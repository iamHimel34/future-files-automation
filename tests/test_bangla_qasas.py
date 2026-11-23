from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bangla-qasas"))
import pipeline


class BanglaQasasStoryTests(unittest.TestCase):
    def test_bundled_sample_story_passes_quality_validation(self):
        story = pipeline.sample_story()
        pipeline.validate_story(story)
        self.assertEqual(len(story["short_scenes"]), 8)
        self.assertEqual(len(story["long_scenes"]), 8)

    def test_story_without_fiction_disclosure_is_rejected(self):
        story = pipeline.sample_story()
        story["description"] = "একটি নৈতিক গল্প।"
        with self.assertRaisesRegex(ValueError, "fiction"):
            pipeline.validate_story(story)

    def test_story_with_missing_short_scene_is_rejected(self):
        story = pipeline.sample_story()
        story["short_scenes"].pop()
        with self.assertRaisesRegex(ValueError, "8 short scenes"):
            pipeline.validate_story(story)

    def test_story_with_empty_narration_is_rejected(self):
        story = pipeline.sample_story()
        story["long_scenes"][0]["narration"] = ""
        with self.assertRaisesRegex(ValueError, "long scene 1"):
            pipeline.validate_story(story)


if __name__ == "__main__":
    unittest.main()
