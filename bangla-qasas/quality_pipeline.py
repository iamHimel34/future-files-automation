from __future__ import annotations

import argparse
import asyncio
import base64
import json
import math
import os
import re
import subprocess
import unicodedata
import requests
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = ROOT.parent / "artifacts" / "quality-production"
TEXT_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")
# This free endpoint is temporary; after its retirement, set OPENROUTER_IMAGE_MODEL
# to a model that you have explicitly budgeted for.
IMAGE_MODEL = os.getenv("OPENROUTER_IMAGE_MODEL", "recraft/recraft-v4.1-flash-v2:free")
VOICE = os.getenv("TTS_VOICE", "bn-BD-NabanitaNeural")
FPS = 30
LONG_SCENES = 14
SHORT_SCENES = 8
FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/noto/NotoSansBengali-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf",
)

SYSTEM_PROMPT = """তুমি বাংলাদেশের দর্শকদের জন্য একজন অভিজ্ঞ বাংলা screenwriter, story editor এবং animation storyboard artist।
একটি সম্পূর্ণ মৌলিক, আবেগপূর্ণ, cinematic Bengali social/moral story লিখবে। কোনো YouTube channel, creator,
studio, copyrighted story, existing character, thumbnail বা branding নকল করবে না। গল্পে পরিবার, প্রতিবেশী,
বিশ্বাস, দায়িত্ব, ক্ষমা, লোভ, অহংকার, ন্যায়বোধ, দয়া বা সামাজিক দ্বন্দ্ব থাকতে পারে; কিন্তু cliché moral lecture নয়।

STORY RULES:
- প্রথম ১০ সেকেন্ডে শক্ত hook: অস্বাভাবিক ঘটনা, কঠিন প্রশ্ন, বিপদ বা রহস্য। পরিচিতি/ভূমিকা নয়।
- protagonist-এর স্পষ্ট লক্ষ্য, বাস্তব stakes, believable antagonist/obstacle, মূল্য দিতে হয় এমন কঠিন সিদ্ধান্ত থাকতে হবে।
- ২-৪টি চরিত্রের আলাদা motive থাকবে। অন্তত ৫টি natural, short dialogue line থাকবে, quotation marks-সহ narration-এর মধ্যে।
- mid-story reveal আগের clue থেকে যৌক্তিকভাবে আসবে। ending-এ দৃশ্যমান consequence থাকবে, বক্তৃতা নয়।
- ১৪টি long scene-এ প্রতিটিতে ১০৫-১২৫ বাংলা whitespace-separated শব্দ। মোট গল্প অন্তত ১৪৫০ শব্দ।
- প্রত্যেক scene আগের scene-এর ফল; setting, action, framing, mood বারবার একই হবে না।
- short version: ঠিক ৮টি scene, প্রতিটিতে ১৩-১৮ শব্দ; ৪৫-৬৫ সেকেন্ডের teaser arc, শেষ পর্যন্ত মূল রহস্যের সব উত্তর বলে দেবে না।
- short_scenes-এর প্রতিটি visual_scene_index একটি long scene-এর 1-14 index নির্দেশ করবে।
- character_bible-এ ২-৪টি original character; প্রতিটির id, name, age_range, appearance, outfit, distinguishing_features থাকবে। চরিত্রের চেহারা সব visual_prompt-এ consistent রাখবে।
- long_scenes-এর প্রতিটি item-এ caption, setting, focus (character id list), emotion, shot, camera_motion, visual_prompt, narration থাকবে।
- visual_prompt ইংরেজিতে ৩০-৬০ শব্দ; location, foreground/midground/background, character pose, facial expression, lighting, composition, weather/props স্পষ্ট বলবে। ছবিতে কোনো লেখা, watermark, logo, subtitle থাকবে না।
- setting / action যেন একই পুরোনো ব্যাগ, হারানো টাকা, মৃত বাবার ছবি, লাইব্রেরি বা আকস্মিক পুরস্কারের গল্প না হয়। নতুন premise নিজে আবিষ্কার করো।
- ধর্মীয় আয়াত/হাদিস উদ্ধৃতি, নম্বর, ঐতিহাসিক দাবি বা যাচাইহীন fact বানাবে না। উদ্ধৃতি না থাকলে religious_note-এ তা স্পষ্ট বলবে।
- বাংলা হবে স্বাভাবিক, কথ্য, উচ্চারণে পরিষ্কার; অতিরিক্ত সাধুভাষা, কৃত্রিম কান্না, পুনরাবৃত্তি নিষিদ্ধ।
VISUAL DIRECTION:
Original premium 2D animated-film illustration, hand-painted environment, expressive character acting, clean linework,
layered depth, cinematic lighting, rich but controlled color grading, detailed background props and strong visual
storytelling. Every scene should be a distinct storyboard composition. This is an original art direction; do not
reference or imitate a named channel, artist, studio, or existing film.
Return valid JSON only, with keys:
title, short_title, hook, description_bn, description_en, moral, religious_note, character_bible, long_scenes, short_scenes.
No markdown fences or additional text."""

