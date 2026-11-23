# Bangla Qasas Story Pipeline

The initial channel identity is **গল্পের আলো** and is provisional. This workflow creates original Bengali moral-story previews using locally drawn illustrations, Bengali narration, subtitles and FFmpeg.

## Output
- A vertical 9:16 Short using eight story beats.
- A landscape 16:9 story video using eight connected scenes.
- MP4s, thumbnails, Bengali SRT captions, story JSON and build metadata.

The current art direction is an original 2D motion-comic: designed illustrated stills with slow camera movement. It is not frame-by-frame character animation or lip-sync.

## Run locally
Install FFmpeg, Noto Sans Bengali and Python dependencies:
python -m pip install -r bangla-qasas/requirements.txt
python bangla-qasas/pipeline.py --force-sample --render-scale 0.667

When an OpenRouter key is present, a new story is attempted; otherwise the bundled sample is used. Neural Edge TTS is preferred, with offline eSpeak Bengali as a fallback. The fallback sounds more synthetic.

## Workflow
The preview workflow tests, renders both MP4s, validates the streams and stores a GitHub Actions artifact. It never uploads to YouTube. Review story quality, pronunciation, captions and art before deciding whether to publish.

## Editorial checks
Every generated story must be labelled fictional. The prompt forbids invented Quran/Hadith quotations, references and historical claims. Generated religious statements still require human verification.
