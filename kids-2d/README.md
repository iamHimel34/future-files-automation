# Bengali 2D Cartoon Story Pilot

A cloud-rendered, original Bengali cartoon short. No local rendering or paid media API is required.

## Story and animation

- Six story-driven camera scenes: shop entrance, boy close-up, shopkeeper close-up, empty-pocket reveal, biscuit handover, and goodbye. Review stills are extracted from the actual dialogue beat timestamps.
- Two original vector-puppet characters with walk-in motion, blinking, head tilts, gestures, dialogue-timed mouth states and waving.
- Animated packet handover with the boy's receiving arm and a held-biscuit pose.
- 8 original Bengali dialogue beats generated as separate Edge TTS clips; exact clip timings drive mouth states and SRT subtitles.
- Original synthesized background music.
- 16:9 landscape, 1280×720, 24 fps, H.264/AAC.

## Cloud workflow

The \`Kids 2D Cartoon Pilot\` GitHub Actions workflow installs free/open-source rendering dependencies on Ubuntu, generates Bengali audio, renders every SVG frame, mixes audio, burns subtitles, creates six review stills and validates the MP4.

The workflow is push/manual only on the \`kids-2d-cartoon-pilot\` branch. It has no schedule and no YouTube upload action. It produces a 14-day GitHub Actions review artifact only. GitHub Actions is free within applicable account limits; compute is not unlimited.

## Acceptance checks

- Unit tests cover all six scene ranges, speech-active character selection, pocket/wave/handover poses, camera drift, final-scene continuity and subtitle safe area.
- ffprobe validation requires a 20–40 second MP4, H.264 at 24 fps, 1280×720, AAC audio and a non-trivial file size.
- The six review stills should be visually inspected for readable captions, character separation, clear gestures and consistent framing.

This is a self-contained short-story pilot. A recurring content schedule and automatic channel publishing remain disabled until the user approves the visual style and upload behaviour.
