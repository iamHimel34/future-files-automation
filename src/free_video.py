from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
W, H = 720, 1280


def font(size: int):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap(draw, text: str, fnt, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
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


def render_manifest(manifest_path: Path) -> Path:
    manifest = json.loads(manifest_path.read_text())
    run_id = manifest["run_id"]
    topic = manifest["topic"]
    frame_dir = ARTIFACTS / f"frames-{run_id}"
    frame_dir.mkdir(parents=True, exist_ok=True)
    title_font = font(48)
    small_font = font(26)

    for i in range(10):
        image = Image.new("RGB", (W, H), (5, 12, 32))
        pixels = image.load()
        phase = i / 9
        for y in range(H):
            for x in range(W):
                glow = int(36 * math.sin((x / W + phase) * math.pi))
                pixels[x, y] = (5 + glow // 4, 12 + glow // 3, 32 + glow)
        draw = ImageDraw.Draw(image, "RGBA")
        draw.ellipse((80 + i * 12, 180 - i * 4, 620 + i * 12, 720 - i * 4), fill=(40, 100, 190, 35))
        draw.ellipse((230 - i * 8, 480 + i * 3, 700 - i * 8, 980 + i * 3), fill=(150, 70, 210, 30))
        draw.rounded_rectangle((48, 120, W - 48, H - 150), radius=26, outline=(120, 190, 255, 130), width=2)
        draw.text((72, 190), "FUTURE FILES", font=small_font, fill=(145, 220, 255, 255))
        lines = wrap(draw, topic, title_font, W - 150)
        y = 420
        for line in lines:
            box = draw.textbbox((0, 0), line, font=title_font)
            draw.text(((W - (box[2] - box[0])) / 2, y), line, font=title_font, fill=(245, 250, 255, 255))
            y += 66
        draw.text((72, H - 235), "One impossible question. One cinematic answer.", font=small_font, fill=(210, 220, 240, 230))
        draw.text((72, H - 190), "Original concept • Speculative science", font=small_font, fill=(145, 220, 255, 220))
        image.save(frame_dir / f"frame-{i:02d}.png")

    output = ARTIFACTS / f"future-files-{run_id}.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-framerate", "2", "-i",
        str(frame_dir / "frame-%02d.png"), "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-movflags", "+faststart", str(output)
    ], check=True)
    return output


if __name__ == "__main__":
    manifests = sorted(ARTIFACTS.glob("*.json"))
    if not manifests:
        raise SystemExit("No run manifest found")
    print(render_manifest(manifests[-1]))
