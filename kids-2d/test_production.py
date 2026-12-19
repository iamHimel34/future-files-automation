from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from generate_story import extract_message_text, load_fallback, normalize_story_fields, parse_json_object, validate_story
from make_audio import choose_audio_timing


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


    def test_small_model_word_count_drift_is_accepted(self):
        story = load_fallback(FALLBACK)
        added = 0
        for index, line in enumerate(story["lines"]):
            while added < 270 and len(line["text"].split()) < 30:
                token = f"অতিরিক্ততথ্য{index}_{added}"
                line["text"] += " " + token
                added += 1
        self.assertEqual(added, 270)
        count, words = validate_story(story)
        self.assertGreater(words, 1350)
        self.assertLessEqual(words, 1450)
        self.assertEqual(count, len(story["lines"]))

    def test_model_enum_aliases_are_normalized_without_losing_story_text(self):
        story = load_fallback(FALLBACK)
        first = story["lines"][0]
        original_text = first["text"]
        first["speaker"] = "Rafi"
        first["scene"] = "market"
        first["action"] = "thinking"
        first["bubble"] = "this is an excessively long speech bubble"
        normalized = normalize_story_fields(story)
        self.assertEqual(normalized["lines"][0]["speaker"], "boy")
        self.assertEqual(normalized["lines"][0]["scene"], "shop")
        self.assertEqual(normalized["lines"][0]["action"], "look")
        self.assertEqual(normalized["lines"][0]["text"], original_text)
        self.assertLessEqual(len(normalized["lines"][0]["bubble"]), 38)
        self.assertLessEqual(len(normalized["lines"][0]["bubble"].split()), 5)
        self.assertEqual(validate_story(normalized)[0], len(normalized["lines"]))

    def test_scene_and_action_variety_is_restored_from_story_acts(self):
        story = load_fallback(FALLBACK)
        for line in story["lines"]:
            line["act"] = "hook"
            line["scene"] = "shop"
            line["action"] = "talk"
        normalized = normalize_story_fields(story)
        self.assertEqual(
            {line["act"] for line in normalized["lines"]},
            {"hook", "problem", "clue_hunt", "discovery", "teamwork", "resolution", "reflection"},
        )
        self.assertGreaterEqual(len({line["scene"] for line in normalized["lines"]}), 4)
        self.assertGreaterEqual(len({line["action"] for line in normalized["lines"]}), 6)
        count, words = validate_story(normalized)
        self.assertGreaterEqual(count, 52)
        self.assertGreaterEqual(words, 950)

    def test_audio_pipeline_minimum_48_turn_story_is_supported(self):
        story = load_fallback(FALLBACK)
        targets = {
            "hook": 5,
            "problem": 7,
            "clue_hunt": 12,
            "discovery": 7,
            "teamwork": 7,
            "resolution": 5,
            "reflection": 5,
        }
        selected = []
        for act, amount in targets.items():
            act_lines = [line for line in story["lines"] if line["act"] == act]
            selected.extend(act_lines[:amount])
        story["lines"] = selected
        for index, line in enumerate(story["lines"]):
            line["text"] += f" অতিরিক্ততথ্য{index}"
        count, words = validate_story(normalize_story_fields(story))
        self.assertEqual(count, 48)
        self.assertGreaterEqual(words, 950)

    def test_dialogue_uses_short_natural_gaps_and_never_slows_speech(self):
        gap, tempo = choose_audio_timing([8.5] * 56, 56, 600)
        self.assertAlmostEqual(gap, 0.45, places=2)
        self.assertEqual(tempo, 1.0)

    def test_target_duration_does_not_create_four_second_holds(self):
        gap, tempo = choose_audio_timing([7.0] * 54, 54, 600)
        self.assertLessEqual(gap, 0.5)
        self.assertEqual(tempo, 1.0)

    def test_very_long_natural_episode_is_rejected_instead_of_slowed(self):
        with self.assertRaises(RuntimeError):
            choose_audio_timing([13.0] * 56, 56, 600)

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
