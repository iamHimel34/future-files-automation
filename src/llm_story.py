from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import time
from typing import Any


def _extract_message_text(response_data: Any) -> str:
    """Handle standard text content, multipart text blocks, and OpenRouter error bodies."""
    if not isinstance(response_data, dict):
        raise ValueError("OpenRouter returned a non-object response")
    api_error = response_data.get("error")
    if isinstance(api_error, dict):
        code = api_error.get("code", "unknown")
        message = str(api_error.get("message", "unspecified API error"))[:180]
        raise ValueError(f"OpenRouter API error {code}: {message}")

    choices = response_data.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ValueError("OpenRouter response contained no completion choices")
    choice = choices[0]
    message = choice.get("message")
    if not isinstance(message, dict):
        raise ValueError("OpenRouter response contained no assistant message")

    content = message.get("content")
    if isinstance(content, str) and content.strip():
        return content.strip()
    if isinstance(content, list):
        text_parts = []
        for part in content:
            if isinstance(part, str) and part.strip():
                text_parts.append(part.strip())
            elif isinstance(part, dict):
                part_text = part.get("text")
                if isinstance(part_text, str) and part_text.strip():
                    text_parts.append(part_text.strip())
        if text_parts:
            return "\n".join(text_parts)

    usage = response_data.get("usage", {})
    completion_tokens = usage.get("completion_tokens") if isinstance(usage, dict) else None
    token_details = usage.get("completion_tokens_details", {}) if isinstance(usage, dict) else {}
    reasoning_tokens = token_details.get("reasoning_tokens") if isinstance(token_details, dict) else None
    visible_tokens = (
        completion_tokens - reasoning_tokens
        if isinstance(completion_tokens, (int, float)) and isinstance(reasoning_tokens, (int, float))
        else None
    )
    finish_reason = str(choice.get("finish_reason", "unknown"))
    raise ValueError(
        "OpenRouter returned no usable text content "
        f"(finish_reason={finish_reason}, completion_tokens={completion_tokens}, "
        f"reasoning_tokens={reasoning_tokens}, visible_tokens={visible_tokens})"
    )


def _parse_episode_json(raw: str) -> dict[str, Any]:
    """Parse JSON even when a model wraps it in Markdown or adds a short preamble."""
    cleaned = raw.strip()
    fence = chr(96) * 3
    if cleaned.startswith(fence):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
        if cleaned.rstrip().endswith(fence):
            cleaned = cleaned.rstrip()[:-3].strip()
    try:
        episode = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("OpenRouter response did not contain a JSON object")
        episode = json.loads(cleaned[start:end + 1])
    if not isinstance(episode, dict):
        raise ValueError("OpenRouter episode JSON must be an object")
    return episode