def request_json(url: str, payload: dict[str, Any], key: str, timeout: int = 180) -> dict[str, Any]:
    if not key.strip():
        raise RuntimeError("OPENROUTER_API_KEY is empty; set it in GitHub Actions secrets.")
    headers = {
        "Authorization": f"Bearer {key.strip()}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/iamHimel34/future-files-automation",
        "X-Title": "Original Bengali Animated Story Pipeline",
    }
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    if not response.ok:
        auth_sent = bool(response.request and response.request.headers.get("Authorization"))
        raise RuntimeError(
            f"API returned HTTP {response.status_code}; auth_header_present_on_request={auth_sent}; "
            f"final_url={response.url}; body={response.text[:1200]}"
        )
    try:
        return response.json()
    except ValueError as exc:
        raise RuntimeError("OpenRouter returned invalid JSON") from exc

def normalize(value: str) -> str:
    return unicodedata.normalize("NFC", value).replace("\u00a0", " ").strip()

def count_words(value: str) -> int:
    return len(normalize(value).split())

def validate_story(story: dict[str, Any]) -> None:
    for field in ("title", "short_title", "hook", "description_bn", "description_en",
                  "moral", "religious_note", "character_bible", "long_scenes", "short_scenes"):
        if not story.get(field):
            raise ValueError(f"Missing story field: {field}")
    if len(story["long_scenes"]) != LONG_SCENES:
        raise ValueError(f"Expected exactly {LONG_SCENES} long scenes")
    if len(story["short_scenes"]) != SHORT_SCENES:
        raise ValueError(f"Expected exactly {SHORT_SCENES} short scenes")
    if not 2 <= len(story["character_bible"]) <= 4:
        raise ValueError("Character bible must contain 2-4 original characters")
    character_ids = set()
    for character in story["character_bible"]:
        for field in ("id", "name", "age_range", "appearance", "outfit", "distinguishing_features"):
            if not character.get(field):
                raise ValueError(f"Character is missing {field}")
        character_ids.add(str(character["id"]))
    total_words = 0
    settings = set()
    shots = set()
    for index, scene in enumerate(story["long_scenes"], 1):
        for field in ("caption", "setting", "focus", "emotion", "shot", "camera_motion", "visual_prompt", "narration"):
            if not scene.get(field):
                raise ValueError(f"Long scene {index} missing {field}")
        words = count_words(scene["narration"])
        if not 105 <= words <= 125:
            raise ValueError(f"Long scene {index} has {words} words; expected 105-125")
        if not 30 <= count_words(scene["visual_prompt"]) <= 60:
            raise ValueError(f"Long scene {index} visual_prompt must contain 30-60 words")
        if not isinstance(scene["focus"], list) or not set(scene["focus"]).issubset(character_ids):
            raise ValueError(f"Long scene {index} references an unknown character")
        settings.add(str(scene["setting"]))
        shots.add(str(scene["shot"]))
        total_words += words
    if total_words < 1450:
        raise ValueError(f"Long story is too short ({total_words} words; minimum 1450)")
    if len(settings) < 7:
        raise ValueError("Long story needs at least 7 distinct settings")
    if len(shots) < 4:
        raise ValueError("Long story needs at least 4 different shot types")
    for index, scene in enumerate(story["short_scenes"], 1):
        for field in ("caption", "visual_scene_index", "emotion", "narration"):
            if field not in scene:
                raise ValueError(f"Short scene {index} missing {field}")
        words = count_words(scene["narration"])
        if not 13 <= words <= 18:
            raise ValueError(f"Short scene {index} has {words} words; expected 13-18")
        if not 1 <= int(scene["visual_scene_index"]) <= LONG_SCENES:
            raise ValueError(f"Short scene {index} has invalid visual_scene_index")
    if count_words(story["moral"]) > 30:
        raise ValueError("Moral must be concise (30 words maximum)")
    story["title"] = normalize(str(story["title"]))
    story["short_title"] = normalize(str(story["short_title"]))
    story["hook"] = normalize(str(story["hook"]))

