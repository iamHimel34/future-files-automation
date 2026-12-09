from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SCENES = {"shop", "road", "garden", "pond", "school"}
ACTIONS = {"talk", "walk", "point", "look", "wave", "surprised", "cheer", "clap"}
SPEAKERS = {"boy", "shopkeeper"}
ACT_ORDER = {
    "hook": 0,
    "problem": 1,
    "clue_hunt": 2,
    "discovery": 3,
    "teamwork": 4,
    "resolution": 5,
    "reflection": 6,
}


def parse_json_object(text: str) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Model returned an empty message body.")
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


def extract_message_text(message: dict) -> str:
    if not isinstance(message, dict):
        raise ValueError("Model response omitted the assistant message object.")
    content = message.get("content")
    if isinstance(content, str) and content.strip():
        return content
    if isinstance(content, list):
        chunks = [
            str(item.get("text", ""))
            for item in content
            if isinstance(item, dict) and item.get("type") in {"text", "output_text"}
        ]
        combined = "\n".join(chunk for chunk in chunks if chunk.strip())
        if combined.strip():
            return combined
    # Some free routes return a reasoning field and leave content null.
    for key in ("reasoning", "reasoning_content", "output_text"):
        value = message.get(key)
        if isinstance(value, str) and "{" in value and "}" in value:
            return value
    raise ValueError(f"Model message had no usable text content; keys={sorted(message.keys())}")


def validate_story(story: dict) -> tuple[int, int]:
    title = str(story.get("title", "")).strip()
    summary = str(story.get("summary", "")).strip()
    lines = story.get("lines")
    if not title or len(title) > 80:
        raise ValueError("Story title is missing or too long.")
    if len(summary) < 55 or len(summary) > 320:
        raise ValueError("Story summary must explain the problem and resolution in 55–320 characters.")
    if not isinstance(lines, list) or not 52 <= len(lines) <= 75:
        raise ValueError(f"Expected 52–75 dialogue beats, received {len(lines) if isinstance(lines, list) else 'invalid'}.")

    total_words = 0
    all_words: list[str] = []
    texts: list[str] = []
    speakers: list[str] = []
    acts: list[str] = []
    scenes: set[str] = set()
    actions: set[str] = set()
    highlights: list[int] = []
    for index, line in enumerate(lines):
        if not isinstance(line, dict):
            raise ValueError(f"Line {index + 1} is not an object.")
        speaker = line.get("speaker")
        scene = line.get("scene")
        action = line.get("action")
        act = line.get("act")
        text = str(line.get("text", "")).strip()
        bubble = str(line.get("bubble", "")).strip()
        if speaker not in SPEAKERS or scene not in SCENES or action not in ACTIONS:
            raise ValueError(f"Line {index + 1} has an unsupported speaker, scene, or action.")
        if act not in ACT_ORDER:
            raise ValueError(f"Line {index + 1} has an unsupported story-act label.")
        count = len(text.split())
        if count < 14 or count > 27:
            raise ValueError(f"Line {index + 1} should contain 14–27 spoken Bengali words; got {count}.")
        bubble_words = len(bubble.split())
        if not 2 <= bubble_words <= 5 or len(bubble) > 38:
            raise ValueError(f"Line {index + 1} needs a readable 2–5-word speech bubble.")
        total_words += count
        all_words.extend(text.split())
        texts.append(re.sub(r"\s+", " ", text))
        speakers.append(speaker)
        acts.append(act)
        scenes.add(scene)
        actions.add(action)
        if line.get("short_highlight") is True:
            highlights.append(index)

    if not 1000 <= total_words <= 1350:
        raise ValueError(f"Story length must be 1,000–1,350 words; got {total_words}.")
    if len(set(texts)) / len(texts) < 0.98:
        raise ValueError("Repeated dialogue detected; every turn must advance the story.")
    if len(set(all_words)) / max(1, len(all_words)) < 0.19:
        raise ValueError("Vocabulary diversity is too low; the script appears repetitive.")
    if len(scenes) < 4 or len(actions) < 6:
        raise ValueError("Story needs at least four locations and six distinct visual actions.")
    alternations = sum(speakers[i] != speakers[i - 1] for i in range(1, len(speakers)))
    if alternations / max(1, len(speakers) - 1) < 0.82:
        raise ValueError("Dialogue must alternate between the two recurring characters naturally.")
    if set(acts) != set(ACT_ORDER):
        raise ValueError("Story must include all seven structural acts.")
    order = [ACT_ORDER[act] for act in acts]
    if order != sorted(order):
        raise ValueError("Story acts must progress from hook through reflection without jumping backwards.")
    if any(acts.count(act) < 3 for act in ACT_ORDER):
        raise ValueError("Every story act needs at least three meaningful dialogue turns.")
    if len(highlights) != 1 or not 0.30 <= highlights[0] / len(lines) <= 0.70:
        raise ValueError("Exactly one Short highlight must appear near the middle of the story.")
    if speakers[-1] not in SPEAKERS or acts[-1] != "reflection":
        raise ValueError("The story must end with a reflective, resolved ending.")
    return len(lines), total_words


