from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
NARRATION = ARTIFACTS / "narration"
FPS = 2
FALLBACK_LONG_SCENE_SECONDS = 12
AI_LONG_SCENE_SECONDS = 75
FALLBACK_LONG_DURATION = 72


def run(command: list[str]) -> None:
    subprocess.run(command, cwd=ROOT, check=True)


def media_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    return max(0.1, float(result.stdout.strip()))


def _edge_tts(text: str, path: Path) -> None:
    voice = os.getenv("TTS_VOICE", "en-US-GuyNeural")
    rate = os.getenv("TTS_RATE", "+10%")
    run([
        sys.executable, "-m", "edge_tts", "--voice", voice, f"--rate={rate}",
        "--text", text, "--write-media", str(path),
    ])


def _espeak_fallback(text: str, path: Path) -> None:
    executable = shutil.which("espeak-ng")
    if not executable:
        raise RuntimeError(
            "Edge TTS was unavailable and espeak-ng is not installed. "
            "The GitHub workflow must install espeak-ng."
        )
    temporary = path.with_suffix(".wav")
    run([executable, "-v", "en-us", "-s", "168", "-w", str(temporary), text])
    run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(temporary),
        "-ar", "44100", "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "96k",
        str(path),
    ])
    temporary.unlink(missing_ok=True)


def synthesize(text: str, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    if not text.strip():
        raise ValueError("Every scene needs non-empty narration.")
    try:
        _edge_tts(text.strip(), path)
        if path.exists() and path.stat().st_size > 1000:
            return "edge-tts"
    except Exception as exc:
        print(f"Edge TTS unavailable ({type(exc).__name__}); trying offline narration.")
    path.unlink(missing_ok=True)
    _espeak_fallback(text.strip(), path)
    if not path.exists() or path.stat().st_size <= 1000:
        raise RuntimeError(f"Narration output was empty: {path.name}")
    return "espeak-ng"


def generate_ambience(path: Path, duration: float) -> None:
    # An original procedural ambient bed: filtered pink noise and two quiet synth tones.
    # No commercial song, stock track, or third-party recording is used.
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", f"anoisesrc=color=pink:sample_rate=44100:duration={duration}",
        "-f", "lavfi", "-i", f"sine=frequency=55:sample_rate=44100:duration={duration}",
        "-f", "lavfi", "-i", f"sine=frequency=82.41:sample_rate=44100:duration={duration}",
        "-filter_complex",
        "[0:a]lowpass=f=520,volume=0.035[n];"
        "[1:a]volume=0.040[a];"
        "[2:a]volume=0.016[b];"
        "[n][a][b]amix=inputs=3:duration=longest:normalize=0,"
        f"afade=t=in:st=0:d=3,afade=t=out:st={max(0.0, duration - 3):.3f}:d=3,"
        "alimiter=limit=0.85[out]",
        "-map", "[out]", "-t", str(duration), "-ar", "44100", "-ac", "2",
        "-codec:a", "libmp3lame", "-b:a", "128k", str(path),
    ])


def mix_track(
    ambience: Path,
    clips: list[Path],
    scene_starts: list[float],
    duration: float,
    output: Path,
) -> None:
    command = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(ambience)]
    for path in clips:
        command.extend(["-i", str(path)])
    filters = [f"[0:a]atrim=duration={duration:.3f},volume=0.12[bg]"]
    labels = ["[bg]"]
    for index, start in enumerate(scene_starts):
        delay_ms = max(0, round(start * 1000))
        label = f"[voice{index}]"
        filters.append(
            f"[{index + 1}:a]adelay={delay_ms}|{delay_ms},"
            f"volume=1.35,aresample=44100{label}"
        )
        labels.append(label)
    inputs = "".join(labels)
    filters.append(
        f"{inputs}amix=inputs={len(labels)}:duration=longest:normalize=0,"
        f"alimiter=limit=0.92,atrim=duration={duration:.3f},"
        f"afade=t=out:st={max(0.0, duration - 2.0):.3f}:d=2[out]"
    )
    command.extend([
        "-filter_complex", ";".join(filters), "-map", "[out]", "-t", f"{duration:.3f}",
        "-ar", "44100", "-ac", "2", "-codec:a", "libmp3lame", "-b:a", "160k",
        str(output),
    ])
    run(command)


