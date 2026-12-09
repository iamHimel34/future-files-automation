from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from generate_story import parse_json_object, validate_story


class LongFormStoryContractTests(unittest.TestCase):
    def sample_story(self):
        scenes = ["shop", "road", "garden", "pond", "school"]
        actions = ["talk", "walk", "point", "look", "wave", "surprised", "cheer", "clap"]
        lines = []
        for index in range(48):
            lines.append({
                "speaker": "boy" if index % 2 == 0 else "shopkeeper",
                "scene": scenes[index % len(scenes)],
                "action": actions[index % len(actions)],
                "text": " ".join(["আজকে"] * 24),
                "bubble": "চলো দেখি",
                "short_highlight": index == 24,
            })
        return {"title": "একটি ছোট গল্প", "lines": lines}

    def test_story_schema_and_ten_minute_length_gate(self):
        count, words = validate_story(self.sample_story())
        self.assertEqual(count, 48)
        self.assertEqual(words, 1152)

    def test_exactly_one_short_highlight_is_required(self):
        story = self.sample_story()
        story["lines"][24]["short_highlight"] = False
        with self.assertRaises(ValueError):
            validate_story(story)

    def test_json_response_parser_finds_object_inside_wrapper_text(self):
        parsed = parse_json_object('Result: {"title":"গল্প","lines":[]}')
        self.assertEqual(parsed["title"], "গল্প")


if __name__ == "__main__":
    unittest.main()
