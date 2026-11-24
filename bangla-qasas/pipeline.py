from __future__ import annotations
import argparse, asyncio, json, os, shutil, subprocess, urllib.error, urllib.request
from pathlib import Path
from typing import Any
from visuals import render_scene, render_thumbnail

ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = ROOT.parent / "artifacts" / "bangla-qasas"
SAMPLE_FILE = ROOT / "story.sample.json"
SHORT_SIZE, LONG_SIZE = (1080, 1920), (1920, 1080)
SHORT_VOICE = os.getenv("TTS_VOICE", "bn-BD-NabanitaNeural")
VOICE_FALLBACKS = ["bn-BD-NabanitaNeural", "bn-IN-BashkarNeural"]
SUPPORTED_SETTINGS = {"rain_market", "shop_close", "street_rain", "home_night", "shop_morning", "market_morning"}
SUPPORTED_FOCUS = {"rafi", "karim", "both"}

def scaled_size(size: tuple[int, int], scale: float) -> tuple[int, int]:
    if not 0.25 <= scale <= 1.0:
        raise ValueError("render scale must be between 0.25 and 1.0")
    return tuple(max(2, int(round(d * scale / 2)) * 2) for d in size)  # type: ignore[return-value]

def sample_story() -> dict[str, Any]:
    data = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))
    data["generation_mode"] = "sample"
    return data

def validate_story(story: dict[str, Any]) -> None:
    for key in ("title", "description", "moral", "short_scenes", "long_scenes"):
        if key not in story:
            raise ValueError(f"Story is missing required field: {key}")
    if not str(story["title"]).strip():
        raise ValueError("Story title is empty")
    if not any(t in str(story["description"]).lower() for t in ("কল্পিত", "কাল্পনিক")):
        raise ValueError("Story description needs a fiction disclosure")
    for key, count, low, high in (("short_scenes", 8, 7, 20), ("long_scenes", 8, 55, 140)):
        scenes = story[key]
        if not isinstance(scenes, list) or len(scenes) != count:
            raise ValueError(f"Story must contain exactly {count} {key.replace('_', ' ')}")
        for i, scene in enumerate(scenes, 1):
            if not isinstance(scene, dict):
                raise ValueError(f"{key} scene {i} must be an object")
            words = str(scene.get("narration", "")).strip().split()
            if not words:
                raise ValueError(f"{key[:-1]} {i} narration is empty")
            if not low <= len(words) <= high:
                raise ValueError(f"{key[:-1]} {i} has {len(words)} words; expected {low}-{high}")
            if not str(scene.get("caption", "")).strip():
                raise ValueError(f"{key[:-1]} {i} caption is empty")
            setting = str(scene.get("setting", "")).strip()
            if setting not in SUPPORTED_SETTINGS:
                raise ValueError(f"{key[:-1]} {i} has unsupported setting: {setting}")
            focus = str(scene.get("focus", "rafi")).strip()
            if focus not in SUPPORTED_FOCUS:
                raise ValueError(f"{key[:-1]} {i} has unsupported character focus: {focus}")
    note = str(story.get("religious_note", ""))
    if not note or not any(t in note for t in ("কোনো আয়াত", "কোনো হাদিস", "উদ্ধৃতি")):
        raise ValueError("Religious-reference note must clarify whether scripture is quoted")

def _extract_text(data: dict[str, Any]) -> str:
    choices = data.get("choices") or []
    if not choices:
        raise ValueError("OpenRouter returned no choices")
    content = (choices[0].get("message") or {}).get("content")
    if isinstance(content, list):
        content = "".join(str(x.get("text", "")) for x in content if isinstance(x, dict))
    if not isinstance(content, str) or not content.strip():
        raise ValueError("OpenRouter returned empty story text")
    cleaned = content.strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("OpenRouter response did not contain a JSON object")
    return cleaned[start:end + 1]

