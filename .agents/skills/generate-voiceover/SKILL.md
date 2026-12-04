---
name: generate-voiceover
description: Generates an offline narrated voiceover.mp3 from plain narration text using Kokoro-82M TTS and the configured narrator voice blend in .agents/voice_config.json. Run this before audio alignment and video rendering whenever the user asks to create a video without supplying an audio file.
---

# Generate Voiceover (Kokoro-82M Offline TTS)

Use this skill to synthesize `voiceover.mp3` locally before running `slidevid align` and `slidevid render`.

## Steps

1. **Write pure narration text to `projects/<name>/script.txt`** (or `script.txt`):
   - Include ONLY spoken narration sentences.
   - Do NOT include markdown formatting, headings, bullet points, stage directions, or timestamps.

2. **Generate `projects/<name>/voiceover.mp3` from the repository root:**
   ```bash
   Audio_setup/.venv_tts/bin/python .agents/skills/generate-voiceover/tts_generate.py projects/<name>/script.txt projects/<name>/voiceover.mp3
   ```

   This reads `.agents/voice_config.json` (which blends `am_michael` 0.70 + `am_fenrir` 0.30 at speed `1.10` with `0.25s` inter-chunk pauses), splits long narration cleanly at sentence boundaries (~380 chars max per chunk), synthesizes WAV audio, encodes to 192 kbps MP3 via `ffmpeg`, and deletes the temporary WAV file.

3. **Verify `projects/<name>/voiceover.mp3` exists and is non-empty:**
   ```bash
   ls -lh projects/<name>/voiceover.mp3 && ffprobe -v error -show_entries format=duration,size -of default=noprint_wrappers=1 projects/<name>/voiceover.mp3
   ```

4. **Continue into the video pipeline:**
   Pass `projects/<name>/script.txt` and `projects/<name>/voiceover.mp3` directly into `slidevid scaffold`, `slidevid assets`, `slidevid fetch-assets`, `scenes.json` planning, `slidevid storyboard`, `slidevid align --audio projects/<name>/voiceover.mp3`, and `slidevid render`.
