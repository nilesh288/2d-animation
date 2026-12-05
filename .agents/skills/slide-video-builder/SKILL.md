---
name: slide-video-builder
description: Renders a validated scenes.json into a finished narrated MP4 with the slidevid engine on a Raspberry Pi or Linux/macOS host. Runs hybrid asset fetches, 4-stage quality gates, voiceover alignment, visual storyboard inspection, resumable per-scene rendering, and final broadcast QA. Use whenever the user has a project under projects/ and wants to fetch assets, align narration, preview, render, re-render a changed scene, make a draft, or produce the final video.
---

# Slide Video Builder

Prerequisite: `projects/<name>/scenes.json` exists (use the `explainer-planner` skill first to design it).
All commands run from the repository root. Never edit `slidevid/` code; fix layout/timing issues in `scenes.json`.

## Steps

1. **Check the machine (first time only):**
   `python3 -m slidevid doctor`
   If anything is missing, run `./setup_pi.sh`.
2. **Fetch Google Flow PNGs & Pass Stage 1 Gate (if project has `assets_manifest.json`):**
   - Check DeepX Chrome Extension bridge (`http://127.0.0.1:8792`, or `DEEPX_API_URL`):
     `python3 -m slidevid fetch-assets projects/<name> --status`
   - Fetch missing PNGs (strips Gemini sparkle watermarks + checks MD5 duplicates):
     `python3 -m slidevid fetch-assets projects/<name> --new-project --batch-size 6 --delay-sec 5.0`
   - Pass Stage 1:
     `python3 -m slidevid check projects/<name> --stage 1`
3. **Pass Stage 2 Gate (Layout, Objects, Overlaps & Anti-Freeze):**
   `python3 -m slidevid check projects/<name> --stage 2`
   Fix every `ERROR` and blocking layout/freeze issue in `scenes.json` until it prints `[STAGE 2: PASS]`.
4. **Narration audio & alignment:**
   If the user supplied an audio file (`.wav`/`.mp3`/`.m4a`), use it. Otherwise, **do NOT skip audio or fall back to estimated timing**—run the `generate-voiceover` skill first on `projects/<name>/script.txt` to produce `projects/<name>/voiceover.mp3`:
   ```bash
   Audio_setup/.venv_tts/bin/python .agents/skills/generate-voiceover/tts_generate.py projects/<name>/script.txt projects/<name>/voiceover.mp3
   ```
   Then pick the best available alignment source in this order:
   - Audio-derived word timestamps: `python3 -m slidevid align projects/<name> --audio <file> --whisper` (slower on Pi; run once and reuse `words.json`).
   - Kokoro chunk/word timestamps or external forced alignment: `python3 -m slidevid align projects/<name> --audio <file> --words projects/<name>/words.json` (external forced-aligned JSON gives exact word boundaries; Kokoro `words.json` pairs exact 1-sentence chunk durations with weighted word estimates).
   - Coarse pause-based timing: `python3 -m slidevid align projects/<name> --audio <file> --rms` (fast, but not word-level).
   - Estimate only: `python3 -m slidevid align projects/<name>` (preview only; timing can drift on long scenes).
5. **Storyboard & Visual Inspection (Stage 3 Gate):**
   `python3 -m slidevid storyboard projects/<name>`
   **REQUIRED:** Open and visually inspect `projects/<name>/out/<name>_storyboard.png` (check text fit, visual variety, zero overlaps, and clean hero PNGs). Then verify freshness:
   `python3 -m slidevid check projects/<name> --stage 3`
6. **Optional per-scene preview:**
   `python3 -m slidevid preview projects/<name> --scene s01,s02`
   Inspect PNGs in `projects/<name>/preview/` for any complex scenes before rendering.
7. **Draft render (fast review):**
   `python3 -m slidevid render projects/<name> --draft --jobs 2` (720p, 24 fps). Check logs for scene errors.
8. **Full render (1080p30 final):**
   `python3 -m slidevid render projects/<name> --jobs 2`
   *(Optional background music: add `--music path/to/bgm.mp3` — auto-ducked under voiceover + `-14 LUFS` mastered. Burned-in narration subtitles are permanently disabled.)*
   Scene clips render in `/dev/shm` (RAM); final video saves to `projects/<name>/out/<name>.mp4`. On a Raspberry Pi 5 (8 GB), keep `--jobs 2` (max `3`).
9. **Thumbnail & Stage 4 Final QA Gate (required before saying done):**
   - `python3 -m slidevid thumbnail projects/<name>` -> `projects/<name>/out/<name>_thumbnail.png`
   - `python3 -m slidevid check projects/<name> --stage 4` -> verifies MP4 exists, 0 black frames (`blackdetect`), and `-14 LUFS` loudness (`ebur128`).
   - *(Optional, only if the user explicitly asks for YouTube CC files: `python3 -m slidevid srt projects/<name>`.)*
   - Extract 3–4 frames (`ffmpeg -ss 60 -i projects/<name>/out/<name>.mp4 -frames:v 1 /tmp/check.png`) and inspect them visually.
10. **Report:** Output MP4 path, duration, alignment source, Stage 1–4 status, and any warnings.

## Resuming and Fixing

- `python3 -m slidevid status projects/<name>` lists each scene as `rendered` / `failed` / `pending`.
- Rendering is cached per scene (hash of spec + timing). Re-running `render` only re-renders edited scenes; pass `--force` to re-render all.
- `--only s05,s06` renders just those scenes (skips stitch); run `render` without `--only` afterwards to stitch.
- A reboot clears `/dev/shm`: scenes simply re-render.

## Do Not

- Do not render before Stage 1, Stage 2, and Stage 3 pass.
- Do not enable `captions: true` (narration subtitles are disabled).
- Do not run more than 3 render jobs on a Raspberry Pi 5.
- Do not claim sync is exact when the timeline source is `estimate`.

Problems: see `references/troubleshooting.md`.