def generate_story(api_key: str) -> dict[str, Any]:
    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": (
            "আজকের জন্য সম্পূর্ণ নতুন premise বেছে নাও। বাংলাদেশের দর্শকের উপযোগী বাস্তবসম্মত পরিবেশ ও সংলাপ লেখো। "
            "পুরোনো sample বা পরিচিত moral-story trope ব্যবহার করবে না। ১৪টি long scene এবং ৮টি short scene-এর "
            "সব word-count ও JSON schema কঠোরভাবে মেনে চলো।"
        )},
    ]
    last_error: Exception | None = None
    for attempt in range(1, 4):
        response = request_json(
            "https://openrouter.ai/api/v1/chat/completions",
            {"model": TEXT_MODEL, "temperature": 0.9 if attempt == 1 else 0.75,
             "max_tokens": 11000, "response_format": {"type": "json_object"},
             "messages": messages},
            api_key,
        )
        choices = response.get("choices") or []
        if not choices:
            last_error = ValueError("Text model returned no choices")
        else:
            raw = (choices[0].get("message") or {}).get("content", "")
            if isinstance(raw, list):
                raw = "".join(str(part.get("text", "")) for part in raw if isinstance(part, dict))
            try:
                start, end = raw.find("{"), raw.rfind("}")
                story = json.loads(raw[start:end + 1])
                validate_story(story)
                story["generation_model"] = response.get("model", TEXT_MODEL)
                story["generation_mode"] = "openrouter"
                return story
            except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
                last_error = exc
        if attempt < 3:
            messages.append({"role": "user", "content": (
                f"আগের JSON গ্রহণযোগ্য হয়নি: {last_error}. সম্পূর্ণ নতুন করে valid JSON লিখো; "
                "সব ১৪ long scene, ৮ short scene, word-count এবং character schema ঠিক করো।"
            )})
    raise RuntimeError(f"Could not generate a validated story after 3 attempts: {last_error}")

def generate_image(api_key: str, prompt: str, output: Path, aspect_ratio: str) -> None:
    payload = {"model": IMAGE_MODEL, "prompt": prompt, "aspect_ratio": aspect_ratio,
               "response_format": "url"}
    response = request_json("https://openrouter.ai/api/v1/images", payload, api_key, timeout=240)
    images = response.get("data") or []
    if not images:
        raise RuntimeError("Image API returned no image data")
    item = images[0]
    encoded = item.get("b64_json")
    if encoded:
        output.write_bytes(base64.b64decode(encoded))
    elif item.get("url"):
        with urllib.request.urlopen(str(item["url"]), timeout=180) as image_response:
            output.write_bytes(image_response.read())
    else:
        raise RuntimeError("Image API response contained neither b64_json nor url")
    if not output.exists() or output.stat().st_size < 10_000:
        raise RuntimeError(f"Generated image is empty or too small: {output}")
    with Image.open(output) as image:
        image.verify()
    cost = (response.get("usage") or {}).get("cost")
    if cost not in (None, 0, 0.0, "0", "0.0"):
        raise RuntimeError(f"Configured image endpoint was not free (reported cost={cost}); stopping.")
    print(f"Generated {output.name}; model={IMAGE_MODEL}; reported_cost={cost}")

def make_art_prompt(scene: dict[str, Any], characters: list[dict[str, Any]], aspect_ratio: str) -> str:
    cast = []
    focus = set(scene.get("focus", []))
    for item in characters:
        if item["id"] in focus:
            cast.append(
                f'{item["name"]}: age {item["age_range"]}; appearance {item["appearance"]}; '
                f'outfit {item["outfit"]}; distinguishing features {item["distinguishing_features"]}.'
            )
    framing = "Wide cinematic 16:9 frame with safe central subject placement." if aspect_ratio == "16:9" else \
              "Vertical 9:16 composition; keep faces and key action in the central safe area."
    return (
        "Create an original premium hand-drawn 2D animated film still. " + str(scene["visual_prompt"]) + " "
        + "Character continuity bible: " + " ".join(cast) + " "
        + framing + " Layered foreground, midground and background, expressive readable faces, "
        "detailed South Asian/Bangladeshi environment, painterly textures, controlled cinematic lighting, "
        "natural anatomy and consistent costume details. No text, no subtitles, no watermark, no logo, "
        "no panels, no collage, no reference to existing creators or films."
    )

