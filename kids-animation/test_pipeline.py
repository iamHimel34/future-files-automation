from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent

class KidsPilotTests(unittest.TestCase):
    def test_palette_source_contains_bangla_names_and_rgb(self):
        source = (ROOT / "make_audio.py").read_text(encoding="utf-8")
        self.assertIn("লাল", source)
        self.assertIn("নীল", source)
        self.assertIn('"rgb"', source)

    def test_original_song_lyrics_are_bangla_templates(self):
        source = (ROOT / "make_audio.py").read_text(encoding="utf-8")
        for phrase in ("বেলুন", "হাততালি", "বন্ধু হলে"):
            self.assertIn(phrase, source)

    def test_blender_scene_has_real_animation_keyframes(self):
        source = (ROOT / "blender_scene.py").read_text(encoding="utf-8")
        self.assertIn("keyframe_insert", source)
        self.assertIn("BLENDER_EEVEE_NEXT", source)
        self.assertIn("render(animation=True)", source)

    def test_pipeline_does_not_upload_to_youtube(self):
        workflow = (ROOT.parent / ".github" / "workflows" / "kids-cartoon.yml").read_text(encoding="utf-8")
        self.assertNotIn("upload_youtube", workflow.lower())
        self.assertNotIn("YOUTUBE_REFRESH_TOKEN", workflow)

if __name__ == "__main__":
    unittest.main()
