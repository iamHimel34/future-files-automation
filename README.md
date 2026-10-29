# Future Files Automation

A free-first GitHub Actions pipeline for **Future Files**, scheduled daily at 02:07 UTC (08:07 Bangladesh time).

## What the pipeline creates

Each run creates a six-scene speculative story, a vertical Short, a 16:9 landscape video, a thumbnail, an avatar, a channel banner, and a Wikimedia Commons attribution ledger.

Narration uses Edge TTS, with offline `espeak-ng` fallback if the remote voice service fails. FFmpeg creates an original procedural ambient audio bed and mixes narration into both MP4s. The renderers add licensed still imagery, captions, drifting particles, and slow pan/zoom camera motion. A validation step checks file presence, dimensions, durations, and audio streams before upload.

With a working OpenRouter key, the pipeline generates separate short and long narration: the Short targets 35-55 seconds, while the landscape episode targets about eight minutes. If `OPENROUTER_API_KEY` is missing or generation fails validation, a reliable built-in template produces the Short and a 72-second landscape companion instead. The visuals are animated still images—not text-to-video AI footage.

## Upload behavior

- **Scheduled runs:** run daily at 08:07 Bangladesh time and upload the Short and landscape video as private. GitHub may start scheduled jobs a little later during platform load.
- **Push runs:** build, render, validate, and store artifacts; do not upload videos.
- **Manual runs:** open **Actions → Future Files pipeline → Run workflow**. Keep `publish_new_public=false` for private uploads; set it to `true` to request public visibility for newly uploaded videos.
- **Existing uploads:** the pipeline does not alter existing private videos.

On 28 October 2026, the one-time public Short upload request succeeded and returned video ID `1s1bmajMI4M`: https://www.youtube.com/watch?v=1s1bmajMI4M. The upload API accepted the request with requested privacy `public`, but public viewer visibility was not independently confirmed from this environment. Check the link while signed out, or inspect the video status in YouTube Studio, before relying on public publishing for scheduled runs.

YouTube's current official API references have conflicting statements about private-only restrictions on unverified API projects. Therefore an API success response alone is not proof that viewers can access a video publicly.

## OAuth limits and thumbnails

The configured upload refresh token uses `youtube.upload`. Newly uploaded videos now receive the generated custom thumbnail where YouTube permits it; the [YouTube thumbnails API](https://developers.google.com/youtube/data/reference/rest/v3/thumbnails/set) explicitly accepts this scope. The upload token does not have the broader `youtube` scope needed to update channel branding, and changing code cannot extend the permissions of an existing refresh token.

To automate the banner, create a separate authorized refresh token with the `youtube` scope, save it as `YOUTUBE_BRANDING_REFRESH_TOKEN`, then run **Actions → Apply Future Files channel branding**. This does not replace the upload token. The avatar still needs to be set in YouTube Studio.

## Optional LLM story generation

To enable original model-generated scripts, add `OPENROUTER_API_KEY` under **Repository → Settings → Secrets and variables → Actions → Secrets**. The workflow defaults to the OpenRouter `openrouter/free` router. You can override it with an Actions repository variable named `OPENROUTER_MODEL` containing a model identifier supported by your OpenRouter account. If the key is not set, or generation fails, the run uses the built-in free templates instead.

OpenRouter's free models still require an API key and may be rate-limited; if the service fails, the built-in fallback keeps the workflow running. This generates the story text and shot prompts, not AI video footage. The current visuals are Wikimedia Commons still images with motion effects.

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
