from __future__ import annotations

import argparse
import json
import math
import shutil
from pathlib import Path

import cairosvg

from animate import build_svg


def render_frames(dialogue_path: Path, outdir: Path, fps: int = 24) -> int:
    if fps < 8 or fps > 30:
        raise ValueError("FPS must be between 8 and 30.")
    timing = json.loads(dialogue_path.read_text(encoding="utf-8"))
    lines = timing.get("lines")
    duration = float(timing.get("duration_seconds", 0))
    if not isinstance(lines, list) or not lines:
        raise ValueError("Dialogue timing JSON has no lines.")
    if duration < 20 or duration > 40:
        raise ValueError(f"Episode duration is outside the story bounds: {duration}")
    for line in lines:
        if line.get("speaker") not in {"boy", "shopkeeper"}:
            raise ValueError(f"Unknown dialogue speaker: {line.get('speaker')!r}")
        if float(line.get("end", 0)) <= float(line.get("start", 0)):
            raise ValueError("Every dialogue line must have a positive time interval.")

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
        if frame_index % 30 == 0:
            print(f"RENDERED_FRAME {frame_index + 1}/{frame_count} t={now:.2f}s")
    print(f"FRAMES_READY count={frame_count} fps={fps} duration={duration:.2f}s")
    return frame_count


def main() -> None:
    parser = argparse.ArgumentParser(description="Render reusable 2D SVG puppet scenes to PNG frames.")
    parser.add_argument("--dialogue", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    parser.add_argument("--fps", type=int, default=24)
    args = parser.parse_args()
    if not args.dialogue.exists():
        raise SystemExit(f"Dialogue timing file not found: {args.dialogue}")
    render_frames(args.dialogue, args.outdir, args.fps)


if __name__ == "__main__":
    main()
