from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def srt_timestamp(seconds: float) -> str:
    millis = max(0, round(seconds * 1000))
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    whole, millis = divmod(millis, 1000)
    return f"{hours:02}:{minutes:02}:{whole:02},{millis:03}"


def wrap_text(text: str, max_chars: int = 38) -> str:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > max_chars:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return "\n".join(lines)


def build_short_srt(timing: dict, start: float, duration: float = 30.0) -> str:
    cues: list[str] = []
    for line in timing.get("lines", []):
        line_start = float(line.get("start", 0.0))
        line_end = float(line.get("end", 0.0))
        cue_start = max(start, line_start)
        cue_end = min(start + duration, line_end)
        if cue_end <= cue_start:
            continue
        cues.extend([
            str(len(cues) // 4 + 1),
            f"{srt_timestamp(cue_start - start)} --> {srt_timestamp(cue_end - start)}",
            wrap_text(str(line.get("text", ""))),
            "",
        ])
    if not cues:
        raise ValueError("The selected 30-second highlight contains no spoken dialogue.")
    return "\n".join(cues).rstrip() + "\n"


def create_short(long_video: Path, timing_json: Path, output: Path) -> Path:
    timing = json.loads(timing_json.read_text(encoding="utf-8"))
    duration = float(timing.get("duration_seconds", 0))
    start = float(timing.get("short_start_seconds", 0))
    if duration < 30 or start < 0 or start + 30 > duration + 0.01:
        raise ValueError("The selected highlight must fit inside the ten-minute master.")
    if not long_video.is_file() or long_video.stat().st_size < 150_000:
        raise FileNotFoundError(f"Long-form master is missing or too small: {long_video}")

    output.parent.mkdir(parents=True, exist_ok=True)
    captions = output.parent / "short-captions.srt"
    captions.write_text(build_short_srt(timing, start), encoding="utf-8")

    # A portrait 9:16 center crop follows the active-speaker camera. The opaque
    # lower panel hides the landscape subtitle before a portrait-sized SRT is burned in.
    subtitle_filter = (
        "crop=405:720:(iw-405)/2:0,"
        "scale=720:1280:flags=lanczos,"
        "drawbox=x=0:y=1025:w=720:h=255:color=black@0.88:t=fill,"
        f"subtitles={captions}:fontsdir=/usr/share/fonts/truetype/noto:"
        "force_style='FontName=Noto Sans Bengali,FontSize=27,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
        "BackColour=&H50000000,BorderStyle=3,Outline=8,Shadow=0,"
        "Alignment=2,MarginL=35,MarginR=35,MarginV=95'"
    )
    run([
        "ffmpeg", "-y", "-ss", f"{start:.3f}", "-i", str(long_video), "-t", "30",
        "-vf", subtitle_filter,
        "-map", "0:v:0", "-map", "0:a:0",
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
    if audio.get("codec_name") != "aac":
        raise RuntimeError("The Short audio must be AAC.")
    if not 29.8 <= actual <= 30.2:
        raise RuntimeError(f"Short duration must be 30 seconds; got {actual:.3f}s")
    if output.stat().st_size < 100_000:
        raise RuntimeError("Vertical Short is unexpectedly small.")
    print(f"SHORT_VALID duration={actual:.3f}s size=720x1280 fps=32")
    return captions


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
