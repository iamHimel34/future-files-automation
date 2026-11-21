# Future Files: The Midnight Museum

A separate Hindi-language 3D animation track inside the Future Files repository. It does not replace or modify the existing suspense-story pipeline.

## Series concept

The Midnight Museum is an impossible museum where each mysterious artifact opens a new original story-world. The museum is the recurring hub; episodes rotate between comedy, mystery, emotional stories, adventure, and fantasy.

Two recurring characters anchor the series:

- **Ruhan** — a curious young museum apprentice in a teal jacket and mustard scarf.
- **Tikki** — a small copper-orange clockwork fox with a clock-face chest and cyan eyes.

The same procedural 3D models are reused every episode to preserve character identity. New stories, dialogue, artifacts, and locations are generated independently. The included pilot is a Hindi mystery/fantasy story about a clock that changes the date.

## Production pipeline

1. OpenRouter generates an original six-scene Hindi script, then the validator checks the structure and narration length.
2. Edge TTS creates Hindi narration using the configured Hindi voice.
3. Blender creates the recurring 3D characters, museum set, props, camera moves, lighting, and character animation. Rendering uses Cycles on CPU; no local GPU or paid video-generation API is required.
4. FFmpeg mixes narration with a subtle generated ambience bed, burns in timed Hindi captions, and produces an H.264 vertical MP4 plus a thumbnail and render report.
5. GitHub Actions stores the review files as an artifact.

The intended visual direction is stylized cinematic 3D, not a flat character image over a 3D background. This is a first reusable production rig; the first render must be reviewed before scaling the episode length, resolution, or upload frequency.

## Run in GitHub Actions

The repository already contains the OpenRouter Actions secret used by the other production track. Keep the secret in GitHub Actions; never put its value in code or commit it.

1. Open the repository's **Actions** tab.
2. Select **Render Hindi 3D Midnight Museum Short**.
3. Choose **preview** quality and **yes** for the bundled pilot story.
4. Run the workflow and open its artifact after it completes.
5. Review the MP4, thumbnail, Hindi voice, character appearance, and captions before deciding whether to publish.

For a newly generated story, run the workflow again with **no** for the sample-story input and provide an optional story seed. The OpenRouter free model is provider-controlled; rate limits and free model availability can change.

## Output

The preview render is 480 × 854 at 20 fps. Final mode is 720 × 1280 at 24 fps. Both are vertical 9:16 H.264 videos. The render artifact contains:

- final MP4;
- thumbnail JPG;
- source story JSON;
- timed Hindi subtitles;
- render metadata report.

The local pipeline can also be run from a machine with Blender, FFmpeg, Python 3.12, and the packages in requirements.txt installed.

## Cost and runtime limits

This is a zero-subscription design, not unlimited free compute. GitHub Actions has account-specific usage limits. Blender Cycles runs on CPU and can be slow; start with preview quality. OpenRouter free models and Edge TTS are external services with availability and rate limits outside this repository's control. Do not start daily production until the first complete render has passed quality review.

## Publishing and account safety

This workflow **does not upload or publish** to YouTube, Instagram, or Facebook. It produces an artifact for review only. The existing YouTube upload workflow and its OAuth credentials are not changed. The main README currently records an expired YouTube refresh token; that must be re-authorized separately before a future publishing integration can work.

Do not make this private repository public merely to try to obtain more compute. Never commit API keys, OAuth refresh tokens, client secrets, or downloaded account data.
