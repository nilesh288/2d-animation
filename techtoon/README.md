# techtoon: cinematic 2D explainers for tech topics (no characters)

One `story.json` becomes a 1080p30 MP4.

## What makes it not look like slides
- Each chapter is one large canvas. A camera travels, zooms and pulls back between ideas.
- Objects enter in varied ways (focus-in, spring drop, rise, bloom, glide), never twice in a row.
- Motion follows the narration: links draw themselves, data travels with a light trail, arrival
  ripples, spotlight blurs what is not being discussed, numbers count, terminals type.
- Nothing loops for decoration. Chapters change by zoom, whip, wipe or dissolve.
- Themes: `porcelain` / `studio` (light paper default), `midnight` (dark), and `pulse2pixel` (reference-inspired navy gradient, crisp white type, cyan/green/coral accents, terminal palette, and flat outlined props). Existing themes remain unchanged.
- `pulse2pixel` is opt-in: set `meta.theme` to `pulse2pixel`. It does not change existing projects unless selected.
- Audio: PulseFrame Gemini `Charon` primary voice (or offline Kokoro fallback) + `ambient` chord bed with O(N) speech ducking + chapter/beat SFX + 2-pass `-14 LUFS` mastering.
- Watermarks: Gemini sparkle watermarks are automatically stripped (`alpha_48.b64`, 0% crop) during `fetch`.

## Install
Python 3.10+, FFmpeg on PATH, `pip install -r requirements.txt`.

## Use
    python -m techtoon render projects/how_dns_works --draft      # works before any images exist
    python -m techtoon fetch  projects/how_dns_works              # Google Flow via DeepX
    python -m techtoon check  projects/how_dns_works              # story notes + image scores
    python -m techtoon voice  projects/how_dns_works              # optional, pip install edge-tts
    python -m techtoon storyboard projects/how_dns_works
    python -m techtoon render projects/how_dns_works              # about 4 min per minute of video on 2 cores

New topic: `python -m techtoon new projects/<name>`, or write `story.json` with TOPIC_PROMPT.md. Try the visual reference demo with `python -m techtoon storyboard projects/pulse2pixel_preview` and `python -m techtoon render projects/pulse2pixel_preview --draft`.

## Images
- `fetch` needs your DeepX Chrome extension and bridge (http://127.0.0.1:8792, or `--api-url`),
  with Chrome open on Google Flow. The extension is not included.
- `meta.style`: `iso3d` (default), `clay`, `glass`, `flat`, or your own sentence. One style is
  applied to every image so they match.
- It makes `--takes 2` versions of each image, scores them (resolution, sharpness, flat backdrop,
  subject size and edges, cached duplicates) and keeps the best. The others stay in
  `assets/_takes/`. The score is technical only, so look at the results yourself.
- Redo one image: `fetch <project> --only resolver`.
- Objects are generated on green and cut out with soft edges. For a green object set
  `"key": "magenta"` on that asset.
- Without the bridge: `prompts <project>`, then save images into `assets/` with the listed names.
- Gemini sparkle watermarks in generated assets are stripped via `alpha_48.b64` when downloaded via `fetch`.

## Narration & Soundtrack
`voice` defaults to Gemini TTS (`Charon` documentary voice, batched + `faster-whisper` silence-gap aligned; requires `GEMINI_API_KEY` in env or `.env`), with offline Kokoro (`--provider kokoro`) and `edge-tts` (`--provider edge`) fallbacks.
Or record `voice/c1_00.mp3`, `c1_01.mp3`, ... (chapter id, beat number). `render` automatically mixes an `ambient` speech-ducked music bed (`music_gain: 0.05`), transition SFX, 2-pass `-14 LUFS` mastering, and optional `meta.outro_video` concatenation (`--outro`). Without audio the video is timed from `meta.wpm`.
