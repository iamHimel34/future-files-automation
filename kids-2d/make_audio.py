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

VOICES = {
    "boy": "bn-BD-NabanitaNeural",
    "shopkeeper": "bn-BD-PradeepNeural",
}
SAMPLE_RATE = 22050


def run(command: list[str]) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def choose_audio_timing(
    raw_durations: list[float],
    line_count: int,
    target_duration: float | None,
) -> tuple[float, float]:
    """Keep dialogue conversational; never stretch speech or insert long holds."""
    if line_count < 1 or not raw_durations:
        raise ValueError("At least one dialogue line and one audio duration are required.")
    if len(raw_durations) != line_count:
        raise ValueError("Audio duration count must match the dialogue line count.")
    if any(not math.isfinite(float(value)) or float(value) <= 0 for value in raw_durations):
        raise ValueError("Every speech clip must have a positive finite duration.")
    if target_duration is not None:
        target = float(target_duration)
        if not math.isfinite(target) or target <= 0:
            raise ValueError("Target duration must be a positive finite number.")

    # 450 ms is enough to separate turns without making the characters sound
    # like they are waiting several seconds after every sentence.
    gap_seconds = 0.45
    natural_duration = sum(raw_durations) + gap_seconds * max(0, line_count - 1) + 1.0
    if natural_duration > 660:
        raise RuntimeError(
            f"Natural episode duration is {natural_duration:.1f}s, over the 11-minute "
            "render limit. Shorten the dialogue; do not slow it down or add artificial gaps."
        )
    return gap_seconds, 1.0


def probe_duration(path: Path) -> float:
    value = run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ])
    duration = float(value)
    if duration <= 0.1:
        raise RuntimeError(f"Invalid speech duration for {path.name}: {duration}")
    return duration


async def synthesize_line(text: str, voice: str, target: Path, rate: str = "+0%") -> None:
    """Synthesize one line with bounded retries for truncated/network responses."""
    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                target.unlink()
            communicate = edge_tts.Communicate(
                text=text,
                voice=voice,
                rate=rate,
                pitch="+0Hz",
                volume="+0%",
            )
            await asyncio.wait_for(communicate.save(str(target)), timeout=90.0)
            if not target.exists() or target.stat().st_size < 1024:
                raise RuntimeError(f"Edge TTS returned an empty clip: {target.name}")
            return
        except Exception as exc:
            last_error = exc
            try:
                target.unlink(missing_ok=True)
            except OSError:
                pass
            if attempt >= 3:
                break
            delay = 1.5 * (2 ** (attempt - 1))
            print(
                f"VOICE_CLIP_RETRY {target.name}: attempt {attempt}/3 failed "
                f"({type(exc).__name__}); retrying in {delay:.1f}s."
            )
            await asyncio.sleep(delay)

    raise RuntimeError(
        f"Edge TTS could not produce {target.name} after 3 attempts "
        f"({type(last_error).__name__ if last_error else 'unknown error'})."
    ) from last_error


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


def wrap_caption(text: str, max_chars: int = 44) -> str:
    words = text.split()
    rows: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > max_chars:
            rows.append(current)
            current = word
        else:
            current = candidate
    if current:
        rows.append(current)
    return "\n".join(rows)


def write_captions(lines: list[dict], target: Path) -> None:
    chunks = []
    for index, line in enumerate(lines, start=1):
        chunks.extend([
            str(index),
            f"{timestamp(line['start'])} --> {timestamp(line['end'])}",
            wrap_caption(str(line["text"])),
            "",
        ])
    target.write_text("\n".join(chunks).rstrip() + "\n", encoding="utf-8")


