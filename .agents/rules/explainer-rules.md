# Explainer video rules (always on)

- Videos in this repo are made with the `slidevid` engine (`theme: "studio"`). For normal video authoring, edit `projects/<name>/scenes.json`; modify `slidevid/` only when explicitly requested for an engine upgrade (preserving DeepX bridge compatibility).
- Never write custom standalone Manim, Remotion, HTML or ad-hoc ffmpeg video generators outside `slidevid/`.
- For physical or spatial topics (space, GPS, signals, waves, geometry) use the `scene` template with clean vector diagrams and flat editorial blocks.
- Use only the templates, element types, intents, roles, emphasis modes, and icons documented in `.agents/skills/explainer-planner/references/`.
- After every edit of `scenes.json` run `python3 -m slidevid validate projects/<name>` and `python3 -m slidevid check projects/<name> --stage 1` / `--stage 2`, fixing every blocking issue before previewing or rendering.
- Always review `out/<name>_storyboard.png` (`--max` ≥ scene count) and `preview/*.png` before running a full 1080p render.
- Do not mark a video "done" until the final MP4 passes Stage 4 QA (`-14 LUFS` target, `0` black gaps), you have checked its duration/streams with `ffprobe`, verified tail silence RMS, and visually inspected extracted frames.

## Typography & Clean Headers (Mandatory)
- **Fonts:** Always use `Inter` (Regular / Medium / Bold) for UI text, titles, and cards (`#0F172A` titles, `#64748B` muted subtitles), and `JetBrains Mono` for terminals and `mono: true` code pills. **Never** fall back to `DejaVu Sans` / `DejaVu Sans Mono`, and **never** italicize scene subtitles.
- **Minimal Left-Aligned Headers:** Keep every scene header minimal and left-aligned with a thin `1.5px` horizontal bottom divider.
  - **NO** circular scene-number badges (`01`..`15`) on the left.
  - **NO** `"STEP X / Y"` or `"EXTRA X / Y"` pill badges on the top-right.

## Dual-View Hybrid Composition & Pacing Standard
- **Never explain a technical concept using only floating PNG images or standalone props.**
- Pair **Left Zone** (`code` terminal or visual anchor) with **Right Zone (Live Technical Breakdown)** (`stack`, `connector` (`connect`), `card` with valid `icon`/`prop`, `pill`, `code`, `gauge`, `callout`).
- Build diagrams **progressively beat-by-beat** (`reveal`, `connect`, `step`, `swap`, `move`, `camera` zoom) rather than dumping everything at `t=0`.
- **First 45s Hook Rule:** Split the opening topic (Scenes 1–2 / first ~75–90s) into **5–6 uncluttered sub-scenes** (`s01a`–`s01e`, `s02a`–`s02e`) of **6–8 seconds each**, sharing the chapter `title`.
- **Close Anti-Freeze Loophole:** Repeating `pulse`, `highlight`, or `focus` on static objects does **NOT** satisfy anti-freeze. Every scene must deliver a **real visual change** (new sub-scene cut, `sub_beats`, or `reveal`, `hide`, `swap`, `move`, `camera`, `connect`, `count`, `step`, `compare`) at least every **8 seconds**, and no scene over **18s** may sit on one static layout.
- **Calm Camera Zooms (`1.0x` default, max `1.05x`):** Lock camera zoom at **`1.0x` by default** (`max 1.05x` only for rare full-diagram emphasis, **never** on terminal scenes).
- **Seamless Intra-Chapter Cuts (No Blank Dips):** Same-chapter scene cuts default to `"transition": "cut"`. Reserve `"dip"`, `"push"`, or `"wipe"` strictly for major chapter boundaries. Never emit white/background dip fades inside the same chapter or full-scene `hide` + `reveal` resets.

## ByteByteGo Editorial Style, Motion & Terminal Rules
- **Warm Paper Canvas & Flat Semantic Cards:** Use `theme: "studio"` (`#FAF9F6` warm-white paper, `#0F172A` primary text, `#64748B` muted subtitles) with flat semantic pastel blocks (sky `#EFF6FF`, mint `#ECFDF5`, amber `#FFFBEB`, rose `#FFF1F2`, slate `#F8FAFC`), `12–14px` rounded corners, `1.5px` stroke borders, and subtle `2px` bottom shadows—no neon halos or heavy drop shadows.
- **Smooth Arrows & Zero Polka-Dot Streams:** Use progressive tail-to-tip `connect` draw-on arrows with filled arrowheads and opaque collision-free offset label pills, plus smooth ease-in-out traveling packet badges (`flow`/`packet`)—**never** marching polka-dot circles (`dots: false`).
- **Vary Entrances & No Baked-In Channel Subscribe Cards:** Alternate reveal/entrance styles cleanly (never repeat the same entrance animation twice in a row), and **never** bake a channel logo (`Pulse2Pixel Studio`) or `"Subscribe"` CTA card into the final technical scene (the dedicated 9s `Chanel_video/Pulse2Pixel_subscribe_outro_studio.mp4` outro handles channel branding/CTA after the video).
- **Zero Zoom/Pulse/Breathe on Terminals:** Lock every `type: "code"` terminal strictly at `1.0x` scale with **NO** `camera` zoom, `pulse`, `highlight`, `focus`, `breathe`, or scale entrance animation on any scene containing a terminal.
- **Command-by-Command Progression + Active Line Highlight:** Never dump 3–5 future commands before the narrator reaches them. Split into command-by-command sub-scenes or progressively reveal commands (`visible_lines` via `step` beats) right when spoken, sliding `highlight_lines` directly onto the exact active command (never highlight `#` comment lines or leave highlights stuck on earlier lines).

## Audio, Pronunciation & End Padding
- **Crystal-Clean Narration Audio:** Zero repetitive beat/reveal chimes (`"tan... tan..."`). `sfx.py` allows at most an ultra-subtle (`-28 dB`) soft air whoosh strictly on major chapter cuts, or full mute via `sfx: false`.
- **Mandatory TTS Pronunciation Map:** Always generate narration via `.agents/skills/generate-voiceover/tts_generate.py`, which runs spoken chunks through the case-insensitive/variant `TTS_PRONUNCIATION_MAP` (`RAM`→`ram`, `ARM`→`Arm`, `cpio`→`C-P-I-O`, `dmesg`→`d-message`, `initramfs`→`in-it ram F-S`, `localmodconfig`→`local mod config`, `olddefconfig`→`old def config`, `tinyconfig`→`tiny config`, `kernelrelease`→`kernel release`, `nographic`→`no graphic`, `nokaslr`→`no K-A-S-L-R`, `qemu(?=-system|\b)`→`Q-E-M-U`, `libssl[- ]?dev`, `libelf[- ]?dev`, `libncurses[- ]?dev`→`lib en-curses dev`, `Ctrl[- ]A|Control A`→`Control, A,`) while leaving `script.txt`, `words.json`, and on-screen/terminal text unmutated.
- **End-Tail Safety Pad:** Always maintain `+1.5s` trailing silence padding on the final scene (`slidevid/timeline.py`) so the final spoken word is never clipped.
