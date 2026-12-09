from __future__ import annotations

import math
from html import escape
from typing import Any

WIDTH = 1280
HEIGHT = 720
DURATION = 20.0


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def shot_for_time(time_seconds: float) -> str:
    """Return the deterministic camera composition for an episode timestamp."""
    t = _clamp(float(time_seconds), 0.0, DURATION - 1e-6)
    if t < 4.0:
        return "wide_shop"
    if t < 8.0:
        return "two_shot"
    return "close_up"


def camera_pose(time_seconds: float) -> dict[str, float]:
    """Smoothly reframe between story beats instead of holding a static crop."""
    t = _clamp(float(time_seconds), 0.0, DURATION - 1e-6)
    if t < 4.0:
        p = t / 4.0
        eased = p * p * (3.0 - 2.0 * p)
        return {"zoom": 1.0 + 0.045 * eased, "pan": -12.0 + 24.0 * eased}
    if t < 8.0:
        p = (t - 4.0) / 4.0
        eased = p * p * (3.0 - 2.0 * p)
        return {"zoom": 1.065 + 0.085 * eased, "pan": 12.0 - 22.0 * eased}
    p = _clamp((t - 8.0) / 5.8, 0.0, 1.0)
    eased = p * p * (3.0 - 2.0 * p)
    return {"zoom": 1.15 + 0.09 * eased, "pan": -10.0 - 12.0 * eased}


