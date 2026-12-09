from __future__ import annotations

import math
from html import escape
from typing import Any

WIDTH = 1280
HEIGHT = 720
DURATION = 600.0


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _beat_line(dialogue: list[dict[str, Any]], beat: str) -> dict[str, Any] | None:
    return next((line for line in dialogue if line.get("beat") == beat), None)


def _beat_start(dialogue: list[dict[str, Any]], beat: str, default: float) -> float:
    line = _beat_line(dialogue, beat)
    return float(line["start"]) if line else default


def _is_legacy_timeline(dialogue: list[dict[str, Any]]) -> bool:
    legacy_beats = {"request", "ask_money", "empty_pocket", "show_pocket", "reassure", "handover", "thanks", "goodbye"}
    return any(line.get("beat") in legacy_beats for line in dialogue)


def shot_for_time(time_seconds: float, dialogue: list[dict[str, Any]] | None = None) -> str:
    """Choose a story-driven shot for either the original pilot or a generated episode."""
    t = max(0.0, float(time_seconds))
    lines = dialogue or []
    if not _is_legacy_timeline(lines):
        active = next(
            (line for line in lines if float(line.get("start", 0.0)) <= t < float(line.get("end", 0.0))),
            None,
        )
        if not active:
            # Keep the last camera setup during the short silence between dialogue turns.
            active = next(
                (line for line in reversed(lines) if float(line.get("start", 0.0)) <= t),
                None,
            )
        if not active:
            return "wide_shop"
        action = active.get("action", "talk")
        if action == "surprised":
            return "pocket_reveal"
        if action == "cheer":
            return "handover_closeup"
        if action == "wave":
            return "goodbye_wide"
        if action in {"walk", "look", "clap"}:
            return "wide_shop"
        return "boy_closeup" if active.get("speaker") == "boy" else "shopkeeper_closeup"

    boy_cut = 3.0
    shopkeeper_cut = max(boy_cut + 0.8, _beat_start(lines, "ask_money", 5.0))
    pocket_cut = max(shopkeeper_cut + 0.8, _beat_start(lines, "empty_pocket", 9.0))
    handover_cut = max(pocket_cut + 1.0, _beat_start(lines, "handover", 18.0))
    goodbye_cut = max(handover_cut + 1.0, _beat_start(lines, "thanks", 23.0))
    if t < boy_cut:
        return "wide_shop"
    if t < shopkeeper_cut:
        return "boy_closeup"
    if t < pocket_cut:
        return "shopkeeper_closeup"
    if t < handover_cut:
        return "pocket_reveal"
    if t < goodbye_cut:
        return "handover_closeup"
    return "goodbye_wide"


def camera_pose(time_seconds: float, dialogue: list[dict[str, Any]] | None = None) -> dict[str, float]:
    """Use shot-specific camera framing with a gentle animated drift."""
    t = max(0.0, float(time_seconds))
    lines = dialogue or []
    presets = {
        "wide_shop": (1.00, 0.0),
        "boy_closeup": (1.16, 230.0),
        "shopkeeper_closeup": (1.16, -220.0),
        "pocket_reveal": (1.04, 80.0),
        "handover_closeup": (1.10, -28.0),
        "goodbye_wide": (1.00, 0.0),
    }
    shot = shot_for_time(t, lines)
    zoom, pan = presets[shot]
    if not _is_legacy_timeline(lines):
        active = next(
            (line for line in lines if float(line.get("start", 0.0)) <= t < float(line.get("end", 0.0))),
            None,
        )
        if not active:
            active = next(
                (line for line in reversed(lines) if float(line.get("start", 0.0)) <= t),
                None,
            )
        start = float(active.get("start", t)) if active else t
        end = float(active.get("end", t + 1.0)) if active else t + 1.0
        progress = _clamp((t - start) / max(0.8, end - start), 0.0, 1.0)
        eased = progress * progress * (3.0 - 2.0 * progress)
        drift = 0.025 * eased if zoom > 1.05 else 0.012 * eased
        return {"zoom": round(zoom + drift, 4), "pan": round(pan + 8.0 * math.sin(progress * math.pi), 2)}

    cuts = [
        0.0, 3.0,
        max(3.8, _beat_start(lines, "ask_money", 5.0)),
        max(5.0, _beat_start(lines, "empty_pocket", 9.0)),
        max(6.0, _beat_start(lines, "handover", 18.0)),
        max(7.0, _beat_start(lines, "thanks", 23.0)),
        max(8.0, _beat_start(lines, "goodbye", 27.0) + 3.0),
    ]
    names = ["wide_shop", "boy_closeup", "shopkeeper_closeup", "pocket_reveal", "handover_closeup", "goodbye_wide"]
    index = names.index(shot)
    start, end = cuts[index], cuts[index + 1]
    progress = _clamp((t - start) / max(0.8, end - start), 0.0, 1.0)
    eased = progress * progress * (3.0 - 2.0 * progress)
    drift = 0.025 * eased if zoom > 1.05 else 0.012 * eased
    return {"zoom": round(zoom + drift, 4), "pan": round(pan + 8.0 * math.sin(progress * math.pi), 2)}


