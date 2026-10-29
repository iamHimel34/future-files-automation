from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from subtitles import phrase_at_time


class SubtitleTimingTests(unittest.TestCase):
    def test_first_phrase_at_start(self):
        self.assertEqual(
            phrase_at_time("The signal arrived before sunrise and nobody believed it", 0, 6),
            "The signal arrived before sunrise",
        )

    def test_later_phrase_tracks_elapsed_time(self):
        self.assertEqual(
            phrase_at_time("one two three four five six seven eight nine ten", 6, 10),
            "six seven eight nine ten",
        )

    def test_no_subtitle_outside_speech(self):
        text = "a short line"
        self.assertEqual(phrase_at_time(text, -0.1, 2), "")
        self.assertEqual(phrase_at_time(text, 2, 2), "")
        self.assertEqual(phrase_at_time(text, 0, 0), "")

    def test_handles_blank_text_and_invalid_group_size(self):
        self.assertEqual(phrase_at_time("", 0, 2), "")
        self.assertEqual(phrase_at_time("a b c", 0, 2, 0), "")


if __name__ == "__main__":
    unittest.main()
