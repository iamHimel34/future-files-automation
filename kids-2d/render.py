from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
from pathlib import Path

import cairosvg

from animate import build_svg


def load_timing(dialogue_path: Path) -> tuple[list[dict], float]:
    if not dialogue_path.exists():
        raise FileNotFoundError(f"Dialogue timing file not found: {dialogue_path}")
    timing = json.loads(dialogue_path.read_text(encoding="utf-8"))
    lines = timing.get("lines")
    duration = float(timing.get("duration_seconds", 0))
    if not isinstance(lines, list) or not lines:
        raise ValueError("Dialogue timing JSON has no lines.")
    if duration < 20 or duration > 660:
        raise ValueError(f"Episode duration is outside supported bounds: {duration}")
    for line in lines:
        if line.get("speaker") not in {"boy", "shopkeeper"}:
            raise ValueError(f"Unknown dialogue speaker: {line.get('speaker')!r}")
        if float(line.get("end", 0)) <= float(line.get("start", 0)):
            raise ValueError("Every dialogue line must have a positive time interval.")
        if not 0 <= float(line.get("start", 0)) < duration:
            raise ValueError("Dialogue starts outside the episode duration.")
    return lines, duration


def render_frames(dialogue_path: Path, outdir: Path, fps: int = 32) -> int:
    if fps < 8 or fps > 60:
        raise ValueError("FPS must be between 8 and 60.")
    lines, duration = load_timing(dialogue_path)
    outdir.mkdir(parents=True, exist_ok=True)
    frame_count = math.ceil(duration * fps)
    for frame_index in range(frame_count):
        now = frame_index / fps
        svg = build_svg(now, lines)
        output = outdir / f"{frame_index:05d}.png"
        cairosvg.svg2png(
            bytestring=svg.encode("utf-8"),
            write_to=str(output),
            output_width=1280,
            output_height=720,
        )
        if frame_index % fps == 0:
            print(f"RENDERED_FRAME {frame_index + 1}/{frame_count} t={now:.2f}s")
    print(f"FRAMES_READY count={frame_count} fps={fps} duration={duration:.2f}s")
    return frame_count


def render_video(dialogue_path: Path, output: Path, fps: int = 32) -> int:
    """Render frames directly into FFmpeg so a ten-minute episode needs no PNG frame folder."""
    if fps < 8 or fps > 60:
        raise ValueError("FPS must be between 8 and 60.")
    lines, duration = load_timing(dialogue_path)
    frame_count = int(round(duration * fps))
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "png", "-framerate", str(fps), "-i", "pipe:0",
        "-an", "-frames:v", str(frame_count),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-pix_fmt", "yuv420p", "-r", str(fps), "-movflags", "+faststart",
        str(output),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert process.stdin is not None
    try:
        for frame_index in range(frame_count):
            now = frame_index / fps
            svg = build_svg(now, lines)
            png = cairosvg.svg2png(
                bytestring=svg.encode("utf-8"),
                output_width=1280,
                output_height=720,
            )
            process.stdin.write(png)
            if frame_index % (fps * 15) == 0:
                print(f"RENDERED_FRAME {frame_index + 1}/{frame_count} t={now:.1f}s")
        process.stdin.close()
        code = process.wait()
    except Exception:
        try:
            process.stdin.close()
        except Exception:
            pass
        process.kill()
        process.wait()
        raise
    if code != 0 or not output.exists() or output.stat().st_size < 150_000:
        raise RuntimeError(f"FFmpeg streaming render failed (exit={code}).")
    print(f"VIDEO_RENDER_READY frames={frame_count} fps={fps} duration={duration:.2f}s size={output.stat().st_size}")
    return frame_count


def main() -> None:
    parser = argparse.ArgumentParser(description="Render reusable 2D SVG puppet scenes to video or PNG frames.")
    parser.add_argument("--dialogue", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, default=Path("kids-2d/frames"))
    parser.add_argument("--video", type=Path)
    parser.add_argument("--fps", type=int, default=32)
    args = parser.parse_args()
    for command in ("ffmpeg",):
        if not shutil.which(command):
            raise SystemExit(f"{command} is required.")
    if args.video:
        render_video(args.dialogue, args.video, args.fps)
    else:
        render_frames(args.dialogue, args.outdir, args.fps)


if __name__ == "__main__":
    main()
