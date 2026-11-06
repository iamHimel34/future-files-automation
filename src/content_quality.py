from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EPISODE = ROOT / "artifacts" / "episode.json"
REPORT = ROOT / "artifacts" / "content_quality_report.json"
GENERIC = {
    "amazing", "incredible", "insane", "ultimate", "unbelievable",
    "the real danger", "the first surprise", "you won't believe",
    "this changes everything", "watch until the end",
}
FIRST_PERSON = {"i", "i'm", "i've", "i'd", "me", "my", "mine", "we", "we're", "we've", "our", "ours"}


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def evaluate(data: dict) -> dict:
    checks: list[dict] = []
    score = 0
    title = str(data.get("title", "")).strip()
    title_len = len(title)
    title_ok = (
        18 <= title_len <= 60
        and not any(term in title.lower() for term in ("true story", "real story", "you won't believe"))
    )
    score += 15 if title_ok else (7 if 12 <= title_len <= 75 else 0)
    checks.append({"name": "title", "passed": title_ok, "detail": f"{title_len} characters; target 18–60, no unsupported true-story claim"})

    hook = str(data.get("hook", "")).strip()
    hook_words = words(hook)
    hook_ok = 8 <= len(hook_words) <= 32 and not hook.lower().startswith(("imagine", "welcome", "in this video"))
    score += 20 if hook_ok else (8 if len(hook_words) >= 5 else 0)
    checks.append({"name": "hook", "passed": hook_ok, "detail": f"{len(hook_words)} words; opens on a specific unsettling event"})

    scenes = data.get("scenes", [])
    scene_count_ok = isinstance(scenes, list) and len(scenes) == 6
    narrations = [str(s.get("narration", "")).strip() for s in scenes] if scene_count_ok else []
    counts = [len(words(text)) for text in narrations]
    lengths_ok = bool(counts) and all(150 <= count <= 245 for count in counts)
    starts = [" ".join(words(text)[:5]) for text in narrations]
    unique_starts = len(set(starts)) == len(starts)
    pair_first_person = []
    for start in (0, 2, 4):
        pair_words = words(" ".join(narrations[start:start + 2]))
        pair_first_person.append(sum(token in FIRST_PERSON for token in pair_words))
    first_person_ok = len(pair_first_person) == 3 and all(count >= 5 for count in pair_first_person)
    generic_flags = sum(1 for text in narrations if any(phrase in text.lower() for phrase in GENERIC))
    story_ok = (
        scene_count_ok and lengths_ok and unique_starts
        and first_person_ok and generic_flags <= 2
    )
    score += 30 if story_ok else (15 if scene_count_ok and lengths_ok else 0)
    checks.append({
        "name": "three_story_structure",
        "passed": story_ok,
        "detail": (
            f"{len(scenes) if isinstance(scenes, list) else 0} scenes; "
            f"word counts {counts}; first-person markers per two-scene story {pair_first_person}; "
            f"generic-phrase flags {generic_flags}"
        ),
    })

    prompts = [str(scene.get("visual_prompt", "")).strip().lower() for scene in scenes] if scene_count_ok else []
    captions = [str(scene.get("caption", "")).strip().lower() for scene in scenes] if scene_count_ok else []
    short_lines = [len(words(str(scene.get("short_narration", "")))) for scene in scenes] if scene_count_ok else []
    visuals_ok = (
        len(set(prompts)) == len(prompts)
        and all(len(words(prompt)) >= 8 for prompt in prompts)
        and len(set(captions)) == len(captions)
        and all(2 <= len(words(caption)) <= 5 for caption in captions)
    )
    short_ok = bool(short_lines) and all(11 <= count <= 17 for count in short_lines)
    score += 20 if visuals_ok and short_ok else 8
    checks.append({
        "name": "visuals_short_and_captions",
        "passed": visuals_ok and short_ok,
        "detail": f"Distinct scene prompts/captions; Short narration word counts {short_lines}",
    })

    description = str(data.get("description", "")).strip()
    tags = data.get("tags", [])
    metadata_ok = (
        len(description) >= 120
        and "fiction" in description.lower()
        and isinstance(tags, list)
        and len(tags) >= 5
        and any("horror" in str(tag).lower() or "scary" in str(tag).lower() for tag in tags)
    )
    score += 15 if metadata_ok else 3
    checks.append({
        "name": "fiction_disclosure_and_metadata",
        "passed": metadata_ok,
        "detail": f"description {len(description)} characters; fictional framing required; {len(tags) if isinstance(tags, list) else 0} tags",
    })

    mode = str(data.get("generation_mode", "template"))
    model_ok = mode == "openrouter"
    checks.append({
        "name": "llm_generation",
        "passed": model_ok,
        "detail": "Model-generated original script" if model_ok else "Preview/template detected; publishing is blocked",
    })
    required_pass = title_ok and hook_ok and story_ok and visuals_ok and short_ok and metadata_ok
    report = {
        "title": title,
        "score": score,
        "generation_mode": mode,
        "publish_eligible": score >= 85 and model_ok and required_pass,
        "checks": checks,
        "note": "Heuristic checks reject weak packaging, repetitive scripts, and missing fiction disclosure; they cannot guarantee retention, originality, or views.",
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--enforce", action="store_true")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    if not EPISODE.exists():
        print(f"Episode file missing: {EPISODE}")
        return 2
    try:
        data = json.loads(EPISODE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"Cannot read episode JSON: {exc}")
        return 2
    report = evaluate(data)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.enforce and not report["publish_eligible"]:
        print("QUALITY GATE FAILED: require an original model-generated, three-story first-person script with all checks passing.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
