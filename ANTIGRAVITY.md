# Antigravity Master Workflow — Explainer2D Flow Studio

This repository is a self-contained **Hybrid 2D Motion-Graphics Studio** combining:
1. **Google Flow `.png` Hero Assets** fetched automatically via your **unmodified `Deepx_extension`** (`http://127.0.0.1:8792`) with automatic **Gemini sparkle watermark removal** (`slidevid/alpha_48.b64`, 0% crop) and **MD5 duplicate detection**, AND
2. **PyCairo ByteByteGo-Style Live Vector Animation (`slidevid` v8.1):** Role-aware non-repeating calm entrances & exits, **7 modular scene layouts** (`full_diagram`, `big_stat`, `before_after`, `flow_ltr`, `terminal_focus`, `annotated_hero`, `recap_grid`), closed-form `spring()` easing, `sub_beats` inside 14–20 word sentences, 6 distinct `highlight`/`focus`/`pulse` emphasis modes (`underline`, `bracket`, `tint`, `lift`, `dim_others`, `ripple`), seamless intra-chapter `cut` & chapter-boundary `push`/`iris` transitions, gentle living drift (`1.000->1.024x` on non-terminal scenes), clean `connect` arrows + labeled `flow` packet pills, flat semantic pastel `card`s, `pill` badges, rock-steady `1.0x` `code` blocks, `gauge` dials, clean 2-pass `-14 LUFS` mastering with voice-sidechain music ducking, Pixel-Motion QA, zero beat chimes, and `+1.5s` end-tail safety padding.

## Prerequisites (`Deepx_extension` Bridge)
- `Deepx_extension` is **not** bundled inside this package and requires zero modifications.
- Before Step 3, make sure Chrome is open to Google Flow and the DeepX local bridge is running at `http://127.0.0.1:8792` (or set `DEEPX_API_URL` / pass `--api-url`).
- Verify connectivity anytime with `python3 -m slidevid fetch-assets projects/<name> --status`.
- If the bridge is unavailable, start/reload `Deepx_extension` in Chrome—or manually place PNGs at the exact paths listed in `projects/<name>/assets_manifest.json` (`projects/<name>/assets/<id>.png`) and verify with `check --stage 1`.

## End-to-End Turnkey Pipeline

0. **Generate Offline Voiceover (`generate-voiceover`, when no audio file is supplied):**
   Save pure, plain spoken narration text (no markdown, headings, or timestamps) to `projects/<name>/script.txt`, then synthesize `projects/<name>/voiceover.mp3` using `.agents/voice_config.json` (`am_michael` 0.70 + `am_fenrir` 0.30, `speed: 1.10`):
   ```bash
   Audio_setup/.venv_tts/bin/python .agents/skills/generate-voiceover/tts_generate.py projects/<name>/script.txt projects/<name>/voiceover.mp3
   ffprobe -v error -show_entries format=duration,size -of default=noprint_wrappers=1 projects/<name>/voiceover.mp3
   ```

1. **Scaffold Chapters from Script:**
   ```bash
   python3 -m slidevid scaffold <name> --script <path/to/script.txt>
   ```
   *(Groups short paragraphs into cohesive chapters and stamps `_scaffold_unedited: true` — you MUST design every scene before rendering.)*

2. **Generate Google Flow Asset Manifest (`assets_manifest.json`):**
   ```bash
   python3 -m slidevid assets projects/<name> --script <path/to/script.txt>
   ```
   Review & expand `projects/<name>/assets_manifest.json` using `prompts/flow_image_master_prompt.md` so every distinct physical object, cutaway, analogy visual, and backdrop has a clean `id`, `filename` (`projects/<name>/assets/<id>.png`), `aspect_ratio`, `remove_bg`, and style-locked `flow_prompt`.
   - **Fresh Topic-Specific Assets (Never Copy from `projects/demo_*`):** Always generate fresh PNGs via `assets_manifest.json` + `fetch-assets` for every distinct physical object, hardware cutaway, and analogy in your new script (typically 6–12 custom PNGs per 6–10 minute video). Never copy PNGs out of bundled `projects/demo_*` folders.

