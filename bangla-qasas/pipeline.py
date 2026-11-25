from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
import unicodedata
from pathlib import Path
from typing import Any

from visuals import render_scene, render_scene_frame, render_thumbnail
from editorial import write_editorial_report
from ai_art import generate_story_art

ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = ROOT.parent / "artifacts" / "bangla-qasas"
SAMPLE_FILE = ROOT / "story.sample.json"
SHORT_SIZE, LONG_SIZE = (1080, 1920), (1920, 1080)
SHORT_VOICE = os.getenv("TTS_VOICE", "bn-BD-PradeepNeural")
VOICE_FALLBACKS = ["bn-BD-NabanitaNeural", "bn-IN-BashkarNeural"]
SUPPORTED_SETTINGS = {
    "bookshop", "bus_stop", "street_rain", "library_night", "library_day",
    "home_morning", "home_night", "apartment", "rooftop", "construction_site",
    "hospital", "office", "market", "school", "village_road", "railway_station",
    "restaurant", "courthouse", "mosque_courtyard", "factory", "riverbank",
    "wedding_hall", "police_station", "community_center", "parking_garage",
}
SUPPORTED_FOCUS = {"nabil", "karim", "both"}
SUPPORTED_EMOTIONS = {
    "curious", "surprised", "worried", "determined", "sad", "warm", "hopeful",
    "calm", "angry", "guilty", "relieved", "shocked", "ashamed", "frustrated",
    "joyful", "compassionate",
}
SUPPORTED_ACTIONS = {
    "search", "examine_photo", "hold_wallet", "walk", "remember", "return_wallet",
    "open_library", "read_book", "speak", "stand", "sit", "run", "argue", "point",
    "hand_over", "read_letter", "open_door", "close_door", "fall", "kneel",
    "embrace", "drive", "wait", "work", "write", "hide", "reveal_object",
    "look_back", "apologize", "refuse", "help", "leave",
}
SUPPORTED_SHOTS = {"wide", "medium", "close", "over_shoulder", "low_angle", "high_angle"}
FPS = int(os.getenv("ANIMATION_FPS", "20"))


def scaled_size(size: tuple[int, int], scale: float) -> tuple[int, int]:
    if not 0.25 <= scale <= 1.0:
        raise ValueError("render scale must be between 0.25 and 1.0")
    return tuple(max(2, int(round(d * scale / 2)) * 2) for d in size)  # type: ignore[return-value]


def sample_story() -> dict[str, Any]:
    data = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))
    data["generation_mode"] = "sample"
    return data