def generate_story() -> dict[str, Any]:
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        print("No OPENROUTER_API_KEY; using bundled sample story.")
        return sample_story()
    model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"
    system = """তুমি বাংলাদেশের দর্শকদের জন্য মৌলিক বাংলা ইসলামি নৈতিক গল্প লেখো। কোনো বিদ্যমান চ্যানেলের স্ক্রিপ্ট, চরিত্র, বাক্য, শিরোনাম বা ব্র্যান্ড অনুকরণ করবে না। গল্পটি সম্পূর্ণ কল্পিত, আবেগপূর্ণ, সংযত এবং বাংলাদেশি পরিবেশে হবে। সততা, দয়া, আমানত বা মানুষের উপকারের একটি স্পষ্ট নৈতিক শিক্ষা থাকবে। কোনো আয়াত বা হাদিস উদ্ধৃত করবে না এবং ধর্মীয় সূত্র/নম্বর বানাবে না। description-এ স্পষ্ট fiction disclosure থাকবে। JSON keys: title, short_title, hook, description, moral, religious_note, characters, short_scenes, long_scenes. 8 short_scenes, each 7-20 words; 8 long_scenes, each 55-140 words. Every scene has caption, setting, focus, narration. setting: rain_market, shop_close, street_rain, home_night, shop_morning, market_morning. focus: rafi, karim, both. religious_note says no Quran/Hadith quotation. Return valid JSON only."""
    payload = {"model": model, "temperature": 0.8, "max_tokens": 7000,
      "response_format": {"type": "json_object"},
      "messages": [{"role": "system", "content": system},
       {"role": "user", "content": "বৃষ্টিভেজা বাজারে এক তরুণ দোকানকর্মী ও এক বয়স্ক প্রতিবেশীর সাহায্য, কৃতজ্ঞতা ও স্বাভাবিক কিন্তু শক্তিশালী সমাপ্তি নিয়ে নতুন গল্প লেখো।"}]}
    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",
      data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
      headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
       "HTTP-Referer": "https://github.com/iamHimel34/future-files-automation", "X-Title": "Bangla Qasas"},
      method="POST")
    try:
        with urllib.request.urlopen(req, timeout=100) as response:
            data = json.loads(response.read().decode("utf-8"))
        story = json.loads(_extract_text(data))
        story["generation_mode"] = "openrouter"
        validate_story(story)
        print("Generated OpenRouter story:", data.get("model", model))
        return story
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
        print(f"Story generation failed ({type(exc).__name__}: {exc}); using sample.")
        return sample_story()

async def _synthesize_async(text: str, path: Path) -> str:
    try:
        import edge_tts
    except ImportError:
        edge_tts = None
    last_error = None
    if edge_tts is not None:
        for voice in [SHORT_VOICE] + [v for v in VOICE_FALLBACKS if v != SHORT_VOICE]:
            try:
                await edge_tts.Communicate(text, voice, rate="-8%", pitch="+0Hz", volume="+0%").save(str(path))
                if path.exists() and path.stat().st_size > 2000:
                    return voice
                raise RuntimeError("Empty TTS output")
            except Exception as exc:
                last_error = exc
                path.unlink(missing_ok=True)
                print(f"{voice} failed: {type(exc).__name__}: {exc}")
    exe, ffmpeg = shutil.which("espeak-ng") or shutil.which("espeak"), shutil.which("ffmpeg")
    if exe and ffmpeg:
        wav = path.with_suffix(".wav")
        try:
            spoken = subprocess.run([exe, "-v", "bn", "-s", "145", "-w", str(wav), text],
              capture_output=True, text=True, timeout=90)
            if spoken.returncode or not wav.exists() or wav.stat().st_size < 2000:
                raise RuntimeError(spoken.stderr or "eSpeak returned no Bengali audio")
            encoded = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(wav),
              "-codec:a", "libmp3lame", "-b:a", "128k", str(path)],
              capture_output=True, text=True, timeout=90)
            if encoded.returncode or not path.exists() or path.stat().st_size < 2000:
                raise RuntimeError(encoded.stderr or "MP3 encoding failed")
            wav.unlink(missing_ok=True)
            print("Using offline eSpeak Bengali voice (less natural than neural TTS).")
            return "espeak-bn"
        except Exception as exc:
            wav.unlink(missing_ok=True)
            last_error = exc
    raise RuntimeError(f"All Bengali TTS options failed: {last_error or 'install Edge TTS or eSpeak Bengali'}")

def synthesize(text: str, path: Path) -> str:
    return asyncio.run(_synthesize_async(text, path))

def _run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"Command failed: {' '.join(cmd[:4])}\n{(p.stderr or p.stdout)[-3000:]}")

def media_duration(path: Path) -> float:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
      "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, check=True)
    return max(0.1, float(p.stdout.strip()))

def _stamp(seconds: float) -> str:
    ms = max(0, round(seconds * 1000))
    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"

def subtitle_margin_for_height(height: int) -> int:
    """Return MarginV in libass's default 288px PlayResY coordinate space."""
    if height <= 0:
        raise ValueError("Subtitle frame height must be positive")
    desired_margin_px = height * 0.20
    return round(desired_margin_px * 288 / height)

def make_subtitles(rows: list[dict[str, Any]]) -> str:
    cues, number, offset = [], 1, 0.0
    for row in rows:
        words = str(row["narration"]).split()
        chunks = [words[i:i + 3] for i in range(0, len(words), 3)]
        weights = [sum(max(1, len(w)) for w in chunk) for chunk in chunks]
        total = sum(weights) or 1
        usable, cursor = max(0.1, row["duration"] - 0.15), offset + 0.05
        for chunk, weight in zip(chunks, weights):
            end = min(offset + row["duration"], cursor + usable * weight / total)
            cues += [str(number), f"{_stamp(cursor)} --> {_stamp(max(cursor + 0.08, end))}", " ".join(chunk), ""]
            cursor, number = end, number + 1
        offset += row["duration"]
    return "\n".join(cues)

