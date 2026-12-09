from __future__ import annotations

import io
import json
import os
import sys
from urllib.error import HTTPError
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from llm_story import try_generate_episode


class FakeResponse:
    def __init__(self, payload: dict):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


def episode_payload(long_words: int = 200) -> dict:
    scenes = []
    for index in range(2):
        scenes.append({
            "visual_prompt": f"Cinematic shot {index + 1} of the lunar research station",
            "caption": f"SCENE {index + 1}",
            "short_narration": "Imagine the Moon disappears and every coastal city notices the change.",
            "narration": " ".join([f"story{index}"] * long_words),
            "seconds": 6,
        })
    episode = {
        "title": "What If the Moon Vanished?",
        "description": "An original speculative story. #FutureFiles",
        "tags": ["future files", "what if"],
        "hook": "Imagine the Moon disappears.",
        "scenes": scenes,
    }
    return {"choices": [{"message": {"content": json.dumps(episode)}}]}


class LLMStoryTests(unittest.TestCase):
    def test_missing_key_uses_template_fallback(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": ""}, clear=False):
            self.assertIsNone(try_generate_episode("What if the Moon vanished?"))

    def test_accepts_six_scene_short_and_long_episode(self):
        fake = FakeResponse(episode_payload())
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=[fake, fake, fake]):
                episode = try_generate_episode("What if the Moon vanished?")
        self.assertIsNotNone(episode)
        self.assertEqual(len(episode["scenes"]), 6)
        self.assertEqual(episode["scenes"][0]["seconds"], 6)
        self.assertGreaterEqual(len(episode["scenes"][0]["narration"].split()), 175)
        self.assertLessEqual(len(episode["scenes"][0]["narration"].split()), 235)

    def test_rejects_long_narration_outside_target(self):
        fake = FakeResponse(episode_payload(long_words=40))
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=[fake, fake, fake, fake, fake, fake, fake, fake, fake]):
                self.assertIsNone(try_generate_episode("What if the Moon vanished?"))


    def test_retries_when_first_response_has_no_text_content(self):
        empty = FakeResponse({"choices": [{"message": {"content": None}, "finish_reason": "stop"}]})
        valid = FakeResponse(episode_payload())
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=[empty, valid, valid, valid]) as mocked:
                episode = try_generate_episode("What if the Moon vanished?")
        self.assertIsNotNone(episode)
        self.assertEqual(mocked.call_count, 4)

    def test_accepts_multipart_text_content(self):
        payload = episode_payload()
        raw = payload["choices"][0]["message"]["content"]
        payload["choices"][0]["message"]["content"] = [{"type": "text", "text": raw}]
        fake = FakeResponse(payload)
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=[fake, fake, fake]):
                episode = try_generate_episode("What if the Moon vanished?")
        self.assertIsNotNone(episode)
        self.assertEqual(len(episode["scenes"]), 6)

    def test_retries_after_provider_rate_limit(self):
        limited = HTTPError(
            "https://openrouter.ai/api/v1/chat/completions",
            429,
            "Too Many Requests",
            {"Retry-After": "2"},
            io.BytesIO(b'{"error":{"message":"provider rate limit"}}'),
        )
        valid = FakeResponse(episode_payload())
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key"}, clear=False):
            with patch("urllib.request.urlopen", side_effect=[limited, valid, valid, valid]) as mocked:
                with patch("time.sleep") as sleep:
                    episode = try_generate_episode("What if the Moon vanished?")
        self.assertIsNotNone(episode)
        self.assertEqual(mocked.call_count, 4)
        sleep.assert_called_once_with(2.0)


if __name__ == "__main__":
    unittest.main()
