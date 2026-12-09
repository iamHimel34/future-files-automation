# Bengali 2D Cartoon Story Pilot — Design

## Intent
Create an original, reusable 2D cartoon story pipeline inspired by the broad visual language of Bengali children’s story-animation channels. It must render on a cloud runner and cost nothing beyond available free GitHub Actions minutes and the free TTS endpoint.

## Story
A child visits a village shop, asks for a biscuit, realizes the money was forgotten, shows an empty pocket, receives a biscuit from the kind shopkeeper, and promises to pay the next day.

## Visual plan
Six camera scenes:
1. Wide shop entrance with a moving character walk-in.
2. Boy close-up for the request.
3. Shopkeeper close-up for the question.
4. Pocket reveal with a visible empty-pocket gesture.
5. Biscuit handover with independent arm and prop movement.
6. Wide goodbye with both characters waving.

The scene uses two original SVG puppet rigs, layered illustrated shop props, speech bubbles, expression/gesture changes and camera reframing. Subtitle-safe lower band must not cover character faces or feet; close-up zoom is capped to preserve clearance. Review stills are sampled from dialogue beat timing rather than fixed timestamps.

## Audio
Eight original Bengali dialogue lines are synthesized independently with two Edge TTS voices. The actual audio clip durations populate dialogue timing JSON; the renderer uses the active speaker interval to select mouth states. An original synthesized instrumental motif sits below the dialogue. Bengali captions are timed to the generated clips.

## Architecture
Python generates time-indexed SVG frames. CairoSVG rasterizes frames; FFmpeg encodes 1280×720 H.264/AAC video and burns Bengali SRT captions. GitHub Actions runs tests and the complete render on Ubuntu.

## Constraints
- 20–40 seconds, 24 fps, 16:9 landscape.
- Free/open-source libraries and free TTS only; no paid API or local user render.
- Branch and workflow are isolated; no scheduled runs and no YouTube upload action.
- TTS/render failures fail the build; silent placeholder output is not accepted.

## Acceptance
All tests pass; all six review stills are uploaded; ffprobe verifies duration, codecs, dimensions and frame rate. Visual review must confirm readable subtitles in the dedicated lower band, six distinct compositions, visible character movement, and the biscuit moving from shopkeeper to boy.
