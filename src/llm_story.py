from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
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
        print("OpenRouter key not configured; using built-in free template story.")
        return None

    model = os.getenv("OPENROUTER_MODEL", "google/gemma-4-31b-it:free").strip() or "google/gemma-4-31b-it:free"
    system_prompt = (
        "You are the lead writer for a high-retention, cinematic speculative-story channel called Future Files. "
        "Treat the premise as fiction, not factual reporting. Every episode must feel specifically written for its premise, not like a reusable template. Return ONLY valid JSON with keys: "
        "title, description, tags, hook, scenes. tags must be an array of 5-8 short strings. "
        "scenes must be exactly 6 objects; each has visual_prompt, caption, short_narration, narration, seconds. "
        "short_narration must be 11-17 words for a 35-55 second vertical Short. "
        "narration must be 190-220 words per scene for an approximately eight-minute landscape episode. "
        "The six long narrations must connect into one coherent story with a hook, escalating consequences, "
        "a meaningful twist caused by an earlier event, a concrete choice with a cost, and a memorable ending. "
        "Each scene must add a NEW event, clue, decision, or consequence; never restate the premise, pad with generic claims, "
        "or repeat phrases like 'the first surprise', 'the real danger', 'find a way forward', or 'the future'. "
        "Use specific objects, places, sensory details, measurable stakes when plausible, and cause-and-effect. "
        "Keep the scenario clearly speculative; do not invent real-world statistics or present fiction as news. "
        "Write titles under 60 characters that create a specific curiosity gap without generic clickbait. "
        "The hook must immediately establish a concrete strange event and an unanswered question; do not start with 'Imagine' or channel branding. "
        "Every visual_prompt must describe a different, physically specific cinematic shot that could be illustrated; vary shot size, setting, action, and lighting. "
        "No generic space scenery unless the scene actually takes place in space. Do not ask for words rendered in the image. "
        "Captions must be 2-5 words and should tease the scene rather than summarize it. Set seconds to 6. "
        "Description must clearly state the speculative premise and include a natural viewer question. Do not include markdown fences or extra keys."
    )
    base_payload = {
        "model": model,
        "temperature": 0.85,
        "max_tokens": 8000,
                "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Create one original Future Files episode from this premise: {topic}"},
        ],
        "response_format": {"type": "json_object"},
    }

    last_error: Exception | None = None
    for attempt in range(2):
        payload = json.loads(json.dumps(base_payload))
        if attempt == 1:
            # Some free endpoints return empty or non-text structured output. Retry in plain text.
            payload.pop("response_format", None)
            payload["temperature"] = 0.65
            payload["max_tokens"] = 10000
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
                if not 9 <= short_words <= 22:
                    raise ValueError(f"Short narration in scene {index} has {short_words} words; expected 9-22")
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
            if not isinstance(episode.get("hook"), str) or not episode["hook"].strip():
                episode["hook"] = scenes[0]["short_narration"]
            print(f"Generated episode with OpenRouter model: {actual_model} (attempt {attempt + 1})")
            return episode
        except (urllib.error.URLError, TimeoutError, KeyError, TypeError, ValueError, IndexError) as exc:
            last_error = exc
            print(f"OpenRouter attempt {attempt + 1}/2 failed: {type(exc).__name__}: {str(exc)[:220]}")
            if attempt == 0:
                print("Retrying once with plain-text JSON output.")
    error_name = type(last_error).__name__ if last_error else "unknown"
    print(f"OpenRouter generation failed after two attempts ({error_name}); using built-in template story.")
    return None