def character_pose(
    name: str,
    time_seconds: float,
    dialogue: list[dict[str, Any]],
) -> dict[str, Any]:
    """Calculate a reusable puppet pose; mouth motion follows generated voice timing."""
    t = max(0.0, float(time_seconds))
    active = next(
        (
            line for line in dialogue
            if line.get("speaker") == name
            and float(line.get("start", 0.0)) <= t < float(line.get("end", 0.0))
        ),
        None,
    )
    phase = 0.0 if name == "boy" else 1.25
    walk_amount = _clamp(1.0 - t / 1.8, 0.0, 1.0) if name == "boy" else 0.0
    wave = math.sin(t * 8.6 + phase)
    arm_angle = (-20.0 if name == "boy" else -10.0) + 19.0 * wave
    if active:
        arm_angle += -20.0 if name == "boy" else 10.0
    if name == "shopkeeper" and t >= 8.0:
        arm_angle = -42.0 + 8.0 * math.sin(t * 4.8)
    blink_phase = (t + (0.7 if name == "shopkeeper" else 0.0)) % 3.8
    leg_swing = 17.0 * walk_amount * math.sin(t * 12.5)
    if walk_amount < 0.01:
        leg_swing = 3.0 * math.sin(t * 3.4 + phase)
    return {
        "mouth": "open" if active else "closed",
        "arm_angle": round(arm_angle, 2),
        "head_tilt": round(3.6 * math.sin(t * 2.1 + phase), 2),
        "body_bob": round(4.0 * walk_amount * math.sin(t * 12.5 + 0.4) + 3.0 * math.sin(t * 4.6 + phase), 2),
        "leg_swing": round(leg_swing, 2),
        "walk_amount": round(walk_amount, 3),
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
    boy_x = 270.0 + 135.0 * _clamp(t / 1.8, 0.0, 1.0)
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
    return f"""
    <g id="boy-rig" transform="translate({boy_x:.2f} {610+bob:.2f}) scale(1.10)">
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
    handover = t >= 8.0
    return f"""
    <g id="shopkeeper-rig" transform="translate(850 {610+bob:.2f}) scale(1.13)">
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
      <text x="640" y="98" text-anchor="middle" font-family="Noto Sans Bengali, sans-serif"
            font-size="39" font-weight="bold" fill="#fff1d1">মায়ের দোয়া দোকান</text>
    </g>
    <g opacity=".9">
      <path d="M105 80 V38 M92 38 H118" stroke="#594437" stroke-width="6" stroke-linecap="round"/>
      <circle cx="105" cy="83" r="16" fill="#e6b55d" stroke="#574133" stroke-width="5"/>
      <path d="M105 83 L105 74 M105 83 L112 88" stroke="#6b4831" stroke-width="3"/>
    </g>
    """


def _speech_bubble(line: dict[str, Any] | None) -> str:
    if not line:
        return ""
    who = line.get("speaker")
    text = escape(str(line.get("bubble", "")))
    if not text:
        return ""
    x = 245 if who == "boy" else 760
    anchor = x + 185
    return f"""
    <g id="speech-bubble">
      <path d="M{x} 198 Q{x} 175 {x+26} 175 H{x+350} Q{x+375} 175 {x+375} 201
               V253 Q{x+375} 278 {x+350} 278 H{anchor+12} L{anchor-5} 301 L{anchor-8} 278
               H{x+26} Q{x} 278 {x} 253Z"
            fill="#fff9eb" stroke="#4a342b" stroke-width="5" stroke-linejoin="round"/>
      <text x="{x+188}" y="241" text-anchor="middle" font-family="Noto Sans Bengali, sans-serif"
            font-size="26" font-weight="bold" fill="#392a27">{text}</text>
    </g>
    """


def build_svg(
    time_seconds: float,
    dialogue: list[dict[str, Any]],
    width: int = WIDTH,
    height: int = HEIGHT,
) -> str:
    """Build one complete landscape SVG frame with two reusable animated character rigs."""
    t = _clamp(float(time_seconds), 0.0, DURATION)
    shot = shot_for_time(t)
    boy_pose = character_pose("boy", t, dialogue)
    uncle_pose = character_pose("shopkeeper", t, dialogue)
    active_line = next(
        (
            line for line in dialogue
            if float(line.get("start", 0.0)) <= t < float(line.get("end", 0.0))
        ),
        None,
    )
    camera_state = camera_pose(t)
    camera_scale = camera_state["zoom"]
    camera_pan = camera_state["pan"]
    packet = ""
    handover_arm = ""
    boy_reach = ""
    if t >= 9.05:
        progress = _clamp((t - 9.05) / 3.75, 0.0, 1.0)
        eased = progress * progress * (3.0 - 2.0 * progress)
        packet_x = 840.0 - 280.0 * eased
        packet_y = 463.0 - 5.0 * math.sin(eased * math.pi)
        handover_arm = f'''
        <g id="uncle-handover-arm">
          <path d="M895 455 Q{(895+packet_x+25)/2:.1f} 431 {packet_x+25:.1f} {packet_y:.1f}"
                fill="none" stroke="#342a29" stroke-width="21" stroke-linecap="round"/>
          <path d="M895 455 Q{(895+packet_x+25)/2:.1f} 431 {packet_x+25:.1f} {packet_y:.1f}"
                fill="none" stroke="#e4b18b" stroke-width="14" stroke-linecap="round"/>
          <ellipse cx="{packet_x+25:.1f}" cy="{packet_y:.1f}" rx="11" ry="10"
                   fill="#e4b18b" stroke="#342a29" stroke-width="3"/>
        </g>'''
        packet = f'''
        <g id="biscuit-packet" transform="translate({packet_x:.1f} {packet_y:.1f})">
          <path d="M-29 -18 Q0 -28 29 -18 L25 20 Q0 28 -25 20Z"
                fill="#edc66b" stroke="#49342c" stroke-width="4"/>
          <path d="M-18 -6 H18 M-15 5 H15" stroke="#a36e40" stroke-width="4"/>
          <circle cx="0" cy="-15" r="5" fill="#fff1bf"/>
        </g>'''
        if progress > 0.58:
            hand_x = packet_x - 24.0
            boy_reach = f'''
            <g id="boy-receiving-arm">
              <path d="M444 466 Q{(444+hand_x)/2:.1f} 430 {hand_x:.1f} {packet_y:.1f}"
                    fill="none" stroke="#342a29" stroke-width="19" stroke-linecap="round"/>
              <path d="M444 466 Q{(444+hand_x)/2:.1f} 430 {hand_x:.1f} {packet_y:.1f}"
                    fill="none" stroke="#efaa74" stroke-width="12" stroke-linecap="round"/>
              <ellipse cx="{hand_x:.1f}" cy="{packet_y:.1f}" rx="10" ry="10"
                       fill="#efaa74" stroke="#342a29" stroke-width="3"/>
            </g>'''
    camera = (
        f'translate({640+camera_pan:.1f} 360) scale({camera_scale:.3f}) '
        f'translate(-640 -360)'
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{int(width)}" height="{int(height)}"
        viewBox="0 0 1280 720" role="img" aria-label="Original Bengali 2D village-shop cartoon">
      {_background()}
      <g id="animated-shot" data-shot="{shot}" transform="{camera}">
        {_shopkeeper(t, uncle_pose)}
        <g id="shop-counter">
          <path d="M620 482 H1210 L1232 513 H595Z" fill="#ba855b"
                stroke="#4b3529" stroke-width="7"/>
          <rect x="600" y="506" width="620" height="158" rx="6" fill="url(#counter)"
                stroke="#4b3529" stroke-width="8"/>
          <path d="M615 526 H1205 M615 640 H1205" stroke="#d5a16c" stroke-width="5" opacity=".65"/>
          <path d="M700 514 V655 M1120 514 V655" stroke="#5f4032" stroke-width="5" opacity=".45"/>
        </g>
        {handover_arm}
        {packet}
        {_boy(t, boy_pose)}
        {boy_reach}
        {_speech_bubble(active_line)}
      </g>
      <rect x="0" y="0" width="1280" height="720" fill="none" stroke="#49372e" stroke-width="10"/>
    </svg>"""