def load_fallback(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Curated fallback story is missing: {path}")
    story = json.loads(path.read_text(encoding="utf-8"))
    count, words = validate_story(story)
    story["line_count"] = count
    story["word_count"] = words
    story["source"] = "curated_editorial_fallback"
    story["language"] = "bn"
    story["fps"] = 32
    story["target_duration_seconds"] = 600
    return story


def generate_from_model(seed: str) -> dict:
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is missing.")
    model = os.environ.get("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"
    prompt = f"""
Write an ORIGINAL Bengali children's cartoon story that feels like a polished, engaging episode, not a list of moral lessons.
Story seed: {seed or "A school garden plant keeps drying even though a child waters it."}

Recurring characters:
- রাফি (speaker id: boy): curious, observant, sometimes impatient, but willing to learn.
- দোকানদার কাকা (speaker id: shopkeeper): kind, practical, lightly humorous; asks questions rather than simply giving answers.

Return ONLY one JSON object:
{{
  "title": "short Bengali title",
  "summary": "55–320 Bengali characters describing the problem and resolution",
  "lines": [
    {{
      "speaker": "boy or shopkeeper",
      "act": "hook, problem, clue_hunt, discovery, teamwork, resolution, or reflection",
      "scene": "shop, road, garden, pond, or school",
      "action": "talk, walk, point, look, wave, surprised, cheer, or clap",
      "text": "natural spoken Bengali dialogue",
      "bubble": "short 2–5-word Bengali phrase",
      "short_highlight": false
    }}
  ]
}}

Editorial and structure requirements:
- Write 52–75 dialogue turns and 1,000–1,350 Bengali words total. Each spoken line must be 14–27 words.
- Alternate the two speakers naturally. Do not add an off-screen narrator or any other speaking character.
- Use all seven acts in order: hook (intriguing opening), problem (clear stakes), clue_hunt (at least two distinct clues), discovery (a plausible explanation), teamwork (a practical solution), resolution (visible result), reflection (short, earned lesson).
- Each clue must change what the characters believe. Do not repeat the same question, observation, or advice.
- Use at least four of the five locations. Location changes must have a story reason, not random sightseeing.
- Include concrete visual actions that can be animated. Avoid abstract discussion and long lectures.
- Keep dialogue warm, conversational and distinctly Bengali. Use varied sentence patterns, natural reactions and a little gentle humour.
- Avoid repetitive filler, generic praise, repeated morals, unnecessary summaries and phrases such as "একদম ঠিক" in many consecutive lines.
- No danger, frightening scenes, injuries, cruelty or unsafe instructions. Child-friendly and reassuring.
- Exactly one line must have short_highlight=true, placed around the middle, and it must form a satisfying 30-second mini-moment.
- The final act must resolve the central problem and show what changed. Do not end on a cliffhanger.
"""
    payload = {
        "model": model,
        "temperature": 0.72,
        "max_tokens": 6500,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "You are an experienced Bengali children's animation head writer. Write original, emotionally engaging scripts with clear cause-and-effect. Output only valid JSON."},
            {"role": "user", "content": prompt},
        ],
    }
    body = json.dumps(payload).encode("utf-8")
    last_error: Exception | None = None
    for attempt in range(2):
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
            with urlopen(request, timeout=110) as response:
                envelope = json.loads(response.read().decode("utf-8"))
            choices = envelope.get("choices") or []
            if not choices:
                raise ValueError("OpenRouter returned no completion choices.")
            message = choices[0].get("message") or {}
            story = parse_json_object(extract_message_text(message))
            count, words = validate_story(story)
            story["line_count"] = count
            story["word_count"] = words
            story["language"] = "bn"
            story["fps"] = 32
            story["target_duration_seconds"] = 600
            story["source"] = f"openrouter:{envelope.get('model', model)}"
            return story
        except HTTPError as exc:
            # Authentication/configuration errors are not fixed by retrying.
            if exc.code in {400, 401, 403}:
                raise RuntimeError(f"OpenRouter request rejected with HTTP {exc.code}; use curated story fallback.") from exc
            last_error = exc
        except (URLError, TimeoutError, KeyError, IndexError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt == 0:
            time.sleep(3)
    raise RuntimeError(f"Could not create a high-quality story from the free model: {last_error}") from last_error


def generate(seed: str, fallback_path: Path) -> dict:
    try:
        story = generate_from_model(seed)
        print(f"STORY_SOURCE model | title={story['title']} | words={story['word_count']}")
        return story
    except Exception as exc:
        print(f"MODEL_STORY_FALLBACK reason={type(exc).__name__}: {exc}", file=sys.stderr)
        story = load_fallback(fallback_path)
        print(f"STORY_SOURCE curated_fallback | title={story['title']} | words={story['word_count']}")
        return story


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate and validate a Bengali children's story.")
    parser.add_argument("--outdir", type=Path, default=Path("kids-2d/artifacts"))
    parser.add_argument("--seed", default=os.environ.get("STORY_SEED", ""))
    parser.add_argument(
        "--fallback",
        type=Path,
        default=Path("kids-2d/story-library/plant-pot-mystery.json"),
    )
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    story = generate(args.seed, args.fallback)
    target = args.outdir / "story.json"
    target.write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"STORY_READY title={story['title']} lines={story['line_count']} words={story['word_count']}")


if __name__ == "__main__":
    main()
