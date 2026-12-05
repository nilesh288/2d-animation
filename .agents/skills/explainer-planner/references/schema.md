# scenes.json Schema Reference

```json
{
  "meta": {
    "title": "...",
    "theme": "studio",
    "fps": 30,
    "resolution": [1920, 1080],
    "wpm": 150,
    "captions": false,
    "topic_badge": false,
    "progress_bar": false,
    "sfx": true
  },
  "scenes": [
    { "id": "s01", "template": "scene", "title": "...", "chapter": "...", "chapter_num": "01", "beats": [ ... ] }
  ]
}
```

- **Theme:** Always use `studio` (warm-white `#FAF9F6` editorial paper with semantic pastel blocks).
- **Captions & Badges:** Always keep `"captions": false` (burned-in narration subtitles are permanently disabled and fail Stage 1 / `validate`) and `"topic_badge": false`.
- **Scene-level options:** `id` (unique), `template`, `title`, `subtitle`, `chapter`, `chapter_num` (e.g. `"01"`), `accent`, `transition` (`"cut"` default within chapter, `"push"`, `"wipe"`, or `"dip"` strictly for major chapter boundaries), `backdrop` (`"none"`, `"dots"`, `"grid"`, `"space"`), plus hybrid backdrop fields:
  - `bg_asset`: exact asset `id` from `assets_manifest.json` (preferred)
  - `bg_image`: direct relative path fallback
  - `bg_alpha`: backdrop opacity (default `0.92`, use `0.20–0.35` behind foreground diagrams)
  - `bg_pan`: `true` for subtle slow Ken Burns zoom/pan
- **Built-in Icons (44 total, check via `python3 -m slidevid icons`):**
  `antenna`, `atom`, `battery`, `bolt`, `brain`, `car`, `check`, `chip`, `clock`, `cloud`, `code`, `container`, `cross`, `database`, `factory`, `file`, `gear`, `globe`, `gpu`, `key`, `lock`, `magnet`, `magnifier`, `monitor`, `motor`, `neural`, `packet`, `phone`, `prism`, `ram`, `rocket`, `router`, `satellite`, `sensor`, `server`, `shield`, `solar`, `terminal`, `token`, `tower`, `turbine`, `user`, `wave_icon`, `wifi`.
- **Built-in Vector Props (14 total, check via `python3 -m slidevid props`):**
  `broadcast_studio`, `car`, `computer`, `cpu`, `motherboard`, `person_listening`, `person_talking`, `radio_set`, `radio_tower`, `ram_stick`, `satellite_dish`, `smartphone_map`, `speaker`, `ssd` (plus custom JSON props in `projects/<name>/props/<name>.json`).

## Primary Template: `scene` (16 × 9 Free Motion Canvas)

Coordinates are in **units** (1 unit = 120 px at 1080p): stage is `16` wide × `9` tall, `[8, 4.5]` is center.
Keep foreground elements inside **`x: 0.8..15.2`, `y: 2.1..7.8`** (below title bar and above bottom progress bar). Angles are degrees (`0` = right, `90` = up).

Position any element with `"at": [x, y]` or `"around": {"of": id, "angle": deg, "dist": units | "surface", "offset": units}`.

