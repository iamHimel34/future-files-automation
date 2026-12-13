from __future__ import annotations

import argparse
import io
import json
import math
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import cairosvg
from PIL import Image, ImageDraw, ImageFont, features

from animate import build_svg

WIDTH, HEIGHT = 1280, 720


@lru_cache(maxsize=2)
def _font_path(style: str) -> str:
    family = f"Noto Sans Bengali:style={style}"
    result = subprocess.run(
        ["fc-match", "-f", "%{file}", family],
        check=True,
        capture_output=True,
        text=True,
    )
    path = result.stdout.strip()
    if not path or not Path(path).is_file():
        raise RuntimeError(f"Could not locate the {family} font.")
    return path


@lru_cache(maxsize=32)
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    if not features.check("raqm"):
        raise RuntimeError("Pillow was built without RAQM; Bengali conjunct shaping is required.")
    style = "Bold" if bold else "Regular"
    return ImageFont.truetype(
        _font_path(style),
        size,
        layout_engine=ImageFont.Layout.RAQM,
    )


def wrap_bengali_text(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """Wrap Bengali words using RAQM-measured glyph widths instead of character counts."""
    words = str(text).split()
    if not words:
        return []
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    result: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        width = probe.textlength(candidate, font=font, language="bn")
        if current and width > max_width:
            result.append(current)
            current = word
        else:
            current = candidate
    if current:
        result.append(current)
    return result


def _transform(x: float, y: float, camera: dict[str, float]) -> tuple[int, int]:
    zoom = float(camera["zoom"])
    pan = float(camera["pan"])
    return (
        round(640.0 + pan + (x - 640.0) * zoom),
        round(360.0 + (y - 360.0) * zoom),
    )


def draw_bengali_overlays(
    image: Image.Image,
    time_seconds: float,
    lines: list[dict],
    *,
    include_sign: bool = True,
    include_bubble: bool = True,
    include_subtitle: bool = True,
) -> Image.Image:
    """Draw sign, speech bubble and subtitles with proper Bengali OpenType shaping."""
    frame = image.convert("RGBA")
    draw = ImageDraw.Draw(frame, "RGBA")
    active = next(
        (line for line in lines if float(line.get("start", 0.0)) <= time_seconds < float(line.get("end", 0.0))),
        None,
    )

    # Determine the active location across the tiny pauses between dialogue clips.
    current_scene = "shop"
    for candidate in lines:
        if float(candidate.get("start", 0.0)) <= time_seconds:
            current_scene = str(candidate.get("scene", current_scene))
        else:
            break

    # Shop sign text is rasterized with RAQM, not Cairo's unshaped SVG text.
    if include_sign and current_scene == "shop":
        sign_font = _font(39, True)
        sign_text = "মায়ের দোয়া দোকান"
        while draw.textlength(sign_text, font=sign_font, language="bn") > 420 and sign_font.size > 28:
            sign_font = _font(sign_font.size - 1, True)
        draw.text(
            (640, 91),
            sign_text,
            font=sign_font,
            fill=(255, 241, 209, 255),
            anchor="mm",
            align="center",
            language="bn",
        )

    # Mirror the camera used by build_svg so bubbles remain attached to the active speaker.
    from animate import camera_pose
    camera = camera_pose(time_seconds, lines)

    if active:
        who = active.get("speaker")
        bubble = str(active.get("bubble", "")).strip()
        if include_bubble and bubble:
            x = 245.0 if who == "boy" else 760.0
            left, top = _transform(x, 175.0, camera)
            right, bottom = _transform(x + 375.0, 278.0, camera)
            tail_x, tail_y = _transform(x + 185.0, 301.0, camera)
            base_left, base_y = _transform(x + 166.0, 277.0, camera)
            base_right, _ = _transform(x + 204.0, 277.0, camera)
            fill = (255, 249, 235, 255)
            stroke = (74, 52, 43, 255)
            width = max(3, round(5 * float(camera["zoom"])))
            # Tail first; the rounded rectangle then hides the top edge of the tail.
            draw.polygon(
                [(base_left, base_y), (tail_x, tail_y), (base_right, base_y)],
                fill=fill,
                outline=stroke,
            )
            draw.rounded_rectangle(
                (left, top, right, bottom),
                radius=max(18, round(25 * float(camera["zoom"]))),
                fill=fill,
                outline=stroke,
                width=width,
            )
            max_text_width = max(220, right - left - 54)
            font_size = 34
            bubble_lines: list[str] = []
            bubble_font = _font(font_size, True)
            for size in range(34, 23, -1):
                candidate_font = _font(size, True)
                candidate_lines = wrap_bengali_text(bubble, candidate_font, max_text_width)
                bbox = draw.multiline_textbbox(
                    (0, 0),
                    "\n".join(candidate_lines),
                    font=candidate_font,
                    spacing=3,
                    align="center",
                    language="bn",
                )
                if len(candidate_lines) <= 2 and bbox[3] - bbox[1] <= bottom - top - 24:
                    bubble_font, bubble_lines, font_size = candidate_font, candidate_lines, size
                    break
            if not bubble_lines:
                bubble_font = _font(23, True)
                bubble_lines = wrap_bengali_text(bubble, bubble_font, max_text_width)
            draw.multiline_text(
                ((left + right) // 2, (top + bottom) // 2 - 3),
                "\n".join(bubble_lines),
                font=bubble_font,
                fill=(57, 42, 39, 255),
                anchor="mm",
                align="center",
                spacing=3,
                language="bn",
            )

        # Clean, two-to-four-line caption panel. No oversized single-line subtitle.
        subtitle = str(active.get("text", "")).strip()
        if include_subtitle and subtitle:
            panel = (64, 586, 1216, 710)
            draw.rounded_rectangle(
                panel,
                radius=22,
                fill=(34, 27, 23, 224),
                outline=(242, 221, 187, 210),
                width=2,
            )
            selected_font = _font(28, True)
            subtitle_lines: list[str] = []
            for size in range(28, 19, -1):
                candidate_font = _font(size, True)
                candidate_lines = wrap_bengali_text(subtitle, candidate_font, 1070)
                bbox = draw.multiline_textbbox(
                    (0, 0),
                    "\n".join(candidate_lines),
                    font=candidate_font,
                    spacing=2,
                    align="center",
                    language="bn",
                )
                if len(candidate_lines) <= 4 and bbox[3] - bbox[1] <= 104:
                    selected_font, subtitle_lines = candidate_font, candidate_lines
                    break
            if not subtitle_lines:
                selected_font = _font(19, True)
                subtitle_lines = wrap_bengali_text(subtitle, selected_font, 1070)
            draw.multiline_text(
                (640, 648),
                "\n".join(subtitle_lines),
                font=selected_font,
                fill=(255, 255, 255, 255),
                anchor="mm",
                align="center",
                spacing=2,
                language="bn",
            )
    return frame.convert("RGB")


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
    previous_start = -1.0
    for line in lines:
        if line.get("speaker") not in {"boy", "shopkeeper"}:
            raise ValueError(f"Unknown dialogue speaker: {line.get('speaker')!r}")
        start, end = float(line.get("start", 0)), float(line.get("end", 0))
        if end <= start or start < previous_start:
            raise ValueError("Dialogue timing must be positive and chronological.")
        if not 0 <= start < duration:
            raise ValueError("Dialogue starts outside the episode duration.")
        previous_start = start
    return lines, duration


def render_frame(
    time_seconds: float,
    lines: list[dict],
    *,
    include_sign: bool = True,
    include_bubble: bool = True,
    include_subtitle: bool = True,
) -> Image.Image:
    svg = build_svg(time_seconds, lines)
    png = cairosvg.svg2png(
        bytestring=svg.encode("utf-8"),
        output_width=WIDTH,
        output_height=HEIGHT,
    )
    base = Image.open(io.BytesIO(png)).convert("RGB")
    return draw_bengali_overlays(
        base,
        time_seconds,
        lines,
        include_sign=include_sign,
        include_bubble=include_bubble,
        include_subtitle=include_subtitle,
    )


def render_frames(dialogue_path: Path, outdir: Path, fps: int = 32) -> int:
    if fps < 8 or fps > 60:
        raise ValueError("FPS must be between 8 and 60.")
    lines, duration = load_timing(dialogue_path)
    outdir.mkdir(parents=True, exist_ok=True)
    frame_count = math.ceil(duration * fps)
    for frame_index in range(frame_count):
        now = frame_index / fps
        image = render_frame(now, lines)
        image.save(outdir / f"{frame_index:05d}.png", optimize=True)
        if frame_index % fps == 0:
            print(f"RENDERED_FRAME {frame_index + 1}/{frame_count} t={now:.2f}s")
    print(f"FRAMES_READY count={frame_count} fps={fps} duration={duration:.2f}s")
    return frame_count


def render_video(dialogue_path: Path, output: Path, fps: int = 32) -> int:
    """Render shaped Bengali text and animation frames directly into FFmpeg."""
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
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert process.stdin is not None
    try:
        for frame_index in range(frame_count):
            now = frame_index / fps
            image = render_frame(now, lines)
            buffer = io.BytesIO()
            image.save(buffer, format="PNG", optimize=False)
            process.stdin.write(buffer.getvalue())
            if frame_index % (fps * 15) == 0:
                print(f"RENDERED_FRAME {frame_index + 1}/{frame_count} t={now:.1f}s")
        process.stdin.close()
        stderr = process.stderr.read().decode("utf-8", errors="replace") if process.stderr else ""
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
        raise RuntimeError(f"FFmpeg streaming render failed (exit={code}): {stderr[-1200:]}")
    print(f"VIDEO_RENDER_READY frames={frame_count} fps={fps} duration={duration:.2f}s size={output.stat().st_size}")
    return frame_count


def main() -> None:
    parser = argparse.ArgumentParser(description="Render shaped Bengali 2D cartoon scenes to MP4 or PNG frames.")
    parser.add_argument("--dialogue", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, default=Path("kids-2d/frames"))
    parser.add_argument("--video", type=Path)
    parser.add_argument("--fps", type=int, default=32)
    args = parser.parse_args()
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg is required.")
    if args.video:
        render_video(args.dialogue, args.video, args.fps)
    else:
        render_frames(args.dialogue, args.outdir, args.fps)


if __name__ == "__main__":
    main()
