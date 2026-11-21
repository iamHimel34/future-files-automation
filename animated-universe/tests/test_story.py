from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from generate_story import validate_story, word_count


class StoryValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = json.loads(
            (ROOT / "story.sample.json").read_text(encoding="utf-8")
        )

    def test_bundled_pilot_is_valid(self):
        story = validate_story(json.loads(json.dumps(self.sample)))
        self.assertEqual(len(story["scenes"]), 6)
        self.assertTrue(story["title"])
        self.assertGreaterEqual(
            sum(word_count(scene["narration"]) for scene in story["scenes"]), 85
        )

    def test_requires_exactly_six_scenes(self):
        story = json.loads(json.dumps(self.sample))
        story["scenes"].pop()
        with self.assertRaisesRegex(ValueError, "exactly six"):
            validate_story(story)

    def test_rejects_unmapped_animation_action(self):
        story = json.loads(json.dumps(self.sample))
        story["scenes"][0]["action"] = "do_something_unbounded"
        with self.assertRaisesRegex(ValueError, "action must be one of"):
            validate_story(story)

    def test_each_scene_has_narration(self):
        story = json.loads(json.dumps(self.sample))
        story["scenes"][2]["narration"] = ""
        with self.assertRaisesRegex(ValueError, "missing narration"):
            validate_story(story)


if __name__ == "__main__":
    unittest.main()
