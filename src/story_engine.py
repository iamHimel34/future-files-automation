from __future__ import annotations

import json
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
    """Create a clearly labelled local preview when the free LLM endpoint is unavailable."""
    rows = [
        (
            "Empty roadside motel reception at 2 a.m., one desk lamp on, rain on the glass doors, realistic cinematic photography",
            "THE ROOM WAS BOOKED",
            "I was covering the night desk at a nearly empty roadside motel. At 1:40 a.m., a guest asked for a room key, but the reservation screen showed that the room had been closed for repairs all week.",
            "I handed over the key, then noticed the guest had already signed the register in handwriting I recognized.",
        ),
        (
            "Quiet motel corridor with a single open doorway, warm light at the far end, no visible people, cinematic suspense photograph",
            "NO ONE CHECKED IN",
            "I checked the security monitor. The corridor outside that room was empty, and the front door camera showed nobody entering. The key was still missing from the hook beside my desk.",
            "At sunrise, the room was locked from the inside. The bed had not been touched, but a second key was waiting on the pillow.",
        ),
        (
            "Apartment building hallway with a long row of closed doors, dim ceiling light and polished floor, realistic night photography",
            "THE FOOTSTEPS STOPPED",
            "I lived on the seventh floor and knew the building's usual sounds. One night, footsteps climbed the stairs slowly, stopped outside my door, and stayed there long enough for the hallway light to switch off.",
            "I looked through the peephole. The corridor was empty, but the elevator display showed that it was travelling upward from the ground floor.",
        ),
        (
            "Apartment elevator doors opening onto an empty dim hallway, floor indicator glowing, moody realistic photography",
            "THE ELEVATOR WAS EMPTY",
            "I waited until morning to tell the building manager. He checked the lift log and found no trip to my floor that night. Then he showed me the maintenance note: the elevator had been disconnected before midnight.",
            "The next evening, someone slid a folded note under my door. It only said, 'You left the hallway light on.'",
        ),
        (
            "Small all-night diner beside a dark highway, one booth illuminated, empty road outside in mist, cinematic realistic photography",
            "THE LAST CUSTOMER",
            "I was closing a diner when a customer in the corner booth asked what time the last bus passed. I told him there had not been a bus on that road for years.",
            "He nodded, left exact change on the table, and walked toward the highway. The receipt printer then produced a ticket dated tomorrow.",
        ),
        (
            "Close-up of a paper receipt on an empty diner counter beside a switched-off lamp, dark window reflection, cinematic macro photograph",
            "THE DATE WAS TOMORROW",
            "I called the number printed at the bottom of the ticket. It belonged to the diner. When I turned around, the booth was clean and the front door was still locked.",
            "I kept the receipt. It was the only explanation I had, and by morning the date printed on it had become today.",
        ),
    ]
    scenes = [
        Scene(number=index, visual_prompt=visual, caption=caption, narration=narration,
              short_narration=short, seconds=6)
        for index, (visual, caption, narration, short) in enumerate(rows, start=1)
    ]
    title = topic.strip() or "Three Unsettling Night Stories"
    description = (
        "A preview of three original fictional suspense stories told in first person. "
        "These are invented stories for entertainment, not reports of real events. "
        "Which moment would have made you leave first?\n\n"
        "#FutureFiles #FictionalHorror #ScaryStories #AfterDark"
    )
    tags = [
        "future files", "fictional horror stories", "scary stories",
        "first person horror", "suspense stories", "after dark stories",
    ]
    return Episode(title, description, tags, scenes[0].narration, scenes)


def save_episode(topic: str, out: Path) -> Episode:
    out.parent.mkdir(parents=True, exist_ok=True)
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
