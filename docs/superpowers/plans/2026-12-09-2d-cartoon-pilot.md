# Six-Scene Bengali 2D Cartoon Pilot — Implementation Plan

## Goal
Render a complete original Bengali 20–40 second story short in the cloud, with six distinct camera scenes, animated characters, dialogue, subtitles and original background music.

## Implementation
- [x] Define a testable SVG puppet animation contract.
- [x] Build original boy and shopkeeper rigs with face, body and arm controls.
- [x] Generate Bengali Edge TTS voices and dialogue timing.
- [x] Add motion and camera drift.
- [x] Expand the story to six scene beats.
- [x] Reserve a clean subtitle-safe bottom band.
- [x] Run feature-branch cloud tests and complete render.
- [x] Reduce close-up zoom to protect subtitle clearance.
- [x] Extract review stills from actual speech-beat timings.
- [ ] Validate six review stills, MP4 streams and actual motion.
- [ ] Keep YouTube publishing disabled.

## Review gates
Tests passing is not sufficient. Inspect all six scenes for readable subtitles, no overlapping characters, visible handover, character wave, and no freeze at the end.