def speech_style(emotion: str) -> tuple[str, str]:
    styles = {
        "tense": ("-5%", "-1Hz"), "worried": ("-7%", "-2Hz"),
        "sad": ("-10%", "-2Hz"), "angry": ("+3%", "+1Hz"),
        "hopeful": ("+2%", "+1Hz"), "warm": ("-2%", "+0Hz"),
        "surprised": ("+4%", "+2Hz"), "calm": ("-3%", "+0Hz"),
    }
    return styles.get(emotion, ("-2%", "+0Hz"))

async def synthesize_with_timing(text: str, path: Path, emotion: str) -> tuple[str, list[dict[str, Any]]]:
    import edge_tts
    rate, pitch = speech_style(emotion)
    errors = []
    for voice in (VOICE, "bn-BD-PradeepNeural", "bn-BD-NabanitaNeural"):
        if voice in errors:
            continue
        boundaries: list[dict[str, Any]] = []
        try:
            communicator = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch,
                                                volume="+0%", boundary="WordBoundary")
            with path.open("wb") as handle:
                async for chunk in communicator.stream():
                    if chunk.get("type") == "audio":
                        handle.write(chunk["data"])
                    elif chunk.get("type") == "WordBoundary":
                        boundaries.append({
                            "offset": float(chunk["offset"]) / 10_000_000,
                            "duration": float(chunk["duration"]) / 10_000_000,
                            "text": str(chunk.get("text", "")),
                        })
            if path.stat().st_size < 2_000 or not boundaries:
                raise RuntimeError("TTS returned empty audio or missing word boundaries")
            aligned = align_word_boundaries(text, boundaries)
            return voice, aligned
        except Exception as exc:
            errors.append(f"{voice}: {exc}")
            path.unlink(missing_ok=True)
    raise RuntimeError("All neural Bengali voices failed: " + " | ".join(errors))

