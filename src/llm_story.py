from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


def try_generate_episode(topic: str) -> dict[str, Any] | None:
    """Generate an episode through OpenRouter when configured; return None for safe template fallback."""
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        print("OpenRouter key not configured; using built-in free template story.")
        return None

    model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"
    system_prompt = (
        "You write original, family-friendly speculative science stories for Future Files. "
        "Treat the premise as fiction, not factual reporting. Return ONLY valid JSON with keys: "
        "title, description, tags, hook, scenes. tags must be an array of 5-8 short strings. "
        "scenes must be exactly 6 objects; each has visual_prompt, caption, short_narration, narration, seconds. "
        "short_narration must be 11-17 words for a 35-55 second vertical Short. "
        "narration must be 190-220 words per scene for an approximately eight-minute landscape episode. "
        "The six long narrations must connect into one coherent story with a hook, escalating consequences, "
        "a meaningful twist, practical adaptation, and a memorable ending; avoid repeating the same idea. "
        "Every visual_prompt must describe a distinct cinematic shot and subject, not generic scenery, and "
        "must not ask for words rendered in the image. captions must be 2-5 words. Set seconds to 6. "
        "Do not include markdown fences or extra keys."
    )
    payload = {
        "model": model,
        "temperature": 0.85,
        "max_tokens": 3600,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Create one original Future Files episode from this premise: {topic}"},
        ],
        "response_format": {"type": "json_object"},
    }
    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/iamHimel34/future-files-automation",
            "X-Title": "Future Files Automation",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            response_data = json.loads(response.read().decode("utf-8"))
        raw = response_data["choices"][0]["message"]["content"]
        episode = json.loads(raw)
        scenes = episode.get("scenes")
        if not isinstance(scenes, list) or len(scenes) != 6:
            raise ValueError("LLM response must contain exactly six scenes")
        for scene in scenes:
            if not all(isinstance(scene.get(key), str) and scene[key].strip()
                       for key in ("visual_prompt", "caption", "short_narration", "narration")):
                raise ValueError("LLM scene is missing required text")
            short_words = len(scene["short_narration"].split())
            long_words = len(scene["narration"].split())
            if not 9 <= short_words <= 22:
                raise ValueError(
                    f"Short narration has {short_words} words; expected 9-22"
                )
            if not 175 <= long_words <= 235:
                raise ValueError(
                    f"Long narration has {long_words} words; expected 175-235"
                )
            if len(scene["caption"].split()) > 5:
                raise ValueError("Scene caption exceeds five words")
            scene["seconds"] = 6
        if not isinstance(episode.get("title"), str) or not episode["title"].strip():
            raise ValueError("LLM response has no title")
        if not isinstance(episode.get("description"), str):
            episode["description"] = f"An original speculative Future Files story about {topic}. #FutureFiles"
        if not isinstance(episode.get("tags"), list) or not episode["tags"]:
            episode["tags"] = ["future files", "what if", "speculative science"]
        episode["tags"] = [str(tag).strip() for tag in episode["tags"] if str(tag).strip()]
        if not isinstance(episode.get("hook"), str):
            episode["hook"] = scenes[0]["short_narration"]
        print(f"Generated episode with OpenRouter model: {model}")
        return episode
    except (urllib.error.URLError, TimeoutError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"OpenRouter generation unavailable ({type(exc).__name__}); using built-in template story.")
        return None