def load_authored_story(path: Path) -> dict[str, Any]:
    """Load a locally authored original story without calling a remote LLM."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Authored story file must contain a JSON object")
    data["generation_mode"] = "authored"
    return data



def normalize_bengali_text(value: str) -> str:
    """Canonicalize Bengali Unicode so vowel signs and combining marks render consistently."""
    return unicodedata.normalize("NFC", value).replace("\u00a0", " ").strip()


def normalize_story_text(story: dict[str, Any]) -> dict[str, Any]:
    """Normalize all viewer-facing and spoken Bengali text before TTS and caption generation."""
    for key in ("title", "short_title", "hook", "description", "moral", "religious_note"):
        if isinstance(story.get(key), str):
            story[key] = normalize_bengali_text(story[key])
    for character in story.get("characters", []):
        if isinstance(character, dict):
            for key in ("name", "role", "clothing"):
                if isinstance(character.get(key), str):
                    character[key] = normalize_bengali_text(character[key])
    for group in ("short_scenes", "long_scenes"):
        for scene in story.get(group, []):
            if isinstance(scene, dict):
                for key in ("caption", "narration"):
                    if isinstance(scene.get(key), str):
                        scene[key] = normalize_bengali_text(scene[key])
    return story


def validate_story(story: dict[str, Any]) -> None:
    for key in ("title", "description", "moral", "short_scenes", "long_scenes"):
        if key not in story:
            raise ValueError(f"Story is missing required field: {key}")
    if not str(story["title"]).strip():
        raise ValueError("Story title is empty")
    if not any(t in str(story["description"]).lower() for t in ("কল্পিত", "কাল্পনিক")):
        raise ValueError("Story description needs a fiction disclosure")
    is_sample = story.get("generation_mode") == "sample"
    scene_specs = [
        ("short_scenes", 8, 7, 24),
        ("long_scenes", 8 if is_sample else 18, 55 if is_sample else 80, 140 if is_sample else 130),
    ]
    for key, count, low, high in scene_specs:
        scenes = story[key]
        if not isinstance(scenes, list) or len(scenes) != count:
            raise ValueError(f"Story must contain exactly {count} {key.replace('_', ' ')}")
        for i, scene in enumerate(scenes, 1):
            if not isinstance(scene, dict):
                raise ValueError(f"{key} scene {i} must be an object")
            words = str(scene.get("narration", "")).strip().split()
            if not words:
                raise ValueError(f"{key[:-1]} {i} narration is empty")
            if not low <= len(words) <= high:
                raise ValueError(f"{key[:-1]} {i} has {len(words)} words; expected {low}-{high}")
            if not str(scene.get("caption", "")).strip():
                raise ValueError(f"{key[:-1]} {i} caption is empty")
            if not is_sample:
                visual_prompt = str(scene.get("visual_prompt", "")).strip()
                if not 24 <= len(visual_prompt.split()) <= 90:
                    raise ValueError(f"{key[:-1]} {i} visual_prompt must contain 24-90 words")
            if str(scene.get("setting", "")).strip() not in SUPPORTED_SETTINGS:
                raise ValueError(f"{key[:-1]} {i} has unsupported setting: {scene.get('setting')}")
            if str(scene.get("focus", "nabil")).strip() not in SUPPORTED_FOCUS:
                raise ValueError(f"{key[:-1]} {i} has unsupported character focus: {scene.get('focus')}")
            if str(scene.get("emotion", "calm")).strip() not in SUPPORTED_EMOTIONS:
                raise ValueError(f"{key[:-1]} {i} has unsupported emotion: {scene.get('emotion')}")
            if str(scene.get("action", "stand")).strip() not in SUPPORTED_ACTIONS:
                raise ValueError(f"{key[:-1]} {i} has unsupported action: {scene.get('action')}")
            if str(scene.get("shot", "medium")).strip() not in SUPPORTED_SHOTS:
                raise ValueError(f"{key[:-1]} {i} has unsupported shot: {scene.get('shot')}")
    long_scenes = story["long_scenes"]
    required_diversity = 4 if is_sample else 6
    if len({str(scene.get("setting", "")) for scene in long_scenes}) < required_diversity:
        raise ValueError(f"Long story needs at least {required_diversity} distinct visual settings")
    if len({str(scene.get("action", "")) for scene in long_scenes}) < required_diversity:
        raise ValueError(f"Long story needs at least {required_diversity} distinct character actions")
    if len({str(scene.get("shot", "")) for scene in long_scenes}) < (3 if is_sample else 4):
        raise ValueError("Long story needs stronger camera shot variation")
    from editorial import evaluate_story_quality
    quality = evaluate_story_quality(story)
    if not quality["passed"]:
        raise ValueError(
            f"Story editorial quality gate failed ({quality['score']}/{quality['maximum']}): "
            + ", ".join(quality["failed_checks"])
        )
    # Normalize both sides: Bengali yya/nukta and vowel-sign sequences can
    # change code-point representation under NFC even when they look identical.
    note = normalize_bengali_text(str(story.get("religious_note", "")))
    scripture_markers = tuple(normalize_bengali_text(term) for term in
                              ("কোনো আয়াত", "কোনো হাদিস", "উদ্ধৃতি", "উদ্ধৃত"))
    if not note or not any(term in note for term in scripture_markers):
        raise ValueError("Religious-reference note must clarify whether scripture is quoted")


def _extract_text(data: dict[str, Any]) -> str:
    choices = data.get("choices") or []
    if not choices:
        raise ValueError("OpenRouter returned no choices")
    content = (choices[0].get("message") or {}).get("content")
    if isinstance(content, list):
        content = "".join(str(x.get("text", "")) for x in content if isinstance(x, dict))
    if not isinstance(content, str) or not content.strip():
        raise ValueError("OpenRouter returned empty story text")
    cleaned = content.strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("OpenRouter response did not contain a JSON object")
    return cleaned[start:end + 1]


def generate_story() -> dict[str, Any]:
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        print("No OPENROUTER_API_KEY; using the bundled original story.")
        return sample_story()
    model = os.getenv("OPENROUTER_MODEL", "baidu/ernie-5.5-flash-preview:free").strip() or "baidu/ernie-5.5-flash-preview:free"
    system = """তুমি বাংলা ভাষার জন্য একটি উচ্চমানের animated cinematic story channel-এর অভিজ্ঞ showrunner, screenwriter, continuity editor এবং visual director। কাজ: দর্শককে প্রথম কয়েক সেকেন্ডে আটকে রাখা, পুরো গল্প জুড়ে emotional investment ধরে রাখা এবং শেষে earned payoff দেওয়া। একটি জনপ্রিয় reference channel-এর মতো narrative discipline, pacing, scene density, production polish ও audience retention লক্ষ্য করতে পারো, কিন্তু কোনো creator-এর script, title, dialogue, character, plot sequence, artwork, thumbnail, logo, brand বা নির্দিষ্ট visual composition নকল করা যাবে না। প্রতিটি গল্প, চরিত্র, দৃশ্য ও design সম্পূর্ণ মৌলিক হবে।

গল্পের ধরন: সমসাময়িক বাংলাদেশি পরিবার, সামাজিক দ্বন্দ্ব, দায়িত্ব, আস্থা, ক্ষমা, ন্যায়বোধ, বিশ্বাস, অহংকার, অর্থনৈতিক চাপ, বন্ধুত্ব, প্রজন্মের দূরত্ব, ভুল তথ্য, কর্মক্ষেত্রের নৈতিক সিদ্ধান্ত—প্রতিবার আলাদা genre ও dilemma বেছে নাও। গল্প যেন শিশুতোষ উপদেশ বা এক লাইনের moral lecture না হয়; কিশোর ও প্রাপ্তবয়স্ক দর্শক উভয়ের কাছে বিশ্বাসযোগ্য, আবেগপূর্ণ ও বুদ্ধিদীপ্ত লাগে। কোনো বাস্তব ব্যক্তি বা চলমান ঘটনার বিরুদ্ধে অপ্রমাণিত দাবি করো না।

