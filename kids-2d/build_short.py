from __future__ import annotations

import argparse
import io
import json
import math
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from render import _font, render_frame, wrap_bengali_text


WIDTH, HEIGHT = 720, 1280
FPS = 32
SHORT_SECONDS = 30.0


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


def build_short_srt(timing: dict, start: float, duration: float = SHORT_SECONDS) -> str:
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


def active_line_at(time_seconds: float, lines: list[dict]) -> dict | None:
    return next(
        (
            line for line in lines
            if float(line.get("start", 0.0)) <= time_seconds < float(line.get("end", 0.0))
        ),
        None,
    )


def render_vertical_frame(time_seconds: float, lines: list[dict]) -> Image.Image:
    """Compose a portrait Short with a full-scene inset and a clean Bengali caption area."""
    landscape = render_frame(
        time_seconds,
        lines,
        include_sign=False,
        include_bubble=False,
        include_subtitle=False,
    )

    # The blurred portrait background fills 9:16; a full-width landscape inset
    # preserves both characters and story props instead of cutting them off.
    crop_width = round(HEIGHT * 9 / 16)
    left = (landscape.width - crop_width) // 2
    background = landscape.crop((left, 0, left + crop_width, landscape.height))
    background = background.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    background = background.filter(ImageFilter.GaussianBlur(radius=26)).convert("RGBA")
    shade = Image.new("RGBA", (WIDTH, HEIGHT), (10, 15, 24, 105))
    portrait = Image.alpha_composite(background, shade)
    draw = ImageDraw.Draw(portrait, "RGBA")

    inset_width, inset_height = WIDTH - 36, round((WIDTH - 36) * 9 / 16)
    inset_left = 18
    inset_top = 300
    draw.rounded_rectangle(
        (inset_left - 6, inset_top - 6, inset_left + inset_width + 6, inset_top + inset_height + 6),
        radius=22,
        fill=(8, 10, 14, 180),
        outline=(245, 229, 197, 235),
        width=3,
    )
    inset = landscape.resize((inset_width, inset_height), Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", (inset_width, inset_height), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, inset_width - 1, inset_height - 1),
        radius=17,
        fill=255,
    )
    portrait.paste(inset, (inset_left, inset_top), mask)

    # A compact hook label fills the upper safe area without crowding the story.
    header_box = (54, 150, WIDTH - 54, 238)
    draw.rounded_rectangle(
        header_box,
        radius=24,
        fill=(18, 18, 20, 226),
        outline=(245, 229, 197, 225),
        width=2,
    )
    draw.text(
        (WIDTH // 2, 194),
        "গল্পের মজার মুহূর্ত",
        font=_font(34, True),
        fill=(255, 255, 255, 255),
        anchor="mm",
        language="bn",
    )

    active = active_line_at(time_seconds, lines)
    if active:
        draw.rounded_rectangle(
            (24, 760, WIDTH - 24, HEIGHT - 20),
            radius=28,
            fill=(18, 18, 20, 238),
            outline=(245, 229, 197, 235),
            width=3,
        )
        text = str(active.get("text", "")).strip()
        selected_font = _font(30, True)
        selected_lines: list[str] = []
        max_width = WIDTH - 92
        for size in range(30, 21, -1):
            candidate_font = _font(size, True)
            candidate_lines = wrap_bengali_text(text, candidate_font, max_width)
            bbox = draw.multiline_textbbox(
                (0, 0),
                "\n".join(candidate_lines),
                font=candidate_font,
                spacing=5,
                align="center",
                language="bn",
            )
            if len(candidate_lines) <= 4 and bbox[3] - bbox[1] <= 345:
                selected_font, selected_lines = candidate_font, candidate_lines
                break
        if not selected_lines:
            selected_font = _font(22, True)
            selected_lines = wrap_bengali_text(text, selected_font, max_width)
        draw.multiline_text(
            (WIDTH // 2, 1010),
            "\n".join(selected_lines),
            font=selected_font,
            fill=(255, 255, 255, 255),
            anchor="mm",
            align="center",
            spacing=5,
            language="bn",
        )

    return portrait.convert("RGB")

def render_vertical_video(
    lines: list[dict],
    start: float,
    audio_path: Path,
    output: Path,
    fps: int = FPS,
) -> int:
    frame_count = int(round(SHORT_SECONDS * fps))
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "png", "-framerate", str(fps), "-i", "pipe:0",
        "-ss", f"{start:.3f}", "-i", str(audio_path),
        "-t", str(SHORT_SECONDS),
        "-map", "0:v:0", "-map", "1:a:0",
        "-frames:v", str(frame_count),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-pix_fmt", "yuv420p", "-r", str(fps),
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", str(output),
    ]
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    assert process.stdin is not None
    try:
        for frame_index in range(frame_count):
            current_time = start + frame_index / fps
            frame = render_vertical_frame(current_time, lines)
            buffer = io.BytesIO()
            frame.save(buffer, format="PNG", optimize=False)
            process.stdin.write(buffer.getvalue())
            if frame_index % (fps * 10) == 0:
                print(f"SHORT_FRAME {frame_index + 1}/{frame_count} t={frame_index / fps:.1f}s")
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
    if code != 0 or not output.exists() or output.stat().st_size < 100_000:
        raise RuntimeError(f"Vertical FFmpeg render failed (exit={code}): {stderr[-1200:]}")
    return frame_count


def validate_short(output: Path) -> dict:
    check = subprocess.run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,size",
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
    if (video.get("width"), video.get("height")) != (WIDTH, HEIGHT):
        raise RuntimeError(f"Unexpected Short dimensions: {video.get('width')}x{video.get('height')}")
    if video.get("codec_name") != "h264" or video.get("avg_frame_rate") != f"{FPS}/1":
        raise RuntimeError(f"Short must be H.264 at {FPS} fps.")
    if audio.get("codec_name") != "aac":
        raise RuntimeError("The Short audio must be AAC.")
    if not 29.8 <= actual <= 30.2:
        raise RuntimeError(f"Short duration must be 30 seconds; got {actual:.3f}s")
    print(f"SHORT_VALID duration={actual:.3f}s size={WIDTH}x{HEIGHT} fps={FPS}")
    return info


def create_short(timing_json: Path, audio_path: Path, output: Path) -> Path:
    timing = json.loads(timing_json.read_text(encoding="utf-8"))
    duration = float(timing.get("duration_seconds", 0))
    start = float(timing.get("short_start_seconds", 0))
    lines = timing.get("lines")
    if not isinstance(lines, list) or not lines:
        raise ValueError("Dialogue timing file has no lines.")
    if duration < SHORT_SECONDS or start < 0 or start + SHORT_SECONDS > duration + 0.01:
        raise ValueError("The selected highlight must fit inside the ten-minute master.")
    if not audio_path.is_file() or audio_path.stat().st_size < 20_000:
        raise FileNotFoundError(f"Episode audio mix is missing or too small: {audio_path}")

    output.parent.mkdir(parents=True, exist_ok=True)
    captions = output.parent / "short-captions.srt"
    captions.write_text(build_short_srt(timing, start), encoding="utf-8")
    render_vertical_video(lines, start, audio_path, output, FPS)
    validate_short(output)
    return captions


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Re-render a 30-second vertical Short from the episode's animated story highlight."
    )
    parser.add_argument("--timing", type=Path, required=True)
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for command in ("ffmpeg", "ffprobe"):
        if not shutil.which(command):
            raise SystemExit(f"{command} is required.")
    create_short(args.timing, args.audio, args.output)


if __name__ == "__main__":
    main()
