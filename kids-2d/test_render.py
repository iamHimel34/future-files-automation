from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from render import _font, render_frame, wrap_bengali_text
from test_animation import TIMELINE


class BengaliTextRenderingTests(unittest.TestCase):
    def test_bengali_text_wraps_by_measured_width(self):
        font = _font(27, True)
        value = "চাচা, একটা বিস্কুট দেবেন? আজকে খুব ক্ষুধা লেগেছে।"
        wrapped = wrap_bengali_text(value, font, 420)
        self.assertGreaterEqual(len(wrapped), 2)
        self.assertLessEqual(len(wrapped), 3)
        self.assertEqual(" ".join(wrapped), value)

    def test_overlay_renderer_returns_a_full_resolution_rgb_frame(self):
        frame = render_frame(2.0, TIMELINE)
        self.assertEqual(frame.size, (1280, 720))
        self.assertEqual(frame.mode, "RGB")

    def test_svg_no_longer_contains_unshaped_bengali_text(self):
        from animate import build_svg
        svg = build_svg(2.0, TIMELINE)
        self.assertNotIn("মায়ের দোয়া দোকান", svg)
        self.assertNotIn("বিস্কুট দেবেন?", svg)


if __name__ == "__main__":
    unittest.main()