def character_pose(name: str, time_seconds: float, dialogue: list[dict[str, Any]]) -> dict[str, Any]:
    """Calculate a reusable puppet pose from a story action and active dialogue beat."""
    t = max(0.0, float(time_seconds))
    active = next(
        (line for line in dialogue if line.get("speaker") == name
         and float(line.get("start", 0.0)) <= t < float(line.get("end", 0.0))),
        None,
    )
    if not _is_legacy_timeline(dialogue):
        action = str(active.get("action", "talk")) if active else "idle"
        phase = 0.0 if name == "boy" else 1.25
        wave = action == "wave"
        walk_amount = 0.92 if action == "walk" else 0.0
        if action == "point":
            arm_angle = -72.0 + 5.0 * math.sin(t * 5.0 + phase)
        elif action == "wave":
            arm_angle = -132.0 + 15.0 * math.sin(t * 7.0 + phase)
        elif action == "surprised":
            arm_angle = 48.0 + 5.0 * math.sin(t * 4.0 + phase)
        elif action == "cheer":
            arm_angle = -145.0 + 10.0 * math.sin(t * 7.0 + phase)
        elif action == "clap":
            arm_angle = -55.0 + 16.0 * math.sin(t * 12.0 + phase)
        else:
            arm_angle = (-20.0 if name == "boy" else -10.0) + 19.0 * math.sin(t * 3.6 + phase)
        blink_phase = (t + (0.7 if name == "shopkeeper" else 0.0)) % 3.8
        jump = 8.0 * abs(math.sin(t * 7.0 + phase)) if action in {"cheer", "surprised"} else 0.0
        leg_swing = 18.0 * walk_amount * math.sin(t * 12.5)
        if walk_amount < 0.01:
            leg_swing = 3.5 * math.sin(t * 3.4 + phase)
        return {
            "mouth": "open" if active else "closed",
            "arm_angle": round(arm_angle, 2),
            "head_tilt": round(4.2 * math.sin(t * 2.1 + phase), 2),
            "body_bob": round(jump + 3.4 * math.sin(t * 4.6 + phase), 2),
            "leg_swing": round(leg_swing, 2),
            "walk_amount": round(walk_amount, 3),
            "position_offset": round(42.0 * math.sin(t * 1.1 + phase), 2) if action == "walk" and name == "boy" else 0.0,
            "show_pocket": False,
            "receiving": False,
            "wave": wave,
            "blink": blink_phase < 0.14,
            "speaking": active is not None,
        }

    pocket_start = _beat_start(dialogue, "empty_pocket", 9.0)
    handover_start = _beat_start(dialogue, "handover", 18.0)
    thanks_start = _beat_start(dialogue, "thanks", 23.0)
    walk_amount = _clamp(1.0 - t / 2.8, 0.0, 1.0) if name == "boy" else 0.0
    phase = 0.0 if name == "boy" else 1.25
    wave_value = math.sin(t * 8.6 + phase)
    arm_angle = (-20.0 if name == "boy" else -10.0) + 19.0 * wave_value
    show_pocket = name == "boy" and pocket_start <= t < handover_start
    receiving = name == "boy" and handover_start <= t < thanks_start
    goodbye_wave = t >= thanks_start
    if show_pocket:
        arm_angle = -83.0 + 7.0 * math.sin(t * 5.0)
    elif receiving:
        arm_angle = -54.0 + 6.0 * math.sin(t * 4.0)
    elif goodbye_wave:
        arm_angle = -135.0 + 15.0 * math.sin(t * 7.0 + phase)
    elif active:
        arm_angle += -20.0 if name == "boy" else 10.0
    if name == "shopkeeper" and goodbye_wave:
        arm_angle = -132.0 + 13.0 * math.sin(t * 6.2)
    blink_phase = (t + (0.7 if name == "shopkeeper" else 0.0)) % 3.8
    leg_swing = 18.0 * walk_amount * math.sin(t * 12.5)
    if walk_amount < 0.01:
        leg_swing = 3.5 * math.sin(t * 3.4 + phase)
    return {
        "mouth": "open" if active else "closed",
        "arm_angle": round(arm_angle, 2),
        "head_tilt": round(4.2 * math.sin(t * 2.1 + phase), 2),
        "body_bob": round(5.0 * walk_amount * math.sin(t * 12.5 + 0.4) + 3.4 * math.sin(t * 4.6 + phase), 2),
        "leg_swing": round(leg_swing, 2),
        "walk_amount": round(walk_amount, 3),
        "show_pocket": show_pocket,
        "receiving": receiving,
        "wave": goodbye_wave,
        "blink": blink_phase < 0.14,
        "speaking": active is not None,
    }


