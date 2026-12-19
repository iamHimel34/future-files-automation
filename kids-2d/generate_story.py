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

# Prime-sized pools combine into thousands of deterministic, distinct premises.
# GitHub's workflow run number selects a new combination on every scheduled run.
STORY_OBJECTS = [
    "একটি লাল ঘুড়ির লেজ", "একটি হারানো লাইব্রেরি কার্ড", "একটি নীল ছাতা",
    "একটি কাগজের নৌকা", "একটি ছোট বীজের প্যাকেট", "ভুল নাম লেখা একটি টিফিন বক্স",
    "একটি ঘণ্টা বাজানো খেলনা", "একটি পুরোনো মানচিত্র", "এক জোড়া অসমান জুতো",
    "একটি হারানো রঙ পেন্সিল", "একটি মাটির কলসি", "পাখির বাসার একটি ছবি",
    "একটি ছোট হাতঘড়ি",
]
STORY_PLACES = [
    "স্কুলের বাগানে", "পুকুরপাড়ে", "স্কুলের লাইব্রেরিতে",
    "বাজারের ছোট দোকানে", "স্কুলের রাস্তার পাশে",
]
STORY_PROBLEMS = [
    "জিনিসটি বারবার জায়গা বদলাচ্ছে", "দুজন একই জিনিসের মালিক দাবি করছে",
    "একই চিহ্ন দুই জায়গায় দেখা যাচ্ছে", "একটি গুরুত্বপূর্ণ শব্দ ভুল পড়া হয়েছে",
    "দলের কাজ থেমে যাচ্ছে", "বৃষ্টির পরে কিছু ভিজে গেছে",
    "ঘোষণার সঙ্গে বাস্তব জিনিস মিলছে না", "কেউ ভুল সময় লিখেছে",
    "পথের দিকনির্দেশে গণ্ডগোল হয়েছে", "ছোট ছোট সূত্রে ভিন্ন উত্তর মিলছে",
    "জিনিসটি ফেরত দিতে গিয়ে ভুল বোঝাবুঝি হয়েছে", "গাছের টবের লেবেল বদলে গেছে",
    "বইয়ের পাতায় অদ্ভুত ভাঁজ দেখা গেছে", "খেলার নিয়ম সবাই আলাদা বুঝেছে",
    "দুই বন্ধুর পরিকল্পনা একসঙ্গে মিলছে না", "একটি জিনিসের হিসাব মিলছে না",
    "একটি শব্দের অর্থ ভুল বোঝা হয়েছে",
]
STORY_REVEALS = [
    "শেষ সূত্রটি সবার চোখের সামনেই ছিল", "কেউ দোষী নয়, নির্দেশটাই অস্পষ্ট ছিল",
    "দুটি আলাদা জিনিস দেখতে একই রকম", "যে তথ্যকে ভুল ভাবা হচ্ছিল সেটিই আসল সূত্র",
    "একটি ছোট ভুল বড় বিভ্রান্তি তৈরি করেছে", "সমাধান আসে ভাগাভাগি করে কাজ করার মাধ্যমে",
    "হারানো জিনিসটি আসলে নিরাপদে রাখা ছিল", "দুই পক্ষই কিছুটা ঠিক, কিন্তু পুরোটা নয়",
    "পুরোনো নোট নতুন অর্থ প্রকাশ করে", "সবাই যে সময় ধরেছিল তা ভুল ছিল",
    "একটি সহজ পরীক্ষা সন্দেহ দূর করে", "যে পথটি সহজ মনে হয়েছিল সেটি সঠিক নয়",
    "একটি ছোট শব্দ পুরো নির্দেশ বদলে দেয়", "জিনিসটি হারায়নি, তার অবস্থান বদলেছে",
    "সবার তথ্য একত্র করলে উত্তর মেলে", "নতুন নিয়মে সবাই সমান সুযোগ পায়",
    "শেষে আসল প্রশ্নটি অন্য ছিল", "একজন অপ্রত্যাশিত সহযোগী সূত্র দেয়",
    "সমস্যার সমাধান হয় কাউকে দোষ না দিয়ে সঠিক প্রশ্ন করায়",
]


