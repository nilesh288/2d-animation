# Explainer video rules (always on)

- Videos in this repo are made with the `slidevid` engine. The ONLY file you author for a video is `projects/<name>/scenes.json`.
- Never write custom drawing, Manim, Remotion, HTML or ffmpeg code for a video. Never edit files in `slidevid/` unless the user explicitly asks for an engine change.
- For physical or spatial topics (space, GPS, signals, waves, geometry) use the `scene` template so the thing is actually drawn; do not fall back to cards.
- Use only the templates, element types, intents and icons documented in `.agents/skills/explainer-planner/references/`.
- After every edit of scenes.json run `python3 -m slidevid validate projects/<name>` and fix every ERROR before doing anything else.
- Render only after validate passes. Look at preview PNGs before the first full render.
- Do not mark a video "done" until the final mp4 exists and you have checked its duration with ffprobe and looked at extracted frames.

## Dual-View Hybrid Composition Standard (Never Image-Only Slides)
- **Never explain a technical concept using only floating PNG images or standalone props.**
- Pair **Left Zone (Real-World Anchor)** (`image`/`prop` showing the relatable hardware or action) with **Right Zone (Live Technical Breakdown)** (`stack`, `connector` (`connect`), `card` with valid `icon`/`prop`, `pill`, `code`, `gauge`, `callout`).
- Build diagrams **progressively beat-by-beat** (`reveal`, `connect`, `step`, `swap`, `move`, `camera` zoom) rather than dumping everything at `t=0`.

## YouTube 5–8 Second Retention Rule & Hook Pacing Gate
- **First 45s Hook Rule:** Split the opening topic (Scenes 1–2 / first ~75–90s) into **5–6 uncluttered sub-scenes** (`s01a`–`s01e`, `s02a`–`s02e`) of **6–8 seconds each**, sharing the chapter `title`.
- **Close Anti-Freeze Loophole:** Repeating `pulse`, `highlight`, or `focus` on static objects does **NOT** satisfy anti-freeze. Every scene must deliver a **real visual change** (new sub-scene cut or `reveal`, `hide`, `swap`, `move`, `camera`, `connect`, `count`, `step`, `compare`) at least every **8 seconds**, and no scene over **18s** may sit on one static layout.
- **Safe Camera Zooms (`<= 1.08`):** Cap `camera` zoom at **`<= 1.08`** centered near canvas middle (or omit camera zoom on wide 3-column layouts) so cards, code blocks, and labels are never sliced off at the left/right edges or pushed into the header.
- **No White Blink-and-Redraw Glitches:** Never use full-scene `hide` + `reveal` (or consecutive identical sub-scene cuts) that flash the white background and redraw the exact same diagram. Keep multi-beat chapters steady in one scene and drive pacing with progressive reveals of new callouts/pills, `step`/`count` changes, or clean `connect` draws.

## Terminal Tutorial & Command-by-Command Progression Rules
- **Zero Zoom / Pulse / Breathe on Terminals:** Lock every `type: "code"` terminal element strictly at `scale: 1.0` (use `"show": "start"` or `"fade"`/`"draw"` reveal, never `"pop"`/`"zoom_in"`), with **no** `camera` zoom, `pulse`, `highlight`, `focus`, `breathe`, or `scale` animation on any scene containing a terminal. Animate only the right-side diagrams/cards/connectors and the active line highlight inside the terminal.
- **Command-by-Command Step-by-Step Progression + Active Line Highlight:** Never dump 3–5 future commands into the terminal before the narrator reaches them. Split into tight command-by-command sub-scenes or progressively reveal each command line (`visible_lines` via `step` beats) right when the narrator starts explaining it, and slide the terminal's active line highlight bar (`highlight_lines` via `step`/`highlight` beats) directly onto the exact command currently being spoken (never highlight a `#` comment line or leave the highlight stuck on a previous command).
- **Modern Motion & Card Polish (Zero Arrow Polka Dots):** Never use moving particle/polka-dot `stream` animations along arrows. Use clean curved `"bezier"`/`"curve"` or `14px` rounded `"elbow"` `connect` arrows, subtle `14–16px` slide-up/fade card entrances, in-place status morphs (`to_style` / `to_sub`), and ambient `float` (`<= 3px`) strictly on hero hardware icons—never on text cards or terminals.