def _eye_pair(y: float, blink: bool, stroke: str = "#382a26") -> str:
    if blink:
        return (
            f'<path d="M-29 {y} q10 7 20 0 M9 {y} q10 7 20 0" '
            f'fill="none" stroke="{stroke}" stroke-width="4" stroke-linecap="round"/>'
        )
    return (
        f'<g fill="#fffaf1" stroke="{stroke}" stroke-width="3">'
        f'<ellipse cx="-19" cy="{y}" rx="10" ry="13"/>'
        f'<ellipse cx="19" cy="{y}" rx="10" ry="13"/></g>'
        f'<g fill="#342a29"><ellipse cx="-17" cy="{y+2}" rx="4.2" ry="7"/>'
        f'<ellipse cx="21" cy="{y+2}" rx="4.2" ry="7"/></g>'
        f'<g fill="#ffffff"><circle cx="-18.5" cy="{y-1}" r="2.2"/>'
        f'<circle cx="19.5" cy="{y-1}" r="2.2"/></g>'
    )


def _boy(t: float, pose: dict[str, Any]) -> str:
    bob = pose["body_bob"]
    arm = pose["arm_angle"]
    tilt = pose["head_tilt"]
    leg = pose["leg_swing"]
    boy_x = 230.0 + 175.0 * _clamp(t / 2.8, 0.0, 1.0) + float(pose.get("position_offset", 0.0))
    mouth = (
        '<g id="boy-mouth" data-state="open"><ellipse cx="0" cy="-169" rx="9" ry="11" '
        'fill="#4b2020" stroke="#342724" stroke-width="2"/><path d="M-5 -164 Q0 -159 5 -164" '
        'stroke="#f7a1a0" stroke-width="2" fill="none"/></g>'
        if pose["mouth"] == "open"
        else '<path id="boy-mouth" data-state="closed" d="M-10 -170 Q0 -163 10 -170" '
             'fill="none" stroke="#512d29" stroke-width="3.5" stroke-linecap="round"/>'
    )
    arm_left = (
        '<path d="M-31 -132 Q-52 -116 -56 -85 Q-58 -73 -48 -68" fill="none" '
        'stroke="#3b2c29" stroke-width="18" stroke-linecap="round"/>'
        '<path d="M-31 -132 Q-52 -116 -56 -85 Q-58 -73 -48 -68" fill="none" '
        'stroke="#efaa74" stroke-width="12" stroke-linecap="round"/>'
    )
    arm_right = (
        f'<g transform="rotate({arm} 31 -132)">'
        '<path d="M31 -132 Q53 -118 59 -88 L62 -61" fill="none" stroke="#3b2c29" '
        'stroke-width="19" stroke-linecap="round"/>'
        '<path d="M31 -132 Q53 -118 59 -88 L62 -61" fill="none" stroke="#efaa74" '
        'stroke-width="13" stroke-linecap="round"/>'
        '<ellipse cx="62" cy="-57" rx="10" ry="12" fill="#efaa74" stroke="#3b2c29" stroke-width="3"/>'
        '</g>'
    )
    pocket = (
        '<g id="empty-pocket"><path d="M10 -92 Q22 -102 34 -92 L30 -69 Q22 -62 14 -70Z" '
        'fill="#d8c1a0" stroke="#342a29" stroke-width="3"/>'
        '<path d="M14 -87 Q22 -93 30 -87" fill="none" stroke="#8a6149" stroke-width="3"/>'
        '<path d="M12 -70 Q22 -62 32 -70" fill="none" stroke="#f2dfbf" stroke-width="3"/></g>'
        if pose.get("show_pocket") else ""
    )
    return f"""
    <g id="boy-rig" transform="translate({boy_x:.2f} {565+bob:.2f}) scale(1.10)">
      <ellipse cx="0" cy="1" rx="49" ry="9" fill="#59483b" opacity=".22"/>
      <g transform="rotate({leg:.2f} -20 -55)">
        <path d="M-20 -55 L-23 -12" stroke="#342a29" stroke-width="17" stroke-linecap="round"/>
        <path d="M-23 -15 Q-38 -9 -32 -2 Q-16 5 -5 -3 L-7 -12Z" fill="#473d79" stroke="#342a29" stroke-width="3"/>
      </g>
      <g transform="rotate({-leg:.2f} 20 -55)">
        <path d="M20 -55 L25 -12" stroke="#342a29" stroke-width="17" stroke-linecap="round"/>
        <path d="M13 -15 Q5 -5 22 -2 Q42 1 43 -8 L32 -15Z" fill="#473d79" stroke="#342a29" stroke-width="3"/>
      </g>
      <path d="M-35 -145 Q-43 -112 -34 -51 Q0 -39 34 -51 Q43 -112 35 -145Z"
            fill="#3c9b83" stroke="#342a29" stroke-width="5" stroke-linejoin="round"/>
      <path d="M-17 -143 L0 -123 L17 -143" fill="none" stroke="#e6c7a1" stroke-width="5"/>
      <path d="M-35 -104 Q0 -92 35 -104" fill="none" stroke="#287e70" stroke-width="3" opacity=".7"/>
      {arm_left}
      {arm_right}
      {pocket}
      <g transform="rotate({tilt} 0 -197)">
        <path d="M-42 -210 Q-57 -211 -53 -190 Q-49 -173 -38 -181Z"
              fill="#e9a16e" stroke="#342a29" stroke-width="3"/>
        <path d="M42 -210 Q57 -211 53 -190 Q49 -173 38 -181Z"
              fill="#e9a16e" stroke="#342a29" stroke-width="3"/>
        <ellipse cx="0" cy="-204" rx="49" ry="56" fill="#f0b47e" stroke="#342a29" stroke-width="5"/>
        <path d="M-47 -217 Q-47 -254 -13 -261 Q17 -270 41 -245 Q51 -231 45 -212
                 Q28 -228 10 -226 Q-13 -218 -27 -229 Q-35 -216 -47 -217Z"
              fill="#292528" stroke="#342a29" stroke-width="4" stroke-linejoin="round"/>
        <path d="M-26 -230 Q-20 -242 -8 -245 M2 -247 Q15 -251 25 -238"
              stroke="#53404a" stroke-width="4" fill="none" stroke-linecap="round"/>
        {_eye_pair(-202, bool(pose["blink"]))}
        <path d="M-32 -221 Q-20 -227 -8 -221 M8 -221 Q21 -227 33 -220"
              fill="none" stroke="#4a3029" stroke-width="3.5" stroke-linecap="round"/>
        <path d="M0 -193 Q-8 -183 0 -181" fill="none" stroke="#b97755" stroke-width="3" stroke-linecap="round"/>
        <ellipse cx="-30" cy="-176" rx="8" ry="4" fill="#e88875" opacity=".48"/>
        <ellipse cx="30" cy="-176" rx="8" ry="4" fill="#e88875" opacity=".48"/>
        {mouth}
      </g>
      <path d="M-16 -49 Q0 -43 16 -49" stroke="#277d70" stroke-width="3" fill="none"/>
    </g>
    """


