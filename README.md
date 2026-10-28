# Future Files Automation

A free-first GitHub Actions pipeline for **Future Files**, scheduled daily at 14:00 UTC.

## What the pipeline creates

Each run creates an original six-scene, topic-adaptive speculative story; a vertical Short; a 16:9 landscape video; a thumbnail; an avatar; a channel banner; and a Wikimedia Commons attribution ledger.

Narration uses Edge TTS, with offline `espeak-ng` fallback if the remote voice service fails. FFmpeg creates an original procedural ambient audio bed and mixes narration into both MP4s. The renderers add licensed imagery, caption overlays, drifting particles, and slow pan/zoom camera motion. A validation step checks file presence, dimensions, durations, and audio streams before upload.

The story engine supports optional LLM-generated scripts through OpenRouter. If `OPENROUTER_API_KEY` is absent or the request fails, the workflow safely falls back to the built-in topic-aware story templates. Scene artwork is motion-designed from licensed still images, not text-to-video AI generation. Video generation by an external AI provider is not enabled.

## Upload behavior

- **Scheduled runs:** upload the Short and landscape video as private.
- **Push runs:** build, render, validate, and store artifacts; do not upload videos.
- **Manual runs:** open **Actions → Future Files pipeline → Run workflow**. Keep `publish_new_public=false` for private uploads; set it to `true` to request public visibility for newly uploaded videos.
- **Existing uploads:** the pipeline does not alter existing private videos.

On 28 October 2026, the one-time public Short upload request succeeded and returned video ID `1s1bmajMI4M`: https://www.youtube.com/watch?v=1s1bmajMI4M. The upload API accepted the request with requested privacy `public`, but public viewer visibility was not independently confirmed from this environment. Check the link while signed out, or inspect the video status in YouTube Studio, before relying on public publishing for scheduled runs.

YouTube's current official API references have conflicting statements about private-only restrictions on unverified API projects. Therefore an API success response alone is not proof that viewers can access a video publicly.

## OAuth limits

The configured refresh token works with `youtube.upload`. It previously failed with `invalid_scope` when the code requested the broader `youtube` scope, so the pipeline does not try to update existing videos or channel settings. Reauthorizing OAuth can add scopes to a newly issued token; changing the code alone cannot extend an existing refresh token.

## Optional LLM story generation

To enable original model-generated scripts, add `OPENROUTER_API_KEY` under **Repository → Settings → Secrets and variables → Actions → Secrets**. The workflow defaults to the OpenRouter `openrouter/free` router. You can override it with an Actions repository variable named `OPENROUTER_MODEL` containing a model identifier supported by your OpenRouter account. If the key is not set, or generation fails, the run uses the built-in free templates instead.

This only generates the episode script and scene prompts; it does not generate AI video footage. The current visuals are composed from still images with motion effects.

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
