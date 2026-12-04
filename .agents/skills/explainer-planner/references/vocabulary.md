# Beat Vocabulary Reference

A beat is `{"text": "...", "intent": "...", ...}`. `text` is the exact narration sentence (aim for 8–25 words per beat so visual changes stay under `5s`).
Common optional fields: `anchor_word` (word in `text` where the animation lands), `anchor_nth` (2 = second occurrence), `style`, `stagger` (seconds between multi-target reveals, e.g. `0.35`), `emphasis` (`underline`, `bracket`, `tint`, `lift`, `dim_others`, `ripple`), and `sub_beats` (list of timed sub-actions `{"anchor_word": "...", "intent": "...", "target": "..."}` or `"at": 0.5` inside 14–20 word beats).

| intent | targets | what the viewer sees | extra fields |
|---|---|---|---|
| `reveal` | `"target": "id"` or `"targets": ["a", "b"]` | element(s) enter with role-aware non-repeating calm motion (`slide_up_settle`, `mask_wipe`, `scale_anchor`, `draw_on`) | `style`, `stagger`, `role` (`hero`, `support`, `data`, `label`, `connector`, `background`) |
| `swap` | `"hide": ["old"]`, `"target"` / `"targets": ["new"]` | cleanly hides old element(s) and reveals new ones in one beat | `style`, `stagger` |
| `hide` | element id(s) | fades out element(s) cleanly to make room on stage | |
| `highlight` | element id(s) | sweeps crisp accent `underline` + `tint` under active label (code terminals highlight `highlight_lines` without zooming) | `emphasis`: `underline` (default), `tint`, `bracket`, `lift`, `dim_others`, `ripple` |
| `focus` | element id(s) | draws crisp corner `bracket` outline + `dim_others` (~48% inactive opacity) spotlight | `emphasis`: `bracket` (default), `dim_others`, `tint`, `underline`, `lift` |
| `connect` | connector id, or `"from": "a", "to": "b"` | arrow draws itself cleanly from A to B (waits for both endpoints) | |
| `flow` | connector id | optional clean labelled packet pill slides beside connector (no arrow dots) | `packet`: short label (e.g. `"TLS 1.3"`) |
| `pulse` | element id(s) | gentle `lift` (`+3%` subtle scale + soft shadow) or `ripple` ring wave on icons (`rings: true`) | `emphasis`: `lift` (default) or `ripple`; `rings: true` (for icon/broadcast) |
| `camera` | none | subtle calm zoom (`1.0x` default, capped `<= 1.05x`, **never** on terminal scenes); auto-resets to `1.0` | `zoom` (max `1.05`), `focus` (element id or `[x, y]`), `duration` (`1.4`), `hold: true` |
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
{"text": "We zoom slightly on the shader core while keeping all peripheral blocks anchored on the canvas.", "intent": "camera", "focus": "shader", "zoom": 1.04, "duration": 1.2}
{"text": "Frame rate climbs steadily to sixty FPS.", "intent": "count", "target": "fps_gauge", "anchor_word": "sixty"}
```
