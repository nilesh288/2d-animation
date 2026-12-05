# Explainer video rules (always on)

- Videos in this repo are made with the `slidevid` engine (`theme: "studio"`). For normal video authoring, edit `projects/<name>/scenes.json`; modify `slidevid/` only when explicitly requested for an engine upgrade (preserving DeepX bridge compatibility).
- Never write custom standalone Manim, Remotion, HTML or ad-hoc ffmpeg video generators outside `slidevid/`.
- For physical or spatial topics (space, GPS, signals, waves, geometry) use the `scene` template with clean vector diagrams and flat editorial blocks.
- Use only the templates, element types, intents, roles, emphasis modes, and icons documented in `.agents/skills/explainer-planner/references/`.
- After every edit of `scenes.json` run `python3 -m slidevid validate projects/<name>` and `python3 -m slidevid check projects/<name> --stage 1` / `--stage 2`, fixing every blocking issue before rendering (`render` enforces Stage 1 and Stage 2 unless `--skip-gates` is passed).
- Always review `out/<name>_storyboard.png` (`--max` >= scene count) and `preview/*.png` before running a full 1080p render.
- Do not mark a video "done" until the final MP4 passes Stage 4 QA (`-14 LUFS` within `+/-0.5 LU`, `48 kHz`, `0` black gaps, `< 50%` idle frames, `<= 6s` max idle run), you have checked its duration/streams with `ffprobe`, verified tail silence RMS, and visually inspected extracted frames.

## Typography & Clean Headers (Mandatory)
- **Fonts & Contrast:** Always use `Inter` (Regular / Medium / Bold) for UI text, titles, and cards (`#0F172A` titles, `#475569` muted subtitles >= 7:1 contrast on `#FAF9F6`), and `JetBrains Mono` for terminals and `mono: true` code pills. **Never** fall back to `DejaVu Sans` / `DejaVu Sans Mono`, and **never** italicize scene subtitles.
- **Minimal Left-Aligned Headers:** Keep every scene header minimal and left-aligned with a thin `1.5px` horizontal bottom divider.
  - **NO** circular scene-number badges (`01`..`15`) on the left.
  - **NO** `"STEP X / Y"` or `"EXTRA X / Y"` pill badges on the top-right.

## Layout Diversity, Hybrid Composition & Pacing Standard
- **Never explain a technical concept using only floating PNG images or standalone props.**
- **Layout Library (No Single-Layout Monotony):** Mix layouts from `slidevid/templates.py` (`full_diagram`, `big_stat`, `before_after`, `flow_ltr`, `terminal_focus`, `annotated_hero`, `recap_grid`, plus Dual-View `scene` compositions) so an 8-10 minute explainer uses **5+ distinct layouts** with **no single layout exceeding 30% of runtime** (except explicit all-terminal coding sessions). Keep **1 distinct hero image/asset per concept** (`check_asset_reuse`).
- Build diagrams **progressively beat-by-beat** (`reveal`, `connect`, `step`, `swap`, `move`, `camera` zoom) rather than dumping everything at `t=0`.
- **First 45s Hook Rule:** Split the opening topic into tight **6-8 second beats/sub-scenes** delivering visible progression early.
- **Close Anti-Freeze Loophole:** Repeating `pulse`, `highlight`, or `focus` on static objects does **NOT** satisfy anti-freeze. Every scene must pass **both** Stage 2 real-change pacing (`<= 8s` gap) and Stage 4 pixel-motion QA (`< 50%` idle-only frames, `<= 6s` max idle run).
- **Gentle Living Canvas & Camera Drift:** Non-terminal scenes get subtle continuous `1.000->1.024x` camera drift + multi-frequency hero sway (never exceeding `1.05x`), keeping frames organically alive without breaking text crispness.
- **Real Chapter Transitions (`push` / `iris`):** Same-chapter cuts default to `"transition": "cut"`; major chapter boundaries default to seamless `"push"` or `"iris"` transitions (zero blank canvas dips).

## ByteByteGo Editorial Style, Motion & Terminal Rules
- **Warm Paper Canvas & Flat Semantic Cards:** Use `theme: "studio"` (`#FAF9F6` warm-white paper, `#0F172A` primary text, `#475569` muted subtitles) with flat semantic pastel blocks (sky `#EFF6FF`, mint `#ECFDF5`, amber `#FFFBEB`, rose `#FFF1F2`, slate `#F8FAFC`), `12-14px` rounded corners, `1.5px` stroke borders, and subtle `2px` bottom shadows -- no neon halos or heavy drop shadows.
- **Smooth Arrows & Zero Polka-Dot Streams:** Use progressive tail-to-tip `connect` draw-on arrows with filled arrowheads and opaque collision-free offset label pills, plus smooth ease-in-out traveling packet badges (`flow`/`packet`) -- **never** marching polka-dot circles (`dots: false`; legacy `"stream"` is deprecated).
- **6 Distinct Emphasis Modes & Diverse Entrances/Exits:** Use `underline`, `bracket`, `tint` (~16% fill shift), `lift` (3.8% scale + soft shadow), `ripple` (looping clamped rings), and `dim_others`; alternate entrances deterministically (`stable_hash`) and exit cleanly via `fade_settle`, `slide_down`, `slide_right`, or `wipe`. Never bake a channel logo (`Pulse2Pixel Studio`) or `"Subscribe"` CTA card into the final technical scene (the dedicated 9s `Chanel_video/Pulse2Pixel_subscribe_outro_studio.mp4` outro handles channel branding/CTA after the video).
- **Zero Zoom/Pulse/Breathe on Terminals:** Lock every `type: "code"` terminal strictly at `1.0x` scale (target `>= 28px` font size when lines fit) with **NO** `camera` zoom, `pulse`, `highlight`, `focus`, `breathe`, or scale entrance animation on any scene containing a terminal.
- **Command-by-Command Progression + Active Line Highlight:** Never dump 3-5 future commands before the narrator reaches them. Split into command-by-command sub-scenes or progressively reveal commands (`visible_lines` via `step` beats) right when spoken, sliding `highlight_lines` directly onto the exact active command (never highlight `#` comment lines or leave highlights stuck on earlier lines).

## Audio, Pronunciation & End Padding
- **Crystal-Clean Broadcast Audio (`48 kHz`, 2-Pass `-14 LUFS`, `<= -1.0 dBTP`):** Zero repetitive beat/reveal chimes (`sfx.py` allows at most an ultra-subtle `-28 dB` soft air whoosh on chapter cuts, or full mute via `sfx: false`). Final mux runs 2-pass linear `loudnorm` at `-14.0 LUFS` (`TP=-1.5` for `<= -1.0 dBFS` AAC ceiling) and `48 kHz` AAC; inspect motion/loudness with `python3 tools/motion_report.py <mp4> --max-idle 6`.
- **One-Sentence-Per-Chunk TTS, Variable Pauses & Pronunciation Map:** Setup via `./setup_tts.sh` and synthesize narration via `.agents/skills/generate-voiceover/tts_generate.py` (1 sentence per chunk + variable `~0.36s` sentence / `~0.90s` paragraph pauses / `[pause Xs]` markers + case-insensitive/variant `TTS_PRONUNCIATION_MAP`), leaving `script.txt`, `words.json`, and on-screen/terminal text unmutated.
- **End-Tail Safety Pad:** Always maintain `+1.5s` trailing silence padding on the final scene (`slidevid/timeline.py`) so the final spoken word is never clipped.