def align_word_boundaries(narration: str, boundaries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    words = normalize(narration).split()
    clean = lambda value: "".join(
        char for char in unicodedata.normalize("NFC", value)
        if unicodedata.category(char)[0] in {"L", "M", "N"}
    )
    aligned: list[dict[str, Any]] = []
    cursor = 0
    for word in words:
        target = clean(word)
        joined = ""
        start = None
        end = None
        while cursor < len(boundaries) and len(joined) < len(target):
            part = boundaries[cursor]
            if start is None:
                start = float(part["offset"])
            joined += clean(str(part["text"]))
            end = float(part["offset"]) + float(part["duration"])
            cursor += 1
        if joined != target or start is None or end is None:
            raise ValueError(f"Cannot align TTS word: {word}")
        aligned.append({"text": word, "offset": start, "duration": max(0.04, end - start)})
    if cursor != len(boundaries):
        extra = boundaries[cursor:]
        if any(clean(str(item.get("text", ""))) for item in extra):
            raise ValueError("TTS returned unaligned extra word boundaries")
    return aligned

def stamp(seconds: float) -> str:
    total = max(0, round(seconds * 100))
    hours, total = divmod(total, 360000)
    minutes, total = divmod(total, 6000)
    secs, centis = divmod(total, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"

def make_ass(boundaries: list[dict[str, Any]], width: int, height: int) -> str:
    font_size = 43 if height < width else 46
    margin_v = 58 if height < width else 126
    header = f"""[Script Info]
ScriptType: v4.00+
WrapStyle: 2
ScaledBorderAndShadow: yes
PlayResX: {width}
PlayResY: {height}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Noto Sans Bengali,{font_size},&H00FFFFFF,&H0000D7FF,&HDD101010,&H88000000,-1,0,0,0,100,100,0,0,1,3,2,2,64,64,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    groups: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    for word in boundaries:
        if current:
            pause = float(word["offset"]) - (
                float(current[-1]["offset"]) + float(current[-1]["duration"])
            )
            if len(current) >= 4 or pause >= 0.4:
                groups.append(current)
                current = []
        current.append(word)
    if current:
        groups.append(current)
    events = []
    for group in groups:
        start = float(group[0]["offset"])
        end = float(group[-1]["offset"]) + float(group[-1]["duration"])
        text_parts = []
        for word in group:
            centiseconds = max(1, round(float(word["duration"]) * 100))
            safe_word = str(word["text"]).replace("{", "").replace("}", "")
            text_parts.append(f"{{\\kf{centiseconds}}}{safe_word}")
        events.append(
            f"Dialogue: 0,{stamp(start)},{stamp(max(start + 0.12, end))},Caption,,0,0,0,,"
            + " ".join(text_parts)
        )
    return header + "\n".join(events) + "\n"

def run(command: list[str]) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"Command failed: {' '.join(command[:8])}\n{result.stderr[-2500:]}")

def media_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(result.stdout.strip())

def render_scene_clip(image: Path, audio: Path, boundaries: list[dict[str, Any]],
                      output: Path, aspect: str) -> float:
    vertical = aspect == "9:16"
    width, height = (720, 1280) if vertical else (1280, 720)
    duration = media_duration(audio)
    if duration <= 1:
        raise ValueError("Narration clip is unexpectedly short")
    ass = output.with_suffix(".ass")
    ass.write_text(make_ass(boundaries, width, height), encoding="utf-8")
    ass_filter = "subtitles=" + ass.as_posix().replace(":", r"\:")
    if vertical:
        zoom = (
            "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            "zoompan=z='min(zoom+0.00014,1.07)':x='iw/2-(iw/zoom/2)':"
            "y='ih/2-(ih/zoom/2)':d=1:s=720x1280:fps=30"
        )
    else:
        zoom = (
            "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
            "zoompan=z='min(zoom+0.00012,1.07)':x='iw/2-(iw/zoom/2)':"
            "y='ih/2-(ih/zoom/2)':d=1:s=1280x720:fps=30"
        )
    video_filter = zoom + "," + ass_filter + ",format=yuv420p"
    ambient = "anoisesrc=color=pink:sample_rate=48000:amplitude=0.004"
    mix = (
        "[1:a]afade=t=in:st=0:d=0.12,volume=1.0[voice];"
        "[2:a]lowpass=f=1400,volume=0.16[amb];"
        "[voice][amb]amix=inputs=2:duration=first:dropout_transition=0[aout]"
    )
    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-framerate", str(FPS), "-i", str(image),
        "-i", str(audio), "-f", "lavfi", "-t", f"{duration:.3f}", "-i", ambient,
        "-filter_complex", f"[0:v]{video_filter}[vout];{mix}",
        "-map", "[vout]", "-map", "[aout]", "-t", f"{duration:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "2",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
        "-shortest", "-movflags", "+faststart", str(output),
    ])
    ass.unlink(missing_ok=True)
    return duration

def concat_clips(clips: list[Path], output: Path, work: Path) -> float:
    listing = work / f"{output.stem}-concat.txt"
    listing.write_text("".join(f"file '{clip.resolve().as_posix()}'\n" for clip in clips), encoding="utf-8")
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat",
         "-safe", "0", "-i", str(listing), "-c", "copy", "-movflags", "+faststart", str(output)])
    return media_duration(output)

def thumbnail(image_path: Path, title: str, output: Path) -> None:
    with Image.open(image_path) as source:
        image = source.convert("RGB")
        target_ratio = 16 / 9
        ratio = image.width / image.height
        if ratio > target_ratio:
            crop_w = int(image.height * target_ratio)
            left = (image.width - crop_w) // 2
            image = image.crop((left, 0, left + crop_w, image.height))
        else:
            crop_h = int(image.width / target_ratio)
            top = (image.height - crop_h) // 2
            image = image.crop((0, top, image.width, top + crop_h))
        image = image.resize((1280, 720))
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for y in range(330, 720):
        alpha = int(190 * (y - 330) / 390)
        draw.rectangle((0, y, 1280, y + 1), fill=(0, 0, 0, alpha))
    image = Image.alpha_composite(image.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(image)
    font_path = next((p for p in FONT_CANDIDATES if Path(p).exists()), None)
    if not font_path:
        raise RuntimeError("Noto Sans Bengali font not found")
    font = ImageFont.truetype(font_path, 62, layout_engine=ImageFont.Layout.RAQM)
    words = normalize(title).split()
    lines: list[str] = []
    line = ""
    for word in words:
        candidate = (line + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=font, stroke_width=3)[2] > 1120 and line:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    y = 520 - (len(lines) - 1) * 38
    for text in lines[:2]:
        draw.text((72, y), text, font=font, fill="white", stroke_width=4, stroke_fill=(0, 0, 0, 230))
        y += 80
    image.convert("RGB").save(output, quality=94)

def build(api_key: str, out: Path) -> dict[str, Any]:
    out.mkdir(parents=True, exist_ok=True)
    art_dir, audio_dir, clips_dir = out / "art", out / "audio", out / "clips"
    for folder in (art_dir, audio_dir, clips_dir):
        folder.mkdir(parents=True, exist_ok=True)
    story = generate_story(api_key)
    (out / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
    long_art: list[Path] = []
    short_art: list[Path] = []
    for index, scene in enumerate(story["long_scenes"], 1):
        image = art_dir / f"long_{index:02d}.png"
        prompt = make_art_prompt(scene, story["character_bible"], "16:9")
        generate_image(api_key, prompt, image, "16:9")
        long_art.append(image)
    for index, scene in enumerate(story["short_scenes"], 1):
        image = art_dir / f"short_{index:02d}.png"
        source_scene = story["long_scenes"][int(scene["visual_scene_index"]) - 1]
        short_scene = {**source_scene, "focus": source_scene["focus"],
                       "visual_prompt": source_scene["visual_prompt"] + " Portrait framing for a vertical teaser."}
        prompt = make_art_prompt(short_scene, story["character_bible"], "9:16")
        generate_image(api_key, prompt, image, "9:16")
        short_art.append(image)

    long_clips, short_clips = [], []
    used_voices: set[str] = set()
    long_durations, short_durations = [], []
    for index, scene in enumerate(story["long_scenes"], 1):
        audio = audio_dir / f"long_{index:02d}.mp3"
        voice, boundaries = asyncio.run(synthesize_with_timing(scene["narration"], audio, scene["emotion"]))
        used_voices.add(voice)
        clip = clips_dir / f"long_{index:02d}.mp4"
        long_durations.append(render_scene_clip(long_art[index - 1], audio, boundaries, clip, "16:9"))
        long_clips.append(clip)
        print(f"Rendered long scene {index}/{LONG_SCENES}")
    for index, scene in enumerate(story["short_scenes"], 1):
        audio = audio_dir / f"short_{index:02d}.mp3"
        voice, boundaries = asyncio.run(synthesize_with_timing(scene["narration"], audio, scene["emotion"]))
        used_voices.add(voice)
        clip = clips_dir / f"short_{index:02d}.mp4"
        short_durations.append(render_scene_clip(short_art[index - 1], audio, boundaries, clip, "9:16"))
        short_clips.append(clip)
        print(f"Rendered short scene {index}/{SHORT_SCENES}")

    long_path = out / "episode-long.mp4"
    short_path = out / "episode-short.mp4"
    long_duration = concat_clips(long_clips, long_path, out)
    short_duration = concat_clips(short_clips, short_path, out)
    if not 480 <= long_duration <= 780:
        raise RuntimeError(f"Long episode duration {long_duration:.1f}s is outside the 8-13 minute validation window")
    if not 35 <= short_duration <= 80:
        raise RuntimeError(f"Short duration {short_duration:.1f}s is outside the 35-80 second window")
    thumb_path = out / "thumbnail.jpg"
    thumbnail(long_art[0], story["title"], thumb_path)
    report = {
        "status": "rendered",
        "title": story["title"],
        "long_video_seconds": round(long_duration, 2),
        "short_video_seconds": round(short_duration, 2),
        "long_scene_count": len(long_clips),
        "short_scene_count": len(short_clips),
        "long_word_count": sum(count_words(x["narration"]) for x in story["long_scenes"]),
        "voice_models": sorted(used_voices),
        "image_model": IMAGE_MODEL,
        "art_method": "AI-generated original scene illustrations with camera motion, not frame-by-frame character animation",
        "outputs": ["episode-long.mp4", "episode-short.mp4", "thumbnail.jpg", "story.json"],
    }
    (out / "production-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report

def main() -> int:
    parser = argparse.ArgumentParser(description="Original Bengali animated-story production pipeline")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise SystemExit("OPENROUTER_API_KEY is required; no sample-story fallback is permitted.")
    if IMAGE_MODEL != "recraft/recraft-v4.1-flash-v2:free":
        raise SystemExit("Paid image models are disabled in this workflow. The configured image model must remain the approved free endpoint.")
    report = build(key, args.output)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
