from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from content_quality import evaluate


def valid_episode(mode: str = "openrouter") -> dict:
    scenes = []
    for i in range(6):
        narration = (
            f"At the observatory, the team discovers clue number {i + 1}. "
            + " ".join([f"detail{i}"] * 180)
        )
        scenes.append({
            "narration": narration,
            "short_narration": f"Clue {i + 1} changes the mission.",
            "visual_prompt": f"Cinematic close shot number {i + 1} showing a different device, setting, lighting and action.",
            "caption": f"CLUE NUMBER {i + 1}",
        })
    return {
        "title": "What Happens When Earth Loses Its Moon",
        "hook": "Earth loses the Moon tonight, and the first warning arrives from the ocean.",
        "description": "A fictional speculative story about an impossible astronomical event and the unexpected consequences. What would you do first?",
        "tags": ["future files", "what if", "science fiction", "speculative science", "space"],
        "generation_mode": mode,
        "scenes": scenes,
    }


class ContentQualityTests(unittest.TestCase):
    def test_good_model_episode_is_eligible(self):
        report = evaluate(valid_episode())
        self.assertGreaterEqual(report["score"], 65)
        self.assertTrue(report["publish_eligible"])

    def test_template_fallback_never_eligible(self):
        report = evaluate(valid_episode("template"))
        self.assertFalse(report["publish_eligible"])

    def test_duplicate_visuals_are_flagged(self):
        episode = valid_episode()
        for scene in episode["scenes"]:
            scene["visual_prompt"] = "A generic cinematic landscape with atmospheric lighting and no distinct action."
        report = evaluate(episode)
        visuals = next(c for c in report["checks"] if c["name"] == "visuals_and_captions")
        self.assertFalse(visuals["passed"])


if __name__ == "__main__":
    unittest.main()
