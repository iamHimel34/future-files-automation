from __future__ import annotations

import json
import os
import random
from dataclasses import asdict, dataclass
from pathlib import Path

from llm_story import try_generate_episode

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
TOPICS = ROOT / "config" / "topics.json"


@dataclass
class Scene:
    number: int
    visual_prompt: str
    caption: str
    narration: str
    short_narration: str = ""
    seconds: int = 6


@dataclass
class Episode:
    title: str
    description: str
    tags: list[str]
    hook: str
    scenes: list[Scene]
    generation_mode: str = "template"


def build_preview(topic: str) -> Episode:
    """Create an original, clearly fictional three-story preview when the free LLM is unavailable."""
    rows = [
        (
            "Apartment corridor, late-night delivery, rain-slick glass, package outside the wrong door, illustrated cinematic suspense",
            "THE WRONG DOOR",
            "At 11:48 on a Thursday, my delivery app sent me to apartment 4C with a paper bag that felt much heavier than dinner. The building was almost empty, and the lobby directory had no 4C listed. I called the number on the order. A woman answered in a whisper and said, 'Please leave it by the stairs. Don't knock.' Then the call ended. I could have left. Instead, I checked the label again. It had my own name, spelled correctly, though I had never ordered anything. The bag was warm through the paper, and something inside tapped once against the container. I set it on the landing and took a photo for the app. In the picture, the apartment door behind it was open a few inches. In front of me, it was shut. I looked up. The hall light above 4C clicked off, one fixture at a time, moving toward the stairs.",
            "The delivery label had my name, and the dark hallway seemed to be moving toward me.",
            "I ran downstairs and showed the photo to the night manager. He recognized the door immediately: 4C had been sealed since a pipe burst months earlier. He let me watch the lobby camera. The recording showed me entering alone, carrying an empty bag. I said the order was real and opened the app. The restaurant had no record of it. While we argued, the elevator chimed. Its display showed floor four, even though the car was still at the lobby. The doors opened on an empty cabin. On the floor sat the same paper bag, dry now, with the receipt facing up. My name was still printed on it. Under the total, someone had added a note in blue ink: 'You forgot the sauce.' The manager called building security. I backed into the street and waited for the lift to close. It didn't. The next morning, the app sent me a customer rating request for that order.",
            "The lobby camera showed an empty bag, but the elevator returned with the receipt.",
        ),
        (
            "Empty roadside motel room, rain against a window, old room key on a desk, blue neon, illustrated 2D story scene",
            "A KEY FOR ROOM NINE",
            "I worked the overnight desk at a roadside motel where most guests arrived after midnight and left before breakfast. One stormy evening, a man called from the parking lot and asked whether room nine was still available. I told him it was closed for repairs. He thanked me and hung up. A minute later, the desk bell rang behind me. A brass key rested on the counter, tagged ROOM 9. I checked the lobby camera; I was alone. The key cabinet was locked, and the master ring was still on my belt. I placed the key in an envelope and wrote the time across the seal. At 2:10, the phone rang again. This time, a child asked if I could turn on the light. I asked which room. The child said, 'The one where you left the key.' Then the line went quiet. Through the office window, room nine's curtains glowed yellow, though the building's power had been cut on that side.",
            "I watched the dark motel room light up, and nobody was supposed to have a key.",
            "I called the owner, who told me to stay in the office and wait for the electrician. We watched the room-nine camera together. The door never opened. Still, the curtains shifted as if someone had crossed behind them. When the electrician arrived, he found the room empty and the breaker untouched. The sealed envelope was still on my desk, but the key was gone. I checked the camera footage again. At 2:11, I walked out of the office, crossed the lot, and unlocked room nine. I had no memory of leaving my chair. The recording showed me standing in the doorway for almost a minute, listening. Then I stepped backward and shut the door. We went to the room. On the bed lay a dry child-sized raincoat, neatly folded, with a brass key in its pocket. I quit before sunrise. Years later, I still avoid motel room numbers that end in nine. The owner mailed me the camera still. In the background, the office chair was empty.",
            "The footage showed me opening room nine while I was still watching from the office.",
        ),
        (
            "Suburban house hallway, house-sitter beside an unanswered landline, upstairs door ajar, warm lamp and deep shadows, illustrated",
            "THE HOUSE-SITTING RULE",
            "My aunt left me one rule while I watched her house: if the upstairs landline rang, let it stop. The phone had been disconnected for years, but she still wrote the rule on a yellow note by the kitchen. On my second night, it rang at 12:26. I nearly laughed. Then I heard a second ring from somewhere upstairs. The handset downstairs had not moved. I texted my aunt. The message stayed undelivered. I went to the front door and found the chain latched from the inside, just as I had left it. The upstairs ring stopped. A moment later, my phone buzzed with a voicemail from my aunt's number. It was only six seconds long: a quiet breath, then my own voice saying, 'Don't go up there.' I replayed it. The voice sounded tired, like it had been recorded after a long day. From the landing came one slow creak. The house had been empty when I arrived.",
            "An unplugged phone rang upstairs, then my own voice warned me to stay downstairs.",
            "I slept in the car and called my aunt at sunrise. She said she had never left a note. When I returned with her, the yellow paper was gone. The upstairs phone was still unplugged, its cord coiled on the floor. We checked the voicemail together. It had vanished from my phone. My aunt blamed a sleepwalking dream until she opened the closet. Her old answering machine was inside, powered off, with a fresh cassette turning slowly behind its window. She unplugged it again. The tape stopped. At home that night, I copied the six-second message from a cloud backup and sent it to her. She listened once, then called me back. The recording was clearer now. Between the breathing and the warning, there was a faint house chime. My aunt went silent. She told me that chime had been removed when the upstairs door was replaced, years before I was born. I asked why the voice sounded like mine. She said she didn't know. The next morning, my phone showed a new voicemail from her number.",
            "The old answering machine stopped, but the next morning my phone rang again.",
        ),
    ]
    followup_art = [
        ("Apartment elevator at floor four, security monitor showing an empty hallway, paper bag on tile", "THE BAG RETURNED"),
        ("Motel security office with a glowing monitor, empty chair, room-nine key on desk", "THE OFFICE WAS EMPTY"),
        ("House closet with an old answering machine, cassette turning in shadow", "THE PHONE RANG AGAIN"),
    ]
    scenes = []
    for story_index, row in enumerate(rows):
        visual, caption, narration, short, payoff, payoff_short = row
        next_visual, next_caption = followup_art[story_index]
        scenes.append(Scene(number=story_index * 2 + 1, visual_prompt=visual, caption=caption,
                            narration=narration, short_narration=short, seconds=6))
        scenes.append(Scene(number=story_index * 2 + 2, visual_prompt=next_visual, caption=next_caption,
                            narration=payoff, short_narration=payoff_short, seconds=6))
    title = topic.strip() or "Three Unsettling Night Stories"
    description = (
        "Three original fictional suspense stories about strange late-night deliveries, a motel room, "
        "and a house with one rule. Which detail would make you leave first: the delivery receipt, "
        "the empty room, or the upstairs phone? These are invented stories, not reports of real events."
    )
    tags = ["future files", "fictional horror stories", "scary stories", "suspense stories",
            "late night stories", "first person fiction"]
    hook = "The delivery label had my name, but I had never ordered anything."
    return Episode(title, description, tags, hook, scenes)