LONG STORY STRUCTURE:
- ঠিক ১৮টি connected scene; প্রতিটি narration ৮০-১৩০ বাংলা শব্দ। মোট গল্প প্রায় ১,৫০০-২,২০০ শব্দের মধ্যে রাখো, যাতে স্বাভাবিক বাংলা narration-এ প্রায় ১১-১৬ মিনিটের video তৈরি হয়।
- প্রথম ১-২ বাক্যে বিপদ, অসম্ভব মনে হওয়া ঘটনা, তীব্র প্রশ্ন বা অস্বাভাবিক সিদ্ধান্ত। পরিচয়/শুভেচ্ছা/চ্যানেল intro নয়।
- Scene 1-3: protagonist, তার নির্দিষ্ট লক্ষ্য, emotional relationship এবং হারানোর মতো বাস্তব কিছু establish করো।
- Scene 4-6: বাধা ও pressure বাড়াও; শুধু narration নয়, কাজের মাধ্যমে conflict দেখাও।
- Scene 7-9: ভুল ধারণা, সন্দেহ বা betrayal-এর ইঙ্গিত; আগের clue-গুলো যথেষ্ট স্পষ্ট কিন্তু spoiler নয়।
- Scene 10-12: earned reveal বা moral dilemma; protagonist-কে সত্যিকারের মূল্য দিতে হয়।
- Scene 13-15: সিদ্ধান্তের ফল, relationship-এর পরিবর্তন, stakes-এর সর্বোচ্চ চাপ।
- Scene 16-18: believable resolution, specific consequence, emotional aftertaste; preachy ending নয়।
- প্রতি ১-২ scene-এ একটি নতুন প্রশ্ন, risk, discovery, decision বা reversal যোগ করো। কোনো scene শুধু আগের scene পুনরাবৃত্তি করবে না।
- Dialogue সংক্ষিপ্ত, স্বাভাবিক, চরিত্রভেদে আলাদা। অন্তত ৮টি meaningful dialogue beat রাখো; narration-এ বাংলা quotation mark “ ” ব্যবহার করো।
- protagonist ও opposing character উভয়েরই believable motive থাকবে। villain-কে কার্টুনিশ বা একমাত্রিক করবে না।
- reveal আগের clue থেকে logically earned হতে হবে। অলৌকিক সমাধান, হঠাৎ টাকা/পুরস্কার, কৃত্রিম কান্না, জোর করে moral বা শেষ মুহূর্তে নতুন চরিত্র এনে সব মিটিয়ে দেওয়া নিষিদ্ধ।
- ending-এ বাস্তব ফল দেখাও: সম্পর্ক, কাজ, অর্থ, দায়িত্ব বা community-তে কী বদলালো তা দৃশ্যমান করো। moral সর্বোচ্চ এক বাক্য।

SHORT VERSION:
- ঠিক ৮টি short_scenes; প্রতিটি narration ৭-২৪ শব্দ। Long story-এর মূল emotional conflict ও reveal ধরে ৪৫-৬০ সেকেন্ডের দ্রুত version বানাও। শুধু বাক্য কেটে নয়; নতুন সংক্ষিপ্ত structure করো।
- Short প্রথম বাক্যেই conflict; শেষে একটি earned twist/payoff বা open loop থাকবে।

VISUAL CONTINUITY:
- characters-এ ২-৫টি original character দেবে; প্রত্যেকের id, Bengali name, role, clothing থাকবে। Face, age, hair, wardrobe, body type ও visual silhouette যেন পরের scene-এ consistent রাখা যায়।
- প্রতিটি short ও long scene-এ caption, setting, focus, emotion, action, shot, narration, visual_prompt থাকবে।
- visual_prompt প্রতিটি ২৪-৯০ শব্দ; শুধু story sentence নয়, ছবিতে কী দেখা যাবে তা নির্দিষ্ট করবে: চরিত্রের অবস্থান, gesture, object/prop, environment, lighting, camera composition, time/weather।
- একই scene-এর visual_prompt-এ চরিত্রের নাম উল্লেখ করবে এবং visual consistency বজায় রাখবে। ছবির মধ্যে কোনো লেখা, subtitle, logo বা watermark চাইবে না।
- অন্তত ৬টি আলাদা setting, ৬টি action ও ৪ ধরনের shot variation; সব দৃশ্যে একই দুইজনকে পাশাপাশি দাঁড় করিয়ে রাখবে না।
- setting: apartment, rooftop, construction_site, hospital, office, market, school, village_road, railway_station, restaurant, courthouse, mosque_courtyard, factory, riverbank, wedding_hall, police_station, community_center, parking_garage, bookshop, bus_stop, street_rain, library_night, library_day, home_morning, home_night.
- focus: nabil, karim, both. emotion: curious, surprised, worried, determined, sad, warm, hopeful, calm, angry, guilty, relieved, shocked, ashamed, frustrated, joyful, compassionate.
- action: search, examine_photo, hold_wallet, walk, remember, return_wallet, open_library, read_book, speak, stand, sit, run, argue, point, hand_over, read_letter, open_door, close_door, fall, kneel, embrace, drive, wait, work, write, hide, reveal_object, look_back, apologize, refuse, help, leave.
- shot: wide, medium, close, over_shoulder, low_angle, high_angle.

