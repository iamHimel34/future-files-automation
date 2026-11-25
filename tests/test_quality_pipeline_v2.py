from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bangla-qasas"))

import quality_pipeline as qv2


def valid_story():
    characters = [
        {"id": "safa", "name": "সাফা", "age_range": "young adult",
         "appearance": "short dark hair, expressive brown eyes, medium brown skin",
         "outfit": "deep teal kurta and charcoal trousers",
         "distinguishing_features": "small silver wristwatch"},
        {"id": "rahim", "name": "রহিম", "age_range": "middle aged",
         "appearance": "wavy black hair, trimmed beard, medium brown skin",
         "outfit": "warm beige shirt and dark vest",
         "distinguishing_features": "thin rectangular glasses"},
    ]
    narration = " ".join(["আজ", "একটি", "ঘটনা", "সবার", "চিন্তা", "বদলে", "দিল"] * 16)
    visual = "A quiet Bangladeshi neighborhood street at dusk with layered foreground and background details, expressive characters, warm practical lighting, carefully composed cinematic frame, a distant row of small shops, hanging wires, soft rainy reflections, and a subtle depth of field."
    long_scenes = []
    for index in range(14):
        long_scenes.append({
            "caption": f"দৃশ্য {index + 1}",
            "setting": f"location_{index % 7}",
            "focus": ["safa", "rahim"] if index % 2 else ["safa"],
            "emotion": "worried" if index % 2 else "calm",
            "shot": ["wide", "medium", "close", "over_shoulder"][index % 4],
            "camera_motion": "slow_push_in",
            "visual_prompt": visual,
            "narration": narration,
        })
    short_scenes = [
        {"caption": f"teaser {index + 1}", "visual_scene_index": index + 1,
         "emotion": "tense", "narration": " ".join(["আজ", "একটি", "সত্য", "সবকিছু", "বদলে", "দেবে", "তুমি", "কি", "বিশ্বাস", "করবে", "এই", "কথা", "শেষ", "পর্যন্ত", "দেখো"])}
        for index in range(8)
    ]
    return {
        "title": "পরীক্ষার গল্প",
        "short_title": "একটি সিদ্ধান্ত",
        "hook": "একটি অপ্রত্যাশিত ঘটনা সবকিছু বদলে দিল।",
        "description_bn": "একটি সম্পূর্ণ কল্পিত গল্প।",
        "description_en": "An original fictional story.",
        "moral": "সঠিক সিদ্ধান্তের মূল্য কখনো কখনো সময় নিয়ে বোঝা যায়।",
        "religious_note": "কোনো আয়াত বা হাদিস উদ্ধৃত করা হয়নি।",
        "character_bible": characters,
        "long_scenes": long_scenes,
        "short_scenes": short_scenes,
    }


class QualityPipelineTests(unittest.TestCase):
    def test_valid_14_scene_story_passes(self):
        qv2.validate_story(valid_story())

    def test_rejects_short_long_scene(self):
        story = valid_story()
        story["long_scenes"][0]["narration"] = "এটি ছোট গল্প।"
        with self.assertRaisesRegex(ValueError, "words"):
            qv2.validate_story(story)

    def test_rejects_unknown_character_reference(self):
        story = valid_story()
        story["long_scenes"][0]["focus"] = ["not_a_character"]
        with self.assertRaisesRegex(ValueError, "unknown character"):
            qv2.validate_story(story)

    def test_rejects_short_scene_without_valid_mapping(self):
        story = valid_story()
        story["short_scenes"][0]["visual_scene_index"] = 99
        with self.assertRaisesRegex(ValueError, "visual_scene_index"):
            qv2.validate_story(story)

    def test_alignment_merges_split_bengali_tts_boundaries(self):
        boundaries = [
            {"offset": 0.10, "duration": 0.12, "text": "বা"},
            {"offset": 0.23, "duration": 0.16, "text": "ংলা"},
            {"offset": 0.50, "duration": 0.20, "text": "গল্প"},
        ]
        aligned = qv2.align_word_boundaries("বাংলা গল্প", boundaries)
        self.assertEqual([x["text"] for x in aligned], ["বাংলা", "গল্প"])
        self.assertAlmostEqual(aligned[0]["duration"], 0.29)

    def test_ass_has_native_word_highlight_tags(self):
        boundaries = [
            {"offset": 0.1, "duration": 0.2, "text": "একটি"},
            {"offset": 0.4, "duration": 0.2, "text": "ছোট"},
            {"offset": 0.7, "duration": 0.3, "text": "গল্প"},
        ]
        ass = qv2.make_ass(boundaries, 1280, 720)
        self.assertIn("[Events]", ass)
        self.assertIn("\\kf", ass)
        self.assertIn("একটি", ass)

    def test_art_prompt_uses_original_character_bible(self):
        story = valid_story()
        prompt = qv2.make_art_prompt(story["long_scenes"][0], story["character_bible"], "16:9")
        self.assertIn("সাফা", prompt)
        self.assertIn("deep teal kurta", prompt)
        self.assertIn("No text", prompt)


if __name__ == "__main__":
    unittest.main()
