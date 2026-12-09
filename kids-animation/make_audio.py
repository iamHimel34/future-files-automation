from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import random
import shutil
import struct
import subprocess
import wave
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "artifacts"
VOICE = os.getenv("KIDS_TTS_VOICE", "bn-BD-NabanitaNeural")
DURATION = 12.0
SAMPLE_RATE = 22050

PALETTES = [
    [
        {"name": "লাল", "rgb": [0.95, 0.13, 0.20]},
        {"name": "নীল", "rgb": [0.10, 0.42, 0.95]},
        {"name": "হলুদ", "rgb": [1.00, 0.72, 0.08]},
        {"name": "সবুজ", "rgb": [0.12, 0.70, 0.35]},
    ],
    [
        {"name": "গোলাপি", "rgb": [0.98, 0.28, 0.62]},
        {"name": "আকাশি", "rgb": [0.13, 0.73, 0.94]},
        {"name": "কমলা", "rgb": [1.00, 0.39, 0.10]},
        {"name": "বেগুনি", "rgb": [0.54, 0.25, 0.88]},
    ],
    [
        {"name": "জাম", "rgb": [0.42, 0.17, 0.68]},
        {"name": "পুদিনা", "rgb": [0.30, 0.83, 0.63]},
        {"name": "সোনালি", "rgb": [0.94, 0.66, 0.13]},
        {"name": "নীল", "rgb": [0.12, 0.35, 0.82]},
    ],
    [
        {"name": "লাল", "rgb": [0.92, 0.15, 0.22]},
        {"name": "কমলা", "rgb": [1.00, 0.42, 0.10]},
        {"name": "সবুজ", "rgb": [0.12, 0.67, 0.31]},
        {"name": "আকাশি", "rgb": [0.17, 0.69, 0.95]},
    ],
]

def run(command: list[str]) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout.strip()

def make_music(path: Path, seed: int) -> None:
    rng = random.Random(seed)
    # A short, original major-key motif. It is synthesized from scratch;
    # no third-party recording or copyrighted song is used.
    base_notes = [261.63, 293.66, 329.63, 392.00, 329.63, 349.23, 392.00, 440.00,
                  392.00, 349.23, 329.63, 293.66, 261.63, 329.63, 392.00, 329.63]
    shift = (seed % 3) * 1.05946
    notes = [frequency * shift for frequency in base_notes]
    total_samples = int(DURATION * SAMPLE_RATE)
    frames = bytearray()
    step = 0.375
    for index in range(total_samples):
        t = index / SAMPLE_RATE
        beat = int(t / step)
        local = t - beat * step
        frequency = notes[beat % len(notes)]
        # Soft bell-like melody with a gentle plucked envelope.
        envelope = min(1.0, local / 0.025) * math.exp(-local * 2.1)
        bell = (math.sin(math.tau * frequency * t)
                + 0.22 * math.sin(math.tau * frequency * 2.0 * t)
                + 0.08 * math.sin(math.tau * frequency * 3.0 * t))
        bass_frequency = notes[(beat // 2) % len(notes)] / 2.0
        bass = math.sin(math.tau * bass_frequency * t) * 0.16
        # Light, original beat accents on the first and third pulse.
        pulse = t % 0.75
        kick = math.sin(math.tau * 68.0 * pulse) * math.exp(-pulse * 24.0) * 0.14
        shimmer = math.sin(math.tau * 1760.0 * t) * math.exp(-local * 13.0) * 0.018
        fade = min(1.0, (DURATION - t) / 1.5)
        sample = max(-0.92, min(0.92, (bell * envelope * 0.26 + bass + kick + shimmer) * fade))
        pcm = int(sample * 32767)
        frames.extend(struct.pack("<hh", pcm, int(pcm * 0.985)))
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(frames)

async def make_voice(text: str, output: Path) -> None:
    speech = edge_tts.Communicate(
        text=text,
        voice=VOICE,
        rate="+7%",
        pitch="+3Hz",
        volume="+0%",
    )
    await speech.save(str(output))
    if not output.exists() or output.stat().st_size < 1024:
        raise RuntimeError("Bangla TTS returned an empty audio file.")

def make_srt(lyrics: list[str], path: Path) -> None:
    cues = []
    slot = DURATION / max(1, len(lyrics))
    for index, line in enumerate(lyrics):
        start = index * slot
        end = min(DURATION - 0.04, (index + 1) * slot - 0.04)
        def stamp(value: float) -> str:
            ms = int(round(value * 1000))
            hours, ms = divmod(ms, 3600000)
            minutes, ms = divmod(ms, 60000)
            seconds, millis = divmod(ms, 1000)
            return f"{hours:02}:{minutes:02}:{seconds:02},{millis:03}"
        cues.extend([str(index + 1), f"{stamp(start)} --> {stamp(end)}", line, ""])
    path.write_text("\n".join(cues).rstrip() + "\n", encoding="utf-8")

async def main_async(seed: int) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    palette = PALETTES[seed % len(PALETTES)]
    c0, c1, c2, c3 = [item["name"] for item in palette]
    lyrics = [
        f"{c0} বেলুন, {c1} বেলুন, আকাশ ছুঁয়ে যায়।",
        f"{c2} রোদ, {c3} ঘাসে, মোমো নেচে যায়।",
        "হাততালি, ঘুরে দাঁড়াও, পিকু ডাকে আয়।",
        "রঙের সাথে বন্ধু হলে, হাসি ছড়িয়ে যায়।",
    ]
    text = " ".join(lyrics)
    manifest = {
        "title": "রঙের মেলা",
        "seed": seed,
        "voice": VOICE,
        "duration_seconds": DURATION,
        "palette": palette,
        "lyrics": lyrics,
        "audio_note": "Rhythmic Bengali TTS over an original synthesized melody; this pilot is not a professionally sung vocal track.",
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    voice_path = OUT / "voice.mp3"
    music_path = OUT / "original-music.wav"
    mixed_path = OUT / "music-and-voice.mp3"
    await make_voice(text, voice_path)
    make_music(music_path, seed)
    run([
        "ffmpeg", "-y", "-i", str(voice_path), "-i", str(music_path),
        "-filter_complex",
        "[0:a]highpass=f=100,volume=1.0[voice];"
        "[1:a]volume=0.23[music];"
        "[voice][music]amix=inputs=2:duration=longest:dropout_transition=1,"
        "alimiter=limit=0.96[a]",
        "-map", "[a]", "-t", str(DURATION),
        "-codec:a", "libmp3lame", "-b:a", "160k", str(mixed_path),
    ])
    make_srt(lyrics, OUT / "captions.srt")
    print(f"Audio ready: {mixed_path.name}; voice={VOICE}; seed={seed}")

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=int(os.getenv("KIDS_SEED", "1")))
    args = parser.parse_args()
    if not shutil.which("ffmpeg"):
        raise SystemExit("FFmpeg is required.")
    asyncio.run(main_async(args.seed))

if __name__ == "__main__":
    main()
