from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
W, H = 1280, 720


def fnt(size: int, bold: bool = True):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in paths:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def base(width: int, height: int) -> Image.Image:
    image = Image.new("RGB", (width, height), (3, 7, 20))
    px = image.load()
    for y in range(height):
        for x in range(width):
            r = math.hypot(x - width * 0.72, y - height * 0.25) / max(width, height)
            glow = max(0, int(30 * (1 - r)))
            px[x, y] = (3 + glow // 4, 8 + glow // 3, 22 + glow)
    return image


def mark(draw, cx: int, cy: int, radius: int) -> None:
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=(8, 12, 30), outline=(103, 201, 255), width=max(2, radius // 28))
    draw.arc((cx - radius, cy - radius, cx + radius, cy + radius), 210, 35, fill=(216, 114, 255), width=max(3, radius // 18))
    draw.arc((cx - radius + radius // 5, cy - radius + radius // 5, cx + radius - radius // 5, cy + radius - radius // 5), 25, 205, fill=(105, 220, 255), width=max(2, radius // 24))
    draw.ellipse((cx - radius // 8, cy - radius // 8, cx + radius // 8, cy + radius // 8), fill=(235, 250, 255))


def make_thumbnail(topic: str, out: Path) -> None:
    image = base(W, H).filter(ImageFilter.GaussianBlur(0.3))
    draw = ImageDraw.Draw(image, "RGBA")
    mark(draw, 1060, 135, 74)
    draw.rectangle((0, 0, W, H), fill=(0, 0, 0, 42))
    draw.rectangle((0, 0, 24, H), fill=(166, 86, 92, 255))
    draw.text((72, 68), "FUTURE FILES", font=fnt(30), fill=(142, 224, 255, 255))
    draw.text((72, 115), "AFTER DARK • FICTIONAL HORROR", font=fnt(22), fill=(173, 144, 255, 230))
    words = topic.upper().split()
    lines, current = [], ""
    title_font = fnt(58)
    for word in words:
        candidate = (current + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=title_font)[2] < 930:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    y = 240
    for line in lines[:4]:
        draw.text((72, y), line, font=title_font, fill=(247, 250, 255, 255), stroke_width=2, stroke_fill=(22, 35, 70, 255))
        y += 76
    draw.rounded_rectangle((72, 590, 430, 652), radius=16, fill=(116, 71, 180, 210))
    draw.text((98, 605), "3 STORIES • ONE NIGHT", font=fnt(20), fill=(255, 255, 255, 255))
    image.save(out, quality=95)


def make_avatar(out: Path) -> None:
    image = base(800, 800)
    draw = ImageDraw.Draw(image, "RGBA")
    mark(draw, 400, 350, 230)
    draw.text((400, 620), "FF", anchor="mm", font=fnt(74), fill=(245, 250, 255, 255))
    image.save(out, quality=95)


def make_banner(out: Path) -> None:
    image = base(2560, 1440)
    draw = ImageDraw.Draw(image, "RGBA")
    mark(draw, 1970, 420, 220)
    draw.text((260, 460), "FUTURE FILES", font=fnt(112), fill=(244, 249, 255, 255))
    draw.text((270, 610), "ORIGINAL STORIES FOR THE HOURS AFTER MIDNIGHT.", font=fnt(38), fill=(135, 220, 255, 245))
    draw.text((270, 710), "FICTIONAL SUSPENSE • FIRST-PERSON STORIES • AFTER DARK", font=fnt(26), fill=(183, 147, 255, 220))
    image.save(out, quality=95)


def main() -> None:
    episode_path = ARTIFACTS / "episode.json"
    manifests = sorted(ARTIFACTS.glob("*.json"))
    if episode_path.exists():
        episode = json.loads(episode_path.read_text(encoding="utf-8"))
        topic = episode.get("title") or "What if Earth lost the Moon for 24 hours?"
    elif manifests:
        latest = json.loads(manifests[-1].read_text(encoding="utf-8"))
        topic = latest.get("title") or latest.get("topic") or "What if Earth lost the Moon for 24 hours?"
    else:
        topic = "What if Earth lost the Moon for 24 hours?"
    ARTIFACTS.mkdir(exist_ok=True)
    make_thumbnail(topic, ARTIFACTS / "future-files-thumbnail.jpg")
    make_avatar(ARTIFACTS / "future-files-avatar.jpg")
    make_banner(ARTIFACTS / "future-files-banner.jpg")
    print("Created dark-aesthetic channel assets")


if __name__ == "__main__":
    main()
