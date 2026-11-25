# Bangla Qasas Story Pipeline

The initial channel identity is **গল্পের আলো** and is provisional. This workflow creates original Bengali moral-story previews using locally drawn illustrations, Bengali narration, subtitles and FFmpeg.

## Output
- A vertical 9:16 Short using eight story beats.
- A landscape 16:9 story video using eight connected scenes.
- MP4s, cinematic two-tone thumbnails, Bengali SRT/ASS captions, story JSON and build metadata.\n- Short fade transitions and low-level, setting-specific procedural ambience under narration (rain-like texture outdoors; room tone indoors).

Before rendering, the workflow runs an offline Bengali Hunspell review and writes `editorial-review.json`. Dictionary flags are review candidates only—not automatic corrections—because names, colloquial forms and valid inflections can be false positives. A human Bengali proofread remains required.\n\nCaptions use Edge TTS native word-boundary metadata: each spoken word receives its own timestamp, karaoke highlight duration follows the generated speech, phrase cards are capped at four words and split at natural pauses. Bengali text is NFC-normalized before speech and rendering. SRT and burned-in ASS captions share the same timing source; the render fails rather than silently reverting to guessed word timings.\n\nThe current art direction is an original 2D motion-comic with separately composited actor layers, walk/gesture cycles, emotion-specific facial poses, subtle actor parallax, animated weather, practical-light bokeh, mood-based vignette and scene-aware camera push/pan. It is still not full frame-by-frame character animation or phoneme-accurate lip-sync; mouth motion is approximate.

## Run locally
Install FFmpeg, Noto Sans Bengali and Python dependencies:
python -m pip install -r bangla-qasas/requirements.txt
python bangla-qasas/pipeline.py --force-sample --render-scale 0.667

When an OpenRouter key is present, a new story is attempted; otherwise the bundled sample is used. Neural Edge TTS is used for final renders because its word-boundary stream drives synchronized captions. Offline eSpeak Bengali remains available for local audio-only fallback, but final captioned renders require Edge TTS timing metadata.

## Workflow
The preview workflow tests, renders both MP4s, validates the streams and stores a GitHub Actions artifact. It never uploads to YouTube. Review story quality, pronunciation, captions, mix levels and art before deciding whether to publish. The ambience is generated procedurally and is not a replacement for bespoke foley, a composed score, professional voice acting or frame-by-frame animation.

## Editorial checks
Every generated story must be labelled fictional. The prompt forbids invented Quran/Hadith quotations, references and historical claims. Generated religious statements still require human verification.


## Story quality gate
Generated drafts are screened for a concise curiosity-led hook, concrete stakes, a real conflict, natural dialogue, an earned reveal and a specific payoff. The report is written to `editorial-review.json`; weak drafts are rejected before rendering. This is a heuristic screen, not a substitute for a human editor reviewing originality, pacing, emotional credibility and Bengali fluency. The generation brief explicitly avoids repeating the bundled sample's premise and discourages generic moral-story clichés, convenient rewards and lecture-like endings.

## Reference-informed production branch

The isolated branch \`feat/imran-qasas-inspired-production\` uses the public reference channel only to study broad craft choices: cold opens, story escalation, emotional reversals, scene density, cinematic framing and packaging discipline. Scripts, dialogue, titles, character designs, thumbnails, footage, logos and distinctive compositions remain original. Do not import frames or assets from another channel.

Generated long-form stories target 18 connected scenes, each 80–130 Bengali words, with an 11–16 minute target at normal narration speed. The short version uses eight concise scenes. Each scene has a separate visual brief, setting, action, shot, focus and emotional direction. Character IDs and clothing descriptions are passed into a shared visual continuity-sheet prompt.

### Optional original AI artwork

The production workflow can request one original character reference sheet, two distinct 16:9 illustration beats for each long-form scene, and one 9:16 illustration for each Short scene. These images are passed through the same character reference to reduce design drift. The renderer changes illustration beats within a scene and applies deliberate camera movement, atmospheric grading and the existing word-timed Bengali subtitle track.

This is an illustrated motion-comic pipeline, not frame-by-frame animation, generated video, or phoneme-accurate lip-sync. It is substantially more flexible than the previous flat vector-only scene generator, but visual quality must still be checked from the actual rendered artifact before publishing.

AI artwork is a paid OpenRouter Image API feature. It is disabled by default. Enabling it requires a positive \`ai_art_budget_usd\` in the manual GitHub Actions workflow. The code discovers the chosen model endpoint's published output/reference pricing, forecasts uncached images before the first image request, uses a conservative reserve, reuses cached assets, and records image count and reported/estimated cost in \`ai_art_manifest.json\`. A budget guard can stop a build before the next image call. Never enable the paid option without explicitly selecting a budget.

### Build flow

1. Open GitHub Actions and select **Bangla Qasas — production video build**.
2. Select \`generated\` for a new original story or \`sample\` for the bundled test story.
3. Keep **Enable paid original AI scene artwork** off for a no-image-charge build. For the illustrated build, turn it on and set an explicit USD cap.
4. Select full resolution (\`1.0\`) for production or \`0.667\` for a faster review build.
5. Download the \`bangla-qasas-production\` artifact and inspect story JSON, editorial report, short/long MP4s, captions, thumbnails, build summary and artwork manifest.

The workflow never uploads to YouTube. Review narration pronunciation, scene continuity, image quality, subtitle readability, audio balance and the complete story before any publishing decision. If AI artwork is off, the older procedural 2D fallback is used and should not be treated as the target visual standard.

### Environment

- Required for generated stories: repository secret \`OPENROUTER_API_KEY\`.
- Optional text model selector: repository variable \`OPENROUTER_MODEL\`; defaults to \`openrouter/free\`.
- Image model: \`black-forest-labs/flux.2-klein-4b\` by default; can be changed in the workflow source after checking endpoint support for reference images.
- Bengali neural narration defaults to \`bn-BD-PradeepNeural\`, with the other configured Bangla neural voices as fallbacks.
- Automated checks run on pushes to this isolated branch. The production renderer is started manually so paid image generation is never triggered just by a code push.

