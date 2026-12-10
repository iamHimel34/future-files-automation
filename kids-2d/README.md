# Bengali 2D Cartoon Production

A cloud-rendered Bengali children's cartoon pipeline using original scripts, two reusable 2D puppet characters, Bengali neural TTS and GitHub Actions.

## Episode formats

- Long-form: approximately 10 minutes, 1280×720 landscape, H.264/AAC at 32 fps.
- Short: exactly 30 seconds, 720×1280 portrait, H.264/AAC at 32 fps, taken from a marked highlight in the same episode.
- Five reusable illustrated settings: shop, road, garden, pond and school.
- Dialogue-driven character actions include walking, pointing, looking, waving, surprise, cheering and clapping.
- A changing sapling prop visually reflects the story's problem, investigation and recovery.
- Bengali speech bubbles, the shop sign and subtitles are rasterized using Pillow's RAQM shaping engine with Noto Sans Bengali. SVG/Cairo text is deliberately not used for Bengali glyph shaping.
- Landscape captions are measured and wrapped into a restrained lower panel. The Short is re-rendered from the same animated scene timeline in 9:16, with a full-scene inset over a blurred portrait background so neither character is cropped. Landscape sign/bubbles are omitted and a separate large Bengali caption panel is shaped with RAQM.

## Editorial story quality

Story generation uses a free OpenRouter route when available. Its response is checked for:
- a clear seven-act arc (hook, problem, clue hunt, discovery, teamwork, resolution, reflection);
- 52–75 dialogue turns and 1,000–1,350 Bengali words;
- natural speaker alternation, unique dialogue, varied locations and actions;
- one middle-of-story Short highlight;
- no repetitive filler and a resolved ending.

A curated original Bengali fallback story, **গাছটার পানি কোথায় যায়?**, is included. It follows a child and a shopkeeper investigating why a school garden sapling keeps drying. If the free model returns an empty/invalid response or the API is unavailable, the workflow uses the editorial fallback instead of shipping broken or repetitive model output. The same fallback may repeat until a valid new model story is available.

## Cloud rendering and schedule

The production workflow runs **Tuesday and Saturday at 08:00 Bangladesh time (02:00 UTC)**. Each run creates one 10-minute landscape episode and one 30-second vertical Short from the same story. The Short is published publicly after media validation; the landscape episode is uploaded privately and scheduled for **08:00 the following day**.

Long-form frames stream directly to FFmpeg; they are not stored as tens of thousands of PNGs. Review and publication records are kept in GitHub Actions artifacts for 14 days.

GitHub scheduled workflows only run from the repository's default branch. This production schedule becomes active only after the workflow is merged into the default branch. Feature-branch pushes and manual runs default to build-only; manual publishing requires selecting the `publish` input.

## Free-tier constraints

The pipeline uses free/open-source software and free model/TTS routes, but compute is not unlimited. GitHub Actions minutes, storage, free model routing and Edge TTS availability/rate limits are controlled by their providers.

## Publishing

Scheduled publishing uses the repository's existing `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN` Actions secrets with the `youtube.upload` OAuth scope. The workflow marks both uploads as made for kids and identifies the generated animation as synthetic media. OAuth is checked before rendering; both MP4s must pass validation before any upload begins. Pushes and manual runs remain build-only unless the manual `publish` input is explicitly enabled. Never place API keys or OAuth tokens in source files.

The older `generate-and-upload.yml` schedule is disabled to prevent duplicate uploads from the legacy pipeline.
