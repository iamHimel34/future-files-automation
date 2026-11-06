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
W, H = 1280, 720


def font(size: int, bold: bool = True):
    path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(path, size) if Path(path).exists() else ImageFont.load_default()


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


def frame(
    scene_index: int,
    frame_number: int,
    caption: str,
    scene_number: int,
    total: int,
    source_image: Path | None = None,
    subtitle: str = "",
) -> Image.Image:
    phase = scene_index * 0.21 + frame_number / 60.0
    if source_image and source_image.exists():
        with Image.open(source_image) as raw:
            source = raw.convert("RGB")
        scale = max(W / source.width, H / source.height)
        zoom = 1.02 + 0.045 * (0.5 + 0.5 * math.sin(phase * 0.65))
        source = source.resize((int(source.width * scale * zoom), int(source.height * scale * zoom)), Image.Resampling.LANCZOS)
        max_left = max(0, source.width - W)
        max_top = max(0, source.height - H)
        left = int(max_left * (0.5 + 0.32 * math.sin(phase * 0.50)))
        top = int(max_top * (0.5 + 0.32 * math.cos(phase * 0.42)))
        image = source.crop((left, top, left + W, top + H)).filter(ImageFilter.GaussianBlur(0.3))
    else:
        image = Image.new("RGB", (W, H), (3, 7, 24))
        draw_bg = ImageDraw.Draw(image)
        for y in range(H):
            glow = int(34 * (1 - y / H) + 9 * (0.5 + 0.5 * math.sin(phase)))
            draw_bg.line((0, y, W, y), fill=(3 + glow // 6, 7 + glow // 4, 24 + glow))
    draw = ImageDraw.Draw(image, "RGBA")
    # Preserve the scene's focal point; the animated ring is a small corner HUD.
    cx, cy, r = W - 72, 100 + int(3 * math.sin(phase * 2)), 32 + int(2 * math.sin(phase * 2))
    draw.ellipse((cx-r, cy-r, cx+r, cy+r), outline=(100, 204, 255, 190), width=3)
    draw.arc((cx-r-8, cy-r-8, cx+r+8, cy+r+8), 205, 350, fill=(193, 112, 255, 220), width=4)
    for i in range(26):
        x = (i * 127 + frame_number * (i % 3 + 1)) % W
        y = (i * 71 + scene_index * 53) % (H - 120)
        draw.ellipse((x, y, x + 3, y + 3), fill=(180, 225, 255, 120))
    draw.rectangle((0, 0, W, 10), fill=(105, 214, 255, 255))
    draw.text((44, 30), "FUTURE FILES  |  AFTER DARK", font=font(24), fill=(170, 225, 255, 255))
    draw.text((W - 100, 34), f"{scene_number:02d}/{total:02d}", font=font(20), fill=(205, 180, 255, 240))
    caption_font = font(40)
    lines = wrap(draw, caption.upper(), caption_font, W - 180)
    y = 355
    for line in lines[:3]:
        box = draw.textbbox((0, 0), line, font=caption_font)
        draw.text(((W - box[2]) / 2, y), line, font=caption_font, fill=(248, 251, 255, 255), stroke_width=2, stroke_fill=(10, 22, 52, 255))
        y += 49

    subtitle_lines = wrap(draw, subtitle, font(25), W - 170)[:2]
    if subtitle_lines:
        panel_top, panel_bottom = 545, 625
        draw.rounded_rectangle((58, panel_top, W - 58, panel_bottom), radius=14, fill=(3, 9, 22, 222), outline=(104, 211, 255, 160), width=2)
        line_height = 30
        y = panel_top + (panel_bottom - panel_top - line_height * len(subtitle_lines)) // 2
        for line in subtitle_lines:
            box = draw.textbbox((0, 0), line, font=font(25))
            draw.text(((W - box[2]) / 2, y), line, font=font(25), fill=(255, 255, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0, 210))
            y += line_height

    draw.rounded_rectangle((42, H - 82, W - 42, H - 30), radius=12, fill=(8, 17, 43, 225), outline=(104, 211, 255, 120), width=2)
    draw.text((64, H - 68), "ORIGINAL FICTIONAL SUSPENSE  •  FUTURE FILES", font=font(18), fill=(173, 206, 232, 245))
    return image


def render(episode_path: Path) -> Path:
    data = json.loads(episode_path.read_text(encoding="utf-8"))
    frame_dir = ARTIFACTS / "frames-long"
    if frame_dir.exists():
        shutil.rmtree(frame_dir)
    frame_dir.mkdir(parents=True, exist_ok=True)
    audio_manifest_path = ARTIFACTS / "audio_manifest.json"
    audio_manifest = json.loads(audio_manifest_path.read_text(encoding="utf-8")) if audio_manifest_path.exists() else {}
    scene_seconds = audio_manifest.get("long_scene_seconds", [])
    if not isinstance(scene_seconds, list) or len(scene_seconds) != len(data["scenes"]):
        scene_seconds = [12] * len(data["scenes"])
    speech_durations = audio_manifest.get("long_narration_clip_durations_seconds", [])
    i = 0
    for scene_index, scene in enumerate(data["scenes"]):
        source_image = ARTIFACTS / "source_media" / f"commons-{scene_index + 1:02d}.jpg"
        frame_count = max(1, round(float(scene_seconds[scene_index]) * 2))
        speech_duration = (
            float(speech_durations[scene_index])
            if isinstance(speech_durations, list) and scene_index < len(speech_durations)
            else float(scene_seconds[scene_index])
        )
        narration = str(scene.get("narration", ""))
        for local_frame in range(frame_count):
            subtitle = phrase_at_time(narration, local_frame / 2.0, speech_duration)
            frame(
                scene_index, i, scene["caption"], scene_index + 1,
                len(data["scenes"]), source_image, subtitle,
            ).save(frame_dir / f"frame-{i:04d}.jpg", quality=92, optimize=True)
            i += 1
    output = ARTIFACTS / "future-files-long.mp4"
    audio = ARTIFACTS / "future-files-long-mix.mp3"
    command = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", "2", "-i", str(frame_dir / "frame-%04d.jpg")]
    if audio.exists():
        command += ["-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "160k", "-shortest"]
    command += ["-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-movflags", "+faststart", "-preset", "veryfast", str(output)]
    subprocess.run(command, cwd=ROOT, check=True)
    return output


if __name__ == "__main__":
    print(render(ARTIFACTS / "episode.json"))
