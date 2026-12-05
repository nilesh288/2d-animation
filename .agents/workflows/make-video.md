---
description: Make a narrated 2D explainer video from a topic or voiceover text (TTS audio, plan, assets, validate, align, preview, render)
---

1. **Voiceover Audio (`generate-voiceover`):**
   - If the user provides voiceover text (or asks for a video without supplying an audio file), write pure spoken narration text to `projects/<name>/script.txt` (no markdown, headings, or timestamps).
   - Generate `projects/<name>/voiceover.mp3` immediately using `.agents/voice_config.json`:
     `Audio_setup/.venv_tts/bin/python .agents/skills/generate-voiceover/tts_generate.py projects/<name>/script.txt projects/<name>/voiceover.mp3`
   - Verify `projects/<name>/voiceover.mp3` exists and check its duration with `ffprobe`.
2. **Plan & Assets (`explainer-planner`):**
   - Scaffold `projects/<name>/scenes.json` from `projects/<name>/script.txt`, generate `assets_manifest.json`, fetch Google Flow PNGs, design every scene, and pass Stage 1 and Stage 2 gates.
3. **Storyboard, Align & Render (`slide-video-builder`):**
   - Generate and inspect the storyboard (Stage 3 gate), align timing against `projects/<name>/voiceover.mp3` with `--whisper` for audio-derived word timestamps or `--words` when a timestamp file is available; use `--rms` only for coarse pause-based timing, preview key scenes, draft render if needed, and run the full 1080p30 render.
4. **Final QA:**
   - Generate the thumbnail, pass `python3 -m slidevid check projects/<name> --stage 4`, inspect extracted frames, and report the output MP4 path, duration, audio source, and any warnings.
