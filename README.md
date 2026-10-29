# Future Files Automation

A free-first GitHub Actions pipeline for **Future Files**, scheduled daily at 14:00 UTC.

## What the pipeline creates

Each run creates a six-scene speculative story, a vertical Short, a 16:9 landscape video, a thumbnail, an avatar, a channel banner, and a Wikimedia Commons attribution ledger.

Narration uses Edge TTS, with offline `espeak-ng` fallback if the remote voice service fails. FFmpeg creates an original procedural ambient audio bed and mixes narration into both MP4s. The renderers use licensed still imagery with slow pan/zoom movement, subtle particles, scene titles, and approximate phrase-level subtitles. The visual treatment is a motion-animated still-image montage, not AI-generated moving footage. A validation step checks file presence, dimensions, durations, and audio streams before upload.

With a working OpenRouter key, the pipeline generates separate short and long narration: the Short targets 35-55 seconds, while the landscape episode targets about eight minutes. If `OPENROUTER_API_KEY` is missing or generation fails validation, a reliable built-in template produces the Short and a 72-second landscape companion instead. The visuals are animated still images—not text-to-video AI footage.

## Upload behavior

- **Scheduled and manual runs:** request public visibility for the Short and landscape video (`YOUTUBE_PRIVACY_STATUS=public`). YouTube may still restrict visibility depending on API project verification.
- **Push runs:** build, render, validate, and store artifacts; do not upload videos. When `OPENROUTER_API_KEY` is configured, the quality gate also runs on pushes so generation regressions are caught before the next scheduled upload.
- **Publishing quality gate:** scheduled/manual runs must pass the automated script/title/scene checks and use model-generated content. Template-fallback episodes are not uploaded, to avoid publishing repetitive low-quality videos.
- **Existing uploads:** the pipeline does not alter existing private videos.

On 28 October 2026, the one-time public Short upload request succeeded and returned video ID `1s1bmajMI4M`: https://www.youtube.com/watch?v=1s1bmajMI4M. The upload API accepted the request with requested privacy `public`, but public viewer visibility was not independently confirmed from this environment. Check the link while signed out, or inspect the video status in YouTube Studio, before relying on public publishing for scheduled runs.

YouTube's current official API references have conflicting statements about private-only restrictions on unverified API projects. Therefore an API success response alone is not proof that viewers can access a video publicly.

## OAuth limits and thumbnails

The configured upload refresh token uses `youtube.upload`. Newly uploaded videos now receive the generated custom thumbnail where YouTube permits it; the [YouTube thumbnails API](https://developers.google.com/youtube/data/reference/rest/v3/thumbnails/set) explicitly accepts this scope. The upload token does not have the broader `youtube` scope needed to update channel branding, and changing code cannot extend the permissions of an existing refresh token.

To automate the banner, create a separate authorized refresh token with the `youtube` scope, save it as `YOUTUBE_BRANDING_REFRESH_TOKEN`, then run **Actions → Apply Future Files channel branding**. This does not replace the upload token. The avatar still needs to be set in YouTube Studio.

## Optional LLM story generation

To enable original model-generated scripts, add `OPENROUTER_API_KEY` under **Repository → Settings → Secrets and variables → Actions → Secrets**. The workflow defaults to the OpenRouter `openrouter/free` router. You can override it with an Actions repository variable named `OPENROUTER_MODEL` containing a model identifier supported by your OpenRouter account. If the key is not set, or generation fails, the run uses the built-in free templates instead.

OpenRouter's free models still require an API key and may be rate-limited; if the service fails, the built-in fallback can generate a preview artifact, but scheduled/manual publishing is blocked unless the model-generated episode passes the quality gate. The request limits reasoning tokens so the model has budget left for the visible script. This generates story text and shot prompts, not AI video footage. The current visuals are Wikimedia Commons still images with motion effects and phrase-level subtitles.

## Required repository secrets

- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN` with the `youtube.upload` scope

Never commit these values.

## Local test

Install Python dependencies, FFmpeg, and `espeak-ng` or Edge TTS, then run:

```bash
python -m pip install -r requirements-free.txt edge-tts
python src/pipeline.py
python src/story_engine.py
python src/free_assets.py
python src/audio_pipeline.py
python src/free_video.py
python src/free_long_video.py
python src/brand_assets.py
python src/validate_artifacts.py
```

The workflow saves MP4s, MP3s, JSON manifests, thumbnails, banner/avatar images, and source attribution as a GitHub Actions artifact for 14 days.


## YouTube Agent Skill integration

The original MIT-licensed skill pack is mirrored under `.codex/skills/` for compatible coding agents. It includes the author's script, title/thumbnail, SEO, Shorts, planning, retention, editing, chapters, comments, audit, and viral-research instructions/tools.

GitHub Actions does not automatically execute agent skill instructions. The workflow therefore also uses a native Python quality gate (`src/content_quality.py`) and a stronger OpenRouter story prompt. It writes `artifacts/content_quality_report.json`; scheduled/manual publishing is blocked if the story is only a template fallback or fails basic quality checks. These checks are heuristics, not a guarantee of views or artistic quality.

For original model-generated episodes, configure the `OPENROUTER_API_KEY` repository secret. If generation falls back to a template, the workflow deliberately stops before upload rather than publish the fallback.
