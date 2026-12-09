from __future__ import annotations

import argparse
import json
import os
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SCENES = {"shop", "road", "garden", "pond", "school"}
ACTIONS = {"talk", "walk", "point", "look", "wave", "surprised", "cheer", "clap"}
SPEAKERS = {"boy", "shopkeeper"}


def parse_json_object(text: str) -> dict:
    text = text.strip()
    ticks = chr(96) * 3
    if text.startswith(ticks):
        text = re.sub(r"^" + ticks + r"(?:json)?\s*|\s*" + ticks + r"$", "", text, flags=re.I | re.S)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Model response did not contain a JSON object.")
    value = json.loads(text[start:end + 1])
    if not isinstance(value, dict):
        raise ValueError("Story response must be a JSON object.")
    return value


def validate_story(story: dict) -> tuple[int, int]:
    title = str(story.get("title", "")).strip()
    lines = story.get("lines")
    if not title or len(title) > 80:
        raise ValueError("Story title is missing or too long.")
    if not isinstance(lines, list) or not 48 <= len(lines) <= 78:
        raise ValueError(f"Expected 48–78 dialogue beats, received {len(lines) if isinstance(lines, list) else 'invalid'}.")
    words = 0
    highlight_count = 0
    for index, line in enumerate(lines):
        if not isinstance(line, dict):
            raise ValueError(f"Line {index + 1} is not an object.")
        speaker = line.get("speaker")
        scene = line.get("scene")
        action = line.get("action")
        text = str(line.get("text", "")).strip()
        bubble = str(line.get("bubble", "")).strip()
        if speaker not in SPEAKERS or scene not in SCENES or action not in ACTIONS:
            raise ValueError(f"Line {index + 1} has an unsupported speaker, scene, or action.")
        count = len(text.split())
        if count < 10 or count > 34:
            raise ValueError(f"Line {index + 1} should contain 10–34 Bengali words; got {count}.")
        if not bubble or len(bubble) > 45:
            raise ValueError(f"Line {index + 1} needs a short, readable speech-bubble phrase.")
        words += count
        if line.get("short_highlight") is True:
            highlight_count += 1
    if not 1150 <= words <= 1550:
        raise ValueError(f"Story length must be 1,150–1,550 words; got {words}.")
    if highlight_count != 1:
        raise ValueError("Exactly one dialogue beat must be marked short_highlight=true.")
    return len(lines), words


def generate(seed: str) -> dict:
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is missing from GitHub Actions secrets.")
    model = os.environ.get("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"
    prompt = f"""
Create one ORIGINAL Bengali-language 2D cartoon episode for children, around ten minutes long.
Story seed: {seed or "A kind village adventure about teamwork and solving a small problem."}

The two recurring characters are:
- boy: a curious, kind school-age boy.
- shopkeeper: a patient, funny village shopkeeper who helps the boy think through problems.

Return ONLY a JSON object with this exact structure:
{{
  "title": "short Bengali title",
  "summary": "one-sentence Bengali summary",
  "lines": [
    {{
      "speaker": "boy or shopkeeper",
      "scene": "shop, road, garden, pond, or school",
      "action": "talk, walk, point, look, wave, surprised, cheer, or clap",
      "text": "one natural Bengali spoken turn",
      "bubble": "very short Bengali phrase for the speech bubble",
      "short_highlight": false
    }}
  ]
}}

Strict requirements:
- Write 48–78 dialogue turns and 1,150–1,550 whitespace-separated Bengali words in total.
- Each spoken turn must be 10–34 Bengali words, natural and expressive, suitable for children.
- Alternate speakers naturally; use ONLY the two speakers above.
- Give the story a clear hook, problem, investigation, teamwork, resolution, and a warm ending.
- Use all five locations across the story. Change locations naturally at story beats.
- Use only safe, gentle, age-appropriate events. No frightening violence, injury, dangerous stunts, or adult themes.
- Keep every bubble phrase short enough to fit in one line (about 2–5 Bengali words).
- Mark exactly ONE compelling 30-second moment with short_highlight=true. Put it around the middle of the story.
- Do not include stage directions or narrator text inside spoken dialogue. Let action and scene carry visual storytelling.
- Do not repeat dialogue to inflate the length. Every line must advance the story, reveal a clue, or show a character reaction.
- Ensure the ending resolves the story; no cliffhanger.
"""
    payload = {
        "model": model,
        "temperature": 0.8,
        "max_tokens": 7600,
        "messages": [
            {"role": "system", "content": "You are a Bengali children's animation scriptwriter. Follow the JSON schema and length constraints precisely. Return JSON only."},
            {"role": "user", "content": prompt},
        ],
    }
    body = json.dumps(payload).encode("utf-8")
    last_error: Exception | None = None
    for attempt in range(3):
        request = Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/iamHimel34/future-files-automation",
                "X-Title": "Kids 2D Cartoon Story Pipeline",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=150) as response:
                envelope = json.loads(response.read().decode("utf-8"))
            message = envelope["choices"][0]["message"]["content"]
            story = parse_json_object(message)
            count, words = validate_story(story)
            story["word_count"] = words
            story["line_count"] = count
            story["language"] = "bn"
            story["fps"] = 32
            story["target_duration_seconds"] = 600
            return story
        except (HTTPError, URLError, TimeoutError, KeyError, IndexError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(4 * (attempt + 1))
    raise RuntimeError(f"Could not create a valid original Bengali story after 3 attempts: {last_error}") from last_error


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate and validate an original ten-minute Bengali cartoon story.")
    parser.add_argument("--outdir", type=Path, default=Path("kids-2d/artifacts"))
    parser.add_argument("--seed", default=os.environ.get("STORY_SEED", ""))
    args = parser.parse_args()
    story = generate(args.seed)
    args.outdir.mkdir(parents=True, exist_ok=True)
    target = args.outdir / "story.json"
    target.write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"STORY_READY title={story['title']} lines={story['line_count']} words={story['word_count']}")


if __name__ == "__main__":
    main()