def _shopkeeper(t: float, pose: dict[str, Any]) -> str:
    bob = pose["body_bob"] * 0.85
    arm = pose["arm_angle"]
    tilt = pose["head_tilt"]
    mouth = (
        '<g id="shopkeeper-mouth" data-state="open"><ellipse cx="0" cy="-170" rx="10" ry="11" '
        'fill="#532222" stroke="#342724" stroke-width="2"/><path d="M-6 -165 Q0 -160 6 -165" '
        'stroke="#f4a19a" stroke-width="2" fill="none"/></g>'
        if pose["mouth"] == "open"
        else '<path id="shopkeeper-mouth" data-state="closed" d="M-12 -170 Q0 -164 12 -170" '
             'fill="none" stroke="#512d29" stroke-width="3.5" stroke-linecap="round"/>'
    )
    handover = False
    return f"""
    <g id="shopkeeper-rig" transform="translate(850 {565+bob:.2f}) scale(1.13)">
      <ellipse cx="0" cy="1" rx="58" ry="9" fill="#59483b" opacity=".22"/>
      <path d="M-21 -55 L-25 -7 M21 -55 L24 -7" stroke="#342a29" stroke-width="18"
            stroke-linecap="round" fill="none"/>
      <path d="M-36 -10 Q-24 -18 -8 -8 L-5 -1 L-38 -1Z M12 -8 L37 -13 L44 -2 L11 -1Z"
            fill="#5d5141" stroke="#342a29" stroke-width="3"/>
      <path d="M-45 -151 Q-50 -112 -42 -49 Q0 -35 43 -49 Q50 -111 44 -151Z"
            fill="#f0e1c5" stroke="#342a29" stroke-width="5"/>
      <path d="M-31 -144 L0 -115 L31 -144 L22 -78 L0 -65 L-22 -78Z"
            fill="#8b4b4b" stroke="#342a29" stroke-width="4"/>
      <path d="M-8 -115 L0 -103 L8 -115" fill="none" stroke="#f4d9b5" stroke-width="4"/>
      <path d="M-42 -140 Q-60 -121 -56 -91" fill="none" stroke="#342a29" stroke-width="18" stroke-linecap="round"/>
      <path d="M-42 -140 Q-60 -121 -56 -91" fill="none" stroke="#e4b18b" stroke-width="12" stroke-linecap="round"/>
      <g transform="rotate({arm} 39 -135)">
        <path d="M39 -135 Q59 -122 64 -91 L68 -64" fill="none" stroke="#342a29"
              stroke-width="19" stroke-linecap="round"/>
        <path d="M39 -135 Q59 -122 64 -91 L68 -64" fill="none" stroke="#e4b18b"
              stroke-width="13" stroke-linecap="round"/>
        <ellipse cx="68" cy="-59" rx="10" ry="12" fill="#e4b18b" stroke="#342a29" stroke-width="3"/>
        {('<rect x="58" y="-48" width="43" height="31" rx="5" fill="#e7ba54" stroke="#493325" stroke-width="3"/><path d="M64 -40 H95 M64 -31 H90" stroke="#9e6339" stroke-width="3"/>' if handover else '')}
      </g>
      <g transform="rotate({tilt} 0 -202)">
        <path d="M-47 -218 Q-64 -218 -55 -191 Q-50 -179 -39 -185Z"
              fill="#dfad88" stroke="#342a29" stroke-width="3"/>
        <path d="M47 -218 Q64 -218 55 -191 Q50 -179 39 -185Z"
              fill="#dfad88" stroke="#342a29" stroke-width="3"/>
        <ellipse cx="0" cy="-204" rx="51" ry="58" fill="#e5b28e" stroke="#342a29" stroke-width="5"/>
        <path d="M-49 -220 Q-52 -250 -23 -258 Q0 -264 26 -253 Q48 -239 48 -216
                 Q24 -227 8 -228 Q-14 -221 -30 -229Z"
              fill="#d2d1ca" stroke="#342a29" stroke-width="4"/>
        <path d="M-48 -198 Q-43 -180 -32 -177 M48 -198 Q43 -180 32 -177"
              stroke="#d0cfc7" stroke-width="10" stroke-linecap="round" fill="none"/>
        {_eye_pair(-207, bool(pose["blink"]))}
        <g fill="none" stroke="#342a29" stroke-width="3">
          <circle cx="-20" cy="-207" r="16"/><circle cx="20" cy="-207" r="16"/>
          <path d="M-4 -207 H4 M-37 -207 L-45 -212 M37 -207 L45 -212"/>
        </g>
        <path d="M0 -197 Q-9 -184 0 -182" fill="none" stroke="#b9785a" stroke-width="3"/>
        <path d="M-19 -178 Q0 -191 19 -178 Q13 -166 0 -168 Q-13 -166 -19 -178Z"
              fill="#4a332d" stroke="#342a29" stroke-width="2"/>
        {mouth}
      </g>
    </g>
    """