def select_story_seed(slot_index: int | None = None) -> tuple[str, int]:
    if slot_index is None:
        try:
            configured_slot = os.environ.get("STORY_SLOT_INDEX", "").strip()
            if configured_slot:
                slot_index = int(configured_slot)
        except (TypeError, ValueError):
            slot_index = None
    if slot_index is not None:
        run_number = max(1, int(slot_index) + 1)
    else:
        try:
            run_number = max(1, int(os.environ.get("GITHUB_RUN_NUMBER", "1")))
        except (TypeError, ValueError):
            run_number = 1
    n = run_number - 1
    item = STORY_OBJECTS[n % len(STORY_OBJECTS)]
    place = STORY_PLACES[(n * 3 + 2) % len(STORY_PLACES)]
    problem = STORY_PROBLEMS[(n * 5 + 1) % len(STORY_PROBLEMS)]
    reveal = STORY_REVEALS[(n * 7 + 3) % len(STORY_REVEALS)]
    seed = (
        f"Episode {run_number}: {place} {item} ঘিরে একটি নতুন রহস্য। "
        f"মূল সমস্যা: {problem}। গল্পের আবিষ্কার: {reveal}। "
        "এই চারটি উপাদানকে একটি স্বাভাবিক, সম্পূর্ণ নতুন কাহিনিতে যুক্ত করো।"
    )
    return seed, run_number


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


def normalize_story_fields(story: dict) -> dict:
    """Normalize common model labels without changing story dialogue or plot."""
    if not isinstance(story, dict):
        raise ValueError("Story response must be a JSON object.")
    raw_lines = story.get("lines")
    if not isinstance(raw_lines, list):
        return story

    speaker_aliases = {
        "boy": "boy", "rafi": "boy", "child": "boy", "kid": "boy",
        "রাফি": "boy", "ছেলে": "boy",
        "shopkeeper": "shopkeeper", "shopkeeper_uncle": "shopkeeper",
        "uncle": "shopkeeper", "kaka": "shopkeeper", "দোকানদার": "shopkeeper",
        "দোকানদার_কাকা": "shopkeeper", "কাকা": "shopkeeper",
    }
    scene_aliases = {
        "shop": "shop", "store": "shop", "market": "shop", "bazaar": "shop",
        "road": "road", "street": "road", "path": "road", "roadside": "road",
        "garden": "garden", "school_garden": "garden", "yard": "garden",
        "pond": "pond", "lakeside": "pond", "lake": "pond", "riverbank": "pond",
        "school": "school", "classroom": "school", "library": "school", "schoolyard": "school",
    }
    action_aliases = {
        "talk": "talk", "speak": "talk", "speaking": "talk",
        "walk": "walk", "walking": "walk", "run": "walk",
        "point": "point", "pointing": "point", "show": "point", "showing": "point",
        "look": "look", "looking": "look", "observe": "look", "observing": "look",
        "inspect": "look", "thinking": "look", "think": "look", "nod": "look", "nodding": "look",
        "listen": "look", "listening": "look",
        "wave": "wave", "waving": "wave",
        "surprised": "surprised", "surprise": "surprised", "gasp": "surprised",
        "cheer": "cheer", "cheering": "cheer", "smile": "cheer", "smiling": "cheer",
        "clap": "clap", "clapping": "clap",
    }
    act_aliases = {key: key for key in ACT_ORDER}
    act_aliases.update({
        "opening": "hook", "intro": "hook", "setup": "problem",
        "search": "clue_hunt", "investigation": "clue_hunt",
        "reveal": "discovery", "solution": "teamwork",
        "ending": "resolution", "lesson": "reflection", "moral": "reflection",
    })

    def key(value: object) -> str:
        return re.sub(r"[\s\-]+", "_", str(value or "").strip().lower())

    previous_scene = "garden"
    previous_speaker = "shopkeeper"
    for index, line in enumerate(raw_lines):
        if not isinstance(line, dict):
            continue
        speaker = speaker_aliases.get(key(line.get("speaker")))
        if speaker is None:
            speaker = "boy" if previous_speaker == "shopkeeper" else "shopkeeper"
        line["speaker"] = speaker
        previous_speaker = speaker

        scene = scene_aliases.get(key(line.get("scene")), previous_scene)
        line["scene"] = scene
        previous_scene = scene

        line["action"] = action_aliases.get(key(line.get("action")), "talk")
        act = act_aliases.get(key(line.get("act")))
        line["act"] = act or ""

        text = str(line.get("text", "")).strip()
        line["text"] = text
        bubble = str(line.get("bubble", "")).strip()
        bubble_words = bubble.split()
        if not 2 <= len(bubble_words) <= 5 or len(bubble) > 38:
            bubble = " ".join(text.split()[:4])
            if len(bubble) > 38:
                bubble = bubble[:38].rsplit(" ", 1)[0] or bubble[:38]
        line["bubble"] = bubble
        line["short_highlight"] = line.get("short_highlight") is True

    # Model drafts often contain the full dialogue in order but uneven act tags.
    # Recover those tags from the ordered seven-act story arc without editing dialogue.
    act_sequence = [
        name for name, _ in sorted(ACT_ORDER.items(), key=lambda item: item[1])
    ]
    current_acts = [line.get("act") for line in raw_lines if isinstance(line, dict)]
    act_counts = {act: current_acts.count(act) for act in act_sequence}
    if (
        len(current_acts) >= 48
        and (
            any(act_counts[act] < 3 for act in act_sequence)
            or any(act not in ACT_ORDER for act in current_acts)
            or [ACT_ORDER.get(act, -1) for act in current_acts]
               != sorted(ACT_ORDER.get(act, -1) for act in current_acts)
        )
    ):
        base, extra = divmod(len(raw_lines), len(act_sequence))
        cursor = 0
        for position, act in enumerate(act_sequence):
            amount = base + (1 if position < extra else 0)
            for line in raw_lines[cursor:cursor + amount]:
                if isinstance(line, dict):
                    line["act"] = act
            cursor += amount

    scene_by_act = {
        "hook": "shop", "problem": "road", "clue_hunt": "garden",
        "discovery": "pond", "teamwork": "school",
        "resolution": "garden", "reflection": "road",
    }
    used_scenes = {line.get("scene") for line in raw_lines if isinstance(line, dict)}
    if len(used_scenes) < 4:
        for act, desired_scene in scene_by_act.items():
            if len(used_scenes) >= 4:
                break
            if desired_scene in used_scenes:
                continue
            candidate = next((line for line in raw_lines if isinstance(line, dict) and line.get("act") == act), None)
            if candidate is not None:
                candidate["scene"] = desired_scene
                used_scenes.add(desired_scene)

    action_by_act = {
        "hook": "surprised", "problem": "talk", "clue_hunt": "look",
        "discovery": "point", "teamwork": "clap",
        "resolution": "cheer", "reflection": "wave",
    }
    used_actions = {line.get("action") for line in raw_lines if isinstance(line, dict)}
    if len(used_actions) < 6:
        for act, desired_action in action_by_act.items():
            if len(used_actions) >= 6:
                break
            if desired_action in used_actions:
                continue
            candidate = next((line for line in raw_lines if isinstance(line, dict) and line.get("act") == act), None)
            if candidate is not None:
                candidate["action"] = desired_action
                used_actions.add(desired_action)

    return story