def main() -> int:
    episode_path = ARTIFACTS / "episode.json"
    if not episode_path.exists():
        raise SystemExit("Missing artifacts/episode.json; run src/story_engine.py first.")
    episode = json.loads(episode_path.read_text(encoding="utf-8"))
    scenes = episode.get("scenes", [])
    if len(scenes) != 6:
        raise SystemExit(f"Expected six scenes, found {len(scenes)}.")

    generation_mode = episode.get("generation_mode", "template")
    ai_long_form = generation_mode == "openrouter"
    long_form = True
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    NARRATION.mkdir(parents=True, exist_ok=True)

    short_clips: list[Path] = []
    short_durations: list[float] = []
    short_engines: list[str] = []
    long_clips: list[Path] = []
    long_durations: list[float] = []
    long_engines: list[str] = []

    for index, scene in enumerate(scenes, start=1):
        short_text = str(scene.get("short_narration") or scene.get("narration", "")).strip()
        short_clip = NARRATION / f"scene-{index:02d}.mp3"
        short_engine = synthesize(short_text, short_clip)
        short_duration = media_duration(short_clip)
        short_clips.append(short_clip)
        short_durations.append(short_duration)
        short_engines.append(short_engine)
        print(f"Short narration scene {index}/6: {short_engine}, {short_duration:.1f}s")

        if long_form:
            long_text = str(scene.get("narration", "")).strip()
            long_clip = NARRATION / f"long-scene-{index:02d}.mp3"
            long_engine = synthesize(long_text, long_clip)
            long_duration = media_duration(long_clip)
            long_clips.append(long_clip)
            long_durations.append(long_duration)
            long_engines.append(long_engine)
            print(f"Long narration scene {index}/6: {long_engine}, {long_duration:.1f}s")

    # Leave a short visual breath after each Short line and round to video frames.
    short_scene_seconds = [
        max(float(scene.get("seconds", 6)), math.ceil((clip_duration + 0.45) * FPS) / FPS)
        for scene, clip_duration in zip(scenes, short_durations)
    ]
    short_duration = sum(short_scene_seconds)
    if short_duration > 58:
        raise RuntimeError(
            f"Short narration would run {short_duration:.1f}s. Shorten the generated short_narration."
        )

    if long_form:
        # Keep a proper narrated landscape episode even when the free model is unavailable.
        # Each scene gets a brief breath after speech instead of reusing the short teaser audio.
        long_scene_seconds = [
            max(float(AI_LONG_SCENE_SECONDS), math.ceil((clip_duration + 2.4) * FPS) / FPS)
            for clip_duration in long_durations
        ]
        long_duration = float(sum(long_scene_seconds))
        long_clips_for_mix = long_clips
        long_engines_for_manifest = long_engines
        long_durations_for_manifest = long_durations
    else:
        # No key or model outage: keep a working 72-second landscape companion as the safe fallback.
        long_scene_seconds = [FALLBACK_LONG_SCENE_SECONDS] * len(scenes)
        long_duration = float(FALLBACK_LONG_DURATION)
        long_clips_for_mix = short_clips
        long_engines_for_manifest = short_engines
        long_durations_for_manifest = short_durations

    ambience = ARTIFACTS / "future-files-original-ambient.mp3"
    generate_ambience(ambience, max(short_duration, long_duration))

    short_starts: list[float] = []
    cursor = 0.0
    for seconds in short_scene_seconds:
        short_starts.append(cursor)
        cursor += seconds

    long_starts: list[float] = []
    cursor = 0.0
    for seconds in long_scene_seconds:
        long_starts.append(cursor)
        cursor += seconds

    short_mix = ARTIFACTS / "future-files-short-mix.mp3"
    long_mix = ARTIFACTS / "future-files-long-mix.mp3"
    mix_track(ambience, short_clips, short_starts, short_duration, short_mix)
    mix_track(ambience, long_clips_for_mix, long_starts, long_duration, long_mix)

    manifest = {
        "generation_mode": generation_mode,
        "voice": os.getenv("TTS_VOICE", "en-US-GuyNeural"),
        "tts_engine_per_short_scene": short_engines,
        "short_narration_clip_durations_seconds": [round(item, 3) for item in short_durations],
        "short_scene_seconds": [round(item, 3) for item in short_scene_seconds],
        "short_scene_starts_seconds": [round(item, 3) for item in short_starts],
        "short_duration_seconds": round(short_duration, 3),
        "tts_engine_per_long_scene": long_engines_for_manifest,
        "long_narration_clip_durations_seconds": [round(item, 3) for item in long_durations_for_manifest],
        "long_scene_seconds": [round(item, 3) for item in long_scene_seconds],
        "long_scene_starts_seconds": [round(item, 3) for item in long_starts],
        "long_duration_seconds": round(long_duration, 3),
        "music": "original procedural ambient synth generated locally with FFmpeg",
        "short_mix": str(short_mix.relative_to(ROOT)),
        "long_mix": str(long_mix.relative_to(ROOT)),
    }
    (ARTIFACTS / "audio_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
