from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from generate_story import extract_message_text, load_fallback, parse_json_object, validate_story


FALLBACK = ROOT / "story-library" / "plant-pot-mystery.json"


class LongFormStoryContractTests(unittest.TestCase):
    def test_curated_story_meets_editorial_contract(self):
        story = load_fallback(FALLBACK)
        count, words = validate_story(story)
        self.assertGreaterEqual(count, 52)
        self.assertGreaterEqual(words, 1000)
        self.assertEqual(story["source"], "curated_editorial_fallback")

    def test_exactly_one_short_highlight_is_required(self):
        story = load_fallback(FALLBACK)
        story["lines"][27]["short_highlight"] = False
        with self.assertRaises(ValueError):
            validate_story(story)

    def test_repeated_dialogue_is_rejected(self):
        story = load_fallback(FALLBACK)
        story["lines"][10]["text"] = story["lines"][9]["text"]
        with self.assertRaises(ValueError):
            validate_story(story)

    def test_json_response_parser_accepts_model_wrappers(self):
        parsed = parse_json_object('Result: {"title":"গল্প","lines":[]}')
        self.assertEqual(parsed["title"], "গল্প")

    def test_model_message_with_null_content_is_reported(self):
        with self.assertRaises(ValueError):
            extract_message_text({"content": None, "refusal": None})

    def test_model_message_list_content_is_joined(self):
        value = extract_message_text({
            "content": [
                {"type": "text", "text": '{"title":"গল্প",'},
                {"type": "text", "text": '"summary":"একটি গল্প","lines":[]}'},
            ]
        })
        parsed = parse_json_object(value)
        self.assertEqual(parsed["title"], "গল্প")


if __name__ == "__main__":
    unittest.main()
