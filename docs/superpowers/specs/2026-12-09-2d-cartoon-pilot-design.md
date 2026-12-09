# 2D Cartoon Pilot — Design

## Intent
Replace the failed 3D-object visual direction with a small, original 2D cut-out cartoon pilot inspired by the broad visual language of Bangla story-cartoon channels: outlined characters, expressive faces, layered illustrated backgrounds, dialogue shots, camera reframing and subtitles.

## Goals
- Produce one 12–14 second, 16:9 landscape MP4 entirely on a GitHub-hosted runner.
- Show two original reusable 2D characters in a village shop: a school-age boy and a shopkeeper.
- Include at least three distinct camera compositions, visible head/arm/body movement, blinking and dialogue-timed mouth shapes.
- Generate Bengali dialogue using free Edge TTS voices, align mouth states to actual clip timings, and burn Bengali subtitles.
- Keep all story, artwork and characters original; use no channel footage, artwork, names or scripts.
- Upload only a short-lived GitHub Actions review artifact. Do not publish to YouTube or change the existing upload workflows.

## Non-goals
- No Blender/3D render for this pilot.
- No paid video/image/voice API, account credit or subscription.
- No full-length episode automation until the visual pilot is reviewed.
- No local rendering or setup required from the user.

## Approaches considered
1. Browser animation website: fastest to start, but free exports are capped and rendering happens in the local browser; this conflicts with cloud-only $0 requirements.
2. Synfig/Rigby2D GUI project: capable reusable rigging, but headless automation and project setup add risk for a first pilot.
3. Scripted 2D SVG puppet animation rendered on GitHub Actions: deterministic, free, inspectable, cloud-renderable, and suited to building reusable rigs. Chosen for this first pilot; artistic quality must be judged from the resulting video, not from passing code tests.

## Architecture
Python builds an animated SVG frame sequence from reusable character and environment components. CairoSVG rasterizes frames; FFmpeg creates an H.264/AAC video and burns SRT captions. Edge TTS produces two Bengali character voices; the audio generator writes real speech timings consumed by the renderer for mouth animation.

## Constraints
- Output: 1280×720, 16:9, H.264 video, AAC audio, 15 fps, approximately 12–14 seconds.
- Cloud runner: ubuntu-24.04; no GPU required.
- Free dependencies only: Python, CairoSVG, Edge TTS, FFmpeg, Noto Bengali fonts, GitHub Actions within account usage limits.
- Workflow triggers only on pushes to this feature branch and manual dispatch; no schedule, no YouTube upload.
- A failed TTS or render step fails the build; no silent/placeholder MP4 is accepted.

## Acceptance
A fresh Actions run must pass tests, create a non-empty MP4 with both audio and video, validate duration/dimensions/codecs, and upload a preview artifact. The artifact must then be inspected at representative timestamps for character visibility, distinct poses, readable Bengali captions, coherent framing and actual motion. Passing CI alone does not mean the art is good.
