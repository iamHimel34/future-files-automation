from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from subtitles import phrase_at_time

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
W, H = 720, 1280


def font(size: int, bold: bool = True):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in paths:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap(draw, text, fnt, max_width):
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=fnt)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def scene_frame(
    scene_index: int,
    frame: int,
    caption: str,
    scene_number: int,
    total: int,
    source_image: Path | None = None,
    subtitle: str = "",
) -> Image.Image:
    phase = scene_index * 0.21 + frame / 30.0
    if source_image and source_image.exists():
        with Image.open(source_image) as raw:
            source = raw.convert("RGB")
        scale = max(W / source.width, H / source.height)
        zoom = 1.02 + 0.045 * (0.5 + 0.5 * math.sin(phase * 0.7))
        source = source.resize((int(source.width * scale * zoom), int(source.height * scale * zoom)), Image.Resampling.LANCZOS)
        max_left = max(0, source.width - W)
        max_top = max(0, source.height - H)
        left = int(max_left * (0.5 + 0.32 * math.sin(phase * 0.55)))
        top = int(max_top * (0.5 + 0.32 * math.cos(phase * 0.47)))
        image = source.crop((left, top, left + W, top + H)).filter(ImageFilter.GaussianBlur(0.35))
    else:
        image = Image.new("RGB", (W, H), (3, 7, 24))
        draw_bg = ImageDraw.Draw(image)
        for y in range(H):
            glow = int(34 * (1 - y / H) + 9 * (0.5 + 0.5 * math.sin(phase)))
            draw_bg.line((0, y, W, y), fill=(3 + glow // 6, 7 + glow // 4, 24 + glow))
    draw = ImageDraw.Draw(image, "RGBA")
    # Keep the episode image visible; use a small HUD ring instead of a large opaque overlay.
    cx = W - 86
    cy = 164 + int(4 * math.sin(phase * 2))
    r = 38 + int(2 * math.sin(phase * 2))
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(100, 204, 255, 180), width=3)
    draw.arc((cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8), 205, 350, fill=(193, 112, 255, 220), width=4)
    for i in range(20):
        x = (i * 97 + frame * (i % 3 + 1) * 2) % W
        y = (i * 131 + scene_index * 77) % (H - 300)
        draw.ellipse((x, y, x + 3, y + 3), fill=(180, 225, 255, 130))
    draw.rectangle((0, 0, W, H), fill=(0, 0, 0, 32))
    draw.rectangle((0, 0, 14, H), fill=(105, 214, 255, 255))
    draw.text((48, 52), "FUTURE FILES  |  AFTER DARK", font=font(25), fill=(150, 224, 255, 255))
    draw.text((W - 98, 58), f"{scene_number:02d}/{total:02d}", font=font(22), fill=(185, 160, 255, 230))
    caption_font = font(43)
    lines = wrap(draw, caption.upper(), caption_font, W - 110)
    y = 675
    for line in lines[:4]:
        box = draw.textbbox((0, 0), line, font=caption_font)
        draw.text(((W - box[2]) / 2, y), line, font=caption_font, fill=(248, 251, 255, 255), stroke_width=2, stroke_fill=(10, 22, 52, 255))
        y += 56

    subtitle_lines = wrap(draw, subtitle, font(25), W - 112)[:2]
    if subtitle_lines:
        panel_top, panel_bottom = 955, 1088
        draw.rounded_rectangle((42, panel_top, W - 42, panel_bottom), radius=18, fill=(3, 9, 22, 222), outline=(104, 211, 255, 170), width=2)
        line_height = 32
        y = panel_top + (panel_bottom - panel_top - line_height * len(subtitle_lines)) // 2
        for line in subtitle_lines:
            box = draw.textbbox((0, 0), line, font=font(25))
            draw.text(((W - box[2]) / 2, y), line, font=font(25), fill=(255, 255, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0, 210))
            y += line_height

    draw.rounded_rectangle((48, H - 145, W - 48, H - 55), radius=18, fill=(8, 17, 43, 225), outline=(104, 211, 255, 120), width=2)
    draw.text((72, H - 120), "THREE FICTIONAL STORIES. ONE UNEASY NIGHT.", font=font(19), fill=(173, 206, 232, 245))
    return image


def render_episode(episode_path: Path) -> Path:
    data = json.loads(episode_path.read_text(encoding="utf-8"))
    run_id = episode_path.stem
    frame_dir = ARTIFACTS / f"frames-{run_id}"
    if frame_dir.exists():
        shutil.rmtree(frame_dir)
    frame_dir.mkdir(parents=True, exist_ok=True)
    audio_manifest_path = ARTIFACTS / "audio_manifest.json"
    audio_manifest = json.loads(audio_manifest_path.read_text(encoding="utf-8")) if audio_manifest_path.exists() else {}
    scene_seconds = audio_manifest.get("short_scene_seconds", [scene["seconds"] for scene in data["scenes"]])
    speech_durations = audio_manifest.get("short_narration_clip_durations_seconds", [])
    frame_index = 0
    for scene_index, scene in enumerate(data["scenes"]):
        source_image = ARTIFACTS / "source_media" / f"commons-{scene_index + 1:02d}.jpg"
        frame_count = max(1, round(float(scene_seconds[scene_index]) * 2))
        speech_duration = (
            float(speech_durations[scene_index])
            if isinstance(speech_durations, list) and scene_index < len(speech_durations)
            else float(scene_seconds[scene_index])
        )
        narration = str(scene.get("short_narration") or scene.get("narration", ""))
        for local_frame in range(frame_count):
            subtitle = phrase_at_time(narration, local_frame / 2.0, speech_duration)
            image = scene_frame(
                scene_index, frame_index, scene["caption"], scene_index + 1,
                len(data["scenes"]), source_image, subtitle,
            )
            image.save(frame_dir / f"frame-{frame_index:04d}.jpg", quality=92, optimize=True)
            frame_index += 1
    output = ARTIFACTS / f"future-files-{run_id}.mp4"
    audio = ARTIFACTS / "future-files-short-mix.mp3"
    command = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", "2", "-i", str(frame_dir / "frame-%04d.jpg")]
    if audio.exists():
        command += ["-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "160k", "-shortest"]
    command += ["-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-movflags", "+faststart", "-preset", "veryfast", str(output)]
    subprocess.run(command, cwd=ROOT, check=True)
    return output


if __name__ == "__main__":
    episode = ARTIFACTS / "episode.json"
    if not episode.exists():
        raise SystemExit("No episode manifest found")
    print(render_episode(episode))
