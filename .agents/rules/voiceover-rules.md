# Voiceover Generation Rule (always on)

- Whenever the user provides voiceover text or asks to create a video without supplying an audio file, you MUST run the `generate-voiceover` skill (`.agents/skills/generate-voiceover/SKILL.md`) using `.agents/voice_config.json` before starting `slidevid align` and `slidevid render`.
- Save pure spoken narration text (no markdown, headers, bullets, or timestamps) to `projects/<name>/script.txt`, generate `projects/<name>/voiceover.mp3` via `Audio_setup/.venv_tts/bin/python .agents/skills/generate-voiceover/tts_generate.py projects/<name>/script.txt projects/<name>/voiceover.mp3`, verify it with `ffprobe`, and then proceed automatically through planning, asset fetching, alignment (`--audio projects/<name>/voiceover.mp3`), and rendering.
