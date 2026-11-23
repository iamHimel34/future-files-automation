from __future__ import annotations

import random
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansBengaliUI-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansBengali-VF.ttf",
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size=size, layout_engine=ImageFont.Layout.RAQM)
        except OSError:
            continue
    raise RuntimeError("Noto Sans Bengali font not found. Install fonts-noto-core on Ubuntu.")


def _gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    width, height = size
    image = Image.new("RGB", size)
    pixels = image.load()
    for y in range(height):
        t = y / max(1, height - 1)
        row = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        for x in range(width):
            pixels[x, y] = row
    return image


def _wrap(text: str, max_chars: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in str(text).split():
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > max_chars:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _draw_person(draw: ImageDraw.ImageDraw, x: int, ground: int, scale: float, role: str, pose: str) -> None:
    if role == "karim":
        skin, shirt, trousers, hair = (177, 126, 91), (230, 221, 194), (78, 92, 91), (105, 105, 101)
    else:
        skin, shirt, trousers, hair = (195, 139, 103), (55, 111, 153), (38, 47, 65), (35, 32, 31)

    def point(dx: float, dy: float) -> tuple[int, int]:
        return int(x + dx * scale), int(ground + dy * scale)

    def box(coords: tuple[float, float, float, float]) -> tuple[int, int, int, int]:
        x1, y1 = point(coords[0], coords[1])
        x2, y2 = point(coords[2], coords[3])
        return x1, y1, x2, y2

    draw.rounded_rectangle(box((-38, -170, -8, -8)), radius=max(3, int(12 * scale)), fill=trousers)
    draw.rounded_rectangle(box((8, -170, 38, -8)), radius=max(3, int(12 * scale)), fill=trousers)
    draw.ellipse(box((-50, -24, -3, 1)), fill=(32, 34, 38))
    draw.ellipse(box((1, -24, 52, 1)), fill=(32, 34, 38))
    draw.rounded_rectangle(
        box((-75, -400, 75, -155)), radius=max(8, int(36 * scale)),
        fill=shirt, outline=(27, 37, 48), width=max(2, int(4 * scale)),
    )
    if role != "karim":
        draw.line([point(-42, -372), point(0, -204), point(43, -372)], fill=(190, 154, 111), width=max(2, int(5 * scale)))
    if pose in {"offer", "talk", "help"}:
        draw.line([point(-55, -350), point(-128, -260), point(-145, -310)], fill=skin, width=max(12, int(34 * scale)), joint="curve")
        hx, hy = point(-145, -310)
        draw.ellipse((hx - int(17 * scale), hy - int(17 * scale), hx + int(17 * scale), hy + int(17 * scale)), fill=skin)
    else:
        draw.line([point(-55, -350), point(-90, -180), point(-100, -155)], fill=skin, width=max(12, int(34 * scale)), joint="curve")
    draw.line([point(55, -350), point(95, -175), point(100, -155)], fill=skin, width=max(12, int(34 * scale)), joint="curve")
    draw.ellipse(box((-76, -545, 76, -380)), fill=skin, outline=(48, 37, 33), width=max(2, int(4 * scale)))
    draw.pieslice(box((-79, -560, 79, -395)), 180, 355, fill=hair)
    if role == "karim":
        draw.arc(box((-49, -450, 49, -382)), 0, 180, fill=(120, 118, 111), width=max(3, int(8 * scale)))
    draw.ellipse(box((-38, -472, -21, -454)), fill=(30, 32, 34))
    draw.ellipse(box((21, -472, 38, -454)), fill=(30, 32, 34))
    draw.arc(box((-25, -445, 25, -410)), 10, 170, fill=(95, 44, 42), width=max(2, int(4 * scale)))
    if role == "karim":
        draw.line([point(-20, -418), point(20, -418), point(12, -385)], fill=(185, 183, 174), width=max(2, int(6 * scale)))


def render_scene(scene: dict[str, Any], index: int, title: str, mode: str, output_path: Path, size: tuple[int, int]) -> None:
    width, height = size
    portrait = height > width
    setting = str(scene.get("setting", "market_morning"))
    rain = "rain" in setting
    night = setting in {"rain_market", "shop_close", "street_rain", "home_night"}
    top = (22, 37, 57) if night else (143, 190, 191)
    bottom = (66, 77, 92) if night else (245, 209, 155)
    image = _gradient(size, top, bottom).convert("RGBA")
    draw = ImageDraw.Draw(image, "RGBA")
    unit = width / 540 if portrait else width / 960
    base_h = 960 if portrait else 540
    floor_y = int(base_h * (0.76 if portrait else 0.80) * unit)
    building_color = (27, 38, 50, 220) if night else (73, 105, 111, 230)

    for j in range(6):
        x = int((j * 105 - 20) * unit)
        bw = int(88 * unit)
        bh = int((160 + (j % 3) * 38) * unit)
        draw.rectangle((x, floor_y - bh, x + bw, floor_y), fill=building_color)
        for wy in range(floor_y - bh + int(22 * unit), floor_y - int(26 * unit), int(38 * unit)):
            for wx in range(x + int(15 * unit), x + bw - int(8 * unit), int(28 * unit)):
                color = (247, 184, 100, 160) if night else (240, 221, 172, 175)
                draw.rectangle((wx, wy, wx + int(9 * unit), wy + int(15 * unit)), fill=color)

    if setting in {"shop_close", "shop_morning", "rain_market", "market_morning"}:
        shop_x, shop_y = int(width * 0.08), int(height * (0.27 if portrait else 0.22))
        shop_w, shop_h = int(width * 0.84), int(height * (0.28 if portrait else 0.38))
        draw.rounded_rectangle((shop_x, shop_y, shop_x + shop_w, shop_y + shop_h), radius=int(18 * unit), fill=(74, 54, 48, 235), outline=(25, 28, 35, 255), width=max(3, int(5 * unit)))
        draw.rectangle((shop_x + int(12 * unit), shop_y + int(20 * unit), shop_x + shop_w - int(12 * unit), shop_y + int(40 * unit)), fill=(230, 163, 83, 255))
        shelf_y = shop_y + int(shop_h * 0.54)
        draw.rectangle((shop_x + int(25 * unit), shelf_y, shop_x + shop_w - int(25 * unit), shelf_y + int(8 * unit)), fill=(170, 119, 73, 255))
        for k in range(5):
            bx = shop_x + int((55 + k * 75) * unit)
            draw.rounded_rectangle((bx, shelf_y - int(55 * unit), bx + int(34 * unit), shelf_y - int(5 * unit)), radius=int(8 * unit), fill=(214, 183, 116, 255))
        if setting == "shop_close":
            draw.rectangle((shop_x, shop_y + shop_h - int(25 * unit), shop_x + shop_w, shop_y + shop_h), fill=(38, 34, 37, 255))

    draw.rectangle((0, floor_y, width, height), fill=(33, 43, 58, 230) if rain else (102, 105, 91, 235))
    for j in range(6):
        px = int((j * 93 + 25) * unit)
        py = floor_y + int((24 + (j % 3) * 26) * unit)
        draw.ellipse((px, py, px + int(70 * unit), py + int(16 * unit)), fill=(127, 166, 177, 75) if rain else (225, 191, 139, 65))

    if rain:
        rng = random.Random(index * 911)
        for _ in range(210 if portrait else 140):
            x, y = rng.randrange(0, width), rng.randrange(0, height)
            ln = rng.randrange(max(8, int(14 * unit)), max(12, int(32 * unit)))
            draw.line((x, y, x - int(5 * unit), y + ln), fill=(195, 220, 228, 105), width=max(1, int(unit)))

    lamp_x = int(width * (0.76 if portrait else 0.70))
    lamp_y = int(height * (0.24 if portrait else 0.18))
    draw.ellipse((lamp_x - int(34 * unit), lamp_y - int(34 * unit), lamp_x + int(34 * unit), lamp_y + int(34 * unit)), fill=(255, 198, 119, 45))
    draw.ellipse((lamp_x - int(8 * unit), lamp_y - int(8 * unit), lamp_x + int(8 * unit), lamp_y + int(8 * unit)), fill=(255, 221, 161, 235))

    if portrait:
        rafi_x, karim_x, ground = int(width * 0.36), int(width * 0.72), int(height * 0.78)
        person_scale = width / 540 * 0.72
    else:
        rafi_x, karim_x, ground = int(width * 0.44), int(width * 0.75), int(height * 0.79)
        person_scale = width / 960 * 0.55
    focus = str(scene.get("focus", "rafi"))
    if focus in {"rafi", "both"}:
        _draw_person(draw, rafi_x, ground, person_scale, "rafi", "offer" if index in (4, 5) else "stand")
    if focus in {"karim", "both"}:
        _draw_person(draw, karim_x, ground, person_scale, "karim", "talk" if index in (2, 4) else "stand")

    if rain or index in (3, 4, 5, 6):
        ux, uy = int(width * (0.18 if portrait else 0.23)), int(height * 0.55)
        radius = int(70 * unit)
        draw.pieslice((ux - radius, uy - radius, ux + radius, uy + radius), 180, 360, fill=(192, 107, 66, 245), outline=(54, 46, 43, 255), width=max(2, int(3 * unit)))
        draw.line((ux, uy, ux, uy + int(115 * unit)), fill=(43, 41, 43, 255), width=max(4, int(7 * unit)))

    brand_font = _font(max(22, int(27 * unit)))
    title_font = _font(max(30, int(46 * unit)))
    draw.rounded_rectangle((int(24 * unit), int(22 * unit), int(210 * unit), int(68 * unit)), radius=int(15 * unit), fill=(11, 19, 30, 165))
    draw.text((int(40 * unit), int(26 * unit)), "গল্পের আলো", font=brand_font, fill=(255, 236, 207, 255))
    if index == 1:
        y = int(height * (0.12 if portrait else 0.08))
        for line in _wrap(title, 23 if portrait else 42)[:2]:
            draw.text((int(width * 0.07), y), line, font=title_font, fill=(255, 248, 235, 255), stroke_width=max(1, int(2 * unit)), stroke_fill=(20, 23, 31, 190))
            y += int(58 * unit)

    caption_font = _font(max(28, int((37 if portrait else 34) * unit)))
    bar_top = int(height * (0.84 if portrait else 0.86))
    draw.rounded_rectangle((int(width * 0.06), bar_top, int(width * 0.94), height - int(35 * unit)), radius=int(22 * unit), fill=(8, 14, 24, 190), outline=(244, 190, 117, 160), width=max(2, int(2 * unit)))
    line_y = bar_top + int(16 * unit)
    for line in _wrap(str(scene.get("caption", "")), 20 if portrait else 34)[:2]:
        bbox = draw.textbbox((0, 0), line, font=caption_font)
        text_w = bbox[2] - bbox[0]
        draw.text(((width - text_w) // 2, line_y), line, font=caption_font, fill=(255, 238, 212, 255))
        line_y += int(48 * unit)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(output_path, quality=95)


def render_thumbnail(story: dict[str, Any], first_scene: dict[str, Any], output_path: Path, size: tuple[int, int]) -> None:
    image = _gradient(size, (20, 33, 52), (113, 81, 66)).convert("RGBA")
    draw = ImageDraw.Draw(image, "RGBA")
    width, height = size
    draw.ellipse((int(width * 0.68), int(height * 0.12), int(width * 0.9), int(height * 0.48)), fill=(255, 187, 107, 65))
    draw.rectangle((0, int(height * 0.65), width, height), fill=(17, 28, 39, 230))
    for j in range(5):
        x = int(width * (0.04 + j * 0.2))
        draw.rectangle((x, int(height * (0.37 + (j % 2) * 0.07)), x + int(width * 0.14), int(height * 0.69)), fill=(35, 48, 60, 245))
    title_font, small_font = _font(65), _font(34)
    title = str(story.get("short_title") or story.get("title", "একটি নৈতিক গল্প"))
    y = int(height * 0.17)
    for line in _wrap(title, 20)[:2]:
        draw.text((int(width * 0.07), y), line, font=title_font, fill=(255, 246, 230, 255), stroke_width=3, stroke_fill=(14, 21, 32, 230))
        y += 78
    draw.text((int(width * 0.07), int(height * 0.83)), "গল্পের আলো  •  কল্পিত নৈতিক গল্প", font=small_font, fill=(255, 219, 177, 255))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(output_path, quality=93)