def try_generate_episode(topic: str) -> dict[str, Any] | None:
    """Generate three independently validated story pairs through OpenRouter."""
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        print("OpenRouter key not configured; creating a clearly labelled local preview. No preview is eligible for publishing.")
        return None

    model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"
    episode: dict[str, Any] = {}
    all_scenes: list[dict[str, Any]] = []
    settings = [
        "a quiet overnight workplace, with an unusual but plausible access record",
        "an ordinary residential building, with a confusing sound or building-system event",
        "a late-night roadside business, with a stranger and an unexplained detail",
    ]

    for story_number, setting in enumerate(settings, start=1):
        system_prompt = (
            "You are an original suspense anthology writer for Future Files After Dark. "
            "Write restrained, conversational, first-person fictional suspense. Do not imitate any existing creator, "
            "their scripts, signature phrases, branding, or known premises. Keep it non-graphic and suitable for a broad audience. "
            f"This is story {story_number} of a three-story episode. It must be a distinct, self-contained mini-story. "
            "Return exactly TWO scenes for this one story, in chronological order. Together the two narration fields must form "
            "one complete story with an ordinary setting, concrete unsettling incident, plausible escalation, and a satisfying or lingering ending. "
            "Each narration field MUST contain 180-210 words. Do not summarize, outline, or stop early. "
            "Each short_narration field MUST contain 11-17 words. Each caption must contain 2-5 words. "
            "Each visual_prompt must contain at least 10 words, start with a searchable place or subject, and describe a distinct realistic cinematic still. "
            "Return one JSON object with keys title, description, tags, hook, scenes. The scenes array must contain exactly two objects, "
            "each with visual_prompt, caption, short_narration, narration. Include useful title/description/tags/hook metadata. "
            "The description must clearly say these are fictional stories, not verified events. The hook must be 8-24 words. "
            "No Markdown, preamble, commentary, or extra keys."
        )
        user_prompt = (
            f"Episode collection premise: {topic}. Write only story {story_number} of 3. "
            f"Use this distinct setting direction: {setting}. Do not refer to the other stories. "
            "Scene 1 establishes the incident and raises a specific question. Scene 2 escalates naturally and resolves or deliberately leaves that question open. "
            "Make the narration full-length: 180-210 words in EACH scene, not total. Return exactly two scenes."
        )

        part: dict[str, Any] | None = None
        last_error: Exception | None = None
        for attempt in range(3):
            payload = {
                "model": model,
                "temperature": 0.8 if attempt == 0 else 0.55,
                "max_tokens": 4200,
                "reasoning": {"enabled": False},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": user_prompt + (
                            "\nSTRICT REPAIR: Output exactly two complete scenes. Each narration must be 180-210 words. Do not shorten."
                            if attempt > 0 else ""
                        ),
                    },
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
                try:
                    with urllib.request.urlopen(request, timeout=120) as response:
                        response_data = json.loads(response.read().decode("utf-8"))
                except urllib.error.HTTPError as exc:
                    body = exc.read().decode("utf-8", errors="replace")[:220]
                    retryable = exc.code in {408, 409, 425, 429, 500, 502, 503, 504}
                    if retryable and attempt < 2:
                        retry_after = exc.headers.get("Retry-After") if exc.headers else None
                        try:
                            delay = (
                                max(0.0, min(float(retry_after), 20.0))
                                if retry_after else min(4.0 * (2 ** attempt), 20.0)
                            )
                        except (TypeError, ValueError):
                            delay = min(4.0 * (2 ** attempt), 20.0)
                        print(f"OpenRouter HTTP {exc.code} for story {story_number}; retrying after {delay:g}s.")
                        if delay:
                            time.sleep(delay)
                        continue
                    raise ValueError(f"OpenRouter HTTP {exc.code}: {body}") from exc

                raw = _extract_message_text(response_data)
                part = _parse_episode_json(raw)
                scenes = part.get("scenes")
                if not isinstance(scenes, list) or len(scenes) != 2:
                    raise ValueError(f"Story {story_number}: model must return exactly two scenes")
                for index, scene in enumerate(scenes, start=1):
                    if not isinstance(scene, dict):
                        raise ValueError(f"Story {story_number}, scene {index}: invalid scene object")
                    for key in ("visual_prompt", "caption", "short_narration", "narration"):
                        if not isinstance(scene.get(key), str) or not scene[key].strip():
                            raise ValueError(f"Story {story_number}, scene {index}: missing {key}")
                    short_words = len(scene["short_narration"].split())
                    long_words = len(scene["narration"].split())
                    if not 11 <= short_words <= 17:
                        raise ValueError(f"Story {story_number}, scene {index}: short narration has {short_words} words")
                    if not 175 <= long_words <= 235:
                        raise ValueError(f"Story {story_number}, scene {index}: long narration has {long_words} words")
                    if not 2 <= len(scene["caption"].split()) <= 5:
                        raise ValueError(f"Story {story_number}, scene {index}: caption must be 2-5 words")
                    if len(scene["visual_prompt"].split()) < 8:
                        raise ValueError(f"Story {story_number}, scene {index}: visual prompt is too short")
                    scene["seconds"] = 6

                if story_number == 1:
                    episode = {
                        "title": str(part.get("title", "")).strip(),
                        "description": str(part.get("description", "")).strip(),
                        "tags": part.get("tags", []),
                        "hook": str(part.get("hook", "")).strip(),
                    }
                all_scenes.extend(scenes)
                print(f"Generated story {story_number}/3 using OpenRouter.")
                break
            except (urllib.error.URLError, TimeoutError, KeyError, TypeError, ValueError, IndexError) as exc:
                last_error = exc
                print(f"OpenRouter story {story_number}, attempt {attempt + 1}/3 failed: {type(exc).__name__}: {str(exc)[:200]}")
                if attempt == 2:
                    print(f"Story {story_number} failed validation after three attempts.")

        if part is None:
            error_name = type(last_error).__name__ if last_error else "unknown"
            print(f"OpenRouter could not produce story {story_number}: {error_name}. Using non-publishable preview fallback.")
            return None

    if len(all_scenes) != 6:
        print("OpenRouter did not return all six validated scenes; refusing partial episode.")
        return None
    if len(episode.get("title", "")) < 12:
        print("OpenRouter episode metadata missing a usable title.")
        return None

    description = episode.get("description", "")
    if len(description) < 100 or "fiction" not in description.lower():
        episode["description"] = (
            f"{description}\n\nThese are original fictional suspense stories, not reports of real events. "
            "Which story would you have found most unsettling?"
        ).strip()
    tags = episode.get("tags")
    if not isinstance(tags, list):
        tags = []
    defaults = ["future files", "fictional horror stories", "scary stories", "first person horror", "suspense stories"]
    episode["tags"] = list(dict.fromkeys([str(tag).strip() for tag in tags if str(tag).strip()] + defaults))[:8]
    hook = episode.get("hook", "")
    if not isinstance(hook, str) or not 8 <= len(hook.split()) <= 32:
        episode["hook"] = all_scenes[0]["short_narration"]
    episode["scenes"] = all_scenes
    print("Generated complete six-scene episode using three validated OpenRouter story requests.")
    return episode
