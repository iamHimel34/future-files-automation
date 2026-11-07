# Future Files — Animated Shorts

A separate production engine for original 55–70 second vertical animated stories. It does not alter the existing landscape-video pipeline.

## Visual direction
- Flat, expressive 2D-style characters built from outlined shapes.
- Colourful 3D environments with warm highlights and cool shadows.
- Slow camera drift, layered geometry, bold scene captions.
- Fast conversational English narration and an original ambient sound bed.
- 1080 × 1920, 30 fps, H.264 MP4.

This is a lightweight first implementation of the reference workflow, not a frame-for-frame copy. Stories, characters, environments, audio, and branding are original.

## Free-first stack
- Story: OpenRouter free model (free-tier availability and rate limits vary).
- Voice: Edge TTS, no API key required.
- Animation: Three.js + Remotion.
- Rendering: GitHub Actions within the account's included minutes.
- Music bed: original FFmpeg-generated tones.
- No AI video-generation subscription or paid TTS key is required.

Remotion's free license is available to eligible individuals and teams of up to three people. Check the current terms if the team/business structure changes.

## Run in VS Code (Windows)
Install Node.js 22 LTS, Python 3.12, and FFmpeg. Open the repository in VS Code, then:

~~~powershell
cd animated-short
npm install
python -m pip install edge-tts
$env:OPENROUTER_API_KEY="YOUR_KEY"
$env:OPENROUTER_MODEL="openrouter/free"
$env:STORY_PROMPT="A strange event in a quiet town leads to an unexpected reveal."
python scripts/generate_story.py
python scripts/render_audio.py
npm run studio
~~~

Remotion Studio opens a preview. Render the MP4 with:

~~~powershell
npm run render
~~~

The first render downloads browser dependencies. Use preview quality and low concurrency on an 8 GB laptop.

## GitHub Actions
Add a repository Actions secret named OPENROUTER_API_KEY. Optionally add a repository variable named OPENROUTER_MODEL; the default is openrouter/free.

Open Actions → Render Animated Story Short → Run workflow. Start with preview. The MP4, story, and audio are retained as a 14-day artifact.

## Publishing
This workflow only renders a review file. It does not upload or publish anything. YouTube and Instagram publishing will be connected after the first render passes visual, audio, and caption review.

## Notes
- Never commit API keys.
- OpenRouter free-model availability can change; failed or rate-limited requests need a retry or model change.
- Edge TTS is a free service integration, not a guaranteed unlimited commercial SLA.
