# 2D Cartoon Pilot

An isolated, original 2D Bengali story-cartoon pilot. It is designed to run entirely on GitHub Actions; no local setup or rendering is required.

## Pilot format

- 16:9 landscape, 1280×720, 24 fps, with animated entrance, continuous camera drift and a staged biscuit handover.
- Two original SVG puppet characters: a boy and a village shopkeeper.
- A detailed village-shop background with a signboard, shelves, jars, packets and counter.
- Three camera compositions: wide shop, two-shot conversation and closer handover shot.
- Reusable face/body parts with blinking, head movement, arm gestures and mouth shapes selected from generated dialogue timings.
- Four original Bengali dialogue lines, two Edge TTS voices, timed captions and a quiet original synthesized musical bed.

## Cloud build

The `Kids 2D Cartoon Pilot` workflow runs on a standard GitHub-hosted Ubuntu runner. It installs CairoSVG, Edge TTS, FFmpeg and Noto Bengali fonts, generates dialogue/timing, renders each SVG frame, encodes H.264/AAC MP4, validates the result and uploads a review artifact.

The workflow has no schedule and no YouTube upload step. Artifact names are generated from the GitHub run number so the review package is uniquely named. It runs on pushes to the pilot branch or by manual workflow dispatch. GitHub Actions is free within applicable account usage limits; it is not unlimited compute.

## Outputs

- `kids-2d/artifacts/kids-2d-cartoon-pilot.mp4`
- `kids-2d/artifacts/thumbnail.jpg`
- `kids-2d/artifacts/dialogue_timing.json`
- `kids-2d/artifacts/captions.srt`
- `kids-2d/artifacts/validation.json`

TTS or render errors fail the build. A silent placeholder is never accepted. The first result is a quality pilot; longer episodes and automatic publishing remain disabled until visual and audio review passes.
