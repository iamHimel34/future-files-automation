"""Offline tests for Kids 2D YouTube publishing and next-day scheduling."""

import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from youtube_publish import build_video_body, load_story_metadata, next_day_publish_time, verify_upload_response

DHAKA = ZoneInfo("Asia/Dhaka")


class PublishingScheduleTests(unittest.TestCase):
    def test_tuesday_run_schedules_long_for_wednesday_0800(self):
        now = datetime(2026, 12, 8, 8, 4, tzinfo=DHAKA)
        self.assertEqual(
            next_day_publish_time(now),
            datetime(2026, 12, 9, 8, 0, tzinfo=DHAKA),
        )

    def test_saturday_run_schedules_long_for_sunday_0800(self):
        now = datetime(2026, 12, 12, 8, 2, tzinfo=DHAKA)
        self.assertEqual(
            next_day_publish_time(now),
            datetime(2026, 12, 13, 8, 0, tzinfo=DHAKA),
        )

    def test_late_run_still_returns_a_future_0800_slot(self):
        now = datetime(2026, 12, 9, 9, 0, tzinfo=DHAKA)
        self.assertEqual(
            next_day_publish_time(now),
            datetime(2026, 12, 10, 8, 0, tzinfo=DHAKA),
        )


    def test_missing_story_json_is_reconstructed_from_validated_dialogue_timing(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lines = [
                {
                    "speaker": "boy" if i % 2 == 0 else "shopkeeper",
                    "text": f"বাংলা গল্পের পরীক্ষামূলক সংলাপ নম্বর {i} যা প্রয়োজনীয় তথ্য বহন করে।",
                    "act": "hook",
                    "scene": "shop",
                    "action": "talk",
                    "bubble": "গল্পের সূত্র",
                    "short_highlight": i == 27,
                }
                for i in range(56)
            ]
            (root / "dialogue_timing.json").write_text(
                json.dumps({"title": "হারানো নীল ছাতা", "fps": 32,
                            "duration_seconds": 600, "lines": lines},
                           ensure_ascii=False),
                encoding="utf-8",
            )
            story = load_story_metadata(root)
            self.assertEqual(story["title"], "হারানো নীল ছাতা")
            self.assertEqual(len(story["lines"]), 56)
            self.assertEqual(story["source"], "reconstructed_from_validated_dialogue_timing")
            self.assertTrue((root / "story.json").is_file())

    def test_missing_story_and_timing_metadata_fails_closed(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(RuntimeError):
                load_story_metadata(Path(directory))

    def test_naive_datetime_is_rejected(self):
        with self.assertRaises(ValueError):
            next_day_publish_time(datetime(2026, 12, 8, 8, 0))

    def test_short_is_public_and_made_for_kids(self):
        body = build_video_body(
            {"title": "গাছটার পানি কোথায় যায়?", "summary": "একটি শিক্ষামূলক গল্প।"},
            "short",
        )
        self.assertEqual(body["status"]["privacyStatus"], "public")
        self.assertTrue(body["status"]["selfDeclaredMadeForKids"])
        self.assertIn("#Shorts", body["snippet"]["title"])
        self.assertNotIn("publishAt", body["status"])

    def test_long_is_private_and_scheduled(self):
        publish_at = datetime(2026, 12, 9, 8, 0, tzinfo=DHAKA)
        body = build_video_body(
            {"title": "গাছটার পানি কোথায় যায়?", "summary": "একটি শিক্ষামূলক গল্প।"},
            "long",
            publish_at,
        )
        self.assertEqual(body["status"]["privacyStatus"], "private")
        self.assertTrue(body["status"]["selfDeclaredMadeForKids"])
        self.assertEqual(body["status"]["publishAt"], "2026-12-09T02:00:00Z")

    def test_youtube_response_must_confirm_private_schedule(self):
        publish_at = datetime(2026, 12, 9, 8, 0, tzinfo=DHAKA)
        body = build_video_body(
            {"title": "একটি নতুন গল্প", "summary": "একটি ছোট্ট মৌলিক গল্প।"},
            "long",
            publish_at,
        )
        verify_upload_response(
            {
                "id": "test-video-id",
                "status": {
                    "privacyStatus": "private",
                    "publishAt": "2026-12-09T02:00:00Z",
                },
            },
            body,
        )

    def test_youtube_response_missing_publish_at_is_rejected(self):
        body = {
            "status": {
                "privacyStatus": "private",
                "publishAt": "2026-12-09T02:00:00Z",
            }
        }
        with self.assertRaises(RuntimeError):
            verify_upload_response(
                {"id": "test-video-id", "status": {"privacyStatus": "private"}},
                body,
            )

    def test_youtube_response_wrong_privacy_is_rejected(self):
        body = {"status": {"privacyStatus": "private", "publishAt": "2026-12-09T02:00:00Z"}}
        with self.assertRaises(RuntimeError):
            verify_upload_response(
                {
                    "id": "test-video-id",
                    "status": {
                        "privacyStatus": "public",
                        "publishAt": "2026-12-09T02:00:00Z",
                    },
                },
                body,
            )

    def test_invalid_story_and_schedule_are_rejected(self):
        with self.assertRaises(ValueError):
            build_video_body({"title": "", "summary": "x"}, "short")
        with self.assertRaises(ValueError):
            build_video_body(
                {"title": "Title", "summary": "Summary"},
                "long",
                None,
            )


if __name__ == "__main__":
    unittest.main()