TITLE & PACKAGE:
- title বাংলা, সংক্ষিপ্ত, concrete, curiosity-led; generic "একটি শিক্ষণীয় গল্প" নয়। short_title thumbnail-এর জন্য ২-৬ শব্দে।
- hook আলাদা ১-২ বাক্য; description-এ গল্পটি কল্পিত বলে জানাবে; ৩-৫টি relevant Bengali/English search phrase naturalভাবে রাখবে।
- moral বাস্তব গল্প থেকে derive হবে, cliché নয়।
- religious_note-এ স্পষ্ট বলবে কোনো আয়াত/হাদিস উদ্ধৃত হয়েছে কি না। কোনো scripture, hadith number, religious ruling, historical claim বা ঘটনা বানিয়ে দেবে না। উদ্ধৃতি না থাকলে সেটি স্পষ্ট করবে।
- পুরো গল্প কাল্পনিক হিসেবে disclose করবে; বাস্তব ব্যক্তি/ঘটনার সঙ্গে মিলে গেলে তা কাকতালীয়—এমন wording ব্যবহার করতে পারো।

OUTPUT JSON:
keys: title, short_title, hook, description, moral, religious_note, characters, short_scenes, long_scenes.
প্রতিটি character: id, name, role, clothing.
প্রতিটি scene: caption, setting, focus, emotion, action, shot, narration, visual_prompt.
Valid JSON only; কোনো markdown fence, explanation বা extra key নয়। নতুন premise বেছে নাও; কোনো বিদ্যমান channel-এর সাম্প্রতিক গল্প বা sample premise পুনর্ব্যবহার করবে না।"""
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": "আজকের জন্য সম্পূর্ণ নতুন premise বেছে নাও। পুরোনো sample-এর premise, চরিত্র-সম্পর্ক বা plot twist পুনর্ব্যবহার করবে না। প্রথম দৃশ্য থেকেই conflict শুরু করো."},
    ]
    last_error: Exception | None = None
    for attempt in range(1, 4):
        payload = {
            "model": model,
            "temperature": 0.45 if attempt == 1 else 0.30,
            "max_tokens": 18000,
            "response_format": {"type": "json_object"},
            "messages": messages,
        }
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/iamHimel34/future-files-automation",
                "X-Title": "Bangla Qasas",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=240) as response:
                data = json.loads(response.read().decode("utf-8"))
            raw = _extract_text(data)
            story = json.loads(raw)
            story["generation_mode"] = "openrouter"
            normalize_story_text(story)
            validate_story(story)
            print("Generated and editorially validated story:", data.get("model", model))
            return story
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
            last_error = exc
            print(f"Story attempt {attempt}/3 failed ({type(exc).__name__}: {exc})")
            if attempt < 3:
                messages.append({
                    "role": "user",
                    "content": (
                        f"আগের draft গ্রহণযোগ্য হয়নি: {type(exc).__name__}: {exc}. "
                        "একেবারে নতুন premise দিয়ে সম্পূর্ণ JSON আবার লেখো। সব scene word-count, "
                        "continuity, dialogue, conflict, earned reveal এবং editorial quality checks ঠিক করো।"
                    ),
                })
    print(f"All story-generation attempts failed ({last_error}); using the bundled sample for preview only.")
    return sample_story()


def speech_controls(emotion: str) -> tuple[str, str]:
    controls = {
        "curious": ("-2%", "+2Hz"),
        "surprised": ("+5%", "+3Hz"),
        "worried": ("-8%", "-2Hz"),
        "determined": ("-2%", "-1Hz"),
        "sad": ("-12%", "-3Hz"),
        "warm": ("-3%", "+0Hz"),
        "hopeful": ("+1%", "+1Hz"),
        "calm": ("-5%", "+0Hz"),
    }
    return controls.get(emotion, ("-4%", "+0Hz"))


async def _synthesize_async(text: str, path: Path, emotion: str = "calm") -> str:
    try:
        import edge_tts
    except ImportError:
        edge_tts = None
    rate, pitch = speech_controls(emotion)
    last_error = None
    if edge_tts is not None:
        voices = [SHORT_VOICE] + [v for v in VOICE_FALLBACKS if v != SHORT_VOICE]
        for voice in voices:
            try:
                print(f"TTS attempt: {voice} | mood={emotion} | rate={rate} | pitch={pitch}")
                await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume="+0%").save(str(path))
                if path.exists() and path.stat().st_size > 2_000:
                    return voice
                raise RuntimeError("Empty TTS output")
            except Exception as exc:
                last_error = exc
                path.unlink(missing_ok=True)
                print(f"{voice} failed: {type(exc).__name__}: {exc}")
    if os.getenv("REQUIRE_NEURAL_TTS", "0").strip() == "1":
        raise RuntimeError(f"Neural Bengali TTS failed; refusing robotic fallback: {last_error or 'edge-tts unavailable'}")
    exe, ffmpeg = shutil.which("espeak-ng") or shutil.which("espeak"), shutil.which("ffmpeg")
    if exe and ffmpeg:
        wav = path.with_suffix(".wav")
        try:
            spoken = subprocess.run([exe, "-v", "bn", "-s", "148", "-w", str(wav), text],
              capture_output=True, text=True, timeout=90)
            if spoken.returncode or not wav.exists() or wav.stat().st_size < 2_000:
                raise RuntimeError(spoken.stderr or "eSpeak returned no Bengali audio")
            encoded = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(wav),
              "-codec:a", "libmp3lame", "-b:a", "160k", str(path)],
              capture_output=True, text=True, timeout=90)
            if encoded.returncode or not path.exists() or path.stat().st_size < 2_000:
                raise RuntimeError(encoded.stderr or "MP3 encoding failed")
            wav.unlink(missing_ok=True)
            print("Using offline eSpeak Bengali voice (less natural than neural TTS).")
            return "espeak-bn"
        except Exception as exc:
            wav.unlink(missing_ok=True)
            last_error = exc
    raise RuntimeError(f"All Bengali TTS options failed: {last_error or 'install Edge TTS or eSpeak Bengali'}")



async def _synthesize_with_word_timing_async(text: str, path: Path, emotion: str = "calm") -> tuple[str, list[dict[str, Any]]]:
    """Stream Edge TTS audio and its native word-boundary timestamps into one MP3."""
    try:
        import edge_tts
    except ImportError as exc:
        raise RuntimeError("edge-tts is required for word-aligned captions") from exc
    rate, pitch = speech_controls(emotion)
    voices = [SHORT_VOICE] + [v for v in VOICE_FALLBACKS if v != SHORT_VOICE]
    errors: list[str] = []
    for voice in voices:
        boundaries: list[dict[str, Any]] = []
        try:
            communicator = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume="+0%", boundary="WordBoundary")
            with path.open("wb") as audio_file:
                async for chunk in communicator.stream():
                    if chunk.get("type") == "audio":
                        audio_file.write(chunk["data"])
                    elif chunk.get("type") == "WordBoundary":
                        boundaries.append({
                            "offset": float(chunk["offset"]) / 10_000_000,
                            "duration": float(chunk["duration"]) / 10_000_000,
                            "text": str(chunk.get("text", "")),
                        })
            if not path.exists() or path.stat().st_size < 2_000:
                raise RuntimeError("Edge TTS returned an empty audio stream")
            if not boundaries:
                raise RuntimeError("Edge TTS returned no word-boundary metadata")
            return voice, boundaries
        except Exception as exc:
            path.unlink(missing_ok=True)
            errors.append(f"{voice}: {type(exc).__name__}: {exc}")
            print(f"Word-timed TTS failed for {voice}: {type(exc).__name__}: {exc}")
    raise RuntimeError("Could not produce Bengali audio with word timing: " + " | ".join(errors))


def _alignment_key(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value)
    return "".join(ch for ch in normalized if unicodedata.category(ch)[0] in {"L", "M", "N"})


def align_word_boundaries(narration: str, boundaries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Reconcile TTS segmentation with narration words using Edge's own boundary text.

    A spoken orthographic word can occasionally be split into multiple TTS events.
    Those adjacent native intervals are merged; timestamps are never guessed from
    character counts. Unresolvable alignments fail closed.
    """
    words = narration.split()
    keys = [_alignment_key(str(item.get("text", ""))) for item in boundaries]
    targets = [_alignment_key(word) for word in words]
    if len(boundaries) == len(words) and all(
        key == target for key, target in zip(keys, targets)
    ):
        return boundaries
    if len(boundaries) < len(words):
        raise ValueError(
            f"TTS returned fewer boundaries ({len(boundaries)}) than narration words ({len(words)})"
        )
    memo: dict[tuple[int, int], list[tuple[int, int]] | None] = {}

    def solve(word_index: int, boundary_index: int) -> list[tuple[int, int]] | None:
        state = (word_index, boundary_index)
        if state in memo:
            return memo[state]
        if word_index == len(words):
            result = [] if boundary_index == len(boundaries) else None
            memo[state] = result
            return result
        combined = ""
        for end in range(boundary_index + 1, len(boundaries) + 1):
            combined += keys[end - 1]
            if combined == targets[word_index]:
                tail = solve(word_index + 1, end)
                if tail is not None:
                    result = [(boundary_index, end)] + tail
                    memo[state] = result
                    return result
            if len(combined) > len(targets[word_index]) or not targets[word_index].startswith(combined):
                break
        memo[state] = None
        return None

    groups = solve(0, 0)
    if groups is None:
        details = [str(item.get("text", "")) for item in boundaries]
        raise ValueError(
            f"Cannot align TTS boundary text to narration words; boundaries={details!r}"
        )

    aligned: list[dict[str, Any]] = []
    for word, (start_index, end_index) in zip(words, groups):
        first, last = boundaries[start_index], boundaries[end_index - 1]
        start = float(first["offset"])
        finish = float(last["offset"]) + float(last["duration"])
        aligned.append({
            "offset": start,
            "duration": max(0.035, finish - start),
            "text": word,
        })
    return aligned