def _background() -> str:
    packets = []
    colors = ["#d78d55", "#8ba5a0", "#c97b70", "#d7b36c", "#8d9bb7", "#b5a078"]
    for row, y in enumerate((178, 275, 372)):
        for col in range(11):
            x = 92 + col * 101
            color = colors[(row * 3 + col) % len(colors)]
            packets.append(
                f'<rect x="{x}" y="{y}" width="65" height="55" rx="7" fill="{color}" '
                'stroke="#4b3930" stroke-width="3"/>'
                f'<path d="M{x+10} {y+16} H{x+55} M{x+10} {y+27} H{x+46}" '
                'stroke="#fff4dd" stroke-width="4" opacity=".62"/>'
            )
    jars = []
    for i, x in enumerate((150, 260, 940, 1050, 1150)):
        jar_color = ["#b5d0bd", "#eac47a", "#d6a3a0", "#a4b9d1", "#c3b0d1"][i]
        jars.append(
            f'<g><rect x="{x}" y="398" width="62" height="73" rx="13" fill="{jar_color}" '
            'stroke="#4b3930" stroke-width="4"/>'
            f'<rect x="{x+7}" y="388" width="48" height="14" rx="5" fill="#76523a" '
            'stroke="#4b3930" stroke-width="3"/>'
            f'<path d="M{x+9} 431 H{x+53}" stroke="#fff6e5" stroke-width="5" opacity=".7"/></g>'
        )
    return f"""
    <defs>
      <linearGradient id="wall" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#f1dfbd"/><stop offset="1" stop-color="#dbc49f"/>
      </linearGradient>
      <linearGradient id="floor" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#b78a5d"/><stop offset="1" stop-color="#846047"/>
      </linearGradient>
      <linearGradient id="counter" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#9e6846"/><stop offset="1" stop-color="#704b39"/>
      </linearGradient>
      <linearGradient id="sign" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#285d4d"/><stop offset="1" stop-color="#17463d"/>
      </linearGradient>
    </defs>
    <rect width="1280" height="720" fill="url(#wall)"/>
    <path d="M0 0 H1280 V102 H0Z" fill="#ead7b3" opacity=".5"/>
    <path d="M0 115 H1280" stroke="#9a7855" stroke-width="8"/>
    <path d="M0 482 H1280 V720 H0Z" fill="url(#floor)"/>
    <path d="M0 485 H1280" stroke="#694a37" stroke-width="8"/>
    <path d="M0 625 H1280" stroke="#c49a6c" stroke-width="5" opacity=".6"/>
    <g id="rear-shelf">
      <rect x="55" y="145" width="1170" height="317" rx="10" fill="#8e6647"
            stroke="#4a352a" stroke-width="9"/>
      <rect x="73" y="161" width="1134" height="287" rx="5" fill="#cfb18a"/>
      <rect x="75" y="244" width="1130" height="12" fill="#74513b"/>
      <rect x="75" y="342" width="1130" height="12" fill="#74513b"/>
      {''.join(packets)}
      {''.join(jars)}
    </g>
    <g>
      <rect x="405" y="40" width="470" height="94" rx="12" fill="url(#sign)"
            stroke="#4b3528" stroke-width="8"/>
      <rect x="418" y="52" width="444" height="70" rx="7" fill="none"
            stroke="#d6b56e" stroke-width="4"/>

    </g>
    <g opacity=".9">
      <path d="M105 80 V38 M92 38 H118" stroke="#594437" stroke-width="6" stroke-linecap="round"/>
      <circle cx="105" cy="83" r="16" fill="#e6b55d" stroke="#574133" stroke-width="5"/>
      <path d="M105 83 L105 74 M105 83 L112 88" stroke="#6b4831" stroke-width="3"/>
    </g>
    """


