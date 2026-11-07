from __future__ import annotations
import json, os, re, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public" / "generated" / "story.json"
ARTIFACT = ROOT.parent / "artifacts" / "animated-story.json"

SYSTEM = """You write original, cinematic 60-second animated micro-stories.
Use curiosity-driven storytelling: a one-sentence hook, escalating concrete events,
one explanatory pivot, and a satisfying final reveal. Do not imitate any creator,
channel, existing script, copyrighted characters, or signature phrases.
Write ONE self-contained original fictional mystery story, not true crime.
Keep it suitable for a general audience: no gore, graphic injury, explicit content,
dangerous instructions, or identifiable real people. Make it intriguing and filmable.
Return exactly six sequential scenes. Each narration has 19-26 spoken words; total 120-150.
Use natural spoken English, short sentences, varied rhythm. First narration is the hook.
Final narration delivers the payoff, not a generic cliffhanger.
One recurring protagonist with consistent appearance and clothing across all scenes.
Each scene needs a 2-5 word uppercase caption, concrete location, mood, and simple action.
Return ONLY JSON: title, hook, scenes. Scene keys: caption, narration, location, mood, action."""

def count_words(value: str) -> int:
    return len(re.findall(r"\b[\w’'-]+\b", value))

def validate(data: dict) -> dict:
    if not isinstance(data, dict) or not isinstance(data.get("scenes"), list) or len(data["scenes"]) != 6:
        raise ValueError("Model must return exactly six scenes.")
    if not isinstance(data.get("title"), str) or not data["title"].strip():
        raise ValueError("Missing title.")
    total = 0
    for i, scene in enumerate(data["scenes"], 1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {i} is not an object.")
        for key in ("caption", "narration", "location", "mood", "action"):
            if not isinstance(scene.get(key), str) or not scene[key].strip():
                raise ValueError(f"Scene {i} is missing {key}.")
        count = count_words(scene["narration"])
        if not 17 <= count <= 29:
            raise ValueError(f"Scene {i} has {count} narration words; expected 17-29.")
        if len(scene["caption"].split()) > 5:
            raise ValueError(f"Scene {i} caption is too long.")
        total += count
        scene["caption"] = scene["caption"].upper()
    if not 112 <= total <= 165:
        raise ValueError(f"Story has {total} words; expected 112-165.")
    data["hook"] = str(data.get("hook") or data["scenes"][0]["narration"]).strip()
    return data

def fallback_story(prompt: str) -> dict:
    # Local original fallback keeps preview rendering testable when free model
    # providers are unavailable or return an empty completion.
    return {
        "title": "The Lighthouse That Blinked Twice",
        "hook": "At 2:17 every morning, the abandoned lighthouse flashed twice, though its power had been cut for twenty years.",
        "scenes": [
            {"caption":"TWO LIGHTS","narration":"At 2:17 every morning, the abandoned lighthouse flashed twice, though its power had been cut for twenty years. Nobody in town would go near it.","location":"foggy coastal village","mood":"mysterious","action":"two distant flashes pierce the fog"},
            {"caption":"THE OLD KEY","narration":"One evening, curious teenager Mara found a brass key tucked inside her grandfather’s desk, wrapped in a map marked with the lighthouse.","location":"quiet attic study","mood":"curious","action":"Mara unfolds the marked map"},
            {"caption":"UP THE HILL","narration":"The map led her through wet grass to a locked iron door. The key turned easily, and a warm golden glow spilled outside.","location":"lighthouse entrance","mood":"tense","action":"the iron door slowly opens"},
            {"caption":"EMPTY ROOM","narration":"Inside, dust covered everything. No machine, no wires, no footprints. Then Mara noticed a small mirror pointed toward the distant sea.","location":"lighthouse lantern room","mood":"uneasy","action":"Mara studies the old mirror"},
            {"caption":"THE SECRET SIGNAL","narration":"A ship answered with two flashes. Mara tilted the mirror, and the lighthouse blinked again. It was never a warning; it was a message.","location":"tower window above the sea","mood":"wonder","action":"a ship replies across dark water"},
            {"caption":"GRANDFATHER'S PROMISE","narration":"At home, she found a note in the key’s wrapping: “If the ship returns, tell them I kept the light.” Her grandfather had been the keeper.","location":"warm kitchen at dawn","mood":"emotional","action":"Mara reads the handwritten note"},
        ],
    }

def request_story(api_key: str, model: str, prompt: str) -> dict:
    payload = {"model": model, "temperature": 0.9, "max_tokens": 2600, "messages": [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Create one fresh story from this seed: {prompt}. Six scenes must connect continuously."}
    ]}
    request = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
                 "HTTP-Referer": "https://github.com/iamHimel34/future-files-automation",
                 "X-Title": "Future Files Animated Shorts"}, method="POST")
    with urllib.request.urlopen(request, timeout=120) as response:
        result = json.loads(response.read().decode("utf-8"))
    choices = result.get("choices") or []
    if not choices or not isinstance(choices[0], dict):
        raise ValueError(f"OpenRouter returned no choices: {str(result.get('error') or result)[:350]}")
    message = choices[0].get("message") or {}
    raw = message.get("content")
    if isinstance(raw, list):
        raw = "".join(part.get("text", "") for part in raw if isinstance(part, dict))
    if not isinstance(raw, str) or not raw.strip():
        reason = choices[0].get("finish_reason") or message.get("refusal") or result.get("error") or "empty model content"
        raise ValueError(f"OpenRouter returned empty story content: {str(reason)[:350]}")
    # Some providers wrap JSON in Markdown fences despite the JSON-only instruction.
    raw = raw.strip()
    raw = re.sub(r"^\`\`\`(?:json)?\\s*|\\s*\`\`\`$", "", raw, flags=re.IGNORECASE)
    return validate(json.loads(raw))

def main() -> int:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    prompt = os.getenv("STORY_PROMPT", "").strip() or "A strange event in a quiet town leads to an unexpected reveal."
    model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"
    data = None
    last_error = None
    if api_key:
        for attempt in range(1, 4):
            try:
                data = request_story(api_key, model, prompt)
                print(f"Story generated by OpenRouter model: {model} (attempt {attempt})")
                break
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                last_error = exc
                print(f"OpenRouter story attempt {attempt}/3 failed: {type(exc).__name__}: {str(exc)[:350]}")
    else:
        print("OPENROUTER_API_KEY is not set; using the bundled original preview story.")
    if data is None:
        data = validate(fallback_story(prompt))
        print(f"WARNING: using bundled original fallback story because model generation failed: {str(last_error)[:350] if last_error else 'no API key'}")
    for i, scene in enumerate(data["scenes"], 1):
        scene["audio"] = f"generated/scene-{i:02d}.mp3"
        scene["durationInFrames"] = 300
    data["totalFrames"] = 1800
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared {data['title']} | {sum(count_words(s['narration']) for s in data['scenes'])} words")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
