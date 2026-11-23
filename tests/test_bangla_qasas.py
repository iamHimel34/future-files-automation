from __future__ import annotations
import shutil, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bangla-qasas"))
import pipeline
from visuals import render_scene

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

    def test_scene_art_contains_visible_character_pixels(self):
        output = ROOT / "artifacts" / "character-test.png"
        render_scene({"caption": "একটি সিদ্ধান্ত", "setting": "street_rain", "focus": "rafi"},
            3, "বৃষ্টির দিনে শেষ ছাতাটা", "short", output, (720, 1280))
        image = Image.open(output).convert("RGB")
        self.assertEqual(image.size, (720, 1280))
        crop = image.crop((180, 680, 350, 950))
        colors = crop.getcolors(maxcolors=1_000_000) or []
        blue = sum(count for count, (r, g, b) in colors if b > r * 1.15 and b > g * 0.95 and b > 100)
        self.assertGreater(blue, 500)

    def test_story_with_empty_narration_is_rejected(self):
        story = pipeline.sample_story()
        story["long_scenes"][0]["narration"] = ""
        with self.assertRaisesRegex(ValueError, "long_scene 1"):
            pipeline.validate_story(story)

    def test_unsupported_setting_is_rejected(self):
        story = pipeline.sample_story()
        story["short_scenes"][0]["setting"] = "market_rain"
        with self.assertRaisesRegex(ValueError, "unsupported setting"):
            pipeline.validate_story(story)

    def test_preview_scaling_keeps_even_aspect_dimensions(self):
        self.assertEqual(pipeline.scaled_size((1080, 1920), 2 / 3), (720, 1280))
        with self.assertRaisesRegex(ValueError, "scale"):
            pipeline.scaled_size((1080, 1920), 0)

    def test_short_scene_does_not_draw_video_title_under_top_subtitles(self):
        output = ROOT / "artifacts" / "title-overlay-test.png"
        render_scene(
            scene={"caption": "শেষ ছাতাটা", "setting": "rain_market", "focus": "rafi"},
            index=1,
            title="বৃষ্টির দিনে শেষ ছাতাটা",
            mode="short",
            output_path=output,
            size=(720, 1280),
        )
        image = Image.open(output).convert("RGB")
        crop = image.crop((55, 95, 660, 310))
        colors = crop.getcolors(maxcolors=1_000_000) or []
        near_white_text = sum(count for count, (r, g, b) in colors if r > 220 and g > 220 and b > 210)
        self.assertLess(near_white_text, 40)

    def test_subtitle_margin_uses_ass_reference_canvas_units(self):
        self.assertEqual(pipeline.subtitle_margin_for_height(720), 58)
        self.assertEqual(pipeline.subtitle_margin_for_height(1280), 58)
        with self.assertRaisesRegex(ValueError, "height"):
            pipeline.subtitle_margin_for_height(0)

    def test_subtitles_split_into_short_readable_phrases(self):
        cues = pipeline.make_subtitles([{"narration": "one two three four five six", "duration": 6.0}])
        self.assertIn("one two three", cues)
        self.assertIn("four five six", cues)
        self.assertEqual(cues.count(" --> "), 2)

    @unittest.skipUnless((shutil.which("espeak-ng") or shutil.which("espeak")) and shutil.which("ffmpeg"), "offline Bengali TTS tools are not installed")
    def test_offline_bengali_tts_fallback_creates_mp3(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "bn-voice.mp3"
            with patch.dict(sys.modules, {"edge_tts": None}):
                voice = pipeline.synthesize("বাংলা পরীক্ষার জন্য একটি ছোট বাক্য।", output)
            self.assertEqual(voice, "espeak-bn")
            self.assertGreater(output.stat().st_size, 2_000)

if __name__ == "__main__":
    unittest.main()
