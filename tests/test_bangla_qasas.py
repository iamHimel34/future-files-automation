from __future__ import annotations
import shutil, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bangla-qasas"))
import pipeline
from visuals import render_scene, render_scene_frame
import editorial
import ai_art


class BanglaQasasStoryTests(unittest.TestCase):
    def test_bundled_sample_story_passes_quality_validation(self):
        story = pipeline.sample_story()
        pipeline.validate_story(story)
        self.assertEqual(len(story["short_scenes"]), 8)
        self.assertEqual(len(story["long_scenes"]), 8)
        self.assertIn("নীল ব্যাগ", story["title"])

    def test_bengali_text_is_unicode_normalized_before_rendering(self):
        decomposed = "ক\u09be"  # decomposed vowel sign sequence
        normalized = pipeline.normalize_bengali_text(decomposed)
        self.assertEqual(normalized, "কা")
        story = pipeline.sample_story()
        story["short_scenes"][0]["caption"] = decomposed
        pipeline.normalize_story_text(story)
        self.assertEqual(story["short_scenes"][0]["caption"], "কা")

    def test_normalized_sample_story_keeps_religious_note_validation(self):
        story = pipeline.sample_story()
        pipeline.normalize_story_text(story)
        pipeline.validate_story(story)
        self.assertIn("উদ্ধৃত", story["religious_note"])

    def test_story_quality_gate_detects_missing_story_craft(self):
        weak = pipeline.sample_story()
        weak["hook"] = "নাবিল সকালে ঘুম থেকে উঠল।"
        for scene in weak["long_scenes"]:
            scene["narration"] = "নাবিল সকালে হাঁটল। " * 30
        report = editorial.evaluate_story_quality(weak)
        self.assertFalse(report["passed"])
        self.assertIn("concise_hook", report["failed_checks"])
        self.assertIn("natural_dialogue", report["failed_checks"])

    def test_story_generation_retries_after_editorial_rejection(self):
        import json
        good = pipeline.sample_story()
        base_scenes = good["long_scenes"]
        extended = []
        settings = ["apartment", "rooftop", "office", "market", "hospital", "village_road"]
        actions = ["search", "walk", "argue", "hand_over", "read_letter", "apologize"]
        shots = ["wide", "medium", "close", "over_shoulder", "low_angle", "high_angle"]
        for index in range(18):
            scene = dict(base_scenes[index % len(base_scenes)])
            words = scene["narration"].split()
            while len(words) < 90:
                words += words[:min(len(words), 90 - len(words))]
            scene["narration"] = " ".join(words[:96])
            scene["setting"] = settings[index % len(settings)]
            scene["action"] = actions[index % len(actions)]
            scene["shot"] = shots[index % len(shots)]
            scene["visual_prompt"] = (
                f"Show {scene['caption']} with the lead character clearly visible in a distinct cinematic composition. "
                "Use a detailed original Bangladeshi environment, expressive face and body language, readable foreground "
                "and background, believable objects, atmospheric lighting, and a camera angle that advances the story."
            )
            extended.append(scene)
        good["long_scenes"] = extended
        for index, scene in enumerate(good["short_scenes"]):
            scene["visual_prompt"] = extended[index]["visual_prompt"]
        bad = pipeline.sample_story()
        bad["description"] = "একটি নৈতিক গল্প।"

        class FakeResponse:
            def __init__(self, story):
                self.payload = json.dumps({
                    "choices": [{"message": {"content": json.dumps(story, ensure_ascii=False)}}]
                }, ensure_ascii=False).encode("utf-8")
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return self.payload

        with patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}), \
             patch.object(pipeline.urllib.request, "urlopen", side_effect=[FakeResponse(bad), FakeResponse(good)]) as request:
            result = pipeline.generate_story()
        self.assertEqual(request.call_count, 2)
        self.assertEqual(result["title"], good["title"])
        self.assertEqual(result["generation_mode"], "openrouter")

    def test_bundled_sample_story_passes_editorial_quality_gate(self):
        report = editorial.evaluate_story_quality(pipeline.sample_story())
        self.assertTrue(report["passed"], report)

    def test_spellcheck_reports_unavailable_dictionary_without_claiming_success(self):
        with patch.object(editorial.shutil, "which", return_value=None):
            report = editorial.spellcheck_story(pipeline.sample_story())
        self.assertEqual(report["status"], "unavailable")
        self.assertTrue(report["review_required"])

    def test_spellcheck_uses_bengali_hunspell_candidates(self):
        story = pipeline.sample_story()
        with patch.object(editorial.shutil, "which", return_value="/usr/bin/hunspell"), patch.object(editorial, "find_bengali_dictionary", return_value="/usr/share/hunspell/bn_BD"), patch.object(editorial.subprocess, "run", return_value=type("Result", (), {"returncode": 0, "stdout": "অশুদ্ধশব্দ", "stderr": ""})()):
            report = editorial.spellcheck_story(story)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["misspelled_candidates"][0]["word"], "অশুদ্ধশব্দ")
        self.assertTrue(report["review_required"])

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
        render_scene({"caption": "একটি সিদ্ধান্ত", "setting": "bus_stop", "focus": "nabil"},
            3, "শেষ বাসের নীল ব্যাগ", "short", output, (720, 1280))
        image = Image.open(output).convert("RGB")
        self.assertEqual(image.size, (720, 1280))
        crop = image.crop((100, 600, 410, 1100))
        colors = crop.getcolors(maxcolors=1_000_000) or []
        colored = sum(count for count, (r, g, b) in colors if max(r, g, b) - min(r, g, b) > 28)
        self.assertGreater(colored, 1_000)

    def test_animated_scene_frames_change_over_time(self):
        scene = {"caption": "একটি সিদ্ধান্ত", "setting": "street_rain", "focus": "both",
                 "emotion": "worried", "action": "return_wallet"}
        first = render_scene_frame(scene, 3, "শেষ বাসের নীল ব্যাগ", "short", (720, 1280), 0.0)
        later = render_scene_frame(scene, 3, "শেষ বাসের নীল ব্যাগ", "short", (720, 1280), 1.2)
        self.assertEqual(first.size, (720, 1280))
        self.assertIsNotNone(ImageChops.difference(first, later).getbbox())

    def test_cinematic_camera_changes_framing_over_scene_time(self):
        scene = {"caption": "একটি সিদ্ধান্ত", "setting": "street_rain", "focus": "nabil",
                 "emotion": "worried", "action": "walk", "shot": "medium"}
        first = render_scene_frame(scene, 3, "শেষ বাসের নীল ব্যাগ", "long", (1280, 720), 0.0, 6.0)
        later = render_scene_frame(scene, 3, "শেষ বাসের নীল ব্যাগ", "long", (1280, 720), 5.5, 6.0)
        self.assertEqual(first.size, later.size)
        self.assertIsNotNone(ImageChops.difference(first, later).getbbox())

    def test_scene_transitions_crossfade_video_and_audio(self):
        graph = pipeline.transition_filter_graph([5.0, 6.0, 7.0])
        self.assertIn("xfade=transition=fade", graph)
        self.assertIn("acrossfade=d=0.280", graph)
        self.assertIn("[vout]", graph)
        self.assertIn("[aout]", graph)

    def test_ambience_profiles_are_setting_specific_and_subtle(self):
        rain = pipeline.ambience_profile("street_rain")
        room = pipeline.ambience_profile("library_night")
        self.assertEqual(rain[0], "white")
        self.assertEqual(room[0], "pink")
        self.assertGreater(rain[1], room[1])
        self.assertLessEqual(max(rain[3], room[3]), 0.12)

    def test_character_pose_changes_with_emotion(self):
        base = {"caption": "একটি সিদ্ধান্ত", "setting": "bookshop", "focus": "nabil",
                "action": "stand", "shot": "medium"}
        worried = render_scene_frame({**base, "emotion": "worried"}, 2,
            "শেষ বাসের নীল ব্যাগ", "long", (1280, 720), 0.7)
        hopeful = render_scene_frame({**base, "emotion": "hopeful"}, 2,
            "শেষ বাসের নীল ব্যাগ", "long", (1280, 720), 0.7)
        self.assertIsNotNone(ImageChops.difference(worried, hopeful).getbbox())

    def test_story_with_empty_narration_is_rejected(self):
        story = pipeline.sample_story()
        story["long_scenes"][0]["narration"] = ""
        with self.assertRaisesRegex(ValueError, "long_scene 1"):
            pipeline.validate_story(story)

    def test_repetitive_long_story_visuals_are_rejected(self):
        story = pipeline.sample_story()
        for scene in story["long_scenes"]:
            scene["setting"] = "bus_stop"
            scene["action"] = "stand"
            scene["shot"] = "medium"
        with self.assertRaisesRegex(ValueError, "4 distinct visual settings"):
            pipeline.validate_story(story)

    def test_unsupported_setting_is_rejected(self):
        story = pipeline.sample_story()
        story["short_scenes"][0]["setting"] = "unknown_place"
        with self.assertRaisesRegex(ValueError, "unsupported setting"):
            pipeline.validate_story(story)

    def test_preview_scaling_keeps_even_aspect_dimensions(self):
        self.assertEqual(pipeline.scaled_size((1080, 1920), 2 / 3), (720, 1280))
        with self.assertRaisesRegex(ValueError, "scale"):
            pipeline.scaled_size((1080, 1920), 0)

    def test_scene_caption_text_is_not_burned_into_background(self):
        first = render_scene_frame(
            {"caption": "প্রথম ক্যাপশন", "setting": "bookshop", "focus": "nabil"},
            1, "শেষ বাসের নীল ব্যাগ", "short", (720, 1280), 0.0,
        )
        second = render_scene_frame(
            {"caption": "সম্পূর্ণ আলাদা ক্যাপশন", "setting": "bookshop", "focus": "nabil"},
            1, "শেষ বাসের নীল ব্যাগ", "short", (720, 1280), 0.0,
        )
        self.assertIsNone(ImageChops.difference(first, second).getbbox())

    def test_subtitle_margin_uses_ass_reference_canvas_units(self):
        self.assertEqual(pipeline.subtitle_margin_for_height(720), 58)
        self.assertEqual(pipeline.subtitle_margin_for_height(1280), 58)
        with self.assertRaisesRegex(ValueError, "height"):
            pipeline.subtitle_margin_for_height(0)

    def test_subtitles_split_into_short_readable_phrases(self):
        words = "one two three four five six".split()
        boundaries = [
            {"offset": index * 0.45, "duration": 0.3, "text": word}
            for index, word in enumerate(words)
        ]
        cues = pipeline.make_subtitles([{
            "narration": "one two three four five six",
            "duration": 6.0,
            "word_boundaries": boundaries,
        }])
        self.assertIn("one two three four", cues)
        self.assertIn("five six", cues)
        self.assertEqual(cues.count(" --> "), 2)

    def test_split_tts_boundaries_are_merged_by_native_text(self):
        boundaries = [
            {"offset": 0.10, "duration": 0.12, "text": "বাং"},
            {"offset": 0.24, "duration": 0.16, "text": "লা"},
            {"offset": 0.48, "duration": 0.22, "text": "গল্প"},
        ]
        aligned = pipeline.align_word_boundaries("বাংলা গল্প", boundaries)
        self.assertEqual([item["text"] for item in aligned], ["বাংলা", "গল্প"])
        self.assertAlmostEqual(aligned[0]["offset"], 0.10)
        self.assertAlmostEqual(aligned[0]["duration"], 0.30)

    def test_unmatched_tts_boundaries_fail_closed(self):
        boundaries = [
            {"offset": 0.1, "duration": 0.2, "text": "ভুল"},
            {"offset": 0.4, "duration": 0.2, "text": "শব্দ"},
        ]
        with self.assertRaisesRegex(ValueError, "Cannot align"):
            pipeline.align_word_boundaries("বাংলা গল্প", boundaries)

    def test_kinetic_ass_subtitles_include_word_highlight_and_pop_animation(self):
        boundaries = [
            {"offset": 0.10, "duration": 0.24, "text": "একটি"},
            {"offset": 0.38, "duration": 0.20, "text": "ছোট"},
            {"offset": 0.62, "duration": 0.28, "text": "গল্প"},
            {"offset": 0.95, "duration": 0.18, "text": "আজ"},
        ]
        ass = pipeline.make_kinetic_ass(
            [{"narration": "একটি ছোট গল্প আজ", "duration": 4.0, "word_boundaries": boundaries}],
            width=720, height=1280, font_size=24,
        )
        self.assertIn("[V4+ Styles]", ass)
        self.assertIn("PlayResX: 720", ass)
        self.assertIn("\\kf", ass)
        self.assertIn("\\fscx78", ass)
        self.assertIn("একটি", ass)
        self.assertIn("গল্প", ass)
        self.assertIn("0:00:00.10", ass)

    def test_kinetic_ass_rejects_missing_word_timing(self):
        with self.assertRaisesRegex(ValueError, "Word timing mismatch"):
            pipeline.make_kinetic_ass(
                [{"narration": "একটি ছোট গল্প", "duration": 2.0, "word_boundaries": []}],
                width=720, height=1280, font_size=24,
            )

    def test_edge_tts_stream_requests_and_collects_word_boundaries(self):
        class FakeCommunicate:
            def __init__(self, text, voice, **kwargs):
                FakeCommunicate.last_kwargs = kwargs

            async def stream(self):
                yield {"type": "audio", "data": b"x" * 3000}
                yield {"type": "WordBoundary", "offset": 1_000_000, "duration": 2_000_000, "text": "বাংলা"}
                yield {"type": "WordBoundary", "offset": 3_500_000, "duration": 2_500_000, "text": "গল্প"}

        fake_module = type("FakeEdgeTTS", (), {"Communicate": FakeCommunicate})
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "voice.mp3"
            with patch.dict(sys.modules, {"edge_tts": fake_module}):
                voice, boundaries = pipeline.synthesize_with_word_timing("বাংলা গল্প", output)
            self.assertEqual(voice, pipeline.SHORT_VOICE)
            self.assertEqual(len(boundaries), 2)
            self.assertEqual(FakeCommunicate.last_kwargs.get("boundary"), "WordBoundary")
            self.assertAlmostEqual(boundaries[0]["offset"], 0.1)
            self.assertAlmostEqual(boundaries[1]["duration"], 0.25)
            self.assertTrue(output.exists())

    def test_srt_uses_native_word_boundaries(self):
        boundaries = [
            {"offset": 0.2, "duration": 0.3, "text": "একটি"},
            {"offset": 0.6, "duration": 0.25, "text": "ছোট"},
            {"offset": 0.9, "duration": 0.3, "text": "গল্প"},
        ]
        srt = pipeline.make_subtitles([
            {"narration": "একটি ছোট গল্প", "duration": 2.0, "word_boundaries": boundaries}
        ])
        self.assertIn("00:00:00,200 --> 00:00:01,200", srt)
        self.assertIn("একটি ছোট গল্প", srt)

    def test_generated_story_requires_eighteen_long_scenes(self):
        story = pipeline.sample_story()
        story["generation_mode"] = "openrouter"
        for scene in story["short_scenes"]:
            scene["visual_prompt"] = (
                "A carefully composed cinematic story frame showing the protagonist in an original Bangladeshi setting, "
                "with expressive body language, meaningful objects, layered environment, and natural dramatic lighting."
            )
        with self.assertRaisesRegex(ValueError, "exactly 18 long scenes"):
            pipeline.validate_story(story)

    def test_ai_art_disabled_is_a_no_cost_no_network_path(self):
        with patch.dict("os.environ", {"AI_ART_ENABLED": "false"}):
            result = ai_art.generate_story_art(pipeline.sample_story(), Path(tempfile.gettempdir()) / "qasas-no-art")
        self.assertFalse(result["enabled"])
        self.assertEqual(result["short_paths"], [])

    def test_ai_art_requires_explicit_positive_budget_before_network(self):
        with patch.dict("os.environ", {
            "AI_ART_ENABLED": "true",
            "OPENROUTER_API_KEY": "test-key",
            "AI_ART_BUDGET_USD": "0",
        }):
            with self.assertRaisesRegex(RuntimeError, "explicit positive"):
                ai_art.generate_story_art(pipeline.sample_story(), Path(tempfile.gettempdir()) / "qasas-art-budget")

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
