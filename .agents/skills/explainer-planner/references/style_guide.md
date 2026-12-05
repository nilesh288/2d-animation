# Looks, Themes and Readability

Always use **`meta.theme = "studio"`** (our unified ByteByteGo-inspired flat editorial standard):
- **Canvas:** Warm-white paper `#FAF9F6`, primary ink `#0F172A`, muted secondary `#475569`.
- **Semantic Pastel Blocks:** Soft tinted fills (sky `#EFF6FF`, mint `#ECFDF5`, amber `#FFFBEB`, rose `#FFF1F2`, slate `#F8FAFC`), `12–14px` corners, crisp `1.5px` border, and flat `2px` bottom shadow (zero muddy shadows or neon glow halos).
- *(Legacy themes `light`, `blueprint`, `dark`, `hud` remain only for backwards compatibility on older scenes; never select them for new videos.)*

## Editorial Design Rules
- **Object-Image-First Rule:** Illustrate all physical devices, hardware modules, electronic components, analogies, and environments as crisp Google Flow PNG `"image"` elements (with `remove_bg: true`), using `"scene"` with `"layout"` tags (`flow_ltr`, `pipeline`, `before_after`, `recap_grid`, `full_diagram`) instead of icon-card templates whenever objects can be shown. Reserve `card`s only for abstract concepts, comparisons, or pure data summaries.
- **Persistent-Canvas Spotlighting:** Resting blocks stay clear and neutral; during `focus` (or `highlight` with `dim_others: true`), inactive blocks dim softly to ~48% opacity while active blocks stay sharp with crisp accent borders/underlines/brackets.
- **Keep Labels Short (1–3 words):** Slides carry clean labels and chips; the narration carries full explanations.
- **Rock-Steady Terminals:** Code/terminal blocks are strictly locked at `1.0x` scale with zero zoom, pulse, or breathing animations.
- **Calm Pacing:** Use `cut` (default) between scenes within the same chapter; reserve `push`, or `iris` / `wipe` for major chapter boundaries. Keep subtle canvas drift (`1.000->1.024x`) on non-terminal scenes (`<= 1.05x`, never on terminal scenes).
- **Narration Timing:** Kokoro-generated `words.json` pairs exact sentence-chunk durations with weighted word estimates. Use `align --words` with `words.json` or externally forced-aligned timestamps, or `align --whisper` for audio-derived word timestamps; use `--rms` only for coarse beat timing.
