from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from make_audio import synthesize_line
from youtube_publish import find_existing_scheduled_short


class AudioRetryTests(unittest.IsolatedAsyncioTestCase):
    async def test_transient_tts_disconnect_is_retried(self):
        attempts = 0

        class FakeCommunicate:
            def __init__(self, **kwargs):
                pass

            async def save(self, target: str):
                nonlocal attempts
                attempts += 1
                if attempts == 1:
                    raise ConnectionError("simulated interrupted TTS stream")
                Path(target).write_bytes(b"x" * 2048)

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "line-001.mp3"
            with patch("make_audio.edge_tts.Communicate", FakeCommunicate), patch(
                "make_audio.asyncio.sleep", new_callable=AsyncMock
            ):
                await synthesize_line(
                    "একটি পরীক্ষামূলক বাক্য", "bn-BD-PradeepNeural", target
                )

            self.assertEqual(attempts, 2)
            self.assertGreaterEqual(target.stat().st_size, 1024)

    def test_partial_scheduled_short_is_found_for_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            uploads = Path(tmp)
            (uploads / "partial-short-existing.json").write_text(
                '''
                {
                  "quality_version": "voice-mix-v2",
                  "short": {
                    "video_id": "existingShort123",
                    "privacy": "private",
                    "published": false,
                    "scheduled_for": "2027-01-02T02:00:00Z"
                  },
                  "long": null
                }
                ''',
                encoding="utf-8",
            )
            short_at = datetime.fromisoformat("2027-01-02T08:00:00+06:00")
            found = find_existing_scheduled_short(short_at, uploads)
            self.assertIsNotNone(found)
            self.assertEqual(found["video_id"], "existingShort123")

    def test_legacy_short_from_old_quiet_audio_is_not_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            uploads = Path(tmp)
            (uploads / "legacy.json").write_text(
                '''
                {
                  "short": {
                    "video_id": "oldQuietShort",
                    "privacy": "private",
                    "published": false,
                    "scheduled_for": "2027-01-02T02:00:00Z"
                  },
                  "long": null
                }
                ''',
                encoding="utf-8",
            )
            short_at = datetime.fromisoformat("2027-01-02T08:00:00+06:00")
            self.assertIsNone(find_existing_scheduled_short(short_at, uploads))

    def test_partial_short_for_another_slot_is_not_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            uploads = Path(tmp)
            (uploads / "partial-short-existing.json").write_text(
                '''
                {
                  "quality_version": "voice-mix-v2",
                  "short": {
                    "video_id": "existingShort123",
                    "privacy": "private",
                    "published": false,
                    "scheduled_for": "2027-01-02T02:00:00Z"
                  },
                  "long": null
                }
                ''',
                encoding="utf-8",
            )
            short_at = datetime.fromisoformat("2027-01-05T08:00:00+06:00")
            self.assertIsNone(find_existing_scheduled_short(short_at, uploads))


if __name__ == "__main__":
    unittest.main()