3. **Fetch All `.png` Assets via Unmodified `Deepx_extension`:**
   ```bash
   python3 -m slidevid fetch-assets projects/<name> --status
   python3 -m slidevid fetch-assets projects/<name> --new-project --batch-size 6 --delay-sec 5.0
   python3 -m slidevid check projects/<name> --stage 1
   ```
   *`fetch-assets` generates each image (`🍌 Nano Banana 2.1`), downloads it, strips the Gemini sparkle watermark, saves to `projects/<name>/assets/<id>.png`, and checks MD5 hashes for duplicates.*

4. **Design `projects/<name>/scenes.json` (Using Exact `"asset"` IDs):**
   Reference generated `.png`s by their exact manifest ID so filenames can never mismatch:
   ```json
   {
     "id": "engine",
     "type": "image",
     "asset": "jet_engine_cutaway",
     "at": [8.0, 5.0],
     "size": [7.8, 4.4],
     "enter": "pop",
     "float": true,
     "label": "Turbofan Engine",
     "show": "start"
   }
   ```
   - **Canvas Rules:** Always keep `"theme": "studio"`, `"captions": false` (burned-in narration subtitles are permanently disabled), `"topic_badge": false`, `"progress_bar": false`, `"sfx": true`.
   - **Scene Backdrops:** `"bg_asset": "earth_ionosphere_arc", "bg_alpha": 0.28, "bg_pan": true`.
   - **Smooth Motion Flags on `type: "image"`:** `"enter"` (`"pop"`, `"slide_left"`, `"slide_right"`, `"slide_up"`, `"zoom_in"`), `"float": true`, `"breathe": true`, `"sway": true`.
   - **Dual-View Hybrid Standard (Never Image-Only Slides):** Combine **Left Zone (Real-World Anchor)** (`image`/`prop`/`code`) with **Right Zone (Live Technical Breakdown)** (`stack`, `card`, `pill`, `connector` + `flow` packet pills, `gauge`, `callout`) built progressively beat-by-beat using `cut` transitions within chapters. Stage 2 enforces the **Hybrid Diagram Gate**.
   - **High-Motion Opening Hook Pacing:** Split opening 35–45s topics (`s01`, `s02`) into **5–6 sub-scenes** (`s01a`–`s01e`, `s02a`–`s02e`) of **6–8s** sharing the chapter `title`. Repeating `pulse`/`highlight`/`focus` on static objects does **not** reset the real-change timer; Stage 2 requires a **real visual change** (or `sub_beats` trigger inside 14–20 word beats: `reveal`/`hide`/`swap`/`move`/`connect`/`step`/`camera`) every **<= 8s**, **>= 5 sub-scenes** (or stage changes) in the first **45s**, and no **> 18s** static scenes.
   - **Zero Overlaps & Anti-Freeze Gate:** Stage 2 hard-fails on missing PNGs, invalid `card` props/icons, accidental overlaps (unless `"allow_overlap": true` is explicitly set), static freezes `> 5s`, `> 8s` without a real visual change, Hook Pacing Gate failures, and Hybrid Diagram Gate failures.
   - Remove `"_scaffold_unedited"` from `meta`, then verify:
   ```bash
   python3 -m slidevid check projects/<name> --stage 2
   ```

5. **Visual Storyboard Gate & Final Render:**
   ```bash
   python3 -m slidevid storyboard projects/<name>
   # REQUIRED: Open and visually inspect projects/<name>/out/<name>_storyboard.png!
   python3 -m slidevid check projects/<name> --stage 3

   python3 -m slidevid align projects/<name> --audio projects/<name>/voiceover.mp3 --words projects/<name>/words.json
   python3 -m slidevid render projects/<name>
   python3 -m slidevid check projects/<name> --stage 4
   # Optional (not required): python3 -m slidevid srt projects/<name>
   ```
