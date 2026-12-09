# 2D Cartoon Pilot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Build and cloud-render one original 12–14 second Bengali 2D cut-out cartoon pilot without local rendering or YouTube publishing.

**Architecture:** Python generates timestamped SVG puppet frames and audio timing metadata; CairoSVG rasterizes frames; FFmpeg encodes the final video with Edge TTS dialogue and Bengali captions.

**Tech Stack:** Python 3.12, CairoSVG, Edge TTS, FFmpeg, Noto Sans Bengali, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-09-2d-cartoon-pilot-design.md`

## Global Constraints
- 1280×720, 16:9, 15 fps, H.264 video, AAC audio.
- All rendering occurs on GitHub-hosted ubuntu-24.04; no user local install or render.
- No paid API, service credits, subscription or asset licensing dependency.
- No YouTube upload or scheduled publishing.
- Original character designs and original Bengali dialogue only.

## Review Focus
- Missing or malformed voice timing metadata must fail clearly, not produce unsynchronized mouth movement.
- Bengali glyphs must render with an installed Bengali-capable font.
- A speaker who is not active must not show a talking mouth.
- Camera cut boundaries and out-of-range timestamps must remain deterministic.
- TTS failure must not silently create a silent or placeholder video.

---

### Task 1: Define the animation contract (RED first)

**Files:**
- Create: `kids-2d/test_animation.py`
- Create: `.github/workflows/kids-2d-cartoon.yml`

**Interfaces:**
- Produces tests for `shot_for_time(time_seconds: float) -> str`, `character_pose(name: str, time_seconds: float, dialogue: list[dict]) -> dict`, and `build_svg(time_seconds: float, dialogue: list[dict], width: int = 1280, height: int = 720) -> str`.

- [ ] Write tests for three shot ranges, dialogue-driven open/closed mouth state, animated rig output, and SVG dimensions.
- [ ] Run the feature-branch Actions workflow and verify the tests fail because `animate.py` does not yet exist.
- [ ] Add spec and plan documents.

### Task 2: Implement reusable 2D scene and character rigs

**Files:**
- Create: `kids-2d/animate.py`

**Interfaces:**
- Consumes a dialogue timing list with entries containing `speaker`, `start`, and `end`.
- Produces the functions named in Task 1.
- The scene uses original SVG shapes for a village shop, shelves, counter, signs and two character rigs. The rigs expose head/arm/leg transforms, blinking and dialogue-driven mouth shapes.

- [ ] Implement minimal code for the Task 1 tests.
- [ ] Run the unit-test suite and confirm all animation contract tests pass.

### Task 3: Generate Bengali dialogue, timing, and subtitles

**Files:**
- Create: `kids-2d/make_audio.py`

**Interfaces:**
- Produces `artifacts/dialogue_timing.json`, `artifacts/dialogue_mix.mp3`, and `artifacts/captions.srt`.
- Uses Edge TTS voices `bn-BD-NabanitaNeural` and `bn-BD-PradeepNeural`; records actual clip start/end times after generation.
- TTS errors stop the build.

- [ ] Implement four original lines of Bengali dialogue, clip generation, timing metadata and SRT creation.
- [ ] Run syntax/unit tests and confirm all outputs are written by the workflow.

### Task 4: Render and verify the cloud artifact

**Files:**
- Create: `kids-2d/render.py`
- Modify: `.github/workflows/kids-2d-cartoon.yml`
- Create: `kids-2d/README.md`

- [ ] Render every SVG frame with CairoSVG.
- [ ] Encode H.264/AAC MP4 and burn subtitles with FFmpeg.
- [ ] Validate duration, dimensions, codecs, streams and file size with ffprobe.
- [ ] Upload a review-only artifact; do not add any upload-to-YouTube step.
- [ ] Inspect actual frames at beginning, middle and end; report visual defects honestly.

## Review Focus Tests
The workflow tests shot boundaries, voice interval selection and SVG dimensions. The final visual inspection must separately check correct subject framing, no overlapping characters, visible gesture changes, legible Bangla text and non-static frames.
