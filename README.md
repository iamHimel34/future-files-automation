# Future Files Automation

A GitHub Actions workflow for producing original AI-assisted YouTube Shorts and long-form videos for the **Future Files** channel.

> **Safety default:** the pipeline runs in free local-render mode. It never calls Runway or OpenAI, commits secrets, uses fake views, or downloads/reuploads copyrighted clips.

## Free mode

The zero-cost mode creates an original topic card video with animated gradients, captions, and FFmpeg. It is a free prototype and not a substitute for a full AI-generated cinematic video. Runway and OpenAI remain disabled so the workflow cannot spend credits.

## Content concept

**Future Files — one impossible question, one cinematic answer.**

The pipeline is designed for original speculative-science and future-scenario stories:

- What if Earth lost the Moon for 24 hours?
- The first city built under the ocean
- What would happen if humans stopped sleeping?
- A robot discovers the last human signal

Every episode should have a distinct premise, original script, original/cleared visuals, narration, captions, and sound design.

## Project layout

- `config/topics.json` — seed topics and content rules
- `src/pipeline.py` — dry-run orchestration and validation
- `src/providers.py` — provider interfaces and environment checks
- `src/brand_assets.py` — dark-aesthetic avatar, banner, and thumbnail generator
- `config/channel_profile.json` — channel description, keywords, and brand palette
- `.github/workflows/generate-and-upload.yml` — scheduled/manual workflow
- `.env.example` — local configuration template

## Current behavior

The initial version validates configuration, selects a topic, creates a run manifest, and writes it to `artifacts/`. It intentionally stops before generation/upload until the required secrets and provider choices are configured.

The current free mode additionally renders a vertical MP4 and creates a reusable dark-aesthetic thumbnail, avatar, and banner. The generated files are available in the workflow artifact.

## Local dry run

```bash
python3 src/pipeline.py --dry-run
```

## GitHub Actions

The workflow is scheduled for one run per day and can also be started manually. It remains safe by default because `DRY_RUN` defaults to `true`.

Before enabling real generation/upload, add the secrets listed in `.env.example` to the GitHub repository and confirm the provider choices. Do not paste secrets into issues, commits, logs, or chat.