def validate_story(story: dict) -> tuple[int, int]:
    title = str(story.get("title", "")).strip()
    summary = str(story.get("summary", "")).strip()
    lines = story.get("lines")
    if not title or len(title) > 80:
        raise ValueError("Story title is missing or too long.")
    if len(summary) < 30 or len(summary) > 400:
        raise ValueError("Story summary must explain the problem and resolution in 30–400 characters.")
    if not isinstance(lines, list) or not 48 <= len(lines) <= 75:
        raise ValueError(f"Expected 48–75 dialogue beats, received {len(lines) if isinstance(lines, list) else 'invalid'}.")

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
        if count < 12 or count > 30:
            raise ValueError(f"Line {index + 1} should contain 12–30 spoken Bengali words; got {count}.")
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

    if not 950 <= total_words <= 1450:
        raise ValueError(f"Story length must be 950–1,450 words; got {total_words}.")
    if len(set(texts)) != len(texts):
        raise ValueError("Repeated dialogue detected; every turn must advance the story.")
    if len(set(all_words)) / max(1, len(all_words)) < 0.17:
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
    default_model = "meta/muse-ember-1.1:free"
    model = os.environ.get("OPENROUTER_MODEL", default_model).strip() or default_model
    # Avoid the openrouter/free auto-router: it can select reasoning-only
    # models that consume the output budget without returning story text.
    fallback_models = [
        "google/gemma-4-31b-it:free",
        "google/gemma-4-26b-a4b-it:free",
    ]
    model_chain = [model] + [x for x in fallback_models if x != model]
    print(f"STORY_MODEL_CHAIN: {' -> '.join(model_chain)}")
    prompt = f"""
Write an ORIGINAL Bengali children's cartoon story that feels like a polished, engaging episode, not a list of moral lessons.
Story seed (use this as the central premise; do not replace it with the old plant-watering story): {seed}

Previously used topics that must not be repeated: "গাছটার পানি কোথায় যায়?" and "রাত বারোটার কম্বল".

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
- Write EXACTLY 56 dialogue turns: eight turns in each of the seven acts, in this order: hook, problem, clue_hunt, discovery, teamwork, resolution, reflection. Write 950–1,450 Bengali words total, with 12–30 Bengali words in every spoken line.
- Do not return a teaser, outline, synopsis, or shortened sample. A complete beginning-to-ending story is mandatory.
- Alternate the two speakers naturally. Do not add an off-screen narrator or any other speaking character.
- Use all seven acts in order: hook (intriguing opening), problem (clear stakes), clue_hunt (at least two distinct clues), discovery (a plausible explanation), teamwork (a practical solution), resolution (visible result), reflection (short, earned lesson).
- Each clue must change what the characters believe. Do not repeat the same question, observation, or advice.
- Use at least four of the five locations. Location changes must have a story reason, not random sightseeing.
- Include concrete visual actions that can be animated. Avoid abstract discussion and long lectures.
- Keep dialogue warm, conversational and distinctly Bengali. Use varied sentence patterns, natural reactions and a little gentle humour.
- Avoid repetitive filler, generic praise, repeated morals, unnecessary summaries and phrases such as "একদম ঠিক" in many consecutive lines.
- No danger, frightening scenes, injuries, cruelty or unsafe instructions. Child-friendly and reassuring.
- Exactly one line must have short_highlight=true, placed between 30% and 70% of the story, and it must form a satisfying 30-second mini-moment.
- The final act must resolve the central problem and show what changed. Do not end on a cliffhanger.
"""
    # Prefer a direct Gemini API key when configured. This is independent of
    # OpenRouter's free-model daily quota and keeps the workflow usable when
    # one provider is throttled. No credential is printed to the logs.
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    gemini_models = [
        item.strip()
        for item in os.environ.get(
            "GEMINI_MODEL_CHAIN",
            "gemini-3.1-flash-lite,gemini-3.5-flash-lite",
        ).split(",")
        if item.strip()
    ]
    gemini_errors: list[str] = []
    if gemini_key:
        for gemini_model in gemini_models:
            gemini_payload = {
                "systemInstruction": {
                    "parts": [{
                        "text": (
                            "You are an experienced Bengali children's animation head writer. "
                            "Write original, emotionally engaging stories with clear cause-and-effect. "
                            "Return only valid JSON."
                        )
                    }]
                },
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.72,
                    "maxOutputTokens": 14000,
                    "responseMimeType": "application/json",
                },
            }
            gemini_body = json.dumps(gemini_payload).encode("utf-8")
            endpoint = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{gemini_model}:generateContent"
            )
            for attempt in range(3):
                repair_attempted = False
                request = Request(
                    endpoint,
                    data=gemini_body,
                    headers={
                        "x-goog-api-key": gemini_key,
                        "Content-Type": "application/json",
                    },
                    method="POST",
                )
                try:
                    with urlopen(request, timeout=150) as response:
                        envelope = json.loads(response.read().decode("utf-8"))
                    candidates = envelope.get("candidates") or []
                    if not candidates:
                        raise ValueError("Gemini returned no completion candidates.")
                    parts = (
                        (candidates[0].get("content") or {}).get("parts") or []
                    )
                    message_text = "\n".join(
                        str(part.get("text", ""))
                        for part in parts
                        if isinstance(part, dict) and part.get("text")
                    )
                    if not message_text.strip():
                        finish = candidates[0].get("finishReason")
                        raise ValueError(
                            f"Gemini returned no story text (finishReason={finish!r})."
                        )
                    story = normalize_story_fields(parse_json_object(message_text))
                    try:
                        count, words = validate_story(story)
                    except ValueError as contract_error:
                        repair_attempted = True
                        # Flash-Lite sometimes returns a valid but abbreviated
                        # draft. Ask it to repair that exact draft into the full
                        # episode before switching models or failing the job.
                        draft_lines = story.get("lines", [])
                        print(
                            f"STORY_CONTRACT_REPAIR: model={gemini_model}; "
                            f"turns={len(draft_lines) if isinstance(draft_lines, list) else 'invalid'}; "
                            f"reason={contract_error}",
                            file=sys.stderr,
                        )
                        repair_prompt = (
                            "Your previous JSON is an INCOMPLETE draft. Expand and repair it into "
                            "a complete ORIGINAL Bengali children's cartoon episode. Return ONLY the "
                            "full JSON object using the same schema. Requirements: 48–75 complete dialogue "
                            "turns, all seven acts in this order "
                            "(hook, problem, clue_hunt, discovery, teamwork, resolution, reflection), "
                            "at least three meaningful turns per act, 950–1,450 Bengali words total, "
                            "and 12–30 words in every spoken line. "
                            "Keep the same title, characters, central mystery, established facts and "
                            "chronology. Add meaningful clues, visible actions, teamwork and a fully "
                            "resolved ending; do not pad with repeated lines or summaries. Exactly one "
                            "turn between 30% and 70% of the story must have short_highlight=true; every other turn false. "
                            "Use at least four locations and six distinct visual actions. "
                            f"The previous validation error was: {contract_error}. "
                            "Here is your incomplete draft JSON to repair:\n"
                            + json.dumps(story, ensure_ascii=False)
                        )
                        repair_payload = json.loads(json.dumps(gemini_payload))
                        repair_payload["contents"] = [
                            {"role": "user", "parts": [{"text": repair_prompt}]}
                        ]
                        repair_payload["generationConfig"]["maxOutputTokens"] = 14000
                        repair_request = Request(
                            endpoint,
                            data=json.dumps(repair_payload).encode("utf-8"),
                            headers={
                                "x-goog-api-key": gemini_key,
                                "Content-Type": "application/json",
                            },
                            method="POST",
                        )
                        with urlopen(repair_request, timeout=180) as repair_response:
                            repair_envelope = json.loads(
                                repair_response.read().decode("utf-8")
                            )
                        repair_candidates = repair_envelope.get("candidates") or []
                        if not repair_candidates:
                            raise ValueError("Gemini repair returned no completion candidates.")
                        repair_parts = (
                            (repair_candidates[0].get("content") or {}).get("parts") or []
                        )
                        repair_text = "\n".join(
                            str(part.get("text", ""))
                            for part in repair_parts
                            if isinstance(part, dict) and part.get("text")
                        )
                        if not repair_text.strip():
                            raise ValueError(
                                "Gemini repair returned no text; "
                                f"finishReason={repair_candidates[0].get('finishReason')!r}"
                            )
                        story = normalize_story_fields(parse_json_object(repair_text))
                        count, words = validate_story(story)
                    story["line_count"] = count
                    story["word_count"] = words
                    story["language"] = "bn"
                    story["fps"] = 32
                    story["target_duration_seconds"] = 600
                    story["source"] = f"gemini:{gemini_model}"
                    print(
                        f"STORY_PROVIDER_SUCCESS: Gemini {gemini_model}; "
                        f"title={story['title']}; words={words}"
                    )
                    return story
                except HTTPError as exc:
                    if repair_attempted:
                        gemini_errors.append(
                            f"Gemini {gemini_model} story repair HTTP {exc.code}; "
                            "stopping this model to avoid repeated quota calls."
                        )
                        break
                    try:
                        detail_body = exc.read().decode("utf-8", errors="replace")[:900]
                    except Exception:
                        detail_body = str(exc.reason)
                    detail = f"Gemini {gemini_model} HTTP {exc.code}: {detail_body}"
                    gemini_errors.append(detail)
                    # A quota response is model-specific often enough to justify
                    # moving to the next model; do not hammer the same route.
                    if exc.code == 429 or exc.code in {400, 401, 403, 404}:
                        break
                    if exc.code not in {500, 502, 503, 504} or attempt == 2:
                        break
                except (URLError, TimeoutError, ValueError, KeyError, IndexError, json.JSONDecodeError) as exc:
                    gemini_errors.append(f"Gemini {gemini_model}: {exc}")
                    if repair_attempted or attempt == 2:
                        break
                if attempt < 2:
                    delay = 8 * (attempt + 1)
                    print(
                        f"Gemini transient failure; retry {attempt + 2}/3 "
                        f"for {gemini_model} after {delay}s.",
                        file=sys.stderr,
                    )
                    time.sleep(delay)
        print(
            "GEMINI_PROVIDER_EXHAUSTED: " + " | ".join(gemini_errors[-4:]),
            file=sys.stderr,
        )

    if not api_key:
        raise RuntimeError(
            "No usable story provider is configured. Add GEMINI_API_KEY for direct "
            "Gemini generation or wait for the OpenRouter free quota reset."
        )

    payload = {
        "model": model,
        "models": model_chain[1:],
        "temperature": 0.72,
        # GLM and Gemma accept low reasoning budgets; unsupported model params
        # are ignored by OpenRouter while every fallback remains explicitly free.
        "reasoning": {"effort": "low"},
        "max_tokens": 9000,
        "response_format": {"type": "json_object"},
        "provider": {"require_parameters": True},
        "messages": [
            {"role": "system", "content": "You are an experienced Bengali children's animation head writer. Write original, emotionally engaging scripts with clear cause-and-effect. Output only valid JSON."},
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
            with urlopen(request, timeout=110) as response:
                envelope = json.loads(response.read().decode("utf-8"))
            choices = envelope.get("choices") or []
            if not choices:
                raise ValueError("OpenRouter returned no completion choices.")
            choice = choices[0]
            message = choice.get("message") or {}
            finish_reason = choice.get("finish_reason")
            selected_model = envelope.get("model", model)
            try:
                message_text = extract_message_text(message)
            except ValueError as exc:
                raise ValueError(
                    f"Model {selected_model} returned no story text "
                    f"(finish_reason={finish_reason!r}, usage={envelope.get('usage')!r}, "
                    f"message_keys={sorted(message.keys())})."
                ) from exc
            story = normalize_story_fields(parse_json_object(message_text))
            count, words = validate_story(story)
            story["line_count"] = count
            story["word_count"] = words
            story["language"] = "bn"
            story["fps"] = 32
            story["target_duration_seconds"] = 600
            story["source"] = f"openrouter:{envelope.get('model', model)}"
            return story
        except HTTPError as exc:
            # Include the upstream body so a 503/no-provider response is diagnosable.
            try:
                upstream_detail = exc.read().decode("utf-8", errors="replace")[:1200]
            except Exception:
                upstream_detail = ""
            detail = f"HTTP {exc.code}: {upstream_detail or exc.reason}"
            if exc.code in {400, 401, 403}:
                raise RuntimeError(f"OpenRouter request rejected: {detail}") from exc
            if exc.code == 429:
                raise RuntimeError(
                    "OpenRouter free route or upstream provider returned HTTP 429; "
                    "stop now and retry at the next scheduled batch instead of wasting quota."
                ) from exc
            last_error = RuntimeError(detail)
        except (URLError, TimeoutError, KeyError, IndexError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            if isinstance(exc, ValueError):
                break
        if attempt < 2:
            delay = 10 * (attempt + 1)
            print(
                f"Story generation retry {attempt + 2}/3 after {delay}s: {last_error}",
                file=sys.stderr,
            )
            time.sleep(delay)
    raise RuntimeError(f"Could not create a high-quality story from the free model: {last_error}") from last_error


def generate(seed: str, fallback_path: Path) -> dict:
    # Fail closed: never upload the same static fallback when model generation fails.
    story = generate_from_model(seed)
    print(f"STORY_SOURCE model | title={story['title']} | words={story['word_count']}")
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

    # Stop stale 22-pair queue entries that do not carry the new daily batch
    # identity. The current scheduler passes STORY_BATCH_DAY explicitly.
    raw_slot = os.environ.get("STORY_SLOT_INDEX", "").strip()
    batch_day = os.environ.get("STORY_BATCH_DAY", "").strip()
    if raw_slot and not batch_day:
        try:
            legacy_slot = int(raw_slot)
        except ValueError:
            raise SystemExit("STORY_SLOT_INDEX must be an integer.")
        if legacy_slot >= 4:
            raise SystemExit(
                "Blocked stale oversized Kids 2D batch job before story generation: "
                "only four episode pairs per daily run are allowed."
            )

    selected_seed, episode_number = (
        (args.seed.strip(), None)
        if args.seed.strip()
        else select_story_seed()
    )
    story = generate(selected_seed, args.fallback)
    story["story_seed"] = selected_seed
    if episode_number is not None:
        story["episode_number"] = episode_number
    target = args.outdir / "story.json"
    target.write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"STORY_READY title={story['title']} lines={story['line_count']} words={story['word_count']}")


if __name__ == "__main__":
    main()