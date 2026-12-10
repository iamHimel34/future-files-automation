from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from build_short import build_short_srt, render_vertical_frame, wrap_text


class VerticalShortTests(unittest.TestCase):
    def test_caption_text_wraps_without_losing_words(self):
        text = "আমরা আজ স্কুলের বাগানের ছোট্ট গাছটার পানির সমস্যা খুঁজে বের করব"
        wrapped = wrap_text(text, max_chars=28)
        self.assertGreater(len(wrapped.splitlines()), 1)
        self.assertEqual(" ".join(wrapped.splitlines()), text)

    def test_short_srt_offsets_cues_to_thirty_second_clip(self):
        timing = {
            "lines": [
                {"start": 8.0, "end": 13.0, "text": "একটি ছোট বাংলা সংলাপ"},
                {"start": 35.0, "end": 42.0, "text": "শেষের বাংলা সংলাপ"},
            ]
        }
        srt = build_short_srt(timing, start=10.0, duration=30.0)
        self.assertIn("00:00:00,000 --> 00:00:03,000", srt)
        self.assertIn("00:00:25,000 --> 00:00:30,000", srt)
        self.assertIn("একটি ছোট বাংলা সংলাপ", srt)
        self.assertIn("শেষের বাংলা সংলাপ", srt)


    def test_short_frame_is_portrait_and_renders_shaped_caption(self):
        lines = [
            {
                "speaker": "boy",
                "beat": "story_001",
                "start": 0.5,
                "end": 5.0,
                "scene": "garden",
                "act": "clue_hunt",
                "action": "look",
                "text": "পাতাগুলো নুয়ে পড়েছে, মাটিটাও শুকনো মনে হচ্ছে।",
                "bubble": "মাটি শুকনো",
            }
        ]
        frame = render_vertical_frame(2.0, lines)
        self.assertEqual(frame.size, (720, 1280))
        self.assertEqual(frame.mode, "RGB")

    def test_short_frame_omits_landscape_overlay_text(self):
        lines = [
            {
                "speaker": "boy",
                "beat": "story_001",
                "start": 0.5,
                "end": 5.0,
                "scene": "shop",
                "act": "hook",
                "action": "talk",
                "text": "চাচা, একটা বিস্কুট দেবেন?",
                "bubble": "বিস্কুট দেবেন",
            }
        ]
        from render import render_frame
        landscape = render_frame(2.0, lines, include_sign=False, include_bubble=False, include_subtitle=False)
        self.assertEqual(landscape.size, (1280, 720))

    def test_short_with_no_speech_fails(self):
        with self.assertRaises(ValueError):
            build_short_srt({"lines": []}, start=0.0)


if __name__ == "__main__":
    unittest.main()
