from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from content_quality import evaluate


def valid_episode(mode: str = "openrouter") -> dict:
    opening_lines = [
        "I was closing the roadside motel when the front desk phone rang.",
        "I checked the apartment stairwell after hearing someone climb toward my floor.",
        "I worked the late shift at a quiet diner beside the highway.",
        "I kept the hallway light on while I waited for the elevator.",
        "I was locking the office when a second computer woke up.",
        "I took the last train home and noticed the same empty seat moving.",
    ]
    scenes = []
    for i in range(6):
        narration = opening_lines[i] + " My coworker and I checked every door. " + " ".join(
            [f"detail{i}"] * 170
        )
        scenes.append({
            "narration": narration,
            "short_narration": "I heard the footsteps stop right outside my door that night.",
            "visual_prompt": f"Distinct cinematic shot {i + 1} showing a different night setting, object, action and lighting.",
            "caption": f"STRANGE CLUE {i + 1}",
        })
    return {
        "title": "3 Unsettling Night Shift Stories",
        "hook": "The hallway phone rang at 2:13 a.m., but the building had been empty for hours.",
        "description": "Three original fictional suspense stories told in first person. These invented stories are for entertainment, not reports of real events. Which moment would have made you leave?",
        "tags": ["future files", "fictional horror stories", "scary stories", "first person horror", "suspense"],
        "generation_mode": mode,
        "scenes": scenes,
    }


class ContentQualityTests(unittest.TestCase):
    def test_good_original_fiction_episode_is_eligible(self):
        report = evaluate(valid_episode())
        self.assertGreaterEqual(report["score"], 85)
        self.assertTrue(report["publish_eligible"])

    def test_template_fallback_never_eligible(self):
        report = evaluate(valid_episode("template"))
        self.assertFalse(report["publish_eligible"])

    def test_duplicate_visuals_are_flagged(self):
        episode = valid_episode()
        for scene in episode["scenes"]:
            scene["visual_prompt"] = "A generic dark hallway with atmospheric lighting and no distinct action."
        report = evaluate(episode)
        visuals = next(check for check in report["checks"] if check["name"] == "visuals_short_and_captions")
        self.assertFalse(visuals["passed"])

    def test_three_story_pairs_require_first_person_voice(self):
        episode = valid_episode()
        for scene in episode["scenes"]:
            scene["narration"] = "A person walked into a room. " + " ".join(["quiet"] * 170)
        report = evaluate(episode)
        story = next(check for check in report["checks"] if check["name"] == "three_story_structure")
        self.assertFalse(story["passed"])
        self.assertFalse(report["publish_eligible"])


if __name__ == "__main__":
    unittest.main()