def synthesize_with_word_timing(text: str, path: Path, emotion: str = "calm") -> tuple[str, list[dict[str, Any]]]:
    return asyncio.run(_synthesize_with_word_timing_async(text, path, emotion))


def synthesize(text: str, path: Path, emotion: str = "calm") -> str:
    return asyncio.run(_synthesize_async(text, path, emotion))


def _run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"Command failed: {' '.join(cmd[:4])}\n{(p.stderr or p.stdout)[-3000:]}")


def media_duration(path: Path) -> float:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
      "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, check=True)
    return max(0.1, float(p.stdout.strip()))


def _stamp(seconds: float) -> str:
    ms = max(0, round(seconds * 1000))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1_000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def subtitle_margin_for_height(height: int) -> int:
    """Return MarginV in libass's default 288px PlayResY coordinate space."""
    if height <= 0:
        raise ValueError("Subtitle frame height must be positive")
    return round(height * 0.20 * 288 / height)


def make_subtitles(rows: list[dict[str, Any]]) -> str:
    """Export SRT cues using the same native TTS word boundaries as burned-in captions."""
    cues, number, offset = [], 1, 0.0
    for row in rows:
        words = str(row["narration"]).split()
        boundaries = row.get("word_boundaries") or []
        if len(boundaries) != len(words):
            raise ValueError("SRT export requires one TTS word boundary per narration word")
        group: list[tuple[str, float, float]] = []
        groups: list[list[tuple[str, float, float]]] = []
        for word, boundary in zip(words, boundaries):
            start = offset + max(0.0, float(boundary["offset"]))
            end = start + max(0.035, float(boundary["duration"]))
            if group and (len(group) >= 4 or start - group[-1][2] >= 0.38):
                groups.append(group)
                group = []
            group.append((word, start, end))
        if group:
            groups.append(group)
        for items in groups:
            start, end = items[0][1], items[-1][2]
            cues += [str(number), f"{_stamp(start)} --> {_stamp(max(start + 0.08, end))}",
                     " ".join(item[0] for item in items), ""]
            number += 1
        offset += max(0.0, float(row["duration"]) - 0.28)
    return "\n".join(cues)


