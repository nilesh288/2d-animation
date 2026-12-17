# Turn a tech topic into story.json

Paste the text below into an AI assistant, save the reply as `projects/<name>/story.json`,
then run `check` and `storyboard`.

---

Write a story.json for a cinematic 2D explainer about **<TOPIC>** (<N> minutes, audience: <WHO>).
No people or characters. Reply with JSON only.

{"meta": {"title", "theme": "porcelain|studio|midnight|pulse2pixel", "style": "iso3d|clay|glass|flat", "fps": 30, "wpm": 150, "beat_gap": 0.22, "captions": false, "progress_bar": false, "music": "ambient", "music_gain": 0.05, "sfx": true, "outro_video": "<optional path to outro mp4>"},
 "assets": {"<id>": {"kind": "object|plate", "prompt": "subject only", "key": "green|magenta|white",
                     "aspect": "1:1|16:9", "art": "laptop|server|database|globe|chip"}},
 "chapters": [{"id": "c1", "kicker": "short name", "transition": "auto|dissolve|wipe", "hold": 0.40,
   "plate": "<plate asset id, optional>", "nodes": [...], "beats": [...]}]}

Canvas: world units; 1920x1080 is one screen at zoom 1, but a chapter may spread far wider
(x from 0 to 3200, y from 0 to 1400). The camera frames whatever you focus on.

Nodes (all have id, type):
- prop: kind (see PROPS.md), at [x,y], size (height, 260 to 480), label, sublabel, state {...}
- image: asset, at [x,y], size (height, about 300-440), label, sublabel
- link: from, to (node ids), bend (world pixels, e.g. -65 or -160), label
- card: at, title, lines[], width
- code: at, text (\n for lines), speed
- terminal: at, rows, width, title (filled only by `run`)
- stat: at, value (number or string), prefix, suffix, caption
- headline: text, y (100-130), align "center|left" (fixed to the screen)
Optional "enter": rise|materialize|drop|glide|reveal|bloom (leave out for automatic).

Beats: {"say": "...", "camera": {"focus": ["id", ...] or "all", "max_zoom": 1.45}, "do": [actions]}
Actions (add "pos": 0.0-1.0 or "delay" seconds if needed): {"show": id} {"hide": id}
{"send": linkId, "label": "short", "time": 1.4}
{"spotlight": [ids]} (lasts for this beat) {"highlight": id, "style": "glow|brackets|pop"}

Mandatory Authoring Rules (v3):
1. Two separate arrows for request & response: Never use `"reverse": true` on a forward link.
   Define two separate links: `req_link` (`from: A, to: B, bend: -65`) and `res_link` (`from: B, to: A, bend: -65`).
   `bend` is in world pixels (`-55` to `-80` for parallel arcs; `-150` to `-180` for an outer alternate route).
2. Always use drawn props over text-only cards and generic servers: Whenever narration introduces a tangible or
   canonical concept that has a built-in prop in PROPS.md (`parent`, `child`, `zombie`, `pipe`, `fork_tree`, `cloud`,
   `chip`, `router`, `server`, `rack`, `book`, `padlock`, `certificate`, `handshake`, `balancer`, `cable`, `building`,
   `globe`, `envelope`, etc.), always use `type: "prop"` with the dedicated kind (`parent`/`child` for processes or
   workers, `zombie` for defunct processes, `pipe` for IPC pipes, `fork_tree` for exponential branching — never
   `server`, `rack`, or `desktop`) instead of a plain text `card`.
3. Synchronized beat-boundary `hide` timing: Keep related objects visible together for the full duration of the beat.
   Clear superseded objects together at the start of the next beat (`{"hide": "..."}` with no `pos`) instead of dropping
   individual items mid-sentence.
4. Count-matched recap & summary frames: When narration states a numbered summary (e.g. "Seven steps", "Four layers"),
   keep EVERY counted stage visible together in one wide, unclipped frame — never hide the first item early or crop the last.
5. Spotlight & callout visibility: When using `spotlight` (with `focus_style: "dim"`), always include any active `card`,
   `code`, or `stat` node explaining the current sentence in the `spotlight` array so readable text is never dimmed.
6. Layout & arrow clearance rules:
   - Keep `headline` at `y: 100-130` and ensure no node's top edge overlaps it.
   - Keep at least 120px edge-to-edge horizontal/vertical spacing between connected nodes (`>= 80px` minimum around
     vertical labeled links and extra clearance around wide props like `handshake` and antennas on `router`) so arrows,
     return `send` pills, and subtitles never collide.
   - Size `terminal` (`width`, `rows`) generously for commands/output (long lines auto-wrap inside the window) and verify
     zero node-to-node overlaps.
   - Connect request/response arrows end-to-end between the true narrator-stated endpoints (e.g. `server -> browser`, not
     stopping at an intermediate hop when narration says the server responds to the browser).
   - Include every visible node (including top terminal/code boxes and outer left/right nodes) in `camera.focus`
     whenever zooming so nothing is clipped by frame edges.

Pulse2Pixel reference mode (when `meta.theme` is `pulse2pixel`):
- Use a deep navy atmosphere with a restrained cyan/teal/green/coral accent system; reserve bright colour for meaningful state, syntax, or data emphasis.
- Use bold white editorial headlines, short uppercase kickers, readable muted secondary labels, and monospace terminal/code text.
- Prefer terminal windows with a compact title bar, three small window controls, dark ink surface, cyan command prompt, cool grey output, green success, and coral errors.
- Prefer flat, outlined, rounded vector props with simple silhouettes and clear internal details. Avoid glossy 3D bevels, photorealistic objects, excessive gradients, and generic floating cards.
- Mix full-frame typography, terminal demonstrations, connected diagrams, and one large illustrative object. Do not repeat the same composition in adjacent beats.

General Rules:
- 3-5+ chapters; one journey or system per chapter, laid out spatially (about 600-750 apart).
- Beats are one sentence, under 20 words. Move the camera or change something meaningful each beat.
- Animate only what the sentence is about. Headlines sparingly (opening, key turn, closing). No bullet-list chapters.
- At most 6 objects visible (except wide count-matched recap chains). Keep labels under 4 words.
- Asset prompts describe one physical, recognisable object in detail (no text inside images).
- Plates are calm environments without foreground objects. Check technical facts; do not invent numbers.