def _background_for_scene(scene: str) -> str:
    """Draw five distinct, child-friendly environments for generated episodes."""
    if scene == "shop" or scene not in {"road", "garden", "pond", "school"}:
        return _background()
    base = """
      <defs>
        <linearGradient id="story-sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#a9dcf5"/><stop offset="1" stop-color="#f7e9bd"/>
        </linearGradient>
        <linearGradient id="story-ground" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#8ebc73"/><stop offset="1" stop-color="#5b8b58"/>
        </linearGradient>
      </defs>
      <rect width="1280" height="720" fill="url(#story-sky)"/>
      <circle cx="1080" cy="105" r="54" fill="#ffd56e"/>
      <path d="M0 430 Q180 330 360 425 T720 420 T1080 405 T1280 420 V720 H0Z"
            fill="url(#story-ground)"/>
      <path d="M0 470 Q280 440 590 470 T1280 455" fill="none" stroke="#d5c18a" stroke-width="9" opacity=".65"/>
    """
    if scene == "road":
        details = """
          <path d="M0 590 Q340 510 660 585 T1280 560 V720 H0Z" fill="#cfad78"/>
          <path d="M0 642 Q360 564 690 640 T1280 610" fill="none" stroke="#f0d69e" stroke-width="7"/>
          <g stroke="#6a4d3b" stroke-width="7">
            <path d="M120 410 V250 M1040 415 V225"/>
            <path d="M70 270 Q120 175 172 270 Q220 175 275 277" fill="#4f8c58"/>
            <path d="M980 260 Q1040 150 1110 260 Q1165 170 1210 275" fill="#4f8c58"/>
          </g>
          <g fill="#e9b77f" stroke="#76513b" stroke-width="7">
            <path d="M330 420 V295 L440 220 L550 295 V420Z"/>
            <path d="M760 430 V310 L850 250 L940 310 V430Z"/>
          </g>
          <g fill="#75a6bb" stroke="#76513b" stroke-width="5">
            <rect x="370" y="325" width="48" height="58"/><rect x="455" y="325" width="48" height="58"/>
            <rect x="800" y="335" width="44" height="55"/><rect x="875" y="335" width="44" height="55"/>
          </g>
        """
    elif scene == "garden":
        details = """
          <g>
            <path d="M150 480 V235" stroke="#76543a" stroke-width="25"/>
            <circle cx="150" cy="210" r="105" fill="#4f965d"/>
            <circle cx="80" cy="255" r="62" fill="#62a86b"/><circle cx="220" cy="250" r="66" fill="#5ba267"/>
            <path d="M1080 470 V275" stroke="#76543a" stroke-width="22"/>
            <circle cx="1080" cy="245" r="92" fill="#4a925b"/>
          </g>
          <path d="M0 520 H1280" stroke="#e8d7a6" stroke-width="7" stroke-dasharray="22 14"/>
          <g fill="#f4d46e"><circle cx="245" cy="535" r="12"/><circle cx="300" cy="570" r="14"/><circle cx="1020" cy="550" r="13"/></g>
          <g fill="#e98785"><circle cx="245" cy="535" r="5"/><circle cx="300" cy="570" r="6"/><circle cx="1020" cy="550" r="5"/></g>
          <g stroke="#f6e6c4" stroke-width="7"><path d="M0 610 H1280 M0 660 H1280"/></g>
          <g fill="#f4f0df" stroke="#725a42" stroke-width="5"><path d="M370 520 Q390 480 410 520 V575 H370Z"/><path d="M880 520 Q900 480 920 520 V575 H880Z"/></g>
        """
    elif scene == "pond":
        details = """
          <path d="M0 470 Q250 430 500 470 T1000 470 T1280 455 V720 H0Z" fill="#6bb3c7"/>
          <path d="M0 560 Q260 530 520 560 T1040 560 T1280 545" fill="none" stroke="#b8e4df" stroke-width="8"/>
          <path d="M0 650 Q270 620 560 650 T1120 640" fill="none" stroke="#b8e4df" stroke-width="6"/>
          <g fill="#4a8859"><ellipse cx="220" cy="525" rx="48" ry="13"/><ellipse cx="1040" cy="575" rx="52" ry="14"/></g>
          <g fill="#f4b8bc"><circle cx="220" cy="512" r="14"/><circle cx="205" cy="505" r="11"/><circle cx="235" cy="505" r="11"/></g>
          <g stroke="#4d8655" stroke-width="8"><path d="M80 510 Q65 420 94 382 M115 500 Q145 418 130 370 M1160 500 Q1180 420 1165 375"/></g>
          <g fill="#4d925e"><circle cx="360" cy="350" r="88"/><circle cx="1120" cy="330" r="72"/></g>
        """
    else:
        details = """
          <rect x="345" y="200" width="590" height="265" rx="12" fill="#f3d3a0" stroke="#76513b" stroke-width="9"/>
          <path d="M305 215 L640 85 L975 215Z" fill="#b75f50" stroke="#76513b" stroke-width="9"/>
          <rect x="565" y="315" width="150" height="150" fill="#7eacbd" stroke="#76513b" stroke-width="8"/>
          <g fill="#9cc8d4" stroke="#76513b" stroke-width="7">
            <rect x="395" y="255" width="88" height="84"/><rect x="797" y="255" width="88" height="84"/>
          </g>
          <path d="M565 465 V330 Q640 245 715 330 V465" fill="#8b6041" stroke="#76513b" stroke-width="8"/>
          <path d="M0 520 H1280" stroke="#f3e7b6" stroke-width="7" stroke-dasharray="20 16"/>
          <g fill="#e6bc69" stroke="#76513b" stroke-width="6"><rect x="90" y="475" width="130" height="44"/><rect x="1060" y="475" width="130" height="44"/></g>
        """
    return base + f'<g id="scene-{scene}">' + details + '</g><path d="M0 700 H1280" stroke="#4a7549" stroke-width="12"/>'