async def build(outdir: Path, story_path: Path | None = None, target_duration: float | None = None) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    clips_dir = outdir / "voice-clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    story = {}
    source_lines = LINES
    if story_path:
        story = json.loads(story_path.read_text(encoding="utf-8"))
        source_lines = story.get("lines", [])
        if not isinstance(source_lines, list) or len(source_lines) < 48:
            raise ValueError("A long-form story must contain at least 48 validated dialogue turns.")

    semaphore = asyncio.Semaphore(3)

    async def synthesize_and_probe(index: int, source: dict) -> tuple[Path, float]:
        speaker = source.get("speaker")
        if speaker not in VOICES:
            raise ValueError(f"Unsupported speaker in line {index}: {speaker!r}")
        text = str(source.get("text", "")).strip()
        if len(text.split()) < 3:
            raise ValueError(f"Dialogue line {index} is empty or too short.")
        clip = clips_dir / f"line-{index:03}.mp3"
        async with semaphore:
            await synthesize_line(text, VOICES[speaker], clip, rate="+4%")
        duration = probe_duration(clip)
        if index % 12 == 0 or index == len(source_lines):
            print(f"VOICE_CLIPS_READY {index}/{len(source_lines)}")
        return clip, duration

    synthesized = await asyncio.gather(
        *(
            synthesize_and_probe(index, source)
            for index, source in enumerate(source_lines, start=1)
        )
    )
    clip_paths = [clip for clip, _ in synthesized]
    raw_durations = [duration for _, duration in synthesized]

    leading_and_trailing = 0.90
    gap_seconds, tempo = choose_audio_timing(
        raw_durations,
        len(source_lines),
        target_duration,
    )
    if target_duration is not None and abs(tempo - 1.0) > 0.01:
        for clip in clip_paths:
            adjusted = clip.with_name(clip.stem + "-timed.mp3")
            run([
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(clip),
                "-filter:a", f"atempo={tempo:.6f}",
                "-codec:a", "libmp3lame", "-b:a", "160k", str(adjusted),
            ])
            if not adjusted.exists() or adjusted.stat().st_size < 1024:
                raise RuntimeError(f"Audio duration adjustment failed for {clip.name}")
            adjusted.replace(clip)

    timeline = []
    cursor = 0.35
    highlight_start = 0.0
    for index, (source, clip) in enumerate(zip(source_lines, clip_paths)):
        duration = probe_duration(clip)
        item = {
            "speaker": source["speaker"],
            "beat": str(source.get("beat") or f"story_{len(timeline)+1:03}"),
            "voice": VOICES[source["speaker"]],
            "scene": str(source.get("scene") or "shop"),
            "act": str(source.get("act") or "hook"),
            "action": str(source.get("action") or "talk"),
            "text": str(source["text"]).strip(),
            "bubble": str(source.get("bubble") or ""),
            "short_highlight": bool(source.get("short_highlight", False)),
            "start": round(cursor, 3),
            "end": round(cursor + duration, 3),
        }
        timeline.append(item)
        if item["short_highlight"]:
            highlight_start = max(0.0, item["start"] - 7.0)
        cursor = item["end"]
        if index < len(source_lines) - 1:
            cursor += gap_seconds

    # Use the actual natural runtime. The target is an upper guard, not a reason
    # to slow down every voice clip or pad every dialogue turn with silence.
    spoken_duration = round(cursor + 0.65, 3)
    total_duration = spoken_duration
    if total_duration < 300:
        raise RuntimeError(
            f"Natural episode is only {total_duration:.1f}s; expand the story rather than adding silence."
        )

    timing = {
        "title": story.get("title", "দোকানের ছোট্ট উপহার"),
        "duration_seconds": round(total_duration, 3),
        "spoken_duration_seconds": spoken_duration,
        "dialogue_gap_seconds": round(gap_seconds, 3),
        "speech_tempo_factor": round(tempo, 4),
        "fps": 32,
        "width": 1280,
        "height": 720,
        "short_start_seconds": round(min(highlight_start, max(0.0, total_duration - 30.0)), 3),
        "lines": timeline,
        "audio_note": "Original Bengali dialogue generated with Edge TTS over original synthesized instrumental music.",
    }
    (outdir / "dialogue_timing.json").write_text(
        json.dumps(timing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_captions(timeline, outdir / "captions.srt")

    music = outdir / "original-music.wav"
    make_background_music(music, total_duration)
    inputs = []
    filters = []
    for index, line in enumerate(timeline):
        inputs.extend(["-i", str(clip_paths[index])])
        delay_ms = int(round(line["start"] * 1000))
        filters.append(f"[{index}:a]adelay={delay_ms}|{delay_ms},volume=1.0[v{index}]")
    music_index = len(clip_paths)
    inputs.extend(["-i", str(music)])
    filters.append(f"[{music_index}:a]volume=0.035[bg]")
    mix_inputs = "".join(f"[v{i}]" for i in range(len(clip_paths))) + "[bg]"
    filters.append(
        f"{mix_inputs}amix=inputs={len(clip_paths)+1}:duration=longest:"
        "dropout_transition=0:normalize=0,"
        "loudnorm=I=-16:TP=-1.5:LRA=9,"
        "alimiter=limit=0.95[a]"
    )
    mixed = outdir / "dialogue_mix.mp3"
    run([
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[a]", "-t", str(total_duration),
        "-codec:a", "libmp3lame", "-b:a", "160k", str(mixed),
    ])
    if not mixed.exists() or mixed.stat().st_size < 20_000:
        raise RuntimeError("Final dialogue mix was not created or is unexpectedly small.")
    print(
        f"AUDIO_READY duration={total_duration:.2f}s spoken={spoken_duration:.2f}s "
        f"gap={gap_seconds:.2f}s tempo={tempo:.2f}x loudness_target=-16LUFS "
        f"fps=32 lines={len(timeline)} voice_clips={len(clip_paths)}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Create Bengali dialogue, timing, captions and original audio.")
    parser.add_argument("--outdir", type=Path, default=Path("kids-2d/artifacts"))
    parser.add_argument("--story", type=Path)
    parser.add_argument("--target-duration", type=float)
    args = parser.parse_args()
    for command in ("ffmpeg", "ffprobe"):
        if not shutil.which(command):
            raise SystemExit(f"{command} is required.")
    asyncio.run(build(args.outdir, args.story, args.target_duration))


if __name__ == "__main__":
    main()
