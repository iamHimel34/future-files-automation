# Future Files Automation

A free-first GitHub Actions pipeline for the **Future Files** YouTube channel.

> **Default safety:** no paid AI provider is called, no public upload is performed, and `DRY_RUN=true` plus `UPLOAD_TO_YOUTUBE=false` remain the defaults.

## What the completed pipeline does

Each scheduled run now:

1. Selects a topic from `config/topics.json`.
2. Builds an original six-scene episode with a hook, escalation, twist, and call to follow.
3. Writes a structured storyboard and metadata to `artifacts/episode.json`.
4. Searches Wikimedia Commons for public-domain or compatible Creative Commons visual sources.
5. Saves every source URL, creator, and license in `artifacts/attribution.json`.
6. Renders a multi-scene vertical Short with licensed source imagery, cinematic motion, captions, progress markers, and original editing.
7. Creates a dark-aesthetic thumbnail, avatar, and channel banner.
8. Packages the MP4, thumbnail, branding, storyboard, source media, attribution ledger, and metadata as a GitHub Actions artifact.
9. Optionally uploads the rendered MP4 to YouTube as **private only** when `UPLOAD_TO_YOUTUBE=true`.

The free mode uses Pillow, FFmpeg, and a deterministic story engine. It is a genuine working pipeline with no generation bill, but its visuals are procedural rather than model-generated. Provider adapters can be added later without rewriting the workflow.

## Free media policy

Pinterest is not scraped. Pins often point to material owned by someone else, and permission to view a pin is not a license to reupload it. The collector uses Wikimedia Commons only when the API returns a public-domain, CC0, CC BY, or CC BY-SA result, and it stores an attribution ledger beside every episode. NASA material can be added later with source-specific checks; NASA itself warns that some site imagery is third-party or subject to restrictions.

Free source imagery is supporting material, not the whole creative product. Each episode adds an original script, narration text, captions, story structure, compositing, and channel-specific editing. This is important because YouTube warns against repetitive slideshows, mass-produced templates, and reused content without substantial original value.

## Repository layout

- `src/story_engine.py` — original episode structure, scenes, captions, narration, and metadata
- `src/free_video.py` — multi-scene vertical video renderer
- `src/brand_assets.py` — dark-aesthetic avatar, banner, and thumbnail generator
- `src/upload_youtube.py` — guarded private-only YouTube uploader
- `src/pipeline.py` — topic selection and run manifest
- `config/channel_profile.json` — channel identity, description, keywords, and palette
- `config/topics.json` — topic seeds and content rules
- `.github/workflows/generate-and-upload.yml` — daily schedule and manual trigger

## GitHub Actions settings

The workflow uses the following safe defaults:

```text
DRY_RUN=true
CONTENT_MODE=free-local
UPLOAD_TO_YOUTUBE=false
YOUTUBE_PRIVACY_STATUS=private
```

The existing YouTube OAuth secrets are only used if private upload is explicitly enabled. The code refuses to upload a public video.

To enable private upload after reviewing an artifact, create the repository variable:

```text
UPLOAD_TO_YOUTUBE=true
```

Do not change `YOUTUBE_PRIVACY_STATUS` from `private`; the uploader has a hard safety guard.

## Secrets

Required only for private YouTube upload:

```text
YOUTUBE_CLIENT_ID
YOUTUBE_CLIENT_SECRET
YOUTUBE_REFRESH_TOKEN
```

The OpenAI and Runway secrets are not used in the free workflow. You can leave them absent or delete them.

## Local test

```bash
python3 -m pip install -r requirements-free.txt
python3 src/pipeline.py --dry-run
python3 src/story_engine.py
python3 src/free_video.py
python3 src/brand_assets.py
```

The output is written to `artifacts/`. The scheduled workflow installs FFmpeg on its Ubuntu runner and uploads the generated files as an artifact.