def _plant_prop(time_seconds: float, line: dict[str, Any] | None) -> str:
    """Draw the story's changing potted sapling as a visible, recurring prop."""
    if not line or line.get("scene") not in {"garden", "school"}:
        return ""
    act = str(line.get("act", "hook"))
    recovered = act in {"resolution", "reflection"}
    droop = 1.0 if not recovered else 0.15
    sway = 5.0 * math.sin(time_seconds * 1.4)
    x = 640
    leaf_y = -95 if recovered else -78
    crack = (
        '<path id="sapling-crack" d="M-40 -8 L-28 2 L-37 14" fill="none" stroke="#5f4032" stroke-width="4" stroke-linecap="round"/>'
        if act in {"clue_hunt", "discovery"} else ""
    )
    patch = (
        '<path id="sapling-repair-patch" d="M-44 -5 Q-25 -17 -4 -7 L-9 8 Q-30 14 -46 5Z" fill="#9b7855" stroke="#654936" stroke-width="3"/>'
        if act in {"teamwork", "resolution", "reflection"} else ""
    )
    leaf_left = -17.0 + sway * droop
    leaf_right = 19.0 - sway * droop
    return f"""
    <g id="story-sapling" transform="translate({x} 515)">
      <ellipse cx="0" cy="65" rx="76" ry="12" fill="#4a3b2b" opacity=".25"/>
      <path d="M-58 0 Q-67 31 -48 68 Q0 82 48 68 Q67 31 58 0Z"
            fill="#bd7650" stroke="#49372e" stroke-width="6"/>
      <ellipse cx="0" cy="1" rx="59" ry="14" fill="#66452f" stroke="#49372e" stroke-width="5"/>
      <path d="M0 0 Q-4 -28 0 -58 Q5 -77 2 -94" fill="none"
            stroke="#47784b" stroke-width="9" stroke-linecap="round"/>
      <path d="M0 -43 Q-25 -65 {leaf_left-23:.1f} {-66-droop*10:.1f}"
            fill="none" stroke="#47784b" stroke-width="7" stroke-linecap="round"/>
      <path d="M1 -59 Q25 -80 {leaf_right+22:.1f} {-78-droop*6:.1f}"
            fill="none" stroke="#47784b" stroke-width="7" stroke-linecap="round"/>
      <path d="M-5 -69 Q-37 -92 -57 {leaf_y-10:.1f} Q-36 {-105-droop*14:.1f} -8 -88Z"
            fill="#8eb45b" stroke="#456f43" stroke-width="4"/>
      <path d="M7 -76 Q33 -105 58 {leaf_y-7:.1f} Q36 {-113-droop*10:.1f} 7 -92Z"
            fill="#77a84f" stroke="#456f43" stroke-width="4"/>
      <path d="M-9 -92 Q-17 -122 -4 -139 Q15 -124 8 -94Z"
            fill="#91bc61" stroke="#456f43" stroke-width="4"/>
      {crack}
      {patch}
      <path d="M-26 13 Q0 20 27 13" fill="none" stroke="#e4b080" stroke-width="3" opacity=".75"/>
    </g>
    """


def _shop_counter() -> str:
    return """
        <g id="shop-counter">
          <path d="M620 482 H1210 L1232 513 H595Z" fill="#ba855b"
                stroke="#4b3529" stroke-width="7"/>
          <rect x="600" y="506" width="620" height="158" rx="6" fill="url(#counter)"
                stroke="#4b3529" stroke-width="8"/>
          <path d="M615 526 H1205 M615 640 H1205" stroke="#d5a16c" stroke-width="5" opacity=".65"/>
          <path d="M700 514 V655 M1120 514 V655" stroke="#5f4032" stroke-width="5" opacity=".45"/>
        </g>
    """


def _speech_bubble(line: dict[str, Any] | None) -> str:
    # Bengali text is drawn with Pillow/RAQM after SVG rasterization for proper shaping.
    return ""


