from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"


def probe(path: Path) -> dict:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_streams", "-show_format",
            "-of", "json", str(path),
        ],
        check=True, capture_output=True, text=True,
    )
    return json.loads(result.stdout)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"VALIDATION FAILED: {message}")


def main() -> int:
    episode_path = ARTIFACTS / "episode.json"
    audio_manifest_path = ARTIFACTS / "audio_manifest.json"
    attribution_path = ARTIFACTS / "attribution.json"
    short_path = ARTIFACTS / "future-files-episode.mp4"
    long_path = ARTIFACTS / "future-files-long.mp4"
    require(episode_path.exists(), "episode.json is missing")
    require(audio_manifest_path.exists(), "audio_manifest.json is missing")
    require(attribution_path.exists(), "attribution.json is missing")

    episode = json.loads(episode_path.read_text(encoding="utf-8"))
    audio_manifest = json.loads(audio_manifest_path.read_text(encoding="utf-8"))
    require(len(episode.get("scenes", [])) == 6, "episode must have six scenes")
    narration = sorted((ARTIFACTS / "narration").glob("scene-*.mp3"))
    require(len(narration) == 6, f"expected six narration MP3s, found {len(narration)}")
    for path in narration:
        require(path.stat().st_size > 1000, f"narration file is empty: {path.name}")

    for audio_name in ("future-files-short-mix.mp3", "future-files-long-mix.mp3", "future-files-original-ambient.mp3"):
        path = ARTIFACTS / audio_name
        require(path.exists() and path.stat().st_size > 1000, f"audio output missing or empty: {audio_name}")

    generation_mode = audio_manifest.get("generation_mode", "template")
    # Both model-written episodes and authored review previews contain six long narration clips.
    long_duration_bounds = (450.0, 600.0)
    expected = {
        short_path: (720, 1280, 15.0, 60.0),
        long_path: (1280, 720, long_duration_bounds[0], long_duration_bounds[1]),
    }
    results = {}
    for path, (width, height, minimum, maximum) in expected.items():
        require(path.exists() and path.stat().st_size > 10000, f"video missing or too small: {path.name}")
        meta = probe(path)
        streams = meta.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), None)
        audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
        require(video is not None, f"{path.name} has no video stream")
        require(audio is not None, f"{path.name} has no audio stream")
        require((video.get("width"), video.get("height")) == (width, height),
                f"{path.name} has wrong dimensions: {video.get('width')}x{video.get('height')}")
        duration = float(meta.get("format", {}).get("duration", 0))
        require(minimum <= duration <= maximum, f"{path.name} duration out of bounds: {duration:.2f}s")
        results[path.name] = {
            "bytes": path.stat().st_size,
            "dimensions": f"{width}x{height}",
            "duration_seconds": round(duration, 2),
            "video_codec": video.get("codec_name"),
            "audio_codec": audio.get("codec_name"),
            "audio_sample_rate": audio.get("sample_rate"),
        }

    print(json.dumps({
        "status": "passed",
        "title": episode.get("title"),
        "generation_mode": generation_mode,
        "narration_files": len(narration),
        "short_expected_seconds": audio_manifest.get("short_duration_seconds"),
        "videos": results,
        "attribution_records": len(json.loads(attribution_path.read_text(encoding="utf-8")).get("assets", [])),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
