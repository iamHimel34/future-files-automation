# Bangla Qasas Story Pipeline

The initial channel identity is **গল্পের আলো** and is provisional. This workflow creates original Bengali moral-story previews using locally drawn illustrations, Bengali narration, subtitles and FFmpeg.

## Output
- A vertical 9:16 Short using eight story beats.
- A landscape 16:9 story video using eight connected scenes.
- MP4s, cinematic two-tone thumbnails, Bengali SRT/ASS captions, story JSON and build metadata.\n- Short fade transitions and low-level, setting-specific procedural ambience under narration (rain-like texture outdoors; room tone indoors).

The current art direction is an original 2D motion-comic with separately composited actor layers, walk/gesture cycles, emotion-specific facial poses, subtle actor parallax, animated weather, practical-light bokeh, mood-based vignette and scene-aware camera push/pan. It is still not full frame-by-frame character animation or phoneme-accurate lip-sync; mouth motion is approximate.

## Run locally
Install FFmpeg, Noto Sans Bengali and Python dependencies:
python -m pip install -r bangla-qasas/requirements.txt
python bangla-qasas/pipeline.py --force-sample --render-scale 0.667

When an OpenRouter key is present, a new story is attempted; otherwise the bundled sample is used. Neural Edge TTS is preferred, with offline eSpeak Bengali as a fallback. The fallback sounds more synthetic.

## Workflow
The preview workflow tests, renders both MP4s, validates the streams and stores a GitHub Actions artifact. It never uploads to YouTube. Review story quality, pronunciation, captions, mix levels and art before deciding whether to publish. The ambience is generated procedurally and is not a replacement for bespoke foley, a composed score, professional voice acting or frame-by-frame animation.

## Editorial checks
Every generated story must be labelled fictional. The prompt forbids invented Quran/Hadith quotations, references and historical claims. Generated religious statements still require human verification.
