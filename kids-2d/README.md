# Bengali 2D Cartoon Production

A cloud-rendered Bengali children's cartoon pipeline using original scripts, reusable 2D puppet characters, free Edge TTS voices and GitHub Actions.

## Episode formats

- Long-form episode: approximately 10 minutes, 1280×720 landscape, H.264/AAC at 32 fps.
- Short: exactly 30 seconds, 720×1280 vertical, H.264/AAC at 32 fps.
- The Short is cut from the episode's single marked highlight, so both formats share one story and character continuity.
- Captions are timed from generated Bengali speech clips.
- Five reusable illustrated environments: village shop, road, garden, pond and school.
- Character poses react to dialogue and story actions: walking, pointing, looking, waving, surprise, cheering and clapping.

## Story and audio generation

Run the story generator, then synthesize the Bengali voices and music with a 600-second target. Story generation uses the GitHub Actions secret OPENROUTER_API_KEY and the free route selected by OPENROUTER_MODEL (defaults to openrouter/free). The script checks title, line count, total word count, character IDs, locations, actions and exactly one Short highlight. Bengali dialogue is synthesized using Edge TTS. The audio duration must be close to 600 seconds; the workflow fails rather than filling a short script with silence or music.

## Cloud rendering

The production workflow runs on GitHub Actions at **20:00 Bangladesh time (14:00 UTC) daily**. It renders at 32 fps, builds the 10-minute landscape master, derives a 30-second vertical Short and validates both files with ffprobe.

Long-form frames are streamed into FFmpeg to avoid creating tens of thousands of intermediate PNG files. The workflow uploads review artifacts to GitHub Actions for 14 days. It does not upload or publish to YouTube.

GitHub scheduled workflows only run from the repository's default branch. This workflow must be merged into the default branch before the daily schedule becomes active. Push and manual runs can be tested on this feature branch.

## Free-tier constraints

This design uses free/open-source software and free TTS/model routes, but it is not unlimited free compute. GitHub Actions minutes and storage are subject to account limits. Free model routing and Edge TTS availability/rate limits are controlled by their providers. A 10-minute 32-fps animation is much heavier than the original short pilot.

## Publishing

YouTube publishing remains disabled. No YouTube upload step or schedule is included here. Review the MP4s, captions, voices and story quality before enabling any public upload workflow. Never place API keys or OAuth tokens in source files.
