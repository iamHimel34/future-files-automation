from __future__ import annotations

import argparse
import asyncio
import json
import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path

import edge_tts

LINES = [
    {"speaker": "boy", "beat": "request", "voice": "bn-BD-NabanitaNeural",
     "text": "চাচা, একটা বিস্কুট দেবেন? আজকে খুব ক্ষুধা লেগেছে।", "bubble": "বিস্কুট দেবেন?"},
    {"speaker": "shopkeeper", "beat": "ask_money", "voice": "bn-BD-PradeepNeural",
     "text": "দেব তো বাবু। কিন্তু তোমার কাছে কি পয়সা আছে?", "bubble": "পয়সা আছে তো?"},
    {"speaker": "boy", "beat": "empty_pocket", "voice": "bn-BD-NabanitaNeural",
     "text": "আজ পয়সা আনতে ভুলে গেছি।", "bubble": "আজ ভুলে গেছি!"},
    {"speaker": "boy", "beat": "show_pocket", "voice": "bn-BD-NabanitaNeural",
     "text": "দেখুন, আমার পকেট একদম খালি!", "bubble": "পকেট একদম খালি!"},
    {"speaker": "shopkeeper", "beat": "reassure", "voice": "bn-BD-PradeepNeural",
     "text": "হা হা, ঠিক আছে। ভুল তো হতেই পারে।", "bubble": "ভুল তো হতেই পারে।"},
    {"speaker": "shopkeeper", "beat": "handover", "voice": "bn-BD-PradeepNeural",
     "text": "এই নাও, একটা বিস্কুট। কাল দেখা হলে মনে করে দিও।", "bubble": "এই নাও, বিস্কুট!"},
    {"speaker": "boy", "beat": "thanks", "voice": "bn-BD-NabanitaNeural",
     "text": "ধন্যবাদ চাচা! কালই পয়সা দিয়ে যাব।", "bubble": "ধন্যবাদ চাচা!"},
    {"speaker": "shopkeeper", "beat": "goodbye", "voice": "bn-BD-PradeepNeural",
     "text": "ভালো থেকো বাবু, সাবধানে বাড়ি যেও!", "bubble": "ভালো থেকো বাবু!"},
]

SAMPLE_RATE = 22050


def run(command: list[str]) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def probe_duration(path: Path) -> float:
    value = run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ])
    duration = float(value)
    if duration <= 0.1:
        raise RuntimeError(f"Invalid speech duration for {path.name}: {duration}")
    return duration


async def synthesize_line(text: str, voice: str, target: Path) -> None:
    await edge_tts.Communicate(
        text=text,
        voice=voice,
        rate="+0%",
        pitch="+0Hz",
        volume="+0%",
    ).save(str(target))
    if not target.exists() or target.stat().st_size < 1024:
        raise RuntimeError(f"Edge TTS returned an empty clip: {target.name}")


def make_background_music(target: Path, duration: float) -> None:
    """Create a quiet, original instrumental motif with no sampled music."""
    notes = [261.63, 329.63, 392.00, 329.63, 293.66, 349.23, 392.00, 293.66]
    step = 0.42
    total = int(math.ceil(duration * SAMPLE_RATE))
    with wave.open(str(target), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        block = bytearray()
        for index in range(total):
            t = index / SAMPLE_RATE
            note_index = int(t / step) % len(notes)
            local = t % step
            freq = notes[note_index]
            envelope = min(1.0, local / 0.04) * math.exp(-local * 3.2)
            tone = math.sin(math.tau * freq * t)
            overtone = 0.16 * math.sin(math.tau * freq * 2.0 * t)
            pad = 0.12 * math.sin(math.tau * (freq / 2.0) * t)
            fade = min(1.0, max(0.0, (duration - t) / 1.0))
            sample = int(max(-1.0, min(1.0, (tone + overtone) * envelope * 0.12 + pad * 0.04) * fade) * 32767)
            block.extend(struct.pack("<hh", sample, int(sample * 0.985)))
            if len(block) >= 32768:
                wav.writeframesraw(block)
                block.clear()
        if block:
            wav.writeframesraw(block)


def timestamp(seconds: float) -> str:
    milliseconds = max(0, int(round(seconds * 1000)))
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    whole, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{whole:02},{milliseconds:03}"


def write_captions(lines: list[dict], target: Path) -> None:
    chunks = []
    for index, line in enumerate(lines, start=1):
        chunks.extend([
            str(index),
            f"{timestamp(line['start'])} --> {timestamp(line['end'])}",
            line["text"],
            "",
        ])
    target.write_text("\n".join(chunks).rstrip() + "\n", encoding="utf-8")


async def build(outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    clips_dir = outdir / "voice-clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    timeline = []
    cursor = 0.35
    clip_paths = []

    for index, line in enumerate(LINES, start=1):
        clip = clips_dir / f"line-{index:02}.mp3"
        await synthesize_line(line["text"], line["voice"], clip)
        duration = probe_duration(clip)
        item = {
            "speaker": line["speaker"],
            "beat": line["beat"],
            "voice": line["voice"],
            "text": line["text"],
            "bubble": line["bubble"],
            "start": round(cursor, 3),
            "end": round(cursor + duration, 3),
        }
        timeline.append(item)
        clip_paths.append(clip)
        cursor = item["end"] + 0.38

    total_duration = round(max(12.0, cursor + 0.55), 3)
    timing = {
        "title": "দোকানের ছোট্ট উপহার",
        "duration_seconds": total_duration,
        "fps": 24,
        "width": 1280,
        "height": 720,
        "lines": timeline,
        "audio_note": "Original Bengali dialogue generated with Edge TTS over an original low-volume synthesized music motif.",
    }
    timing_path = outdir / "dialogue_timing.json"
    timing_path.write_text(json.dumps(timing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_captions(timeline, outdir / "captions.srt")

    music = outdir / "original-music.wav"
    make_background_music(music, total_duration)
    inputs = []
    filters = []
    for index, (line, clip) in enumerate(zip(timeline, clip_paths)):
        inputs.extend(["-i", str(clip)])
        delay_ms = int(round(line["start"] * 1000))
        filters.append(f"[{index}:a]adelay={delay_ms}|{delay_ms},volume=1.0[v{index}]")
    music_index = len(clip_paths)
    inputs.extend(["-i", str(music)])
    filters.append(f"[{music_index}:a]volume=0.10[bg]")
    mix_inputs = "".join(f"[v{i}]" for i in range(len(clip_paths))) + "[bg]"
    filters.append(f"{mix_inputs}amix=inputs={len(clip_paths)+1}:duration=longest:dropout_transition=0,alimiter=limit=0.96[a]")
    mixed = outdir / "dialogue_mix.mp3"
    run([
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[a]", "-t", str(total_duration),
        "-codec:a", "libmp3lame", "-b:a", "160k", str(mixed),
    ])
    if not mixed.exists() or mixed.stat().st_size < 20_000:
        raise RuntimeError("Final dialogue mix was not created or is unexpectedly small.")
    print(f"AUDIO_READY duration={total_duration:.2f}s lines={len(timeline)} voice_clips={len(clip_paths)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create original Bengali dialogue and lip-sync timing.")
    parser.add_argument("--outdir", type=Path, default=Path("kids-2d/artifacts"))
    args = parser.parse_args()
    for command in ("ffmpeg", "ffprobe"):
        if not shutil.which(command):
            raise SystemExit(f"{command} is required.")
    asyncio.run(build(args.outdir))


if __name__ == "__main__":
    main()
