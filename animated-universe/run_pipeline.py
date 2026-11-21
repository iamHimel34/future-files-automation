from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT / "artifacts"
STORY = ARTIFACTS / "story.json"
RAW_VIDEO = ARTIFACTS / "midnight-museum-silent.mp4"
FINAL_VIDEO = ARTIFACTS / "future-files-midnight-museum-short.mp4"
AUDIO = ARTIFACTS / "audio" / "story-mix.mp3"
SUBTITLES = ARTIFACTS / "captions.srt"


def run(command: list[str], env: dict[str, str] | None = None) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, check=True, env=env)


def required_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise SystemExit(f"Required tool is not installed or not on PATH: {name}")
    return path


def probe_video(path: Path) -> dict:
    raw = subprocess.run(
        [
            required_tool("ffprobe"), "-v", "error", "-show_entries",
            "format=duration,size:stream=codec_name,width,height,r_frame_rate",
            "-of", "json", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return json.loads(raw)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build one original Hindi 3D Midnight Museum YouTube Short."
    )
    parser.add_argument("--quality", choices=("preview", "final"), default="preview")
    parser.add_argument("--sample", action="store_true", help="Use the included pilot story.")
    parser.add_argument("--seed", default=os.getenv("STORY_SEED", ""))
    args = parser.parse_args()

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    python = sys.executable
    story_command = [python, str(ROOT / "generate_story.py")]
    if args.sample:
        story_command.append("--sample")
    elif args.seed:
        story_command.extend(["--seed", args.seed])
    run(story_command)

    run([python, str(ROOT / "render_audio.py")])

    blender = os.getenv("BLENDER_BIN") or required_tool("blender")
    run(
        [
            blender,
            "--background",
            "--factory-startup",
            "--python",
            str(ROOT / "render_blender.py"),
            "--",
            "--story",
            str(STORY),
            "--output",
            str(RAW_VIDEO),
            "--quality",
            args.quality,
        ]
    )

    subtitles_filter = (
        f"subtitles={SUBTITLES}:fontsdir=/usr/share/fonts/truetype/noto:"
        "force_style='FontName=Noto Sans Devanagari,FontSize=24,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00101018,"
        "BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=145'"
    )
    title_filter = (
        "drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
        "text='THE MIDNIGHT MUSEUM':fontcolor=white:fontsize=22:"
        "x=(w-text_w)/2:y=48:box=1:boxcolor=black@0.38:boxborderw=12"
    )
    run(
        [
            required_tool("ffmpeg"), "-y",
            "-i", str(RAW_VIDEO),
            "-i", str(AUDIO),
            "-vf", f"{subtitles_filter},{title_filter}",
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20" if args.quality == "final" else "23",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "160k",
            "-shortest",
            "-movflags", "+faststart",
            str(FINAL_VIDEO),
        ]
    )

    thumbnail = ARTIFACTS / "thumbnail.jpg"
    run(
        [
            required_tool("ffmpeg"), "-y", "-ss", "2.5", "-i", str(FINAL_VIDEO),
            "-frames:v", "1", "-q:v", "2", str(thumbnail),
        ]
    )

    if not FINAL_VIDEO.exists() or FINAL_VIDEO.stat().st_size < 100_000:
        raise SystemExit("Final MP4 is missing or unexpectedly small.")
    metadata = probe_video(FINAL_VIDEO)
    video_streams = [
        stream for stream in metadata.get("streams", [])
        if stream.get("codec_name") == "h264"
    ]
    if not video_streams:
        raise SystemExit("Final MP4 does not contain an H.264 video stream.")
    stream = video_streams[0]
    expected = (480, 854) if args.quality == "preview" else (720, 1280)
    if (stream.get("width"), stream.get("height")) != expected:
        raise SystemExit(
            f"Unexpected output dimensions: {stream.get('width')}x{stream.get('height')}; "
            f"expected {expected[0]}x{expected[1]}."
        )
    story = json.loads(STORY.read_text(encoding="utf-8"))
    report = {
        "title": story["title"],
        "genre": story["genre"],
        "language": "Hindi",
        "quality": args.quality,
        "dimensions": expected,
        "video": metadata,
        "thumbnail": thumbnail.name,
        "published": False,
        "note": "Review artifact only. This pipeline does not upload or publish.",
    }
    (ARTIFACTS / "render-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"READY FOR REVIEW: {FINAL_VIDEO}")
    print(f"THUMBNAIL: {thumbnail}")
    print("Nothing was uploaded or published.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