def render_format(scenes: list[dict[str, Any]], story: dict[str, Any], out: Path,
                  name: str, size: tuple[int, int], subtitle_size: int) -> dict[str, Any]:
    width, height = size
    folder = out / name
    folder.mkdir(parents=True, exist_ok=True)
    rows, voices = [], set()
    font_size, margin = max(18, round(subtitle_size * width / (1080 if name == "short" else 1920))), subtitle_margin_for_height(height)
    style = f"FontName=Noto Sans Bengali,FontSize={font_size},PrimaryColour=&H00FFFFFF,OutlineColour=&HCC101010,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV={margin}"
    for i, scene in enumerate(scenes, 1):
        audio, image, segment = folder / f"voice_{i:02d}.mp3", folder / f"scene_{i:02d}.png", folder / f"segment_{i:02d}.mp4"
        voices.add(synthesize(scene["narration"], audio))
        duration = media_duration(audio)
        render_scene(scene, i, str(story["title"]), name, image, size)
        local_srt = folder / f"captions_{i:02d}.srt"
        local_srt.write_text(make_subtitles([{"narration": scene["narration"], "duration": duration}]), encoding="utf-8")
        srt_path = str(local_srt.resolve()).replace("\\", "/").replace(":", "\\:")
        zoom = "min(zoom+0.00055,1.13)" if name == "short" else "min(zoom+0.00020,1.10)"
        # Alternate slow pans so adjacent scenes do not feel like repeated static cards.
        pan_x = "iw/2-(iw/zoom/2)+((on/24)*0.35)" if i % 2 else "iw/2-(iw/zoom/2)-((on/24)*0.35)"
        pan_y = "ih/2-(ih/zoom/2)+((on/24)*0.12)" if i % 3 == 0 else "ih/2-(ih/zoom/2)"
        vf = f"zoompan=z='{zoom}':x='{pan_x}':y='{pan_y}':d=1:s={width}x{height}:fps=24,format=yuv420p,subtitles='{srt_path}':force_style='{style}'"
        _run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-loop", "1", "-framerate", "24",
          "-i", str(image), "-i", str(audio), "-vf", vf, "-t", f"{duration:.3f}",
          "-c:v", "libx264", "-preset", "ultrafast", "-threads", "2", "-crf", "24",
          "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(segment)])
        rows.append({"narration": scene["narration"], "segment": str(segment), "duration": duration})
    full_srt = folder / "captions.srt"
    full_srt.write_text(make_subtitles(rows), encoding="utf-8")
    concat = folder / "concat.txt"
    concat.write_text("\n".join("file '" + str(Path(r["segment"]).resolve()).replace("'", "'\\''") + "'" for r in rows) + "\n", encoding="utf-8")
    video = out / f"golper-alo-{name}.mp4"
    _run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
      "-i", str(concat), "-c", "copy", "-movflags", "+faststart", str(video)])
    thumb = out / f"golper-alo-{name}-thumbnail.jpg"
    render_thumbnail(story, scenes[0], thumb, (1280, 720))
    meta = probe_video(video)
    if (meta["width"], meta["height"]) != size or not meta["has_audio"]:
        raise RuntimeError(f"Invalid {name} output: {meta}")
    return {"video": str(video), "thumbnail": str(thumb), "captions": str(full_srt),
      "duration_seconds": round(meta["duration_seconds"], 2), "width": meta["width"],
      "height": meta["height"], "voices": sorted(voices)}

def probe_video(path: Path) -> dict[str, Any]:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
      "stream=codec_type,codec_name,width,height:format=duration", "-of", "json", str(path)],
      capture_output=True, text=True, check=True)
    data = json.loads(p.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    return {"codec": video.get("codec_name"), "width": video.get("width"), "height": video.get("height"),
      "has_audio": audio is not None, "duration_seconds": float((data.get("format") or {}).get("duration", 0))}

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force-sample", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--render-scale", type=float, default=float(os.getenv("RENDER_SCALE", "1.0")))
    args = parser.parse_args(argv)
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    story = sample_story() if args.force_sample else generate_story()
    validate_story(story)
    (out / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Story: {story['title']} | generation: {story.get('generation_mode', 'unknown')}")
    short = render_format(story["short_scenes"], story, out, "short", scaled_size(SHORT_SIZE, args.render_scale), 30)
    long = render_format(story["long_scenes"], story, out, "long", scaled_size(LONG_SIZE, args.render_scale), 26)
    summary = {"channel": story.get("channel_name", "গল্পের আলো"), "title": story["title"],
      "generation_mode": story.get("generation_mode", "unknown"), "religious_note": story["religious_note"],
      "youtube_upload": False, "short": short, "long": long}
    (out / "build-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
