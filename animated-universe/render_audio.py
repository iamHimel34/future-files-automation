from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Iterable

import edge_tts

ROOT = Path(__file__).resolve().parent
STORY_PATH = ROOT / "artifacts" / "story.json"
AUDIO_DIR = ROOT / "artifacts" / "audio"
VOICE = os.getenv("HINDI_TTS_VOICE", "hi-IN-MadhurNeural")
RATE = os.getenv("HINDI_TTS_RATE", "+3%")


def run(command: list[str]) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def audio_duration(path: Path) -> float:
    value = run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ]
    )
    duration = float(value)
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError(f"Invalid audio duration for {path.name}: {value}")
    return duration


async def render_voice(text: str, output: Path) -> None:
    communicator = edge_tts.Communicate(
        text=text,
        voice=VOICE,
        rate=RATE,
        volume="+0%",
    )
    await communicator.save(str(output))
    if not output.exists() or output.stat().st_size < 1024:
        raise RuntimeError(f"Voice synthesis produced an empty file: {output.name}")


def subtitle_chunks(text: str, max_words: int = 5) -> list[str]:
    words = re.findall(r"\S+", text.strip())
    chunks: list[str] = []
    current: list[str] = []
    for word in words:
        current.append(word)
        if len(current) >= max_words:
            chunks.append(" ".join(current))
            current = []
    if current:
        chunks.append(" ".join(current))
    return chunks


def srt_time(seconds: float) -> str:
    milliseconds = max(0, int(round(seconds * 1000)))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"


def write_subtitles(story: dict, path: Path) -> None:
    entries: list[str] = []
    cue_number = 1
    cursor = 0.0
    for scene in story["scenes"]:
        speech_duration = float(scene["speech_duration_seconds"])
        chunks = subtitle_chunks(scene["narration"])
        weights = [max(1, len(chunk)) for chunk in chunks]
        total_weight = sum(weights) or 1
        local_cursor = 0.0
        for chunk, weight in zip(chunks, weights):
            span = speech_duration * weight / total_weight
            start = cursor + local_cursor
            end = cursor + local_cursor + span
            entries.extend(
                [
                    str(cue_number),
                    f"{srt_time(start)} --> {srt_time(end)}",
                    chunk,
                    "",
                ]
            )
            cue_number += 1
            local_cursor += span
        cursor += float(scene["duration_seconds"])
    path.write_text("\n".join(entries).rstrip() + "\n", encoding="utf-8")


async def main_async() -> int:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("FFmpeg and FFprobe must be installed and available on PATH.")
    if not STORY_PATH.exists():
        raise SystemExit("Run generate_story.py first.")

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    story = json.loads(STORY_PATH.read_text(encoding="utf-8"))
    concat_lines: list[str] = []
    cursor = 0.0

    for index, scene in enumerate(story["scenes"], start=1):
        target = AUDIO_DIR / f"scene-{index:02}.mp3"
        await render_voice(scene["narration"], target)
        speech_duration = audio_duration(target)
        pause_after = 0.28 if index < len(story["scenes"]) else 0.0
        scene["audio"] = f"audio/scene-{index:02}.mp3"
        scene["speech_duration_seconds"] = round(speech_duration, 3)
        scene["duration_seconds"] = round(speech_duration + pause_after, 3)
        scene["start_seconds"] = round(cursor, 3)
        cursor += speech_duration + pause_after
        concat_lines.append(f"file '{target.name}'")
        if pause_after:
            concat_lines.append("file 'pause.mp3'")
        print(
            f"Scene {index}: {speech_duration:.2f}s narration, "
            f"{scene['duration_seconds']:.2f}s visual timing"
        )

    pause_path = AUDIO_DIR / "pause.mp3"
    run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i",
            "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-t", "0.28", "-codec:a", "libmp3lame", "-q:a", "9",
            str(pause_path),
        ]
    )

    concat_path = AUDIO_DIR / "concat.txt"
    concat_path.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
    voice_path = AUDIO_DIR / "voice.mp3"
    run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_path),
            "-codec:a", "libmp3lame", "-q:a", "3", str(voice_path),
        ]
    )

    total_duration = cursor
    fade_out_start = max(0.0, total_duration - 2.0)
    mixed_path = AUDIO_DIR / "story-mix.mp3"
    ambience = (
        f"sine=frequency=82:sample_rate=44100:duration={total_duration:.3f}"
    )
    harmony = (
        f"sine=frequency=123.47:sample_rate=44100:duration={total_duration:.3f}"
    )
    filter_complex = (
        "[1:a]volume=0.025,lowpass=f=260,afade=t=in:st=0:d=1.2,"
        f"afade=t=out:st={fade_out_start:.3f}:d=2[bed1];"
        "[2:a]volume=0.012,lowpass=f=420[bed2];"
        "[bed1][bed2]amix=inputs=2:duration=longest[bed];"
        "[0:a][bed]amix=inputs=2:duration=first:dropout_transition=1,"
        "alimiter=limit=0.96[mix]"
    )
    run(
        [
            "ffmpeg", "-y", "-i", str(voice_path),
            "-f", "lavfi", "-i", ambience,
            "-f", "lavfi", "-i", harmony,
            "-filter_complex", filter_complex,
            "-map", "[mix]", "-codec:a", "libmp3lame", "-q:a", "3",
            str(mixed_path),
        ]
    )

    subtitles_path = ROOT / "artifacts" / "captions.srt"
    write_subtitles(story, subtitles_path)
    story["duration_seconds"] = round(total_duration, 3)
    STORY_PATH.write_text(
        json.dumps(story, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Audio and Hindi captions ready: {total_duration:.1f}s | "
        f"{VOICE} | {mixed_path.name}"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Render Hindi voice and captions.")
    parser.parse_args()
    return asyncio.run(main_async())


if __name__ == "__main__":
    raise SystemExit(main())