def save_episode(topic: str, out: Path) -> Episode:
    out.parent.mkdir(parents=True, exist_ok=True)
    if os.getenv("PREVIEW_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}:
        print("Preview mode enabled; using the authored original story for a deterministic review render.")
        generated = None
    else:
        generated = try_generate_episode(topic)
    if generated is not None:
        description = str(generated.get("description", "")).strip()
        fiction_note = (
            "These are original fictional suspense stories told in first person; "
            "they are not reports of real events."
        )
        if "fiction" not in description.lower():
            description = f"{description}\n\n{fiction_note}".strip()
        tags = [str(tag).strip() for tag in generated.get("tags", []) if str(tag).strip()]
        tags.extend([
            "future files", "fictional horror stories", "scary stories",
            "first person horror", "suspense stories", "after dark stories",
        ])
        episode = Episode(
            title=generated["title"].strip(),
            description=description,
            tags=list(dict.fromkeys(tags))[:12],
            hook=generated["hook"].strip(),
            scenes=[
                Scene(
                    number=index,
                    visual_prompt=row["visual_prompt"].strip(),
                    caption=row["caption"].strip(),
                    narration=row["narration"].strip(),
                    short_narration=row["short_narration"].strip(),
                    seconds=6,
                )
                for index, row in enumerate(generated["scenes"], start=1)
            ],
            generation_mode="openrouter",
        )
    else:
        episode = build_preview(topic)

    out.write_text(
        json.dumps({
            "title": episode.title,
            "description": episode.description,
            "tags": episode.tags,
            "hook": episode.hook,
            "generation_mode": episode.generation_mode,
            "scenes": [asdict(scene) for scene in episode.scenes],
        }, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return episode


if __name__ == "__main__":
    data = json.loads(TOPICS.read_text(encoding="utf-8"))
    manifests = sorted(ARTIFACTS.glob("20????????T??????Z.json"))
    if manifests:
        manifest = json.loads(manifests[-1].read_text(encoding="utf-8"))
        topic = manifest.get("topic") or random.choice(data["topics"])
    else:
        topic = random.choice(data["topics"])
    episode = save_episode(topic, ARTIFACTS / "episode.json")
    print(f"Premise: {topic}")
    print(f"Episode: {episode.title}")
    print(f"Generation mode: {episode.generation_mode}")
