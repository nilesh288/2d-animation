---
name: explainer-planner
description: Plans a narrated 2D motion-graphics tech explainer video and writes its scenes.json for ANY technical subject (AI/LLMs, GPUs/chips, cloud/networking, cybersecurity, operating systems, batteries/EVs, aerospace/mechanics, telecom/signals, GPS/space, physics). Produces and validates projects/<name>/scenes.json. Run this BEFORE slide-video-builder.
---

# Explainer Planner — Hybrid Google Flow + PyCairo 2D Studio

You convert a tech topic or voiceover script into `projects/<name>/scenes.json`: a sequence of **animated scenes** made of **word-anchored beats**.
A beat = one sentence of narration + ONE semantic animation intent. The renderer (`slidevid`) handles all vector drawing, motion, and timing.

## MANDATORY DO / DO NOT RULES (READ FIRST)

### 0. Anti-Raw-Scaffold Hard Gate
- **DO NOT** EVER render an unedited `scaffold` output. `python3 -m slidevid scaffold` only creates a timed narration skeleton (`_scaffold_unedited: true`, `Section 1..N`, `obj_1`/`obj_2`). `validate`, `check --stage 2`, and `render` will **HARD-FAIL** until you:
  1. Replace every `Section N` title with a real chapter/scene title.
  2. Replace every `obj_1`/`obj_2` placeholder with real domain-specific visuals (`image` with `"asset"` or `prop` + `connector`/`beam` + `wave`/`card`/`pill`/`plot`/`code`/`stack`/`grid`/`gauge`/`callout`).
  3. Add real dynamic motion beats (`stream`, `flow`, `camera`, `swap`, `move`, `rotate`, `xray`, `count`, `pulse`).
  4. Remove `"_scaffold_unedited"` from `meta` only after every scene is genuinely designed.

### 1. Object-Image-First Rule & Google Flow PNG Assets (`fetch-assets` + `"asset"` / `"bg_asset"`)
- **DO (Object-Image-First Rule — Mandatory):**
  - Generate an illustrated Google Flow PNG (`"type": "image", "asset": "<id>"`) for **every** physical object, device, hardware module, electronic/mechanical component (e.g., microphone, transmitter, oscillator, mixer, filter, amplifier, diode, capacitor, resistor, inductor, antenna, car, plane, person/analogy), or environment in the narration. There is **no cap on image count** (12–30+ bespoke object PNGs for an 8–14 min explainer makes the video vastly richer than generic icon boxes).
  - Use `"template": "scene"` with `"layout": "flow_ltr" | "pipeline" | "before_after" | "recap_grid" | "full_diagram"` and real `"type": "image"` elements connected by `"connectors"` and `"flow"` packets instead of icon-card templates (`pipeline`, `flow_ltr`, `recap_grid`, `full_diagram`, `before_after`) whenever the stages/nodes represent physical objects or components.
  - **Reserve `"type": "card"` ONLY for purely abstract concepts** (or `compare` / `chart` / `takeaway` slides) when a dedicated object illustration or live PyCairo primitive (`wave`, `plot`, `gauge`, `stack`, `grid`, `code`) is not possible.
- **DO (Hybrid Google Flow Mode — Primary Workflow):**
  1. Generate `projects/<name>/assets_manifest.json` with `python3 -m slidevid assets projects/<name> --script <script.txt>` and expand it using `prompts/flow_image_master_prompt.md` so every distinct physical object, module, component, and analogy has its own clean PNG entry.
  2. Fetch all `.png` assets via the unmodified `Deepx_extension` bridge (`http://127.0.0.1:8792`, or `DEEPX_API_URL`):
     `python3 -m slidevid fetch-assets projects/<name> --status`
     `python3 -m slidevid fetch-assets projects/<name> --new-project --batch-size 6 --delay-sec 5.0`
     *(Note: `fetch-assets` automatically skips existing PNGs, so adding more assets later only generates the missing ones.)*
  3. Reference every PNG in `scenes.json` by its exact manifest ID: `"type": "image", "asset": "<id>"` (auto-reads `remove_bg` from manifest) or scene-level `"bg_asset": "<id>"` with `"bg_alpha": 0.28, "bg_pan": true`.
  4. **NEVER** copy PNGs from `projects/demo_*` folders.
- **DO (Vector Prop Fallback):** Only when Google Flow image generation is unavailable or for simple geometric vector props (`cpu`, `ram_stick`, `ssd`, `car`, `speaker`, `satellite_dish`, etc.) or custom `projects/<name>/props/<name>.json`, use `"type": "prop"`. Keep custom prop `lw` in **`0.015–0.05`** (normalized `[-1..1]` space) and verify with `preview-prop` BEFORE editing `scenes.json`.
- **DO:** Whenever `"type": "card"` is used for an abstract concept, ALWAYS attach a valid `"prop"` (checked against `slidevid props`) or valid `"icon"` (checked against `slidevid icons`). Invalid prop/icon names hard-fail validation.
- **DO NOT:** Never show a bare text-only `card`, plain `box`, or generic icon `card` for a physical object or hardware component.

### 2. Labels, Canvas & No Burned-In Subtitles
- **DO:** Keep element `label`s to **1–4 words** and `sub`titles to **2–5 words**. Let the voiceover carry the full explanation.
- **DO:** Use `"type": "pill"` for analogies (`CARRIER = delivery truck`) and `"mono": true` pills for commands/values (`read()`, `455 kHz`).
- **DO:** Always keep `"theme": "studio"`, `"captions": false`, `"topic_badge": false`, `"progress_bar": false`, `"sfx": true`.
- **DO NOT:** Never enable `"captions": true` (burned-in narration subtitles are permanently disabled and fail Stage 1/validate) or `"topic_badge": true`; never place elements in the title bar (`y < 2.1`); keep all elements inside **`x: 0.8..15.2`, `y: 2.1..7.8`** (for `wave`, `at` is the left edge, so keep `x + length <= 15.3`).