def _ass_stamp(seconds: float) -> str:
    centiseconds = max(0, round(seconds * 100))
    hours, centiseconds = divmod(centiseconds, 360000)
    minutes, centiseconds = divmod(centiseconds, 6000)
    secs, cs = divmod(centiseconds, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{cs:02d}"



def make_kinetic_ass(rows: list[dict[str, Any]], width: int, height: int,
                     font_size: int) -> str:
    """Create phrase captions whose karaoke highlights use TTS word-boundary timestamps."""
    margin_v = max(42, round(height * 0.115))
    header = f"""[Script Info]
ScriptType: v4.00+
WrapStyle: 2
ScaledBorderAndShadow: yes
PlayResX: {width}
PlayResY: {height}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Kinetic,Noto Sans Bengali,{font_size},&H0000D7FF,&H00FFFFFF,&HDD101010,&H99000000,-1,0,0,0,100,100,0,0,1,3.2,2,2,48,48,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    scene_offset = 0.0
    for row in rows:
        words = str(row["narration"]).split()
        boundaries = row.get("word_boundaries") or []
        if len(boundaries) != len(words):
            raise ValueError(
                f"Word timing mismatch: narration has {len(words)} words but TTS returned {len(boundaries)} boundaries"
            )
        timed_words = []
        for word, boundary in zip(words, boundaries):
            start = max(0.0, float(boundary["offset"]))
            duration = max(0.035, float(boundary["duration"]))
            timed_words.append((word, scene_offset + start, scene_offset + start + duration))
        groups: list[list[tuple[str, float, float]]] = []
        current: list[tuple[str, float, float]] = []
        for item in timed_words:
            if current and (len(current) >= 4 or item[1] - current[-1][2] >= 0.38):
                groups.append(current)
                current = []
            current.append(item)
        if current:
            groups.append(current)
        for group in groups:
            phrase_start, phrase_end = group[0][1], group[-1][2]
            parts = []
            previous_end = phrase_start
            for word, word_start, word_end in group:
                gap_cs = max(0, round((word_start - previous_end) * 100))
                if gap_cs:
                    parts.append(r"{\k" + str(gap_cs) + "} ")
                word_cs = max(1, round((word_end - word_start) * 100))
                parts.append(
                    r"{\fscx78\fscy78\t(0,105,\fscx112\fscy112)\t(105,205,\fscx100\fscy100)\kf"
                    + str(word_cs) + "}" + word
                )
                previous_end = word_end
            events.append(
                f"Dialogue: 0,{_ass_stamp(phrase_start)},{_ass_stamp(max(phrase_start + 0.08, phrase_end))},"
                f"Kinetic,,0,0,0,,{' '.join(parts)}"
            )
        scene_offset += float(row["duration"])
    return header + "\n".join(events) + "\n"


def ambience_profile(setting: str) -> tuple[str, int, int, float]:
    """Return a copyright-free, restrained procedural room/weather ambience profile."""
    if setting in {"bus_stop", "street_rain"}:
        return ("white", 850, 7200, 0.12)
    if setting in {"bookshop", "library_night", "library_day"}:
        return ("pink", 140, 1500, 0.07)
    if setting in {"home_morning", "home_night"}:
        return ("pink", 100, 2100, 0.055)
    return ("pink", 180, 1800, 0.05)


def create_ambience(path: Path, duration: float, setting: str) -> None:
    """Generate a low-level procedural ambience bed; no stock music or unlicensed SFX."""
    noise, highpass, lowpass, level = ambience_profile(setting)
    fade = min(0.6, max(0.12, duration / 4))
    fade_out_start = max(0.0, duration - fade)
    source = f"anoisesrc=color={noise}:amplitude=0.14:sample_rate=48000:duration={duration:.3f}"
    filters = (f"highpass=f={highpass},lowpass=f={lowpass},volume={level},"
               f"afade=t=in:st=0:d={fade:.3f},afade=t=out:st={fade_out_start:.3f}:d={fade:.3f}")
    _run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", source,
          "-af", filters, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(path)])
    if not path.exists() or path.stat().st_size < 2_000:
        raise RuntimeError(f"Ambience render failed for setting {setting}")


def render_animated_segment(scene: dict[str, Any], index: int, title: str, mode: str,
                            size: tuple[int, int], duration: float, audio: Path,
                            ambience: Path, subtitle_path: Path, segment: Path, style: str) -> None:
    width, height = size
    fps = max(10, min(24, FPS))
    frames = max(1, math.ceil(duration * fps))
    ass_path = str(subtitle_path.resolve()).replace("\\", "/").replace(":", "\\:")
    video_filter = f"fps=30,subtitles='{ass_path}'"
    audio_mix = ("[1:a]aresample=48000[voice];"
                 "[2:a]aresample=48000[amb];"
                 "[voice][amb]amix=inputs=2:duration=first:dropout_transition=0:weights='1 0.18',"
                 "loudnorm=I=-16:TP=-1.5:LRA=11[aout]")
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-video_size", f"{width}x{height}",
           "-framerate", str(fps), "-i", "pipe:0", "-i", str(audio), "-i", str(ambience),
           "-vf", video_filter, "-filter_complex", audio_mix, "-map", "0:v:0", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-threads", "2",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
           "-movflags", "+faststart", str(segment)]
    segment.parent.mkdir(parents=True, exist_ok=True)
    process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert process.stdin is not None
    try:
        for frame_no in range(frames):
            frame = render_scene_frame(scene, index, title, mode, size, frame_no / fps, duration)
            process.stdin.write(frame.tobytes())
        process.stdin.close()
        error = process.stderr.read().decode("utf-8", errors="replace") if process.stderr else ""
        code = process.wait()
    except (BrokenPipeError, OSError) as exc:
        process.kill()
        process.wait()
        raise RuntimeError(f"FFmpeg stopped while rendering scene {index}: {exc}") from exc
    if code:
        raise RuntimeError(f"Animated scene {index} render failed: {error[-3000:]}")
    if not segment.exists() or segment.stat().st_size < 10_000:
        raise RuntimeError(f"Animated scene {index} produced an empty MP4")


def transition_filter_graph(durations: list[float], transition: float = 0.28) -> str:
    """Build chained video dissolves and audio crossfades for adjacent story scenes."""
    if len(durations) < 2 or any(d <= transition for d in durations):
        raise ValueError("Scene durations must all exceed the transition duration")
    filters: list[str] = []
    video_label, audio_label = "0:v", "0:a"
    elapsed = durations[0]
    for index in range(1, len(durations)):
        offset = max(0.0, elapsed - transition)
        next_video, next_audio = f"v{index}", f"a{index}"
        filters.append(
            f"[{video_label}][{index}:v]xfade=transition=fade:duration={transition:.3f}:offset={offset:.3f}[{next_video}]"
        )
        filters.append(
            f"[{audio_label}][{index}:a]acrossfade=d={transition:.3f}:c1=tri:c2=tri[{next_audio}]"
        )
        video_label, audio_label = next_video, next_audio
        elapsed += durations[index] - transition
    filters.append(f"[{video_label}]format=yuv420p[vout]")
    filters.append(f"[{audio_label}]anull[aout]")
    return ";".join(filters)


def join_segments_with_transitions(rows: list[dict[str, Any]], output: Path) -> None:
    durations = [float(row["duration"]) for row in rows]
    graph = transition_filter_graph(durations)
    command = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for row in rows:
        command += ["-i", str(row["segment"])]
    command += ["-filter_complex", graph, "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-threads", "2",
                "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(output)]
    _run(command)


def render_format(scenes: list[dict[str, Any]], story: dict[str, Any], out: Path,
                  name: str, size: tuple[int, int], subtitle_size: int) -> dict[str, Any]:
    width, height = size
    folder = out / name
    folder.mkdir(parents=True, exist_ok=True)
    rows, voices = [], set()
    font_size = max(26, round((42 if name == "short" else 40) * width / (1080 if name == "short" else 1920)))
    margin = subtitle_margin_for_height(height)
    style = (f"FontName=Noto Sans Bengali,FontSize={font_size},PrimaryColour=&H00FFFFFF,"
             f"OutlineColour=&HCC101010,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV={margin}")
    for i, scene in enumerate(scenes, 1):
        audio = folder / f"voice_{i:02d}.mp3"
        image = folder / f"scene_{i:02d}.png"
        segment = folder / f"segment_{i:02d}.mp4"
        ambience = folder / f"ambience_{i:02d}.wav"
        voice, raw_word_boundaries = synthesize_with_word_timing(
            scene["narration"], audio, str(scene.get("emotion", "calm"))
        )
        word_boundaries = align_word_boundaries(scene["narration"], raw_word_boundaries)
        voices.add(voice)
        duration = media_duration(audio)
        render_scene(scene, i, str(story["title"]), name, image, size)
        local_ass = folder / f"captions_{i:02d}.ass"
        local_ass.write_text(
            make_kinetic_ass([{"narration": scene["narration"], "duration": duration,
                               "word_boundaries": word_boundaries}],
                             width, height, font_size),
            encoding="utf-8",
        )
        create_ambience(ambience, duration, str(scene.get("setting", "street_rain")))
        render_animated_segment(scene, i, str(story["title"]), name, size, duration, audio, ambience, local_ass, segment, style)
        rows.append({"narration": scene["narration"], "segment": str(segment), "duration": duration, "word_boundaries": word_boundaries})

    full_srt = folder / "captions.srt"
    full_srt.write_text(make_subtitles(rows), encoding="utf-8")
    video = out / f"golper-alo-{name}.mp4"
    join_segments_with_transitions(rows, video)
    thumb = out / f"golper-alo-{name}-thumbnail.jpg"
    render_thumbnail(story, scenes[0], thumb, (1280, 720))
    meta = probe_video(video)
    if (meta["width"], meta["height"]) != size or not meta["has_audio"]:
        raise RuntimeError(f"Invalid {name} output: {meta}")
    return {"video": str(video), "thumbnail": str(thumb), "captions": str(full_srt),
            "duration_seconds": round(meta["duration_seconds"], 2), "width": meta["width"],
            "height": meta["height"], "fps": 30, "voices": sorted(voices),
            "animation_style": (
                "AI-generated cinematic illustrations with shared character-reference consistency, two distinct visual beats per long scene, camera push/pan and atmospheric grading"
                if any(scene.get("ai_image_paths") for scene in scenes)
                else "2D motion-comic with walk cycles, emotion-specific facial acting, camera push/pan, atmospheric depth and animated weather"
            ),
            "subtitle_style": "Kinetic Bengali captions: four-word phrases, karaoke word-by-word highlight, per-word pop-in scale animation, bold outlined type",
            "sound_design": "Procedural low-level setting-specific ambience mixed under narration; no stock music or unlicensed sound effects",
            "transitions": "0.28-second video dissolves and audio crossfades between story scenes"}


def probe_video(path: Path) -> dict[str, Any]:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
      "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration", "-of", "json", str(path)],
      capture_output=True, text=True, check=True)
    data = json.loads(p.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    return {"codec": video.get("codec_name"), "width": video.get("width"), "height": video.get("height"),
            "frame_rate": video.get("r_frame_rate"), "has_audio": audio is not None,
            "duration_seconds": float((data.get("format") or {}).get("duration", 0))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force-sample", action="store_true")
    parser.add_argument("--story-file", type=Path, default=None,
                        help="Load an explicitly authored original story JSON without remote generation.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--render-scale", type=float, default=float(os.getenv("RENDER_SCALE", "1.0")))
    parser.add_argument("--require-generated", action="store_true",
                        help="Fail instead of silently using the sample when AI-generated story output is required.")
    parser.add_argument("--require-original", action="store_true",
                        help="Require an original authored or AI-generated story; reject the bundled sample.")
    args = parser.parse_args(argv)
    if args.story_file and args.force_sample:
        parser.error("--story-file and --force-sample cannot be used together")
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    story = load_authored_story(args.story_file) if args.story_file else (
        sample_story() if args.force_sample else generate_story()
    )
    if args.require_generated and story.get("generation_mode") != "openrouter":
        raise RuntimeError("Production run requires an AI-generated story; sample fallback is disabled.")
    if args.require_original and story.get("generation_mode") == "sample":
        raise RuntimeError("Preview requires original authored content; bundled sample fallback is disabled.")
    normalize_story_text(story)
    validate_story(story)
    editorial_report = write_editorial_report(story, out / "editorial-review.json")
    print(f"Bengali spelling review: {editorial_report['status']} | "
          f"{len(editorial_report.get('misspelled_candidates', []))} candidate(s)")
    (out / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Story: {story['title']} | generation: {story.get('generation_mode', 'unknown')}")
    art = generate_story_art(
        story, out / "ai_art",
        Path(os.getenv("AI_ART_CACHE_DIR", str(ROOT / ".cache" / "ai_art"))),
    )
    short_scenes = story["short_scenes"]
    long_scenes = story["long_scenes"]
    if art.get("enabled"):
        if len(art["short_paths"]) != len(short_scenes) or len(art["long_paths"]) != len(long_scenes):
            raise RuntimeError("AI artwork count does not match the story scene count")
        short_scenes = [{**scene, "ai_image_paths": paths} for scene, paths in zip(short_scenes, art["short_paths"])]
        long_scenes = [{**scene, "ai_image_paths": paths} for scene, paths in zip(long_scenes, art["long_paths"])]
    print(f"Animation render: {FPS} source fps -> 30 fps delivery | AI artwork: {art.get('enabled', False)}")
    short = render_format(short_scenes, story, out, "short", scaled_size(SHORT_SIZE, args.render_scale), 30)
    long = render_format(long_scenes, story, out, "long", scaled_size(LONG_SIZE, args.render_scale), 26)
    summary = {"channel": story.get("channel_name", "গল্পের আলো"), "title": story["title"],
      "generation_mode": story.get("generation_mode", "unknown"), "religious_note": story["religious_note"],
      "youtube_upload": False, "ai_art": {k: v for k, v in art.items() if k not in {"short_paths", "long_paths"}},
      "short": short, "long": long}
    (out / "build-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
