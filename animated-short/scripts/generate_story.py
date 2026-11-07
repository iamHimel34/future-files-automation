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

def main() -> int:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("OPENROUTER_API_KEY is missing. Add it as a GitHub Actions secret or set it locally.")
    prompt = os.getenv("STORY_PROMPT", "").strip() or "A strange event in a quiet town leads to an unexpected reveal."
    model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"
    payload = {"model": model, "temperature": 0.9, "max_tokens": 2600, "messages": [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Create one fresh story from this seed: {prompt}. Six scenes must connect continuously."}
    ]}
    request = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
                 "HTTP-Referer": "https://github.com/iamHimel34/future-files-automation",
                 "X-Title": "Future Files Animated Shorts"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"OpenRouter HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')[:500]}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise SystemExit(f"OpenRouter request failed: {exc}") from exc
    try:
        raw = result["choices"][0]["message"]["content"]
        if isinstance(raw, list):
            raw = "".join(part.get("text", "") for part in raw if isinstance(part, dict))
        data = validate(json.loads(raw))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Invalid story response: {exc}") from exc
    for i, scene in enumerate(data["scenes"], 1):
        scene["audio"] = f"generated/scene-{i:02d}.mp3"
        scene["durationInFrames"] = 300
    data["totalFrames"] = 1800
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {data['title']} | {sum(count_words(s['narration']) for s in data['scenes'])} words | {result.get('model', model)}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
