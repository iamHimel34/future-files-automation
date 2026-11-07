from __future__ import annotations
import asyncio, json, math, shutil, subprocess
from pathlib import Path
import edge_tts

ROOT = Path(__file__).resolve().parents[1]
GENERATED = ROOT / "public" / "generated"
STORY = GENERATED / "story.json"
FPS = 30
VOICE = "en-US-GuyNeural"
RATE = "+8%"
PITCH = "-2Hz"

def run(command: list[str]) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout.strip()

def audio_duration(path: Path) -> float:
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "default=noprint_wrappers=1:nokey=1", str(path)]))

async def main_async() -> int:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("FFmpeg and FFprobe must be installed and available on PATH.")
    if not STORY.exists():
        raise SystemExit("Run generate_story.py first.")
    story = json.loads(STORY.read_text(encoding="utf-8"))
    GENERATED.mkdir(parents=True, exist_ok=True)
    cursor = 0
    for index, scene in enumerate(story["scenes"], 1):
        target = GENERATED / f"scene-{index:02d}.mp3"
        await edge_tts.Communicate(text=scene["narration"], voice=VOICE, rate=RATE, pitch=PITCH).save(str(target))
        seconds = audio_duration(target)
        frames = max(150, math.ceil((seconds + 0.35) * FPS))
        scene["audio"] = f"generated/scene-{index:02d}.mp3"
        scene["durationInFrames"] = frames
        cursor += frames - (12 if index < len(story["scenes"]) else 0)
        print(f"Scene {index}: {seconds:.2f}s voice, {frames} frames")
    story["totalFrames"] = cursor
    STORY.write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    duration = cursor / FPS
    fade_start = max(0, duration - 2.5)
    ambience = GENERATED / "ambience.mp3"
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=110:duration={duration:.3f}",
         "-f", "lavfi", "-i", f"sine=frequency=164.81:duration={duration:.3f}",
         "-filter_complex",
         "[0:a]volume=0.075,lowpass=f=420[a0];[1:a]volume=0.035,lowpass=f=620[a1];"
         f"[a0][a1]amix=inputs=2:duration=longest,afade=t=in:st=0:d=1.8,afade=t=out:st={fade_start:.3f}:d=2.5[aout]",
         "-map", "[aout]", "-codec:a", "libmp3lame", "-q:a", "6", str(ambience)])
    print(f"Audio ready: {duration:.1f}s | {VOICE} {RATE}")
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main_async()))
