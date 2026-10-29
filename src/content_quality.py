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
    "the future", "the real danger", "the first surprise", "find a way forward",
}


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def evaluate(data: dict) -> dict:
    checks = []
    score = 0
    title = str(data.get("title", "")).strip()
    title_len = len(title)
    title_ok = 18 <= title_len <= 60 and not any(x in title.lower() for x in ("amazing", "ultimate", "unbelievable"))
    score += 15 if title_ok else (7 if 12 <= title_len <= 75 else 0)
    checks.append({"name": "title", "passed": title_ok, "detail": f"{title_len} characters; target 18–60, specific wording"})

    hook = str(data.get("hook", "")).strip()
    hook_words = words(hook)
    hook_ok = 8 <= len(hook_words) <= 32 and not hook.lower().startswith(("imagine", "welcome", "in this video"))
    score += 20 if hook_ok else (8 if len(hook_words) >= 5 else 0)
    checks.append({"name": "hook", "passed": hook_ok, "detail": f"{len(hook_words)} words; should open on the event, not filler"})

    scenes = data.get("scenes", [])
    scene_count_ok = isinstance(scenes, list) and len(scenes) == 6
    narrations = [str(s.get("narration", "")).strip() for s in scenes] if scene_count_ok else []
    counts = [len(words(t)) for t in narrations]
    lengths_ok = bool(counts) and all(150 <= n <= 245 for n in counts)
    starts = [" ".join(words(t)[:5]) for t in narrations]
    unique_starts = len(set(starts)) == len(starts)
    generic_flags = sum(1 for t in narrations if any(g in t.lower() for g in GENERIC))
    total_words = sum(counts)
    story_ok = scene_count_ok and lengths_ok and unique_starts and generic_flags <= 2
    score += 35 if story_ok else (18 if scene_count_ok and lengths_ok else 0)
    checks.append({"name": "story", "passed": story_ok, "detail": f"{len(scenes) if isinstance(scenes, list) else 0} scenes; narration word counts {counts}; generic-phrase flags {generic_flags}; total {total_words} words"})

    prompts = [str(s.get("visual_prompt", "")).strip().lower() for s in scenes] if scene_count_ok else []
    captions = [str(s.get("caption", "")).strip().lower() for s in scenes] if scene_count_ok else []
    visuals_ok = len(set(prompts)) == len(prompts) and all(len(words(p)) >= 8 for p in prompts) and len(set(captions)) == len(captions)
    score += 20 if visuals_ok else 8
    checks.append({"name": "visuals_and_captions", "passed": visuals_ok, "detail": "Distinct prompts and captions across all six scenes"})

    description = str(data.get("description", "")).strip()
    tags = data.get("tags", [])
    metadata_ok = len(description) >= 100 and isinstance(tags, list) and len(tags) >= 5
    score += 10 if metadata_ok else 3
    checks.append({"name": "metadata", "passed": metadata_ok, "detail": f"description {len(description)} characters; {len(tags) if isinstance(tags, list) else 0} tags"})

    mode = str(data.get("generation_mode", "template"))
    checks.append({"name": "llm_generation", "passed": mode == "openrouter", "detail": "Model-generated episode" if mode == "openrouter" else "Built-in template fallback detected; publishing is blocked"})
    report = {
        "title": title, "score": score, "generation_mode": mode,
        "publish_eligible": score >= 65 and mode == "openrouter",
        "checks": checks,
        "note": "Heuristic checks catch obvious repetition and weak packaging; they cannot guarantee audience retention or artistic quality.",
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
        print("QUALITY GATE FAILED: this episode will not be uploaded. Check OPENROUTER_API_KEY and improve the generated script.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
