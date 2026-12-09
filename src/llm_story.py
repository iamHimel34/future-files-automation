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
    """Generate an episode through OpenRouter; return None only after robust retries fail."""
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        print("OpenRouter key not configured; creating a clearly labelled local preview. No preview is eligible for publishing.")
        return None

    model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"
    system_prompt = (
        "You are the original lead writer for Future Files After Dark, a channel publishing three-part fictional suspense anthologies. "
        "Create grounded, original first-person stories with the restrained pacing of an audio storyteller: intimate, conversational, observant, and quietly unsettling. "
        "Use broad suspense/horror genre conventions only. Do not imitate any existing creator's exact voice, signature phrases, scripts, branding, or known story premises. "
        "The episode contains exactly THREE distinct fictional stories. Use exactly six scenes: scenes 1-2 are story one, scenes 3-4 are story two, and scenes 5-6 are story three. "
        "Each pair must be a complete mini-story with its own narrator, ordinary setting, specific unsettling incident, escalation, and satisfying or lingering ending. "
        "Narrate every story in first person ('I', 'my', 'we') as a personal account, but clearly label the work as fiction in the description. Never claim the stories are true, verified, submitted by viewers, or real events. "
        "The long narration must be 190-215 words per scene, for an approximately 8-10 minute landscape episode. Keep spoken English natural, use contractions, and vary sentence length. "
        "The six short_narration lines must each be 11-17 words and work together as a 35-55 second teaser without revealing every ending. "
        "Each story should open with a concrete detail or event, build tension through plausible cause and effect, and avoid generic filler, repeated beats, and over-explaining the mystery. "
        "Use fresh settings and varied endings. Avoid cliches such as 'I will never forget', 'you won't believe', 'the real danger', or 'it was only the beginning'. "
        "Keep the suspense non-graphic: no gore, explicit injury detail, sexual content, or instructions for wrongdoing. Do not involve identifiable real people. "
        "Visual prompts must begin with a concise searchable subject/place (for example, 'Empty apartment hallway, ...'), then describe a different realistic cinematic still for that scene. Vary location, object, framing, and lighting. No text rendered inside images. "
        "The hook must be 8-24 words, begin with a concrete unsettling event, and be suitable as the first spoken line. Captions must be 2-5 words, punchy but not clickbait. Set seconds to 6. "
        "Write a specific title under 60 characters without claiming the stories are true. Description must say these are original fictional stories and include one natural viewer question. "
        "Return ONLY valid JSON with keys title, description, tags, hook, scenes. tags must be an array of 5-8 short strings. Each scene needs visual_prompt, caption, short_narration, narration, seconds. No extra keys, markdown fences, or preamble."
    )
    base_payload = {
        "model": model,
        "temperature": 0.85,
        "max_tokens": 8000,
        # Prevent reasoning-first free models from consuming the entire completion budget.
        "reasoning": {"enabled": False},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Create one original After Dark episode from this collection premise: {topic}. The three stories must be distinct fictional first-person accounts."},
        ],
        "response_format": {"type": "json_object"},
    }

    last_error: Exception | None = None
    for attempt in range(3):
        payload = json.loads(json.dumps(base_payload))
        if attempt >= 1:
            # Some free endpoints return empty or non-text structured output. Retry in plain text.
            payload.pop("response_format", None)
            payload["temperature"] = 0.65
            payload["max_tokens"] = 8000
            if attempt == 2:
                payload["temperature"] = 0.5
                payload["messages"][1]["content"] += (
                    "\\nKeep all six narration scenes complete at 175-235 words each. "
                    "Do not summarize or shorten the stories to fit the response."
                )
            payload["messages"][1]["content"] += (
                "\nReturn the full six-scene episode now. The entire response must be one JSON object, "
                "with no Markdown, preamble, tool calls, or extra keys."
            )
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
                            max(0.0, min(float(retry_after), 30.0))
                            if retry_after is not None
                            else min(5.0 * (2 ** attempt), 30.0)
                        )
                    except (TypeError, ValueError):
                        delay = min(5.0 * (2 ** attempt), 30.0)
                    print(
                        f"OpenRouter HTTP {exc.code}; retrying through the free-model router "
                        f"after {delay:g}s."
                    )
                    if delay:
                        time.sleep(delay)
                    continue
                raise ValueError(f"OpenRouter HTTP {exc.code}: {body}") from exc

            actual_model = str(response_data.get("model", model)) if isinstance(response_data, dict) else model
            raw = _extract_message_text(response_data)
            episode = _parse_episode_json(raw)
            scenes = episode.get("scenes")
            if not isinstance(scenes, list) or len(scenes) != 6:
                raise ValueError("LLM response must contain exactly six scenes")
            for index, scene in enumerate(scenes, start=1):
                if not isinstance(scene, dict):
                    raise ValueError(f"LLM scene {index} is not a JSON object")
                for key in ("visual_prompt", "caption", "short_narration", "narration"):
                    if not isinstance(scene.get(key), str) or not scene[key].strip():
                        raise ValueError(f"LLM scene {index} is missing required text: {key}")
                short_words = len(scene["short_narration"].split())
                long_words = len(scene["narration"].split())
                if not 11 <= short_words <= 17:
                    raise ValueError(f"Short narration in scene {index} has {short_words} words; expected 11-17")
                if not 175 <= long_words <= 235:
                    raise ValueError(f"Long narration in scene {index} has {long_words} words; expected 175-235")
                if len(scene["caption"].split()) > 5:
                    raise ValueError(f"Scene {index} caption exceeds five words")
                scene["seconds"] = 6

            if not isinstance(episode.get("title"), str) or not episode["title"].strip():
                raise ValueError("LLM response has no title")
            description = episode.get("description")
            if not isinstance(description, str) or len(description.strip()) < 100:
                episode["description"] = (
                    f"{str(description or '').strip()}\n\n"
                    f"Future Files explores the speculative scenario: {topic}. "
                    "What would you do if it happened? #FutureFiles"
                ).strip()
            tags = episode.get("tags")
            if not isinstance(tags, list):
                tags = []
            tags = [str(tag).strip() for tag in tags if str(tag).strip()]
            defaults = ["future files", "what if", "speculative science", "future scenarios", "cinematic story"]
            episode["tags"] = list(dict.fromkeys(tags + defaults))[:8]
            hook_text = episode.get("hook")
            hook_word_count = len(hook_text.split()) if isinstance(hook_text, str) else 0
            if not isinstance(hook_text, str) or not 8 <= hook_word_count <= 32:
                # Use a complete, already-validated teaser line rather than a weak model-generated fragment.
                episode["hook"] = scenes[0]["short_narration"]
            print(f"Generated episode with OpenRouter model: {actual_model} (attempt {attempt + 1})")
            return episode
        except (urllib.error.URLError, TimeoutError, KeyError, TypeError, ValueError, IndexError) as exc:
            last_error = exc
            print(f"OpenRouter attempt {attempt + 1}/3 failed: {type(exc).__name__}: {str(exc)[:220]}")
            if attempt < 2:
                print("Retrying with a simpler JSON-only request.")
    error_name = type(last_error).__name__ if last_error else "unknown"
    print(f"OpenRouter generation failed after three attempts ({error_name}); using a clearly labelled local preview story.")
    return None
