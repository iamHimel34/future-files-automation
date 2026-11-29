# Future Files — After Dark

A free-first YouTube production pipeline for original fictional suspense storytelling.

## Format

Each landscape episode contains **three original first-person fictional stories**. Each story spans two connected narration scenes, with a distinct setting, unsettling event, escalation, and ending. The writing uses grounded everyday situations and slow-burn tension. It does not copy another creator's scripts, phrases, branding, or specific stories.

The workflow also creates one short teaser from the six short narration beats. The landscape episode targets roughly 8–10 minutes. Stories are explicitly described as fiction; the channel must not present invented events as verified true stories or viewer submissions.

## Production

- **Writing:** OpenRouter using the configured Gemma 4 31B free model with reasoning disabled for JSON story output. Free-model availability and rate limits are controlled by the provider.
- **Narration:** Edge TTS, with offline espeak-ng fallback.
- **Visuals:** permissively licensed Wikimedia Commons images with attribution, slow pan/zoom animation, scene cards, and subtitles. This is not text-to-video generation.
- **Sound:** original low-volume ambient audio generated locally with FFmpeg.
- **Editing:** Python, Pillow, and FFmpeg on GitHub-hosted runners.
- **Publishing:** YouTube Data API with the repository's OAuth secrets.

GitHub Actions is free within the applicable account usage limits; this is not unlimited compute or unlimited AI generation.

## Schedule and manual runs

The daily schedule remains **14:00 UTC (20:00 Bangladesh time)**. Scheduled runs build the episode and request public YouTube uploads.

Pushes to `main` run tests and build preview artifacts; they never upload to YouTube. Only the daily schedule or a manual run with `publish` explicitly selected can upload.

Manual `workflow_dispatch` runs default to **build only**. Select the `publish` input only when the YouTube OAuth token is valid and you intend to upload.

## Required GitHub Actions secrets

- `OPENROUTER_API_KEY`
- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN` with the `youtube.upload` scope

Never commit secret values.

## YouTube OAuth troubleshooting

The previous scheduled run reached the upload step but Google returned `invalid_grant: Token has been expired or revoked`. That cannot be repaired by changing Python code. Re-authorize the same Google/YouTube channel with the YouTube Data API OAuth client and issue a fresh refresh token with the `youtube.upload` scope. Replace the repository secret `YOUTUBE_REFRESH_TOKEN` in **Settings → Secrets and variables → Actions**. Keep the client ID and client secret paired with the OAuth client that issued the new token.

A successful API upload request with `public` privacy is not proof that the video is publicly viewable. Verify the uploaded video while signed out or in YouTube Studio.

## Quality gate

Scheduled/manual publishing requires:
- Model-generated content (template previews are blocked).
- Three distinct two-scene stories.
- First-person narration in every story.
- Six distinct visual prompts and scene captions.
- A specific hook, valid short narration lengths, and fiction disclosure in the description.

These are automated heuristics, not a guarantee of quality, audience retention, views, or monetization.

## Local preview

Install Python dependencies, FFmpeg, and `espeak-ng` or Edge TTS:

```bash
python -m pip install -r requirements-free.txt edge-tts
python src/pipeline.py
python src/story_engine.py
python src/content_quality.py --report-only
python src/free_assets.py
python src/audio_pipeline.py
python src/free_video.py
python src/free_long_video.py
python src/brand_assets.py
python src/validate_artifacts.py
```

Workflow artifacts are retained for 14 days.
