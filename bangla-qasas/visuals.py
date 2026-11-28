from __future__ import annotations

import math
import random
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansBengaliUI-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansBengali-VF.ttf",
]

PALETTES = {
    "bookshop": ((18, 31, 51), (91, 76, 66), (54, 50, 53)),
    "bus_stop": ((17, 31, 55), (76, 96, 112), (32, 47, 63)),
    "street_rain": ((23, 38, 61), (92, 105, 119), (31, 43, 56)),
    "hospital": ((36, 54, 72), (160, 183, 190), (47, 56, 63)),
    "library_night": ((20, 33, 53), (106, 78, 61), (49, 44, 44)),
    "library_day": ((78, 125, 143), (220, 189, 143), (95, 91, 73)),
    "home_morning": ((97, 143, 159), (237, 202, 151), (111, 91, 72)),
    "home_night": ((16, 29, 48), (73, 67, 70), (40, 38, 44)),
}


def _font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size=size, layout_engine=ImageFont.Layout.RAQM)
        except OSError:
            continue
    raise RuntimeError("Noto Sans Bengali font not found. Install fonts-noto-core.")


def _lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(round(a[i] * (1 - t) + b[i] * t) for i in range(3))


def _gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    width, height = size
    image = Image.new("RGB", size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        c = _lerp(top, bottom, y / max(1, height - 1))
        draw.line((0, y, width, y), fill=c)
    return image.convert("RGBA")


@lru_cache(maxsize=40)
def _make_background(setting: str, size: tuple[int, int], index: int) -> Image.Image:
    width, height = size
    portrait = height > width
    top, middle, floor = PALETTES.get(setting, PALETTES["street_rain"])
    image = _gradient(size, top, middle)
    draw = ImageDraw.Draw(image, "RGBA")
    horizon = int(height * (0.72 if portrait else 0.68))
    rng = random.Random(index * 131 + 71)

    # Deep background: silhouettes, warm windows and atmospheric light.
    for i in range(9):
        bw = int(width * rng.uniform(0.075, 0.15))
        x = int(i * width / 8 - bw / 2)
        bh = int(height * rng.uniform(0.17, 0.33))
        y = horizon - bh
        shade = (25, 37, 53, 220) if setting not in {"library_day", "home_morning"} else (89, 109, 111, 175)
        draw.rectangle((x, y, x + bw, horizon + 8), fill=shade)
        for wy in range(y + int(height * 0.035), horizon - int(height * 0.025), max(18, int(height * 0.045))):
            for wx in range(x + 8, x + bw - 6, max(18, int(width * 0.022))):
                light = (255, 197, 118, 145) if (i + wx + wy) % 3 else (154, 193, 204, 95)
                draw.rounded_rectangle((wx, wy, wx + max(5, int(width * 0.009)), wy + max(8, int(height * 0.018))),
                                       radius=3, fill=light)

    # Ground plane and perspective.
    ground_color = (26, 40, 55, 255) if setting in {"bus_stop", "street_rain", "home_night"} else (*floor, 255)
    draw.rectangle((0, horizon, width, height), fill=ground_color)
    vp = (int(width * 0.52), int(horizon * 0.84))
    for x in range(-width, width * 2, max(80, width // 7)):
        draw.line((vp[0], vp[1], x, height), fill=(177, 181, 170, 55), width=max(1, width // 900))
    draw.line((0, int(height * 0.89), width, int(height * 0.89)), fill=(238, 205, 151, 45), width=max(2, width // 240))

    if setting in {"bookshop", "library_night", "library_day"}:
        wall = (61, 48, 47, 255) if setting != "library_day" else (107, 79, 59, 255)
        draw.rounded_rectangle((int(width * .07), int(height * .16), int(width * .93), int(height * .72)),
                               radius=max(8, width // 80), fill=wall, outline=(25, 31, 42, 255), width=max(3, width // 240))
        shelf_y = int(height * .34)
        for row in range(2):
            y = shelf_y + row * int(height * .17)
            draw.rectangle((int(width * .12), y, int(width * .88), y + max(7, height // 90)), fill=(161, 113, 72, 255))
            for col in range(12):
                x = int(width * (.14 + col * .061))
                bh = int(height * (.085 + (col % 4) * .012))
                color = [(46, 93, 121, 255), (150, 80, 60, 255), (188, 144, 76, 255),
                         (69, 111, 89, 255), (91, 82, 130, 255)][(col + row) % 5]
                draw.rounded_rectangle((x, y - bh, x + int(width * .035), y), radius=3, fill=color)
                draw.line((x + 4, y - bh + 8, x + 4, y - 5), fill=(248, 222, 173, 100), width=2)
        if setting == "bookshop":
            draw.rounded_rectangle((int(width * .08), int(height * .65), int(width * .92), int(height * .79)),
                                   radius=max(8, width // 70), fill=(104, 66, 45, 255), outline=(33, 30, 31, 255), width=max(2, width // 300))
            draw.rectangle((int(width * .1), int(height * .67), int(width * .9), int(height * .70)), fill=(194, 137, 78, 255))
    elif setting == "bus_stop":
        shelter_y = int(height * .34)
        draw.polygon([(int(width * .12), shelter_y), (int(width * .88), shelter_y),
                      (int(width * .80), shelter_y - int(height * .11)), (int(width * .20), shelter_y - int(height * .11))],
                     fill=(40, 57, 72, 255), outline=(204, 171, 120, 255))
        draw.line((int(width * .18), shelter_y, int(width * .18), int(height * .75)), fill=(201, 174, 135, 255), width=max(4, width // 180))
        draw.line((int(width * .82), shelter_y, int(width * .82), int(height * .75)), fill=(201, 174, 135, 255), width=max(4, width // 180))
        by = int(height * .68)
        draw.rounded_rectangle((int(width * .27), by, int(width * .73), by + int(height * .04)), radius=8, fill=(118, 75, 50, 255))
        draw.line((int(width * .31), by + int(height * .04), int(width * .29), by + int(height * .11)), fill=(35, 37, 43, 255), width=max(4, width // 220))
        draw.line((int(width * .69), by + int(height * .04), int(width * .71), by + int(height * .11)), fill=(35, 37, 43, 255), width=max(4, width // 220))
    elif setting == "hospital":
        # District-hospital corridor: doors, curtain bays, beds and receding ceiling lights.
        wall_top = int(height * .08)
        wall_bottom = int(height * .69)
        draw.rectangle((0, 0, width, wall_bottom), fill=(177, 199, 200, 255))
        draw.polygon([(0, wall_bottom), (width, wall_bottom), (int(width*.67), int(height*.43)),
                      (int(width*.33), int(height*.43))], fill=(202, 211, 204, 255))
        draw.polygon([(0, 0), (width, 0), (int(width*.67), int(height*.43)),
                      (int(width*.33), int(height*.43))], fill=(225, 232, 225, 255))
        vanish = (int(width*.5), int(height*.43))
        for x in (0, int(width*.16), int(width*.84), width):
            draw.line((vanish[0], vanish[1], x, height), fill=(236, 228, 208, 90), width=max(2, width//500))
        for x in (int(width*.04), int(width*.23), int(width*.77), int(width*.96)):
            door_top = int(height*.22)
            door_bottom = int(height*.68)
            draw.rounded_rectangle((x-int(width*.07), door_top, x+int(width*.07), door_bottom),
                                   radius=max(4, width//100), fill=(89, 119, 126, 255),
                                   outline=(235, 228, 210, 230), width=max(2, width//300))
            draw.rectangle((x-int(width*.053), door_top+int(height*.04), x+int(width*.053), door_bottom-int(height*.03)),
                           fill=(113, 143, 147, 255))
            draw.ellipse((x+int(width*.038), int(height*.46), x+int(width*.045), int(height*.47)),
                         fill=(243, 194, 118, 255))
        for x in (int(width*.27), int(width*.73)):
            draw.line((x, int(height*.26), x, int(height*.67)), fill=(220, 230, 222, 220), width=max(3, width//160))
            draw.line((x+int(width*.08), int(height*.26), x+int(width*.08), int(height*.67)),
                      fill=(220, 230, 222, 190), width=max(3, width//160))
            bed_y = int(height*.62)
            draw.rounded_rectangle((x-int(width*.1), bed_y, x+int(width*.12), bed_y+int(height*.045)),
                                   radius=max(4, width//160), fill=(224, 226, 214, 255),
                                   outline=(54, 77, 86, 230), width=max(2, width//400))
            draw.line((x-int(width*.07), bed_y+int(height*.045), x-int(width*.08), bed_y+int(height*.1)),
                      fill=(51, 64, 68, 255), width=max(3, width//180))
            draw.line((x+int(width*.08), bed_y+int(height*.045), x+int(width*.09), bed_y+int(height*.1)),
                      fill=(51, 64, 68, 255), width=max(3, width//180))
        for x in (int(width*.38), int(width*.5), int(width*.62)):
            draw.rounded_rectangle((x-int(width*.025), wall_top, x+int(width*.025), wall_top+int(height*.035)),
                                   radius=max(3, width//400), fill=(255, 244, 215, 230))
    elif setting in {"home_morning", "home_night"}:
        draw.rectangle((int(width * .12), int(height * .16), int(width * .49), int(height * .54)), fill=(30, 45, 59, 255), outline=(212, 169, 113, 255), width=max(3, width // 260))
        draw.line((int(width * .305), int(height * .16), int(width * .305), int(height * .54)), fill=(212, 169, 113, 255), width=max(3, width // 280))
        draw.line((int(width * .12), int(height * .35), int(width * .49), int(height * .35)), fill=(212, 169, 113, 255), width=max(3, width // 280))
        draw.rounded_rectangle((int(width * .62), int(height * .55), int(width * .9), int(height * .61)),
                               radius=8, fill=(110, 71, 49, 255))
        draw.rectangle((int(width * .65), int(height * .61), int(width * .68), int(height * .78)), fill=(67, 49, 41, 255))
        draw.rectangle((int(width * .84), int(height * .61), int(width * .87), int(height * .78)), fill=(67, 49, 41, 255))

    # Soft practical light pools make the foreground feel less flat.
    light = Image.new("RGBA", size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(light)
    lx, ly = int(width * .76), int(height * .26)
    radius = int(min(width, height) * .25)
    ld.ellipse((lx - radius, ly - radius, lx + radius, ly + radius), fill=(255, 183, 105, 55))
    light = light.filter(ImageFilter.GaussianBlur(max(12, int(min(width, height) * .07))))
    image = Image.alpha_composite(image, light)
    return image


def _line(draw: ImageDraw.ImageDraw, points: list[tuple[float, float]], fill: tuple[int, int, int, int],
          width: int) -> None:
    draw.line(points, fill=fill, width=max(2, width), joint="curve")
    r = max(1, width // 2)
    for x, y in (points[0], points[-1]):
        draw.ellipse((int(x-r), int(y-r), int(x+r), int(y+r)), fill=fill)


def _draw_character(draw: ImageDraw.ImageDraw, x: float, ground: float, scale: float, role: str,
                    action: str, emotion: str, t: float, phase: float) -> None:
    nabil = role == "nabil"
    skin = (177, 119, 84, 255) if nabil else (188, 139, 103, 255)
    dark = (28, 29, 35, 255)
    shirt = (40, 104, 132, 255) if nabil else (206, 190, 157, 255)
    pants = (35, 45, 63, 255) if nabil else (76, 82, 78, 255)
    hair = (27, 25, 25, 255) if nabil else (99, 97, 91, 255)
    s = scale
    bob = math.sin(t * 3.3 + phase) * 3 * s
    step = math.sin(t * 5.5 + phase) * (12 * s if action == "walk" else 2 * s)
    gx, gy = x, ground + bob

    # Feet and legs: separate shapes so walk cycles read as character movement.
    left_knee = step
    right_knee = -step
    _line(draw, [(gx - 30*s, gy - 174*s), (gx - 34*s + left_knee, gy - 92*s),
                 (gx - 44*s + left_knee, gy - 24*s)], pants, max(10, int(29*s)))
    _line(draw, [(gx + 29*s, gy - 174*s), (gx + 34*s + right_knee, gy - 92*s),
                 (gx + 43*s + right_knee, gy - 24*s)], pants, max(10, int(29*s)))
    draw.ellipse((gx - 74*s + left_knee, gy - 37*s, gx - 26*s + left_knee, gy - 13*s),
                 fill=(24, 27, 33, 255), outline=(12, 15, 20, 255), width=max(1, int(2*s)))
    draw.ellipse((gx + 22*s + right_knee, gy - 37*s, gx + 76*s + right_knee, gy - 13*s),
                 fill=(24, 27, 33, 255), outline=(12, 15, 20, 255), width=max(1, int(2*s)))

    # Torso, shirt panels and tailoring.
    tilt = math.sin(t * 1.8 + phase) * 3 * s
    if emotion == "worried":
        tilt += math.sin(t * 2.4 + phase) * 4 * s
    elif emotion == "determined":
        tilt += 4 * s
    elif emotion == "sad":
        tilt -= 4 * s
    torso = (gx - 77*s + tilt, gy - 337*s, gx + 77*s + tilt, gy - 158*s)
    draw.rounded_rectangle(torso, radius=max(12, int(34*s)), fill=shirt, outline=dark, width=max(2, int(4*s)))
    if nabil:
        draw.polygon([(gx-27*s+tilt,gy-328*s),(gx+3*s+tilt,gy-196*s),(gx+30*s+tilt,gy-328*s)],
                     fill=(226, 211, 180, 255))
        draw.line((gx+40*s+tilt,gy-309*s,gx+40*s+tilt,gy-180*s), fill=(205, 221, 224, 105), width=max(2,int(3*s)))
        draw.rounded_rectangle((gx-62*s+tilt,gy-248*s,gx-22*s+tilt,gy-205*s), radius=4, fill=(23,76,101,255))
    else:
        draw.polygon([(gx-40*s+tilt,gy-333*s),(gx,gy-277*s),(gx+40*s+tilt,gy-333*s),
                      (gx+22*s+tilt,gy-166*s),(gx-22*s+tilt,gy-166*s)], fill=(231,219,187,255))
        draw.line((gx,gy-270*s,gx,gy-177*s), fill=(147,128,99,180), width=max(2,int(3*s)))
        draw.ellipse((gx-5*s,gy-231*s,gx+5*s,gy-221*s), fill=(105,86,68,255))
        draw.ellipse((gx-5*s,gy-202*s,gx+5*s,gy-192*s), fill=(105,86,68,255))

    # Arms are keyed by action; subtle movement is visible on every speaking beat.
    swing = math.sin(t * 5.5 + phase) * 18 * s
    if emotion == "surprised":
        left = [(gx-66*s,gy-313*s),(gx-112*s,gy-382*s),(gx-92*s,gy-420*s)]
        right = [(gx+66*s,gy-313*s),(gx+112*s,gy-382*s),(gx+92*s,gy-420*s)]
    elif emotion == "worried":
        left = [(gx-66*s,gy-313*s),(gx-76*s,gy-245*s),(gx-30*s,gy-222*s)]
        right = [(gx+66*s,gy-313*s),(gx+76*s,gy-245*s),(gx+30*s,gy-222*s)]
    elif action in {"hold_wallet", "examine_photo", "search"}:
        left = [(gx-66*s,gy-313*s),(gx-116*s,gy-245*s),(gx-37*s,gy-225*s)]
        right = [(gx+66*s,gy-313*s),(gx+105*s,gy-245*s),(gx+40*s,gy-224*s)]
    elif action in {"return_wallet", "offer", "hand_over", "help"}:
        left = [(gx-66*s,gy-313*s),(gx-125*s,gy-260*s),(gx-151*s,gy-250*s)]
        right = [(gx+66*s,gy-313*s),(gx+125*s,gy-260*s),(gx+151*s,gy-250*s)]
    elif action in {"speak", "remember"}:
        left = [(gx-66*s,gy-313*s),(gx-105*s,gy-226*s),(gx-87*s,gy-190*s)]
        right = [(gx+66*s,gy-313*s),(gx+94*s,gy-252*s+swing),(gx+105*s,gy-224*s+swing)]
    elif action == "walk":
        left = [(gx-66*s,gy-313*s),(gx-103*s,gy-240*s+swing),(gx-92*s,gy-190*s+swing)]
        right = [(gx+66*s,gy-313*s),(gx+103*s,gy-240*s-swing),(gx+92*s,gy-190*s-swing)]
    else:
        left = [(gx-66*s,gy-313*s),(gx-99*s,gy-239*s),(gx-91*s,gy-187*s)]
        right = [(gx+66*s,gy-313*s),(gx+99*s,gy-239*s),(gx+91*s,gy-187*s)]
    arm_color = shirt
    for pts in (left, right):
        _line(draw, pts, arm_color, max(12, int(34*s)))
        hx, hy = pts[-1]
        draw.ellipse((hx-17*s,hy-17*s,hx+17*s,hy+17*s), fill=skin, outline=(89,57,43,255), width=max(1,int(2*s)))

    # Neck, ears and head.
    draw.rounded_rectangle((gx-19*s,gy-377*s,gx+19*s,gy-327*s), radius=int(10*s), fill=skin)
    head_y = gy - 411*s + math.sin(t*2.1+phase)*2*s
    draw.ellipse((gx-69*s,head_y-78*s,gx+69*s,head_y+83*s), fill=skin, outline=(63,43,37,255), width=max(2,int(3*s)))
    draw.ellipse((gx-81*s,head_y-8*s,gx-60*s,head_y+27*s), fill=skin)
    draw.ellipse((gx+60*s,head_y-8*s,gx+81*s,head_y+27*s), fill=skin)

    # Hair silhouette, different permanent character identities.
    draw.pieslice((gx-75*s,head_y-91*s,gx+75*s,head_y+23*s), 180, 360, fill=hair)
    if nabil:
        for j in range(7):
            hx = gx + (-55 + j*18)*s
            draw.polygon([(hx-10*s,head_y-51*s),(hx,head_y-91*s-(j%2)*8*s),
                          (hx+13*s,head_y-52*s)], fill=hair)
    else:
        draw.pieslice((gx-73*s,head_y-78*s,gx+75*s,head_y+5*s), 185, 350, fill=hair)
        draw.ellipse((gx-43*s,head_y+37*s,gx+43*s,head_y+105*s), fill=(125,122,113,255))

    # Expression: eye blink, brows and mouth animate during narration.
    blink = (int(t*2.7 + phase) % 11 == 0)
    eye_y = head_y + 1*s
    for ex in (-27, 27):
        if blink:
            draw.line((gx+(ex-8)*s,eye_y,gx+(ex+8)*s,eye_y), fill=(42,32,29,255), width=max(2,int(3*s)))
        else:
            eye_open = 6*s if emotion == "sad" else 9*s
            draw.ellipse((gx+(ex-8)*s,eye_y-eye_open,gx+(ex+8)*s,eye_y+eye_open), fill=(247,235,215,255))
            pupil_shift = 3*s if emotion in {"worried","surprised"} else 0
            draw.ellipse((gx+(ex-3)*s+pupil_shift,eye_y-5*s,gx+(ex+5)*s+pupil_shift,eye_y+7*s), fill=(39,34,32,255))
        if emotion == "worried":
            brow_points = (gx+(ex-12)*s, eye_y-25*s, gx+(ex+10)*s, eye_y-17*s)
        elif emotion == "sad":
            brow_points = (gx+(ex-12)*s, eye_y-17*s, gx+(ex+10)*s, eye_y-25*s)
        elif emotion == "determined":
            brow_points = (gx+(ex-12)*s, eye_y-24*s, gx+(ex+10)*s, eye_y-18*s)
        else:
            brow_points = (gx+(ex-11)*s, eye_y-20*s, gx+(ex+10)*s, eye_y-21*s)
        draw.line(brow_points, fill=hair, width=max(2,int(5*s)))
    draw.line((gx,head_y+4*s,gx-5*s,head_y+25*s,gx+3*s,head_y+27*s), fill=(125,79,58,200), width=max(2,int(3*s)))

    mouth_x, mouth_y = gx, head_y+48*s
    talking = (int(t*4 + phase*2) % 4 in (0,1))
    if emotion in {"warm","relieved","hopeful"}:
        draw.arc((mouth_x-19*s,mouth_y-12*s,mouth_x+19*s,mouth_y+12*s), 5, 175,
                 fill=(105,45,42,255), width=max(2,int(4*s)))
    elif emotion == "sad":
        draw.arc((mouth_x-17*s,mouth_y-1*s,mouth_x+17*s,mouth_y+19*s), 185, 355,
                 fill=(91,47,43,255), width=max(2,int(4*s)))
    elif emotion == "worried":
        draw.ellipse((mouth_x-8*s,mouth_y-10*s,mouth_x+8*s,mouth_y+11*s), fill=(82,39,40,255))
    elif talking:
        mouth_h = 7*s + 4*s * abs(math.sin(t*8 + phase))
        draw.ellipse((mouth_x-9*s,mouth_y-mouth_h,mouth_x+9*s,mouth_y+mouth_h), fill=(82,39,40,255))
    else:
        draw.line((mouth_x-15*s,mouth_y,mouth_x+15*s,mouth_y), fill=(91,47,43,255), width=max(2,int(4*s)))

    if not nabil:
        draw.arc((gx-31*s,head_y+24*s,gx+31*s,head_y+65*s), 5, 175,
                 fill=(110,108,101,255), width=max(3,int(6*s)))
        draw.ellipse((gx-17*s,head_y+52*s,gx+17*s,head_y+87*s), fill=(130,126,116,255))


def _draw_prop(draw: ImageDraw.ImageDraw, scene: dict[str, Any], x: float, y: float,
               scale: float, t: float) -> None:
    action = str(scene.get("action", ""))
    s = scale
    if action in {"hold_wallet", "examine_photo", "return_wallet", "search"}:
        bob = math.sin(t * 2.2) * 4 * s
        bx, by = x + 105*s, y - 258*s + bob
        draw.rounded_rectangle((bx-34*s,by-25*s,bx+34*s,by+25*s), radius=max(4,int(8*s)),
                               fill=(91,53,39,255), outline=(226,180,112,255), width=max(2,int(3*s)))
        draw.line((bx-25*s,by-8*s,bx+25*s,by-8*s), fill=(215,176,119,255), width=max(2,int(3*s)))
        if action == "examine_photo":
            draw.rectangle((bx-20*s,by-17*s,bx+20*s,by+12*s), fill=(231,217,187,255))
            draw.ellipse((bx-8*s,by-12*s,bx+8*s,by+3*s), fill=(88,103,110,255))
    elif action in {"offer", "hand_over", "help", "wrap_blanket", "hold_blanket"}:
        bx, by = x + 112*s, y - 250*s + math.sin(t * 2.0) * 3*s
        fabric = (93, 137, 157, 255)
        draw.rounded_rectangle((bx-66*s, by-31*s, bx+66*s, by+31*s), radius=max(5, int(11*s)),
                               fill=fabric, outline=(225, 222, 204, 245), width=max(2, int(4*s)))
        draw.polygon([(bx-66*s,by-4*s),(bx-25*s,by-29*s),(bx+10*s,by-25*s),(bx-22*s,by+4*s)],
                     fill=(124, 164, 177, 255))
        draw.line((bx-49*s,by+20*s,bx+45*s,by+20*s), fill=(221, 221, 203, 210), width=max(2,int(3*s)))
    elif action in {"read_book", "open_library"}:
        bx, by = x + 95*s, y - 248*s
        draw.polygon([(bx-30*s,by-20*s),(bx,by-29*s),(bx+2*s,by+17*s),(bx-30*s,by+8*s)],
                     fill=(210,178,120,255), outline=(54,42,35,255))
        draw.polygon([(bx+2*s,by-29*s),(bx+31*s,by-19*s),(bx+31*s,by+9*s),(bx+2*s,by+17*s)],
                     fill=(230,218,188,255), outline=(54,42,35,255))


def _apply_cinematic_camera(image: Image.Image, scene: dict[str, Any], t: float,
                           scene_duration: float) -> Image.Image:
    """Apply a restrained animated push/pan so shots have deliberate camera movement."""
    width, height = image.size
    shot = str(scene.get("shot", "medium"))
    action = str(scene.get("action", "stand"))
    emotion = str(scene.get("emotion", "calm"))
    start_end = {
        "wide": (1.012, 1.055),
        "medium": (1.025, 1.105),
        "close": (1.065, 1.165),
    }
    start_zoom, end_zoom = start_end.get(shot, start_end["medium"])
    if emotion in {"sad", "worried", "determined", "hopeful"}:
        end_zoom += 0.018
    progress = max(0.0, min(1.0, t / max(0.5, scene_duration)))
    eased = progress * progress * (3.0 - 2.0 * progress)
    zoom = start_zoom + (end_zoom - start_zoom) * eased

    # Walking shots get a gentle tracking pan; emotional close-ups drift toward frame centre.
    direction = -1.0 if action == "walk" else (1.0 if str(scene.get("focus", "nabil")) == "karim" else -0.35)
    pan_x = direction * width * 0.018 * math.sin(progress * math.pi / 2)
    pan_y = -height * 0.006 * math.sin(progress * math.pi)
    scaled_w, scaled_h = round(width * zoom), round(height * zoom)
    enlarged = image.resize((scaled_w, scaled_h), Image.Resampling.LANCZOS)
    max_x, max_y = scaled_w - width, scaled_h - height
    left = max(0, min(max_x, round(max_x / 2 + pan_x)))
    top = max(0, min(max_y, round(max_y / 2 + pan_y)))
    return enlarged.crop((left, top, left + width, top + height))


def _apply_cinematic_grade(image: Image.Image, scene: dict[str, Any], t: float) -> Image.Image:
    """Add restrained depth cues: soft practical bokeh, atmospheric particles and vignette."""
    width, height = image.size
    setting = str(scene.get("setting", "street_rain"))
    mood = str(scene.get("emotion", "calm"))
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay, "RGBA")
    rng = random.Random(7401 + int(t * 7) + width + height)

    # Soft out-of-focus practical lights sit near the frame edges, not over faces.
    bokeh = Image.new("RGBA", image.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(bokeh, "RGBA")
    warm = setting in {"bookshop", "library_night", "home_night", "home_morning"}
    for i in range(9):
        edge = i % 2
        x = int(width * (0.04 + rng.random() * 0.18)) if edge == 0 else int(width * (0.78 + rng.random() * 0.18))
        y = int(height * (0.12 + rng.random() * 0.70))
        radius = max(5, int(min(width, height) * rng.uniform(0.012, 0.035)))
        color = (255, 190, 112, 28) if warm else (139, 194, 222, 25)
        bd.ellipse((x-radius, y-radius, x+radius, y+radius), fill=color)
    bokeh = bokeh.filter(ImageFilter.GaussianBlur(max(5, int(min(width, height) * 0.018))))
    image = Image.alpha_composite(image.convert("RGBA"), bokeh)

    # Floating dust motes indoors; rain is already animated by the scene renderer.
    if setting not in {"bus_stop", "street_rain"}:
        for i in range(24):
            x = rng.randrange(max(1, width))
            y = int((rng.randrange(max(1, height)) - t * (8 + i % 9)) % height)
            radius = max(1, width // 850)
            od.ellipse((x-radius, y-radius, x+radius, y+radius), fill=(255, 224, 173, 42))
    image = Image.alpha_composite(image, overlay)

    # Soft vignette increases contrast without crushing the centre of the frame.
    vignette = Image.new("RGBA", image.size, (4, 8, 15, 72 if mood in {"sad", "worried"} else 54))
    mask = Image.new("L", image.size, 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((int(-width*.16), int(-height*.12), int(width*1.16), int(height*1.12)), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(max(12, int(min(width, height) * 0.12))))
    # Invert the soft ellipse so corners darken while the centre stays clear.
    mask = Image.eval(mask, lambda value: 255 - value)
    vignette.putalpha(ImageChops.multiply(vignette.getchannel("A"), mask))
    return Image.alpha_composite(image, vignette).convert("RGB")


@lru_cache(maxsize=8)
def _load_ai_art(path: str, size: tuple[int, int]) -> Image.Image:
    with Image.open(path) as source:
        fitted = ImageOps.fit(source.convert("RGB"), size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.48))
        return fitted.copy()


def _render_ai_art_frame(scene: dict[str, Any], image_path: str, size: tuple[int, int],
                         t: float, scene_duration: float, local_t: float | None = None,
                         local_duration: float | None = None) -> Image.Image:
    width, height = size
    camera_t = t if local_t is None else local_t
    camera_duration = scene_duration if local_duration is None else local_duration
    image = _load_ai_art(image_path, size).copy()
    image = _apply_cinematic_grade(image, scene, t)
    draw = ImageDraw.Draw(image, "RGBA")
    # A subtle edge treatment keeps the frame clean while the art remains the focus.
    if height <= width:
        bar = max(4, height // 140)
        draw.rectangle((0, 0, width, bar), fill=(7, 12, 21, 120))
        draw.rectangle((0, height - bar, width, height), fill=(7, 12, 21, 120))
    label = "গল্পের আলো"
    font = _font(max(17, int(width * 0.022)))
    pad = max(8, width // 110)
    bbox = draw.textbbox((0, 0), label, font=font)
    label_w, label_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.rounded_rectangle(
        (pad, pad, pad + label_w + pad, pad + label_h + pad),
        radius=max(7, width // 110), fill=(8, 15, 25, 165),
        outline=(230, 191, 139, 145), width=max(1, width // 900),
    )
    draw.text((pad + pad // 2, pad + pad // 3), label, font=font, fill=(255, 245, 225, 245))
    return _apply_cinematic_camera(image, scene, camera_t, camera_duration).convert("RGB")


def render_scene_frame(scene: dict[str, Any], index: int, title: str, mode: str,
                       size: tuple[int, int], t: float, scene_duration: float = 5.0) -> Image.Image:
    width, height = size
    ai_image_paths = scene.get("ai_image_paths") or []
    if isinstance(ai_image_paths, list) and ai_image_paths:
        valid_paths = [str(path) for path in ai_image_paths if Path(str(path)).is_file()]
        if valid_paths:
            progress = max(0.0, min(0.999999, t / max(0.5, scene_duration)))
            position = progress * len(valid_paths)
            slot = min(len(valid_paths) - 1, int(position))
            local_progress = position - slot
            local_duration = scene_duration / len(valid_paths)
            local_t = local_progress * local_duration
            return _render_ai_art_frame(
                scene, valid_paths[slot], size, t, scene_duration, local_t, local_duration
            )
    ai_image_path = str(scene.get("ai_image_path", "")).strip()
    if ai_image_path and Path(ai_image_path).is_file():
        return _render_ai_art_frame(scene, ai_image_path, size, t, scene_duration)
    setting = str(scene.get("setting", "street_rain"))
    image = _make_background(setting, size, index).copy()
    draw = ImageDraw.Draw(image, "RGBA")
    portrait = height > width
    focus = str(scene.get("focus", "nabil"))
    action = str(scene.get("action", "stand"))
    emotion = str(scene.get("emotion", "calm"))
    ground = height * (0.835 if portrait else 0.855)
    scale = height / (760 if portrait else 650)
    shot = str(scene.get("shot", "medium"))
    if shot == "close":
        scale *= 1.18
        ground += height * 0.025

    if focus == "both":
        positions = [("nabil", width * (0.30 if portrait else 0.40)),
                     ("karim", width * (0.72 if portrait else 0.76))]
    elif focus == "karim":
        positions = [("karim", width * 0.54)]
    else:
        positions = [("nabil", width * 0.49)]

    # Atmospheric rain and wet-ground movement are time-based, not baked into a still.
    if setting in {"bus_stop", "street_rain"}:
        rng = random.Random(index * 919)
        for j in range(90 if portrait else 135):
            sx = rng.randrange(0, width)
            sy = (rng.randrange(0, height) + int(t * (250 + j % 170))) % height
            length = max(10, int(height * (0.018 + (j % 5) * 0.004)))
            draw.line((sx, sy, sx - max(2,width//300), sy + length),
                      fill=(190,216,229,95), width=max(1,width//850))
        for j in range(4):
            rx = int(width * (0.18 + j*.21))
            ry = int(height * .82)
            phase = (t * .55 + j*.24) % 1
            radius = int((10 + phase*42) * (height/720))
            draw.ellipse((rx-radius,ry-radius*.22,rx+radius,ry+radius*.22),
                         outline=(177,211,222,int(85*(1-phase))), width=max(1,width//700))

    # Keep actors on their own transparent plane so subtle foreground parallax is possible.
    actor_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    actor_draw = ImageDraw.Draw(actor_layer, "RGBA")
    for role, px in positions:
        phase = 0.0 if role == "nabil" else 1.9
        actor_action = action if role == "nabil" else ("speak" if action in {"return_wallet","remember","open_library"} else "stand")
        actor_emotion = emotion if role == "nabil" else ("warm" if emotion in {"hopeful","relieved"} else "worried")
        drift = math.sin(t*1.15+phase) * (width*.008)
        _draw_character(actor_draw, px+drift, ground, scale, role, actor_action, actor_emotion, t, phase)
        if role == "nabil":
            _draw_prop(actor_draw, scene, px+drift, ground, scale, t)

    parallax_x = math.sin(t * 0.65) * width * 0.004
    actor_layer = actor_layer.transform(
        size, Image.Transform.AFFINE, (1, 0, -parallax_x, 0, 1, 0),
        resample=Image.Resampling.BICUBIC,
    )
    image = Image.alpha_composite(image, actor_layer)
    image = _apply_cinematic_grade(image, scene, t)
    draw = ImageDraw.Draw(image, "RGBA")

    # Small consistent channel mark; scene captions stay exclusively in the subtitle track.
    brand_font = _font(max(17, int(width * .027)))
    label = "গল্পের আলো"
    pad = max(9, width//90)
    bbox = draw.textbbox((0,0), label, font=brand_font)
    bw, bh = bbox[2]-bbox[0], bbox[3]-bbox[1]
    draw.rounded_rectangle((pad, pad, pad+bw+pad, pad+bh+pad), radius=max(8,width//90),
                           fill=(10,18,29,188), outline=(225,183,119,180), width=max(1,width//600))
    draw.text((pad+pad//2, pad+pad//3), label, font=brand_font, fill=(255,235,205,255))
    # Subtle cinematic letterbox for landscape only.
    if not portrait:
        draw.rectangle((0,0,width,max(5,height//110)), fill=(8,13,22,150))
        draw.rectangle((0,height-max(5,height//110),width,height), fill=(8,13,22,150))
    image = _apply_cinematic_camera(image, scene, t, scene_duration)
    return image.convert("RGB")


def render_scene(scene: dict[str, Any], index: int, title: str, mode: str,
                 output_path: Path, size: tuple[int, int]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    render_scene_frame(scene, index, title, mode, size, 0.0).save(output_path, quality=94)


def render_thumbnail(story: dict[str, Any], first_scene: dict[str, Any],
                     output_path: Path, size: tuple[int, int]) -> None:
    image = render_scene_frame(first_scene, 1, str(story.get("title","")), "long", size, 0.8).convert("RGBA")
    width, height = size
    overlay = Image.new("RGBA", size, (0,0,0,0))
    od = ImageDraw.Draw(overlay)
    od.rectangle((0,int(height*.57),width,height), fill=(8,14,24,190))
    image = Image.alpha_composite(image, overlay)
    draw = ImageDraw.Draw(image, "RGBA")
    title = str(story.get("short_title") or story.get("title") or "একটি গল্প")
    font = _font(max(42,int(height*.105)))
    words = title.split()
    lines, current = [], ""
    for word in words:
        candidate = (current+" "+word).strip()
        if current and draw.textbbox((0,0),candidate,font=font)[2] > width*.86:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    # Compact editorial label and high-contrast two-tone headline.
    label_font = _font(max(18, int(height*.035)))
    label = "গল্পের আলো  •  মৌলিক গল্প"
    label_box = draw.textbbox((0, 0), label, font=label_font)
    label_w, label_h = label_box[2] - label_box[0], label_box[3] - label_box[1]
    draw.rounded_rectangle((int(width*.07), int(height*.60), int(width*.07)+label_w+34,
                            int(height*.60)+label_h+24), radius=16,
                           fill=(18, 31, 48, 235), outline=(230, 181, 107, 220), width=2)
    draw.text((int(width*.07)+17, int(height*.60)+9), label, font=label_font, fill=(245, 208, 151, 255))
    y = int(height*.70)
    for line_index, line in enumerate(lines[:2]):
        words = line.split()
        x = int(width*.07)
        for word_index, word in enumerate(words):
            color = (255, 207, 111, 255) if word_index == len(words)-1 else (255, 247, 230, 255)
            draw.text((x+3, y+4), word, font=font, fill=(0, 0, 0, 220),
                      stroke_width=max(2,width//500), stroke_fill=(0,0,0,220))
            draw.text((x, y), word, font=font, fill=color,
                      stroke_width=max(2,width//500), stroke_fill=(12,18,28,255))
            word_box = draw.textbbox((x, y), word + " ", font=font)
            x = word_box[2]
        y += int(height*.13)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(output_path, quality=94)
