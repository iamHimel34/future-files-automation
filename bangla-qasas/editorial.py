from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

BENGALI_WORD = re.compile(r"[\u0980-\u09FF]+")
TEXT_FIELDS = ("title", "short_title", "hook", "description", "moral", "religious_note")


def collect_bengali_text(story: dict[str, Any]) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for field in TEXT_FIELDS:
        value = story.get(field)
        if isinstance(value, str):
            rows.append((field, value))
    for group in ("short_scenes", "long_scenes"):
        for index, scene in enumerate(story.get(group, []), 1):
            if isinstance(scene, dict):
                for field in ("caption", "narration"):
                    value = scene.get(field)
                    if isinstance(value, str):
                        rows.append((f"{group}[{index}].{field}", value))
    return rows


def find_bengali_dictionary() -> str | None:
    root = Path("/usr/share/hunspell")
    if not root.exists():
        return None
    for stem in ("bn_BD", "bn_IN", "bn"):
        if (root / f"{stem}.dic").exists() and (root / f"{stem}.aff").exists():
            return str(root / stem)
    for dic in sorted(root.glob("bn*.dic")):
        if dic.with_suffix(".aff").exists():
            return str(dic.with_suffix(""))
    return None


def spellcheck_story(story: dict[str, Any]) -> dict[str, Any]:
    hunspell = shutil.which("hunspell")
    dictionary = find_bengali_dictionary()
    if not hunspell or not dictionary:
        return {
            "status": "unavailable",
            "engine": "Hunspell Bengali dictionary",
            "misspelled_candidates": [],
            "review_required": True,
            "note": "No Bengali dictionary found; spelling was not checked. NFC normalization is not spell-checking.",
        }

    fields = collect_bengali_text(story)
    all_words: list[str] = []
    locations: dict[str, list[str]] = {}
    for field, text in fields:
        for word in BENGALI_WORD.findall(text):
            if len(word) < 2:
                continue
            all_words.append(word)
            locations.setdefault(word, []).append(field)

    payload = "\n".join(all_words) + "\n"
    result = subprocess.run(
        [hunspell, "-d", dictionary, "-l"],
        input=payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode not in (0, 1):
        return {
            "status": "error",
            "engine": "Hunspell Bengali dictionary",
            "misspelled_candidates": [],
            "review_required": True,
            "note": (result.stderr or "Hunspell failed")[-1000:],
        }

    counts = Counter(line.strip() for line in result.stdout.splitlines() if line.strip())
    candidates = [
        {"word": word, "count": count, "locations": sorted(set(locations.get(word, [])))}
        for word, count in sorted(counts.items())
    ]
    return {
        "status": "completed",
        "engine": "Hunspell Bengali dictionary",
        "unique_words_checked": len(set(all_words)),
        "misspelled_candidates": candidates,
        "review_required": bool(candidates),
        "note": "Dictionary flags are review candidates, not automatic corrections. Proper names, colloquial forms and valid inflections may be false positives; a human Bengali proofread is still required.",
    }


def evaluate_story_quality(story: dict[str, Any]) -> dict[str, Any]:
    """Heuristic editorial gate for story craft; it flags weak drafts, not literary truth."""
    scenes = story.get("long_scenes", [])
    body = " ".join(str(scene.get("narration", "")) for scene in scenes if isinstance(scene, dict))
    hook = str(story.get("hook", "")).strip()
    checks = {
        "concise_hook": 0 < len(hook.split()) <= 26 and any(
            marker in hook for marker in ("কিন্তু", "কেন", "ভেতরে", "অথচ", "হঠাৎ", "শেষ", "নয়", "নেই")
        ),
        "concrete_stakes": any(term in body for term in (
            "হারাবে", "হারিয়ে", "শেষ সুযোগ", "বাঁচাতে", "দায়", "বোন", "পরিবার", "চাকরি",
            "টাকা", "বই", "সময়", "ঋণ", "অপেক্ষা", "ভয়"
        )),
        "real_conflict": any(term in body for term in (
            "কিন্তু", "অথচ", "তবু", "পারত", "সিদ্ধান্ত", "দ্বিধা", "ঝুঁকি", "না কি"
        )),
        "natural_dialogue": sum(body.count(mark) for mark in ("“", "”", "বলল", "জিজ্ঞেস করল")) >= 3,
        "earned_reveal": any(term in body for term in (
            "আসলে", "তখন বুঝ", "চিনতে", "কারণ", "সত্যিটা", "জানত", "লুকিয়ে"
        )),
        "specific_payoff": any(term in body for term in (
            "পরদিন", "দরজা", "ফিরে", "হাতে", "চিঠি", "নাম", "খুলে", "রেখে", "শুরু হলো"
        )),
    }
    score = sum(checks.values())
    return {
        "score": score, "maximum": len(checks), "passed": score >= 4,
        "checks": checks,
        "failed_checks": [name for name, passed in checks.items() if not passed],
        "disclaimer": "Heuristic editorial screen only; a human editor must still judge originality, pacing, emotional credibility and Bengali fluency.",
    }


def write_editorial_report(story: dict[str, Any], output: Path) -> dict[str, Any]:
    report = spellcheck_story(story)
    report["story_quality"] = evaluate_story_quality(story)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report
