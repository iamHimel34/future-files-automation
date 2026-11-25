from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image

API_ROOT = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "black-forest-labs/flux.2-klein-4b"


def enabled() -> bool:
    return os.getenv("AI_ART_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}


def _request(url: str, key: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method="GET" if data is None else "POST")
    try:
        with urllib.request.urlopen(request, timeout=240) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[-2500:]
        raise RuntimeError(f"OpenRouter image API returned HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"OpenRouter image request failed: {exc}") from exc


def _endpoint(model: str, key: str) -> dict[str, Any]:
    url = f"{API_ROOT}/images/models/{urllib.parse.quote(model, safe='/')}/endpoints"
    data = _request(url, key)
    candidates = []
    for row in data.get("endpoints") or []:
        params = row.get("supported_parameters") or {}
        if "input_references" not in params:
            continue
        prices = row.get("pricing") or []
        output = [p for p in prices if p.get("billable") == "output_image"]
        references = [p for p in prices if p.get("billable") == "input_reference"]
        rate = max((float(p.get("cost_usd", 0)) for p in output), default=0.04)
        ref_rate = max((float(p.get("cost_usd", 0)) for p in references), default=0.0)
        unit = next((p.get("unit") for p in output), "image")
        ref_unit = next((p.get("unit") for p in references), "image")
        estimate = rate * (1.5 if unit == "megapixel" else 1.0)
        reference_estimate = ref_rate * (1.5 if ref_unit == "megapixel" else 1.0)
        candidates.append({
            "provider_tag": row.get("provider_tag"),
            "estimated_image_usd": max(0.04, estimate + reference_estimate),
            "reference_rate": ref_rate,
            "unit": unit,
        })
    if not candidates:
        raise RuntimeError(f"No {model} endpoint with input_references support; character consistency cannot be enforced")
    return min(candidates, key=lambda row: row["estimated_image_usd"])


def _character_prompt(story: dict[str, Any]) -> str:
    people = []
    for item in story.get("characters", [])[:5]:
        if isinstance(item, dict):
            people.append(
                f"{item.get('name', 'Character')}: {item.get('role', '')}; "
                f"wardrobe and distinctive features: {item.get('clothing', '')}."
            )
    return (
        "An original character continuity sheet for a premium animated Bengali family-drama feature. "
        "Show each person separately in a full-body front view and three-quarter view, plus a small row "
        "of clear emotional expressions. Distinct silhouettes, natural Bangladeshi clothing, coherent anatomy, "
        "expressive faces, detailed fabric and hair, polished stylized 3D animation, refined cinematic lighting. "
        "Plain neutral studio background. Keep each person visually distinct. No lettering, labels, logos or watermark. "
        "Do not imitate any existing channel, film, artist, character or branded design.\n"
        + "\n".join(people)
    )


def _scene_prompt(story: dict[str, Any], scene: dict[str, Any], index: int, total: int, aspect: str, beat: str = "main moment") -> str:
    visual = str(scene.get("visual_prompt", "")).strip()
    if not visual:
        visual = f"{scene.get('caption', '')}. {str(scene.get('narration', ''))[:600]}"
    people = []
    for item in story.get("characters", [])[:5]:
        if isinstance(item, dict):
            people.append(f"{item.get('name', '')} ({item.get('role', '')}; {item.get('clothing', '')})")
    return (
        f"One premium cinematic animated-film frame for an original Bengali story, scene {index} of {total}. "
        "The attached character sheet is the exact continuity reference: preserve the same face, age, skin tone, "
        "hair, clothing, proportions and accessories. Do not redesign the cast. "
        f"Scene action and staging: {visual}. Location: {scene.get('setting', 'Bangladesh')}. "
        f"Frame purpose: {beat}. This frame must capture a distinct story beat, not a duplicate crop. "
        f"Emotional tone: {scene.get('emotion', 'calm')}. Camera: {str(scene.get('shot', 'medium')).replace('_', ' ')} shot. "
        "Compose a readable moment with expressive body language, natural eye-lines, detailed hands, clear foreground, "
        "midground and background, distinctive cinematic framing. Art direction: original high-end stylized 3D animated "
        "feature film, detailed materials and environments, physically coherent soft lighting, subtle volumetric rays, "
        "rich but restrained color grade, atmospheric depth, polished feature-film render. "
        f"Aspect ratio {aspect}. No captions, subtitles, typography, readable signage, logo, watermark, split panels "
        "or storyboard grid. No duplicated people, deformed hands or extra fingers. Original composition only; do not "
        "copy a known creator, channel, film, character, thumbnail or existing frame. Cast: " + "; ".join(people)
    )


def _cache_key(model: str, prompt: str, aspect: str, ref_hash: str = "") -> str:
    return hashlib.sha256("\n".join((model, prompt, aspect, "1K", ref_hash)).encode("utf-8")).hexdigest()


def _is_image(path: Path) -> bool:
    try:
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            return im.format in {"PNG", "JPEG", "WEBP"} and im.width >= 512 and im.height >= 512
    except Exception:
        return False


def _generate(
    key: str, model: str, prompt: str, aspect: str, destination: Path,
    reference: Path | None, provider_tag: str | None,
) -> float:
    body: dict[str, Any] = {
        "model": model, "prompt": prompt, "n": 1, "resolution": "1K",
        "aspect_ratio": aspect, "output_format": "png",
    }
    if reference is not None:
        ref = base64.b64encode(reference.read_bytes()).decode("ascii")
        body["input_references"] = [{
            "type": "image_url", "image_url": {"url": "data:image/png;base64," + ref}
        }]
    if provider_tag:
        body["provider"] = {"only": [provider_tag], "allow_fallbacks": False}
    result = _request(f"{API_ROOT}/images", key, body)
    rows = result.get("data") or []
    image = rows[0].get("b64_json") if rows and isinstance(rows[0], dict) else None
    if not image:
        raise RuntimeError("Image API response contained no b64_json output")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(base64.b64decode(image))
    if not _is_image(destination):
        destination.unlink(missing_ok=True)
        raise RuntimeError("Image model returned an invalid or undersized image")
    return float((result.get("usage") or {}).get("cost", 0.0) or 0.0)


def generate_story_art(story: dict[str, Any], output_dir: Path, cache_dir: Path | None = None) -> dict[str, Any]:
    if not enabled():
        return {"enabled": False, "reason": "AI_ART_ENABLED is false", "short_paths": [], "long_paths": []}
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise RuntimeError("AI artwork enabled but OPENROUTER_API_KEY is missing")
    model = os.getenv("AI_ART_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    try:
        budget = float(os.getenv("AI_ART_BUDGET_USD", "0").strip())
    except ValueError as exc:
        raise RuntimeError("AI_ART_BUDGET_USD must be a numeric USD amount") from exc
    if budget <= 0:
        raise RuntimeError("AI artwork is paid; set an explicit positive AI_ART_BUDGET_USD before enabling it")

    shorts = story.get("short_scenes") or []
    longs = story.get("long_scenes") or []
    if not shorts or not longs:
        raise RuntimeError("AI artwork requires short_scenes and long_scenes")
    endpoint = _endpoint(model, key)
    output_dir.mkdir(parents=True, exist_ok=True)
    cache = cache_dir or output_dir / ".cache"
    cache.mkdir(parents=True, exist_ok=True)

    char_prompt = _character_prompt(story)
    char_digest = _cache_key(model, char_prompt, "16:9")
    char_cache = cache / f"{char_digest}.png"
    char_output = output_dir / "characters.png"
    char_cached = char_cache.exists() and _is_image(char_cache)
    if char_cached:
        shutil.copy2(char_cache, char_output)
        ref_hash_preflight = hashlib.sha256(char_output.read_bytes()).hexdigest()
    else:
        ref_hash_preflight = ""

    # Long scenes get two distinct illustrated beats; each Short scene gets one vertical key image.
    long_beats = ("establishing moment", "decisive action or reaction")
    short_beats = ("single vertical key moment",)
    all_assets = []
    for index, scene in enumerate(longs, 1):
        for beat_index, beat in enumerate(long_beats, 1):
            all_assets.append((scene, index, len(longs), "16:9", "long", beat_index, beat))
    for index, scene in enumerate(shorts, 1):
        for beat_index, beat in enumerate(short_beats, 1):
            all_assets.append((scene, index, len(shorts), "9:16", "short", beat_index, beat))

    planned_missing = 0 if char_cached else 1
    for scene, index, total, aspect, folder, beat_index, beat in all_assets:
        prompt = _scene_prompt(story, scene, index, total, aspect, beat)
        digest = _cache_key(model, prompt, aspect, ref_hash_preflight) if ref_hash_preflight else ""
        candidate = cache / f"{digest}.png" if digest else None
        if candidate is None or not candidate.exists() or not _is_image(candidate):
            planned_missing += 1
    forecast = planned_missing * endpoint["estimated_image_usd"] * 1.15
    if forecast > budget:
        raise RuntimeError(
            f"Budget guard stopped before image generation: {planned_missing} uncached images "
            f"need an estimated {forecast:.2f} USD including reserve; configured budget is {budget:.2f} USD."
        )

    reported_cost = 0.0
    cache_hits = 1 if char_cached else 0
    if not char_cached:
        reported_cost += _generate(
            key, model, char_prompt, "16:9", char_cache, None, endpoint.get("provider_tag")
        ) or endpoint["estimated_image_usd"]
        shutil.copy2(char_cache, char_output)

    ref_hash = hashlib.sha256(char_output.read_bytes()).hexdigest()
    total_scene_assets = len(all_assets)
    global_cursor = 0

    def render_set(items: list[dict[str, Any]], aspect: str, folder: str,
                   beats: tuple[str, ...]) -> list[list[str]]:
        nonlocal reported_cost, cache_hits, global_cursor
        all_paths: list[list[str]] = []
        for index, scene in enumerate(items, 1):
            frame_paths: list[str] = []
            for beat_index, beat in enumerate(beats, 1):
                prompt = _scene_prompt(story, scene, index, len(items), aspect, beat)
                digest = _cache_key(model, prompt, aspect, ref_hash)
                cache_file = cache / f"{digest}.png"
                suffix = f"_frame_{beat_index:02d}" if len(beats) > 1 else ""
                target = output_dir / folder / f"scene_{index:02d}{suffix}.png"
                target.parent.mkdir(parents=True, exist_ok=True)
                if cache_file.exists() and _is_image(cache_file):
                    shutil.copy2(cache_file, target)
                    cache_hits += 1
                else:
                    remaining = total_scene_assets - global_cursor - 1
                    reserve = endpoint["estimated_image_usd"] * remaining * 1.15
                    if reported_cost + endpoint["estimated_image_usd"] + reserve > budget:
                        raise RuntimeError(
                            f"Budget reserve stopped generation before {folder} scene {index}, frame {beat_index}; "
                            "raise the manually approved budget before retrying."
                        )
                    reported_cost += _generate(
                        key, model, prompt, aspect, cache_file, char_output, endpoint.get("provider_tag")
                    ) or endpoint["estimated_image_usd"]
                    shutil.copy2(cache_file, target)
                    time.sleep(0.25)
                frame_paths.append(str(target))
                global_cursor += 1
            all_paths.append(frame_paths)
        return all_paths

    long_paths = render_set(longs, "16:9", "long", long_beats)
    short_paths = render_set(shorts, "9:16", "short", short_beats)
    manifest = {
        "enabled": True,
        "provider": "OpenRouter Image API",
        "model": model,
        "resolution": "1K",
        "long_scene_count": len(long_paths),
        "short_scene_count": len(short_paths),
        "long_images": sum(len(row) for row in long_paths),
        "short_images": sum(len(row) for row in short_paths),
        "long_beats_per_scene": len(long_beats),
        "cache_hits": cache_hits,
        "reported_cost_usd": round(reported_cost, 4),
        "configured_budget_usd": budget,
        "forecast_usd": round(forecast, 4),
        "character_reference": str(char_output),
        "original_artwork": True,
        "note": "Original AI-generated scene artwork with a shared character reference; no reference-channel frames or assets are used.",
    }
    (output_dir / "ai_art_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {**manifest, "short_paths": short_paths, "long_paths": long_paths}
