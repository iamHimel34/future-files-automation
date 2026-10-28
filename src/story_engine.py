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


def category_for(topic: str) -> str:
    value = topic.lower()
    if any(word in value for word in ("ocean", "underwater", "under the sea", "undersea")):
        return "ocean"
    if any(word in value for word in ("robot", "human signal", "last message", "final message", "signal from mars")):
        return "signal"
    if "bangladesh" in value or "2100" in value:
        return "future-city"
    if "sleep" in value or "dream" in value:
        return "sleep"
    if any(word in value for word in ("moon", "mars", "earth", "planet", "space", "astronaut", "star")):
        return "space"
    return "speculative"


def make_hook(topic: str) -> str:
    premise = topic.strip().rstrip("?").strip()
    if premise.lower().startswith("what if "):
        return f"{premise}? The first surprise would not be the discovery itself; it would be what happens next."
    return (
        f"Imagine {premise[0].lower() + premise[1:]}. "
        "The first surprise would be the problem nobody planned for."
    )


def build_episode(topic: str) -> Episode:
    title = topic.strip().rstrip("?").strip()
    hook = make_hook(title)
    kind = category_for(title)

    # These topic-aware story arcs are intentionally speculative, not factual claims.
    if kind == "ocean":
        rows = [
            ("Aerial view of a vast underwater habitat beneath a deep blue ocean, cinematic push-in", "A CITY BELOW THE WAVES", hook),
            ("Subsea research habitat with glowing windows, people moving through a pressurized corridor", "THE FIRST 24 HOURS", "The first residents would learn that every ordinary routine depends on pressure seals, reliable power, and carefully recycled air."),
            ("Underwater engineers inspecting a transparent viewing dome as a distant storm darkens the sea", "THE OCEAN PUSHES BACK", "A storm above could turn a calm working day into a systems test, while currents carry debris past the habitat."),
            ("Close-up of a leaking pipe sensor and engineers checking a glowing control panel, tense blue lighting", "ONE SMALL FAILURE", "The real danger would be a chain of small failures: a sensor missed, a repair delayed, or a backup system running low."),
            ("Warm lights inside a community greenhouse and hydroponic garden under the ocean, slow cinematic pan", "LIFE FINDS A WAY", "Food gardens, shared workshops, and strict maintenance routines could make the settlement feel less like a station and more like home."),
            ("Wide underwater habitat at dawn with shafts of sunlight reaching the ocean floor, hopeful cinematic pull-back", "THE FUTURE FILE", "The lasting breakthrough would not be escaping the ocean; it would be learning how to live with a world that never stops moving.")
        ]
    elif kind == "signal":
        rows = [
            ("Lonely exploration robot on a red planet beneath an immense star field, slow dramatic push-in", "A SIGNAL IN THE DARK", hook),
            ("Robot antenna turning toward a distant signal while its screen fills with an unfamiliar repeating waveform", "SOMETHING ANSWERS", "At first, the machine would classify the sound as interference, then detect a pattern too consistent to ignore."),
            ("Close-up of a robotic hand sorting dusty communication modules beside a damaged antenna", "FOLLOW THE PATTERN", "Each repeated pulse would offer a new clue, but the source could be far away, years old, or only a machine echo."),
            ("A small rover crossing a rocky ridge toward an abandoned communications tower, long shadows", "THE COST OF KNOWING", "Following it would drain battery power and time, forcing the robot to choose between the mission and preserving its own systems."),
            ("Robot looking out from a ridge at a vast empty alien landscape, quiet cinematic wide shot", "NO EASY ANSWER", "The discovery might reveal no living sender at all—only evidence that someone, somewhere, once tried to be heard."),
            ("Tiny radio dish under a star-filled sky sending a narrow blue beam into space, slow pull-back", "KEEP LISTENING", "That is the mystery Future Files follows: when a signal finally reaches us, what will we understand—and what will remain unknown?")
        ]
    elif kind == "future-city":
        rows = [
            ("Futuristic Dhaka skyline along the Buriganga at sunrise, elevated transit and green rooftops, cinematic aerial view", "BANGLADESH, 2100", hook),
            ("Bangladesh neighborhood with shaded walkways, rooftop gardens, electric buses, and flood-adaptive streets", "A DIFFERENT DAILY LIFE", "The future would be shaped by everyday systems: safer transport, cleaner power, resilient homes, and services that reach more people."),
            ("Riverfront district with floodable parks, water sensors, and elevated pedestrian bridges during monsoon rain", "LIVING WITH WATER", "With heavier pressure on rivers and coastlines, design choices would decide which neighborhoods recover quickly after extreme weather."),
            ("Community microgrid and solar rooftops powering a busy market at dusk, realistic documentary composition", "POWER THAT HOLDS", "Local energy storage and dependable public infrastructure could keep clinics, schools, and markets operating through difficult days."),
            ("Young engineers and residents working together in a bright civic innovation lab, warm hopeful lighting", "PEOPLE BUILD THE FUTURE", "Technology alone would not solve everything; the biggest gains would come when communities help decide what gets built and who benefits."),
            ("Wide Dhaka skyline under a clear evening sky, river reflections and soft lights, cinematic pull-back", "THE NEXT CHAPTER", "A better 2100 would not arrive automatically. It would be built through thousands of decisions made long before that year.")
        ]
    elif kind == "sleep":
        rows = [
            ("Quiet bedroom at night with a person looking out at a city skyline, moonlight, slow push-in", "WHEN SLEEP DISAPPEARS", hook),
            ("Busy early-morning city with tired commuters and soft sunrise light, cinematic tracking shot", "THE FIRST DAY", "At first, people might gain extra hours, but attention, mood, and decision-making would become harder to manage as fatigue builds."),
            ("Laboratory clock beside blinking monitors and a researcher reviewing changing focus-test results", "THE BODY KEEPS SCORE", "Without recovery, small mistakes could spread through classrooms, hospitals, transport, and workplaces before anyone understands the pattern."),
            ("Empty late-night train platform with a worker struggling to focus, moody overhead lighting", "A FRAGILE ROUTINE", "The challenge would not simply be staying awake; it would be keeping complex systems reliable when every person is running low."),
            ("Community center at dawn with people resting in quiet pods and sunlight entering windows", "ADAPT OR FALL BEHIND", "Society would need to rethink schedules and build safer rhythms, rather than pretending that more waking hours automatically mean more progress."),
            ("Sunrise over a calm city skyline as apartment lights fade, cinematic wide shot", "REST STILL MATTERS", "This speculative scenario asks a simple question: if time became easier to fill, would we remember what our minds need to function?")
        ]
    elif kind == "space":
        rows = [
            ("Earth and a distant moon or planet framed through a spacecraft window, slow cinematic push-in", "A COSMIC WHAT-IF", hook),
            ("Astronomers in a dark observatory comparing bright orbital images and unexplained readings", "THE FIRST CLUE", "The first response would be careful measurement: teams would repeat observations, compare instruments, and check whether the signal could be an error."),
            ("Planetary surface or orbital scene with shifting shadows and a vast scale, slow sweeping camera move", "THE WORLD REACTS", "As evidence grows, the discovery would reshape plans and expectations, but unanswered questions would matter as much as the first headline."),
            ("Mission control screens glowing as a flight team discusses a changing orbital model", "THE HARD CHOICE", "Every decision would involve trade-offs between time, limited resources, and the risk of acting before the evidence is strong enough."),
            ("Silhouette of a scientist watching a planet rise above a horizon, hopeful blue lighting", "A NEW PERSPECTIVE", "The greatest change might be human: familiar assumptions would become testable ideas, and cooperation would matter more than quick certainty."),
            ("Wide star field with a luminous planetary horizon, elegant cinematic pull-back", "KEEP QUESTIONING", "Future Files explores imagined possibilities, not predictions. The point is to follow each consequence and ask what we would do next.")
        ]
    else:
        rows = [
            ("Mysterious cinematic landscape connected to the episode premise, atmospheric light, slow push-in", "ONE IMPOSSIBLE QUESTION", hook),
            ("Researchers studying an unusual clue on a large display in a dim modern lab", "THE FIRST SIGN", "The first clue would look small enough to dismiss, until separate observations begin pointing toward the same unexpected explanation."),
            ("A changing city or natural landscape showing the premise's consequences, dramatic wide shot", "THE CONSEQUENCES", "As the idea spreads, routines would start to shift, revealing which systems are robust and which depend on everything going exactly right."),
            ("Close-up of a control panel with a warning light as a team checks backup systems", "THE TWIST", "The biggest risk would not be the obvious event, but a secondary effect that nobody included in the original plan."),
            ("People cooperating to repair equipment and adapt their surroundings, warm cinematic lighting", "FIND A WAY FORWARD", "Adaptation would depend on careful experiments, shared information, and fixing the smallest failures before they become larger problems."),
            ("Wide atmospheric landscape under a starry sky with a luminous horizon, cinematic pull-back", "THE FUTURE FILE", "This is a speculative story, not a prediction. Follow Future Files for another question about the world that might be.")
        ]

    scenes = [
        Scene(index, visual_prompt, caption, narration, seconds=6)
        for index, (visual_prompt, caption, narration) in enumerate(rows, start=1)
    ]
    description = (
        f"{hook}\n\nFuture Files explores a fictional, speculative scenario about {title.lower()}. "
        "This episode is for entertainment and discussion, not a prediction or a report of real events.\n\n"
        "#FutureFiles #WhatIf #SpeculativeScience"
    )
    tags = [
        "future files", "what if", "speculative science", "future scenarios",
        "science storytelling", "future technology", "cinematic story"
    ]
    return Episode(title=title, description=description, tags=tags, hook=hook, scenes=scenes)


def save_episode(topic: str, out: Path) -> Episode:
    out.parent.mkdir(parents=True, exist_ok=True)
    generated = try_generate_episode(topic)
    if generated is not None:
        episode = Episode(
            title=generated["title"].strip(),
            description=generated["description"],
            tags=[str(tag) for tag in generated["tags"]],
            hook=generated["hook"],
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
        episode = build_episode(topic)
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
    print(f"Topic: {topic}")
    print(f"Episode: {episode.title}")