| `type` | What it draws | Main fields |
|---|---|---|
| `image` | Google Flow PNG cutaway/illustration with auto-cutout & smooth motion (**preferred for all physical objects & components**) | `asset` (manifest ID, preferred) or `src`, `size: [w, h]`, `remove_bg` (bool, inherited from manifest), `cutout` (white die-cut border), `enter` (`pop`, `slide_left`, `slide_right`, `slide_up`, `zoom_in`), `float` (bool), `breathe` (bool), `sway` (bool), `label`, `style` |
| `prop` | Animated 2D vector physical object (built-in or custom JSON fallback) | `prop` (name), `size` (scalar or `[w, h]`), `label`, `float` |
| `card` | Top-accent editorial card for **abstract concepts only** (when an `image` or live primitive isn't possible) | `size: [w, h]`, **`prop` OR `icon`** (must be valid; hard-validated), `label`, `sub`, `style` |
| `pill` | Auto-sizing analogy or monospace value capsule | `text` (under 55 chars), `mono` (bool), `filled` (bool), `font`, `style`, `auto_w` (default `true`) |
| `beam` | Directional curved signal / radar / airflow arcs | `from` + `to` (element ids) OR `at` + `angle`, `length`, `spread`, `count`, `speed`, `style` |
| `wave` | Animated scrolling waveform (`at` = **left edge**; keep `x + length <= 15.3`) | `length`, `amp` (units; negative inverts), `cycles`, `kind` (`sine`, `square`, `am`, `fm`), `speed`, `label`, `style` |
| `code` | Dark terminal/code block with auto-fitting monospace width & line reveal | `size: [w, h]`, `lines: [...]`, `highlight_lines: [idx]`, `label`, `style` |
| `gauge` | Semicircular telemetry dial with rim indicator & centered readout (`count` intent) | `size`, `value`, `max`, `unit`, `decimals`, `label`, `style` |
| `stack` | Layered architecture stack (memory, OSI, Transformer, battery) | `size: [w, h]`, `layers: ["L1", {"label": "L2", "sub": "...", "style": "good"}]`, `active`, `label`, `style` |
| `grid` | Matrix / token strip / core array with pulsing active cells | `size: [w, h]`, `rows`, `cols`, `cells: [...]`, `active: [idx, ...]`, `label`, `style` |
| `plot` | Animated XY curve with area fill & live head dot | `size: [w, h]`, `points: [[x, y], ...]`, `xlabel`, `ylabel`, `label`, `style` |
| `group` | Labelled subsystem enclosure / cutaway chassis frame | `size: [w, h]`, `label`, `dashed` (bool), `style` |
| `callout` | Engineering leader line + telemetry badge | `target` (element id) or `at`, `offset: [dx, dy]`, `label`, `sub`, `style` |
| `rotor` | Continuously spinning turbine or gear | `r`, `kind` (`turbine`, `gear`), `spin` (deg/s), `blades`/`teeth`, `label`, `style` |
| `vector` | Animated force / thrust / field vector arrow | `length`, `angle` (deg), `label`, `style` |
| `earth` | Globe with continents & atmosphere | `r` (1.8), `lon`, `spin` (deg/s), `label` |
| `orbit` | Dashed orbital ellipse | `center` (id or `[x, y]`), `rx`, `ry`, `tilt` |
| `circle` | Ring with soft fill | `center` (id or `[x, y]`), `r` OR `through` (id), `style`, `dashed`, `fill` |
| `intersection` | Dot(s) where 2–3 circles meet | `of: [r1, r2, ...]`, `pick: 0/1`, `label` |
| `icon`, `pin`, `dot`, `sun`, `moon` | Standalone icon, map pin, glowing marker, or celestial body | `icon`/`r`/`size`, `label`, `orbit` + `phase` (for orbit riders), `style` |
| `box`, `node`, `text`, `stat` | Basic diagram elements in scene units | `label`, `sub`, `icon`, `text`, `value`, `unit`, `decimals`, `style` |

### Common Element Flags & Connectors
- **Visibility:** `"show": "beat"` (default; revealed by a beat), `"show": "start"` (fades in at scene start), `"show": "now"` (visible at frame 0), `"hidden": true` (anchor only).
- **Motion & Layout Flags:** `"float": true` (gentle hover), `"allow_overlap": true` (explicit opt-in when an overlay on top of a hero `image` is intentional — otherwise Stage 2 hard-fails on overlap).
- **Styles:** `default`, `accent` / `hero`, `blue` / `accent2`, `good`, `warn`, `muted`.
- **Connectors:** `{"id": "c1", "from": "a", "to": "b", "label": "short", "route": "straight"|"elbow"|"curve", "dashed": false, "arrow": "end"|"both"|"none", "style": "accent", "show": "beat"|"start"}`. Connectors automatically wait for both endpoints before drawing; keep connector labels short enough to fit the gap between `from` and `to`.

## Structured Templates

- **`title`**: `{"id", "template": "title", "title", "subtitle"?, "icon"?, "beats"}` (hold at least 4s).
- **`pipeline`**: `{"template": "pipeline", "title", "stages": [{"id", "label", "sub", "icon", "style"}], "beats"}` (2–6 stages; auto-connectors `c0`..`cN` and alias `connectors`).
- **`timeline`**: `{"template": "timeline", "title", "events": [{"id", "year", "title", "sub", "icon", "style"}], "beats"}` (2–6 milestones; use `step`).
- **`compare`**: `{"template": "compare", "title", "left": {"title", "items": [...]}, "right": {"title", "items": [...]}, "beats"}` (up to 6 rows/side; use `compare`).
- **`chart`**: `{"template": "chart", "title", "unit", "max"?, "decimals", "bars": [{"label", "value", "style"?}], "beats"}` (2–8 bars; use `count`).
- **`list`**: `{"template": "list", "title", "items": ["text" | {"text", "sub"}], "numbered": true, "beats"}` (1–7 items; max once per video).
- **`takeaway`**: `{"template": "takeaway", "headline", "points": [...], "beats"}` (up to 5 points; end with `summarize`).
- **`diagram`**: 12 × 6 grid layout (`box`, `node`, `icon`, `text`, `stat`, `connectors`). Prefer `scene` for richer motion.
