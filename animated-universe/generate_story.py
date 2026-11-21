from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "story.sample.json"
OUTPUT = ROOT / "artifacts" / "story.json"
ALLOWED_ACTIONS = {"curious", "inspect", "point", "walk", "activate", "surprised", "celebrate"}

SYSTEM_PROMPT = """
You are the lead writer for an original Hindi animated story series called
Future Files: The Midnight Museum. Write one complete, original, family-friendly
micro-story for a 3D animated YouTube Short.

The fixed recurring characters are Ruhan, a curious young museum apprentice,
and Tikki, a small copper-orange clockwork fox. Preserve their identities.
The museum contains mysterious artifacts; an artifact can open an imaginative
world or create an unusual problem. Choose exactly one genre from comedy,
mystery, emotional, adventure, or fantasy. Rotate genre naturally rather than
forcing horror into every story.

Write in natural spoken Hindi using Devanagari. The first scene must create a
specific curiosity gap immediately. Events must connect through clear cause
and effect. Escalate in visual, filmable beats and end with a satisfying reveal,
emotional payoff, or clever joke. Do not end with a generic "part two" tease.

Return exactly six scenes. Every narration should contain 14-24 whitespace-
separated Hindi words. Keep the total narration between 95 and 145 words.
Each scene needs:
- caption: a short Hindi caption, 2-5 words;
- narration: spoken Hindi, no stage directions;
- action: exactly one of curious, inspect, point, walk, activate, surprised,
  celebrate;
- mood: a short Hindi or English mood label.

Use only the fixed characters Ruhan and Tikki. Do not add new speaking
characters. Do not imitate any existing channel, creator, script, catchphrase,
or copyrighted character. Do not use real people or present fiction as fact.
No graphic violence, gore, sexual content, dangerous challenges, or instructions
for wrongdoing. Keep every story suitable for a general audience.

Return valid JSON only with keys title, genre, hook, scenes. No Markdown fences.
""".strip()


def word_count(text: str) -> int:
    return len(re.findall(r"\S+", text.strip()))


def validate_story(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Story response must be a JSON object.")
    for key in ("title", "genre", "hook"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"Missing or invalid story field: {key}")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or len(scenes) != 6:
        raise ValueError("The story must contain exactly six scenes.")

    total_words = 0
    cleaned_scenes: list[dict[str, str]] = []
    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index} must be an object.")
        values: dict[str, str] = {}
        for key in ("caption", "narration", "action", "mood"):
            value = scene.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Scene {index} is missing {key}.")
            values[key] = value.strip()

        count = word_count(values["narration"])
        if not 12 <= count <= 28:
            raise ValueError(
                f"Scene {index} has {count} narration words; expected 12-28."
            )
        if len(values["caption"].split()) > 5:
            raise ValueError(f"Scene {index} caption exceeds five words.")
        action = values["action"].lower()
        if action not in ALLOWED_ACTIONS:
            raise ValueError(
                f"Scene {index} action must be one of: {', '.join(sorted(ALLOWED_ACTIONS))}"
            )
        values["action"] = action
        total_words += count
        cleaned_scenes.append(values)

    if not 85 <= total_words <= 165:
        raise ValueError(
            f"Story has {total_words} narration words; expected 85-165."
        )

    data["title"] = data["title"].strip()
    data["genre"] = data["genre"].strip()
    data["hook"] = data["hook"].strip()
    data["scenes"] = cleaned_scenes
    return data


def extract_json(text: str) -> dict[str, Any]:
    raw = text.strip()
    fence = chr(96) * 3
    if raw.startswith(fence):
        raw = raw.split("\n", 1)[-1]
        if raw.endswith(fence):
            raw = raw[:-len(fence)].strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise
        return json.loads(raw[start : end + 1])


def request_story(api_key: str, model: str, seed: str) -> dict[str, Any]:
    payload = {
        "model": model,
        "temperature": 0.88,
        "max_tokens": 2600,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    "Create a fresh episode from this optional idea seed: "
                    + (seed or "Choose a surprising artifact and an original genre.")
                    + ". Make the six scenes feel like one continuous short film."
                ),
            },
        ],
    }
    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/iamHimel34/future-files-automation",
            "X-Title": "Future Files Midnight Museum",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        result = json.loads(response.read().decode("utf-8"))

    choices = result.get("choices") or []
    if not choices:
        raise ValueError(
            "OpenRouter returned no choices: "
            + str(result.get("error") or result)[:300]
        )
    message = choices[0].get("message") or {}
    raw_content = message.get("content", "")
    if isinstance(raw_content, list):
        raw_content = "".join(
            part.get("text", "")
            for part in raw_content
            if isinstance(part, dict)
        )
    if not isinstance(raw_content, str) or not raw_content.strip():
        raise ValueError("OpenRouter returned an empty story.")
    return validate_story(extract_json(raw_content))


def main() -> int:
    parser = argparse.ArgumentParser(description="Create one original Hindi episode.")
    parser.add_argument("--sample", action="store_true", help="Use the bundled pilot story.")
    parser.add_argument("--seed", default=os.getenv("STORY_SEED", ""))
    args = parser.parse_args()

    if args.sample:
        story = validate_story(json.loads(SAMPLE.read_text(encoding="utf-8")))
        print("Using the bundled pilot story.")
    else:
        api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        if not api_key:
            raise SystemExit(
                "OPENROUTER_API_KEY is missing. Use --sample for the bundled preview."
            )
        model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()
        last_error: Exception | None = None
        story = None
        for attempt in range(1, 4):
            try:
                story = request_story(api_key, model, args.seed)
                print(f"Generated a new story with {model} (attempt {attempt}).")
                break
            except (
                urllib.error.HTTPError,
                urllib.error.URLError,
                TimeoutError,
                ValueError,
                KeyError,
                TypeError,
            ) as exc:
                last_error = exc
                print(
                    f"Story attempt {attempt}/3 failed: "
                    f"{type(exc).__name__}: {str(exc)[:250]}"
                )
                if attempt < 3:
                    time.sleep(attempt * 3)
        if story is None:
            raise SystemExit(
                "Story generation failed after three attempts. "
                "No repeated fallback episode was generated. "
                + str(last_error)
            )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(story, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    total = sum(word_count(scene["narration"]) for scene in story["scenes"])
    print(f"Saved: {story['title']} | {story['genre']} | {total} Hindi words")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
