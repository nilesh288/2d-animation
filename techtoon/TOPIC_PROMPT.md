# TechToon storyboard authoring prompt

Create a technically accurate 2D explainer about <TOPIC>, <DURATION> minutes, for <AUDIENCE>. Output valid JSON only. Follow the schema demonstrated by `python -m techtoon new`.

## Visual direction
TechToon is a native-first 2D drawing and animation engine. Do not generate PNGs for ordinary technical objects. Construct scenes from editable geometry and procedural technical symbols. The engine itself should create the objects that the narration explains.

Use a clean editorial technical style: strong hierarchy, precise geometry, restrained palette, meaningful camera moves and causal transitions. Avoid slide decks, floating-card collections, generic stock art, people/characters, decorative motion and unrelated imagery.

Google Flow is a last resort for an exceptional subject that cannot reasonably be drawn with native vector shapes (for example, bespoke organic hero artwork). Only that asset may be marked `"source":"flow"`. Never use Flow for CPUs, GPUs, chips, routers, computers, servers, phones, databases, satellites, engines, arrows, charts, icons, screens or network diagrams.

## Native diagram elements
A diagram node has `id`, `type:"diagram"`, `at:[center_x,center_y]`, `width`, `height` and `elements`. Element coordinates are local to the diagram's top-left.

Geometry:
- `rect`, `rounded_rect`, `ellipse`, `circle`: x/y/w/h or x/y/r, fill, stroke, stroke_width, start, duration.
- `line`, `arrow`, `polyline`: points as local [x,y] pairs, stroke, stroke_width, start, duration.
- `text`: text, x/y, color, font_size, anchor, start, word_delay.
- `symbol`: name, x/y/w/h, stroke, fill, stroke_width, start, duration, `sync_word`, `sync_offset`.

Native symbol names: cpu, gpu, chip, microchip, memory, server, server_rack, router, monitor, display, laptop, phone, smartphone, satellite, satellite_dish, database, db, cloud, internet_cloud, globe, earth, battery, speaker, audio_speaker, headphones, microphone, mic, camera, webcam, gear, cog, motor, engine, car, vehicle, antenna, dish, wifi, fan, cooling_fan, packet, data_packet, waveform, signal, circuit.

Theme colors: text, muted, accent, accent2, panel; named colours include white, cyan, blue, amber, green, red and purple. Hex RGB is also accepted.

## Narration-led animation
1. Write and fact-check the voiceover first. Split it into causal chapters and one-sentence beats (normally 8–18 spoken words).
2. Every beat must create a visible consequence in the exact order the mechanism is explained.
3. Reuse the same object across beats; progressively reveal its parts, labels, connections and changing state.
4. Use `show`, `hide`, `send`, `highlight`, `spotlight` and camera actions to coordinate the scene.
5. Use element `start` and `duration` to animate diagram construction.
6. Use `"sync":true` on text elements whose words should follow the narration. Use `"sync_word":"packet"` on a symbol or shape to begin its entrance when that spoken word is heard; `sync_offset` adjusts the cue by seconds. TechToon uses per-beat word timestamp JSON created by `python -m techtoon align projects/<topic>`. Install `faster-whisper` for speech-derived word timestamps; without it, deterministic estimated timings are used.
7. Keep labels concise; narration carries the explanation. Avoid paragraphs in the visual layer.
8. Verify protocol steps, physical mechanisms and numerical claims. Do not invent values.

## Story structure
Use 4–7 chapters for a 6–10 minute video. Each chapter explains one causal stage. Every beat must contain `say`, and may include camera focus and actions. Each chapter should develop a connected visual system rather than a sequence of unrelated slides.

Return JSON only. Ensure ids are unique, dimensions and durations are positive, camera focus ids exist and each native symbol name is supported.
