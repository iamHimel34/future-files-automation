from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def create_short(long_video: Path, timing_json: Path, output: Path) -> None:
    timing = json.loads(timing_json.read_text(encoding="utf-8"))
    duration = float(timing.get("duration_seconds", 0))
    start = float(timing.get("short_start_seconds", 0))
    if duration < 30 or start < 0 or start + 30 > duration + 0.01:
        raise ValueError("The selected highlight must fit inside the ten-minute master.")
    if not long_video.is_file() or long_video.stat().st_size < 150_000:
        raise FileNotFoundError(f"Long-form master is missing or too small: {long_video}")
    output.parent.mkdir(parents=True, exist_ok=True)
    run([
        "ffmpeg", "-y", "-ss", f"{start:.3f}", "-i", str(long_video), "-t", "30",
        "-filter_complex",
        "[0:v]split=2[bg][fg];"
        "[bg]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,boxblur=24:12[background];"
        "[fg]scale=720:405:force_original_aspect_ratio=decrease[foreground];"
        "[background][foreground]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]",
        "-map", "[v]", "-map", "0:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-r", "32", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-t", "30",
        "-movflags", "+faststart", str(output),
    ])
    check = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-show_entries", "stream=codec_type,codec_name,width,height,avg_frame_rate",
        "-of", "json", str(output),
    ], check=True, capture_output=True, text=True)
    info = json.loads(check.stdout)
    streams = info.get("streams", [])
    video = next((item for item in streams if item.get("codec_type") == "video"), None)
    audio = next((item for item in streams if item.get("codec_type") == "audio"), None)
    actual = float(info["format"]["duration"])
    if not video or not audio:
        raise RuntimeError("The vertical Short must contain both video and audio.")
    if (video.get("width"), video.get("height")) != (720, 1280):
        raise RuntimeError(f"Unexpected Short dimensions: {video.get('width')}x{video.get('height')}")
    if video.get("codec_name") != "h264" or video.get("avg_frame_rate") != "32/1":
        raise RuntimeError("The Short must be H.264 at 32 fps.")
    if not 29.8 <= actual <= 30.2:
        raise RuntimeError(f"Short duration must be 30 seconds; got {actual:.3f}s")
    if output.stat().st_size < 100_000:
        raise RuntimeError("Vertical Short is unexpectedly small.")
    print(f"SHORT_VALID duration={actual:.3f}s size=720x1280 fps=32")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a 30-second vertical Short from the episode highlight.")
    parser.add_argument("--master", type=Path, required=True)
    parser.add_argument("--timing", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for command in ("ffmpeg", "ffprobe"):
        if not shutil.which(command):
            raise SystemExit(f"{command} is required.")
    create_short(args.master, args.timing, args.output)


if __name__ == "__main__":
    main()
