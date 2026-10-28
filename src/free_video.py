from __future__ import annotations

import json
import math
import subprocess
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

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


def scene_frame(scene_index: int, frame: int, caption: str, scene_number: int, total: int, source_image: Path | None = None) -> Image.Image:
    image = Image.new("RGB", (W, H), (2, 6, 20))
    if source_image and source_image.exists():
        source = Image.open(source_image).convert("RGB")
        scale = max(W / source.width, H / source.height)
        source = source.resize((int(source.width * scale), int(source.height * scale)), Image.Resampling.LANCZOS)
        left = max(0, (source.width - W) // 2)
        top = max(0, (source.height - H) // 2)
        image = source.crop((left, top, left + W, top + H)).filter(ImageFilter.GaussianBlur(0.7))
    px = image.load()
    phase = (scene_index * 0.21) + frame / 30
    if not source_image or not source_image.exists():
        for y in range(H):
            for x in range(W):
                wave = math.sin((x / W * 4 + phase) * math.pi) * 0.5 + 0.5
                glow = int(35 * wave + 20 * (1 - y / H))
                px[x, y] = (3 + glow // 6, 7 + glow // 4, 24 + glow)
    draw = ImageDraw.Draw(image, "RGBA")
    # Abstract cinematic geometry: eclipse, horizon, and drifting particles.
    cx = int(W * (0.48 + 0.03 * math.sin(phase)))
    cy = int(H * (0.32 + 0.02 * math.cos(phase)))
    r = 210 + int(8 * math.sin(phase * 2))
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(4, 9, 26, 235), outline=(100, 204, 255, 160), width=5)
    draw.arc((cx - r - 20, cy - r - 20, cx + r + 20, cy + r + 20), 205, 350, fill=(193, 112, 255, 220), width=8)
    for i in range(20):
        x = (i * 97 + frame * (i % 3 + 1) * 2) % W
        y = (i * 131 + scene_index * 77) % (H - 300)
        draw.ellipse((x, y, x + 3, y + 3), fill=(180, 225, 255, 130))
    draw.rectangle((0, 0, W, H), fill=(0, 0, 0, 48))
    draw.rectangle((0, 0, 14, H), fill=(105, 214, 255, 255))
    draw.text((48, 52), "FUTURE FILES", font=font(28), fill=(150, 224, 255, 255))
    draw.text((W - 98, 58), f"{scene_number:02d}/{total:02d}", font=font(22), fill=(185, 160, 255, 230))
    lines = wrap(draw, caption.upper(), font(48), W - 110)
    y = 790
    for line in lines[:4]:
        box = draw.textbbox((0, 0), line, font=font(48))
        draw.text(((W - box[2]) / 2, y), line, font=font(48), fill=(248, 251, 255, 255), stroke_width=2, stroke_fill=(10, 22, 52, 255))
        y += 62
    draw.rounded_rectangle((48, H - 145, W - 48, H - 55), radius=18, fill=(8, 17, 43, 225), outline=(104, 211, 255, 120), width=2)
    draw.text((72, H - 120), "ONE IMPOSSIBLE QUESTION. ONE CINEMATIC ANSWER.", font=font(19), fill=(173, 206, 232, 245))
    return image


def render_episode(episode_path: Path) -> Path:
    data = json.loads(episode_path.read_text())
    run_id = episode_path.stem
    frame_dir = ARTIFACTS / f"frames-{run_id}"
    if frame_dir.exists():
        shutil.rmtree(frame_dir)
    frame_dir.mkdir(parents=True, exist_ok=True)
    audio_manifest_path = ARTIFACTS / "audio_manifest.json"
    audio_manifest = json.loads(audio_manifest_path.read_text()) if audio_manifest_path.exists() else {}
    scene_seconds = audio_manifest.get("short_scene_seconds", [scene["seconds"] for scene in data["scenes"]])
    frame_index = 0
    source_images = sorted((ARTIFACTS / "source_media").glob("*.jpg"))
    for scene_index, scene in enumerate(data["scenes"]):
        source_image = source_images[scene_index % len(source_images)] if source_images else None
        for _ in range(round(float(scene_seconds[scene_index]) * 2)):
            image = scene_frame(scene_index, frame_index, scene["caption"], scene_index + 1, len(data["scenes"]), source_image)
            image.save(frame_dir / f"frame-{frame_index:04d}.png")
            frame_index += 1
    output = ARTIFACTS / f"future-files-{run_id}.mp4"
    audio = ARTIFACTS / "future-files-short-mix.mp3"
    command = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", "2", "-i", str(frame_dir / "frame-%04d.png")]
    if audio.exists():
        command += ["-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "160k", "-shortest"]
    command += ["-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-movflags", "+faststart", str(output)]
    subprocess.run(command, check=True)
    return output


if __name__ == "__main__":
    manifests = sorted(ARTIFACTS.glob("*.json"))
    if not manifests:
        raise SystemExit("No episode manifest found")
    print(render_episode(manifests[-1]))