def build_svg(
    time_seconds: float,
    dialogue: list[dict[str, Any]],
    width: int = WIDTH,
    height: int = HEIGHT,
) -> str:
    """Build a complete landscape frame for the six-shot Bengali cartoon story."""
    t = max(0.0, float(time_seconds))
    active_line = next(
        (line for line in dialogue if float(line.get("start", 0.0)) <= t < float(line.get("end", 0.0))),
        None,
    )
    scene_line = next(
        (line for line in reversed(dialogue) if float(line.get("start", 0.0)) <= t),
        None,
    )
    scene = str(scene_line.get("scene", "shop")) if scene_line else "shop"
    shot = shot_for_time(t, dialogue)
    boy_pose = character_pose("boy", t, dialogue)
    uncle_pose = character_pose("shopkeeper", t, dialogue)
    camera_state = camera_pose(t, dialogue)
    camera_scale, camera_pan = camera_state["zoom"], camera_state["pan"]
    handover_line = _beat_line(dialogue, "handover")
    packet = ""
    handover_arm = ""
    boy_reach = ""
    held_packet = ""
    if handover_line and t >= float(handover_line["start"]):
        start, end = float(handover_line["start"]), float(handover_line["end"])
        progress = _clamp((t - start) / max(1.0, (end - start) * 0.85), 0.0, 1.0)
        eased = progress * progress * (3.0 - 2.0 * progress)
        packet_x = 835.0 - 350.0 * eased
        packet_y = 461.0 - 5.0 * math.sin(eased * math.pi)
        if progress < 0.96:
            handover_arm = f'''
            <g id="uncle-handover-arm">
              <path d="M895 430 Q{(895+packet_x+24)/2:.1f} 420 {packet_x+24:.1f} {packet_y:.1f}"
                    fill="none" stroke="#342a29" stroke-width="21" stroke-linecap="round"/>
              <path d="M895 430 Q{(895+packet_x+24)/2:.1f} 420 {packet_x+24:.1f} {packet_y:.1f}"
                    fill="none" stroke="#e4b18b" stroke-width="14" stroke-linecap="round"/>
              <ellipse cx="{packet_x+24:.1f}" cy="{packet_y:.1f}" rx="11" ry="10"
                       fill="#e4b18b" stroke="#342a29" stroke-width="3"/>
            </g>'''
        packet = f'''
        <g id="biscuit-packet" transform="translate({packet_x:.1f} {packet_y:.1f})">
          <path d="M-29 -18 Q0 -28 29 -18 L25 20 Q0 28 -25 20Z"
                fill="#edc66b" stroke="#49342c" stroke-width="4"/>
          <path d="M-18 -6 H18 M-15 5 H15" stroke="#a36e40" stroke-width="4"/>
          <circle cx="0" cy="-15" r="5" fill="#fff1bf"/>
        </g>'''
        if progress > 0.48:
            hand_x = packet_x - 25.0
            boy_reach = f'''
            <g id="boy-receiving-arm">
              <path d="M444 425 Q{(444+hand_x)/2:.1f} 415 {hand_x:.1f} {packet_y:.1f}"
                    fill="none" stroke="#342a29" stroke-width="19" stroke-linecap="round"/>
              <path d="M444 425 Q{(444+hand_x)/2:.1f} 415 {hand_x:.1f} {packet_y:.1f}"
                    fill="none" stroke="#efaa74" stroke-width="12" stroke-linecap="round"/>
              <ellipse cx="{hand_x:.1f}" cy="{packet_y:.1f}" rx="10" ry="10"
                       fill="#efaa74" stroke="#342a29" stroke-width="3"/>
            </g>'''
        if progress >= 0.96:
            held_packet = f'''
            <g id="boy-held-biscuit" transform="translate(477 457)">
              <path d="M-25 -16 Q0 -24 25 -16 L22 17 Q0 23 -22 17Z"
                    fill="#edc66b" stroke="#49342c" stroke-width="4"/>
              <path d="M-15 -5 H15 M-13 5 H13" stroke="#a36e40" stroke-width="3"/>
            </g>'''
    camera = f'translate({640+camera_pan:.1f} 360) scale({camera_scale:.3f}) translate(-640 -360)'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{int(width)}" height="{int(height)}"
        viewBox="0 0 1280 720" role="img" aria-label="Original Bengali 2D village-shop cartoon">
      {_background_for_scene(scene)}
      <g id="animated-shot" data-shot="{shot}" transform="{camera}">
        {_plant_prop(t, scene_line)}
        {_shopkeeper(t, uncle_pose)}
        {_shop_counter() if scene == "shop" else ""}
        {handover_arm}
        {packet}
        {_boy(t, boy_pose)}
        {boy_reach}
        {held_packet}
        {_speech_bubble(active_line)}
      </g>
      <rect x="0" y="623" width="1280" height="97" fill="#30231f" opacity=".25"/>
      <path d="M0 623 H1280" stroke="#f1dbb2" stroke-width="2" opacity=".45"/>
      <rect x="0" y="0" width="1280" height="720" fill="none" stroke="#49372e" stroke-width="10"/>
    </svg>"""
