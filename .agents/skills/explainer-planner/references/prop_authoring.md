# Dynamic 2D Prop Authoring Guide

**Never settle for a text box when a script talks about a real physical object, machine, environment, or character.**
When the built-in props (`python3 -m slidevid props --project projects/<name>`) do not include an object mentioned in the script (for example: a lithium-ion battery cell, EV charger, suspension bridge, wind turbine, MRI scanner, jet nozzle, submarine, solar inverter, or human heart), **create it automatically** as a declarative JSON file in:
- `projects/<name>/props/<prop_name>.json` (used immediately in `scenes.json` as `{"type": "prop", "prop": "<prop_name>", ...}`)
- Or save reusable props to `slidevid/custom_props/<prop_name>.json` so every future project can use them too.

## Coordinate System & Colors
- **Normalized space:** `x` and `y` run from `-1.0` to `+1.0`, with `(0, 0)` at the center of the prop. Keep all drawing inside `[-0.95, 0.95]`.
- **Colors:** Use any hex color (`"#1E293B"`, `"#F59E0B"`, `"#22C55E"`) OR theme tokens (`"$accent"`, `"$accent2"`, `"$good"`, `"$warn"`, `"$fg"`, `"$bg"`, `"$panel"`, `"$muted"`).

## Shape Primitives (`"shapes": [...]`, drawn back-to-front)
- `{"type": "rrect", "x": -0.8, "y": -0.5, "w": 1.6, "h": 1.0, "r": 0.10, "fill": "#1E293B", "stroke": "$accent", "lw": 0.03}`
- `{"type": "rect", "x": -0.5, "y": -0.3, "w": 1.0, "h": 0.6, "fill": "#334155"}`
- `{"type": "circle", "cx": 0, "cy": 0, "r": 0.4, "fill": "$accent", "stroke": "#FFFFFF", "lw": 0.03}`
- `{"type": "ellipse", "cx": 0, "cy": 0, "rx": 0.6, "ry": 0.3, "fill": "$accent2"}`
- `{"type": "polygon", "pts": [[-0.6, 0.4], [0, -0.6], [0.6, 0.4]], "fill": "$warn"}`
- `{"type": "line", "pts": [[-0.7, 0], [0.7, 0]], "stroke": "$fg", "lw": 0.04, "dashed": true}`
- `{"type": "arc", "cx": 0, "cy": 0, "r": 0.5, "a0": -90, "a1": 90, "stroke": "$good", "lw": 0.05}`
- `{"type": "text", "x": 0, "y": -0.65, "text": "Li-ION", "size": 0.14, "color": "#FFFFFF"}`
- `{"type": "wave_arcs", "cx": 0, "cy": -0.7, "r0": 0.14, "r1": 0.50, "a0": -40, "a1": 40, "count": 3, "speed": 1.5, "stroke": "$accent"}`

## Live Micro-Animations (Add `"anim"` to any shape!)
- **Spinning parts (rotors, fans, wheels, gears):** `"anim": {"type": "spin", "speed": 120, "cx": 0, "cy": 0}`
- **Blinking LEDs / beacons / power indicators:** `"anim": {"type": "blink", "speed": 5, "min": 0.25}`
- **Oscillating needles / pistons / ions:** `"anim": {"type": "sweep", "dx": 0.18, "dy": 0, "speed": 2.0}`
- **Floating / hovering parts:** `"anim": {"type": "bob", "amp": 0.04, "speed": 3.0}`
- **Vibrating cones / glowing cores:** `"anim": {"type": "pulse_scale", "amp": 0.07, "speed": 6.0}`

## Visual Verification Workflow
1. Write `projects/<name>/props/<prop_name>.json` (8–22 layered shapes, clear silhouette + 1–2 animated details).
2. Preview it instantly: `python3 -m slidevid preview-prop projects/<name>/props/<prop_name>.json`
3. Inspect the generated PNG to verify clean proportions and zero overlapping text, then reference `"prop": "<prop_name>"` in `scenes.json`.

## Isometric 3D-in-2D Primitives & X-Ray Cutaways
Build solid, recognizable 3D-shaded machines in our light-grey `studio` theme (30° isometric projection, 3-tone directional shading):
- `{"type": "iso_box", "x": -0.45, "y": -0.35, "z": 0.0, "dx": 0.9, "dy": 0.7, "dz": 0.55, "fill": "#334155", "layer": "shell"}` (mark outer casing `"layer": "shell"` so `"intent": "xray"` fades it to dashed ghost lines!)
- `{"type": "iso_cyl", "x": 0.0, "y": 0.0, "z": 0.0, "r": 0.32, "h": 0.45, "fill": "$accent", "layer": "shell"}`
- `{"type": "iso_gear", "x": -0.14, "y": 0.0, "z": 0.26, "r": 0.22, "teeth": 10, "face": "xz", "speed": 75, "fill": "$accent"}` (place a second meshing gear with opposite sign `"speed": -75`!)
- Use `"style": "construct"` on `reveal` to self-draw outlines before fading in fills, and `"intent": "xray"` (`"amount": 1.0`) to open outer shells and reveal inner mechanisms!

## Silhouette Recognition Rule (Mandatory for Scene 1, Thumbnails & All Props)
- **Every object MUST visually match its name before anyone reads its label.** Never use a bare geometric box or plain `iso_box` cube to represent a named real-world object (like a computer, radio, car, engine, phone, or server).
- **Prefer unmistakable built-in props first** (`computer`, `motherboard`, `cpu`, `ram_stick`, `ssd`, `radio_set`, `broadcast_studio`, `radio_tower`, `car`, `smartphone_map`, `speaker`, `person_talking`, `person_listening`, `satellite_dish`).
- **When authoring a new custom prop JSON** (`projects/<name>/props/<name>.json`), include clear external visual landmarks (screen/bezel, wheels, wings, antenna, fan blades, terminals, dials, or ports) and verify with `preview-prop` that the object is immediately recognizable without its text label.
- **Scene 1's first prop is also the YouTube Thumbnail hero**—always pick the most iconic, recognizable object for the topic.
