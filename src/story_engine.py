from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOPICS = ROOT / "config" / "topics.json"


@dataclass
class Scene:
    number: int
    visual_prompt: str
    caption: str
    narration: str
    seconds: int = 5


@dataclass
class Episode:
    title: str
    description: str
    tags: list[str]
    hook: str
    scenes: list[Scene]


def build_episode(topic: str) -> Episode:
    title = topic.rstrip("?")
    hook = f"What if {title.lower()}? The answer is stranger than you think."
    scenes = [
        Scene(1, "black ocean, distant blue planet, eclipse glow, cinematic science documentary", hook, hook),
        Scene(2, "scientists in a dark observatory watching impossible readings, blue monitors", "THE FIRST 24 HOURS", "At first, the world would not notice the change. Then the oceans would begin to move."),
        Scene(3, "giant tidal wave under a violet sky, city lights reflected in floodwater", "THE PLANET RESPONDS", "Tides, weather, and coastlines would enter a new rhythm, pushing millions of people toward higher ground."),
        Scene(4, "lone astronaut looking at Earth through a spacecraft window, red warning lights", "NOTHING STAYS NORMAL", "The frightening part is not the disaster. It is how quickly normal life would become unfamiliar."),
        Scene(5, "quiet futuristic city under stars, emergency lights fading, hopeful blue dawn", "A NEW QUESTION", "Humanity would adapt, but every generation afterward would remember the day the sky changed."),
        Scene(6, "dark starfield with glowing eclipse ring and minimal futuristic typography", "FOLLOW FOR THE NEXT FILE", "That was Future Files: one impossible question, one cinematic answer."),
    ]
    description = f"{hook}\n\nA speculative Future Files episode about {title.lower()}. This is an original fictional scenario created for entertainment and discussion.\n\n#FutureFiles #WhatIf #FutureScience"
    tags = ["future files", "what if", "speculative science", "future scenarios", "AI storytelling", "science fiction"]
    return Episode(title=title, description=description, tags=tags, hook=hook, scenes=scenes)


def save_episode(topic: str, out: Path) -> Episode:
    episode = build_episode(topic)
    out.write_text(json.dumps({"title": episode.title, "description": episode.description, "tags": episode.tags, "hook": episode.hook, "scenes": [asdict(s) for s in episode.scenes]}, indent=2) + "\n")
    return episode


if __name__ == "__main__":
    data = json.loads(TOPICS.read_text())
    topic = random.choice(data["topics"])
    episode = save_episode(topic, ROOT / "artifacts" / "episode.json")
    print(episode.title)