### 3. Animation, Pacing & Anti-Freeze Rule
- **DO:** Keep ALL stages and scenes from the narration (never drop script sections).
- **DO:** Use `"enter": "pop" | "slide_left" | "slide_right" | "slide_up" | "zoom_in"`, `"float": true`, `"breathe": true`, `"sway": true` on hero `image`s; `"stagger": 0.35–0.45` on multi-card/pill reveals; `"intent": "swap"` to cleanly replace old visuals mid-scene; `"route": "curve"` + `"dashed": true` for organic flows; `"type": "beam"` for directional signal/airflow arcs; and `"transition": "wipe"` between major chapters.
- **DO NOT:** Never add `"rings": true` to `pulse` unless illustrating RF/sonar broadcasts; never leave a scene static for `> 5s` (enforced as a blocking gate in Stage 2); never leave a scene opening blank or showing only an empty `group` box/pill for `> 2.5s` (always set `"show": "start"` on a hero foreground object or reveal it in Beat 0, and never `highlight`/`pulse` an empty `group` before its inner objects appear).

### 4. Mandatory 4-Stage Self-Review Gate Checklist
Never jump to the next stage until the current stage prints **`PASS`**:
- **Stage 1 (`python3 -m slidevid check projects/<name> --stage 1`):** Verifies `captions: false`, `topic_badge: false`, valid custom JSON props, and 100% of `assets_manifest.json` PNGs present on disk.
- **Stage 2 (`python3 -m slidevid check projects/<name> --stage 2`):** Verifies 0 raw scaffold placeholders, valid `card` props/icons, real connectors/beams + rich primitives + dynamic motion beats, 0 overlaps (unless `"allow_overlap": true`), 0 title-bar/16:9 overflows, and 0 static freezes `> 5s`.
- **Stage 3 (`python3 -m slidevid storyboard projects/<name>` -> INSPECT PNG VISUALLY -> `python3 -m slidevid check projects/<name> --stage 3`):** Stage 3 checks freshness only—you MUST open and visually inspect `projects/<name>/out/<name>_storyboard.png` for layout balance, legibility, and visual variety before rendering.
- **Stage 4 (`python3 -m slidevid check projects/<name> --stage 4`):** Verifies rendered MP4 exists, 0 black frames, and `-14 LUFS` loudness (`.srt` export is optional).

## 5-Step Mandatory Planning Workflow

1. **Scaffold from the full script:** `python3 -m slidevid scaffold <name> --script <path/to/script.txt>`
2. **Author `assets_manifest.json` & fetch PNGs (or author custom `props/*.json`):**
   `python3 -m slidevid assets projects/<name> --script <path/to/script.txt>`
   `python3 -m slidevid fetch-assets projects/<name> --new-project --batch-size 6 --delay-sec 5.0`
   `python3 -m slidevid check projects/<name> --stage 1`
3. **Design EVERY scene in `scenes.json`:** Replace all placeholders, reference PNGs via `"asset"` / `"bg_asset"`, keep pacing under `5s` between visual changes, remove `"_scaffold_unedited"`.
4. **Pass Stage 2 Gate:** `python3 -m slidevid check projects/<name> --stage 2` until `[STAGE 2: PASS]`.
5. **Storyboard & visual inspection:** `python3 -m slidevid storyboard projects/<name>`, visually inspect the PNG, then pass `python3 -m slidevid check projects/<name> --stage 3`.

## The Anti-PPT Rule

- **At least 70% of scenes MUST use `scene`, `pipeline`, or `timeline`** with living motion (`stream`, `flow`, `pulse`, `camera`, `rotor`, `grid`, `stack`, `plot`, `gauge`, `wave`, `beam`, `orbit`, `move`, `callout`).
- **Never use `list` more than once per video** (and only for a short 3–5 item recap).
- **Use `"chapter"` + `"chapter_num"`** on scenes for clean chapter headers (keep `"progress_bar": false` so YouTube's native scrub bar isn't duplicated).

## Domain-to-Visual Routing Matrix

| Tech Domain | Theme | Primary `scene` Primitives & Templates | Signature Motion |
| :--- | :--- | :--- | :--- |
| **AI / LLMs / ML** | `studio` | `image` (`asset`), `grid`, `stack`, `plot`, `gauge`, `pipeline` | `stream` tokens + `camera` zoom |
| **CPUs / GPUs / Silicon** | `studio` | `image` (`asset`), `group`, `grid`, `stack`, `code`, `gauge`, `callout` | `stream` bus + `count` gauge + `camera` |
| **Networking / Cloud / Security** | `studio` | `pipeline`, `code`, `group`, `card` (`icon`: `shield`, `key`, `router`, `server`) | `stream` packets + `beam` + `code` reveal |
| **EVs / Batteries / Electronics** | `studio` | `image` (`asset`), `group`, `stack`, `wave`, `gauge`, `callout` | `stream` ions + `wave` scroll + `count` |
| **Aerospace / Mechanical / Physics** | `studio` | `image` (`asset`, `remove_bg`), `beam`, `rotor`, `vector`, `plot`, `callout` | `beam` airflow + `rotor` spin + `vector` |
| **GPS / Space / Telecom / RF** | `studio` | `earth`, `orbit`, `wave` (`am`/`fm`/`sine`), `beam`, `plot`, `pin`, `image`/`prop` | `orbit` + `beam` RF link + `wave` scroll |

Read `references/schema.md`, `references/vocabulary.md`, and `references/visual_recipes.md` before writing your first scene.
