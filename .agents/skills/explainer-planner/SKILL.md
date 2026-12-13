---
name: explainer-planner
description: Plans a narrated 2D technical explainer and writes TechToon story.json. Use native editable diagrams by default; Google Flow is only an explicitly declared fallback for artwork that native primitives cannot reasonably create.
---

# TechToon Explainer Planner

Create a complete `projects/<name>/story.json` for the TechToon engine. Read `techtoon/TOPIC_PROMPT.md` first and follow it as the canonical schema and visual policy.

## Mandatory visual policy
- Native 2D is the default. Do not generate PNGs for ordinary technical objects.
- Build hardware, software architecture, devices, components, paths, signals, waveforms, charts, maps and processes from TechToon native diagram primitives.
- Supported diagram primitives: rect, rounded_rect, ellipse, circle, line, arrow, polyline and text.
- Use Google Flow only for an exceptional subject that is genuinely hard to draw natively (for example, bespoke organic hero artwork). Declare only that asset with `"source":"flow"`.
- Never make the DeepX Chrome bridge a prerequisite for a native-only project.
- Do not copy or reuse sample-topic storyboards as a starting point. Start from the neutral `python -m techtoon new` template.

## Narration-first planning
1. Finalize a technically verified voiceover script before designing visuals.
2. Divide narration into causal chapters and beats. One beat should normally be one spoken sentence of 8–18 words.
3. Each beat must have a meaningful visual consequence: construct a component, reveal a label, draw a connection, move a signal, change a state, focus the camera or transition.
4. Match the order of visual construction to the order in which narration explains the mechanism.
5. Keep on-screen text concise. Narration carries the detailed explanation.
6. Reuse objects across beats; do not replace every beat with a new unrelated illustration.
7. Use `diagram.elements[].start` and `duration` to sequence components. Use `text.word_delay` for progressive word reveal. These timings are relative to when the diagram node is shown, not forced-aligned speech timestamps.
8. Use beat-level voice files where available so chapter timing follows actual audio duration.

## Native diagram format
A diagram node has `id`, `type:"diagram"`, `at:[center_x,center_y]`, `width`, `height` and `elements`. Element coordinates are local to the diagram's top-left. Theme colors include text, muted, accent and accent2; named colors and #RRGGBB are also supported.

## Validation and delivery
Run:
~~~bash
python -m techtoon check projects/<name>
python -m techtoon storyboard projects/<name>
python -m techtoon render projects/<name> --draft --jobs 1
~~~
Inspect the storyboard, fix visual problems, then render the final 1920x1080 30fps MP4 with one worker on Raspberry Pi 5 initially. Watch the complete final video and verify audio, timing, legibility, continuity and encoding before calling it YouTube-ready.

Do not claim YouTube readiness based only on a successful render command.

## Native technical object catalogue and synchronized labels
Prefer `symbol` elements inside `diagram` nodes for supported objects such as CPU, GPU, chip, server, router, monitor, laptop, smartphone, satellite, database, cloud, globe, battery, speaker, microphone, camera, gear, motor, engine, car, antenna, Wi-Fi, fan, packet and waveform. Use geometry for custom objects or parts that need precise mechanism detail.

For labels that should appear exactly as the spoken words are heard, set `"sync": true` on the text element and run `python -m techtoon align projects/<name>`. Word timestamps use faster-whisper when installed; otherwise the tool writes estimated timings and reports that they are estimated. Do not claim estimates are forced-aligned.


For true narration-led object entrances, add `sync_word: "packet"` (or the exact spoken word) to any diagram element. Text elements use `sync: true` for progressive word reveal. Run `python -m techtoon align projects/<topic>` before rendering. faster-whisper provides speech-derived word timestamps; without it, estimated timings are used.
