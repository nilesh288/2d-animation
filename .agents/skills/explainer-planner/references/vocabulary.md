# Beat Vocabulary Reference

A beat is `{"text": "...", "intent": "...", ...}`. `text` is the exact narration sentence (aim for 8–25 words per beat so visual changes stay under `5s`).
Common optional fields: `anchor_word` (word in `text` where the animation lands), `anchor_nth` (2 = second occurrence), `style`, `stagger` (seconds between multi-target reveals, e.g. `0.35`).

| intent | targets | what the viewer sees | extra fields |
|---|---|---|---|
| `reveal` | `"target": "id"` or `"targets": ["a", "b"]` | element(s) enter with smooth motion (staggered if list) | `style`: `pop`, `slide_left`, `slide_right`, `slide_up`, `zoom_in`, `up`, `down`, `left`, `right`, `fade`, `draw`, `drop`, `scan`; `stagger` |
| `swap` | `"hide": ["old"]`, `"target"` / `"targets": ["new"]` | cleanly hides old element(s) and reveals new ones in one beat | `style`, `stagger` |
| `hide` | element id(s) | fades out element(s) cleanly to make room on stage | |
| `highlight` | element id(s) | target gently zooms in (+6%) with soft glow and smoothly resets to 1.0x; other objects stay crisp (no dimming/blur) | |
| `focus` | element id(s) | stronger gentle zoom-in (+8%) with soft glow and smooth reset to 1.0x; other objects stay crisp (no dimming/blur) | |
| `connect` | connector id, or `"from": "a", "to": "b"` | arrow draws itself cleanly from A to B (waits for both endpoints) | |
| `flow` | connector id | optional clean labelled packet pill slides beside connector (no arrow dots) | `packet`: short label (e.g. `"TLS 1.3"`) |
| `pulse` | element id(s) | clean scale-pop + soft glow on target(s) | `rings: true` (opt-in ONLY for RF/sonar broadcasts; supports `to`, `reach`, `gap`, `speed`, `for`) |
| `camera` | none | smooth pan & zoom onto target or `[x, y]`; auto-resets to `1.0` at beat end | `zoom` (e.g. `1.5`), `focus` (element id or `[x, y]`), `duration` (`1.4`), `hold: true` (keep zoom) |
| `count` | `stat`, `gauge`, or `bar` id(s) / `"all"` | number/dial/bar animates smoothly from 0 to target value | |
| `grow` | `circle`, `orbit`, `wave`, `vector`, `beam` id(s) | draws outward progressively | `duration` (default `1.1`) |
| `move` | element id(s) | glides smoothly to a new position | `to`: `[x, y]` units or element id, `duration` |
| `rotate` | element id(s) | rotates target smoothly by angle | `angle` (deg), `duration` |
| `xray` | `prop` id(s) | fades outer `"layer": "shell"` housing to dashed ghost lines revealing internals | |
| `orbit` | orbit-rider element id(s) | satellites/bodies circle their declared orbit | `speed` (deg/s, default `18`), `for` (sec) |
| `step` | item index `"0"` or omitted = next item | reveals next item in `list`, `takeaway`, `pipeline`, or `timeline` | |
| `compare` | row index `"0"` | reveals row on both sides of `compare` template | |
| `summarize` | none | dims stage and slides up a one-line takeaway banner | `takeaway` (required): short banner text |

## Targets by Template
- **`scene`**: element ids and connector ids you declared (`intersection` resolves to all its dots).
- **`pipeline`**: stage ids, `"connectors"`, `"0"`..`"N"`, or `"all"`.
- **`timeline`**: event ids, `"0"`..`"N"`, or `"all"`.
- **`diagram`**: element ids and connector ids.
- **`list` / `takeaway`**: `"0"`, `"1"`, ... or `"all"`.
- **`compare`**: row `"0"`.. (both sides), `"left.1"` / `"right.1"`, `"left"` / `"right"`.
- **`chart`**: bar index `"0"`.. or `"all"`.
- **`title`**: `"title"`, `"subtitle"`, `"icon"`.

## Examples
```json
{"text": "Compressed air flows straight into the combustion chamber.", "intent": "connect", "target": "c_airflow", "anchor_word": "flows"}
{"text": "Next, we swap the wireframe mesh for the shaded pixel grid.", "intent": "swap", "hide": ["mesh"], "targets": ["pixels", "shader"], "stagger": 0.35}
{"text": "Zooming into the shader core shows sixty frames per second.", "intent": "camera", "focus": "shader", "zoom": 1.45, "duration": 1.3}
{"text": "Frame rate climbs steadily to sixty FPS.", "intent": "count", "target": "fps_gauge", "anchor_word": "sixty"}
```
