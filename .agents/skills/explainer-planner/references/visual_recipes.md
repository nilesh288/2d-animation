# Visual Recipes (ByteByteGo Flat Editorial Style — `theme: "studio"`)

Always use `theme: "studio"` (`#FAF9F6` warm-white editorial paper, pastel semantic blocks, crisp `1.5px` strokes, `2px` flat shadows). Pair **Object-Image-First** Google Flow PNGs (`"type": "image"`) and progressive reveals with calm motion (`connect`, `flow` packet pills, `step`, `sub_beats`, `rotor`, `wave`) — **never** marching-dot `stream` animations, and **never** use generic icon `card`s when real objects/components (e.g., diodes, capacitors, resistors, oscillators, mixers, filters, antennas, chips, vehicles) can be illustrated as PNGs!

## 1. AI / LLMs & Neural Networks (`theme: "studio"`)
- **Tokenization & Attention:** `grid` (1×5 token strip, `cells: ["How", "AI", "sees", "text", "?"]`, `active: [1, 2]`) -> clean `connect` to `stack` (`layers: ["Embedding", "Self-Attention", "Feed-Forward", "Logits"]`, `active: 1`) -> `gauge` (next-token probability) or `plot` (scaling curve).
- **Motion:** staggered `reveal` grid -> `flow` with labeled `"Tokens"` packet pill into `stack` -> `step` stack layers -> `count` gauge.

## 2. CPUs, GPUs & Silicon Architecture (`theme: "studio"`)
- **Die Cutaway:** `group` (`label: "GPU DIE"`, `size: [7.5, 5.2]`) containing a `grid` (`rows: 3, cols: 4`, active compute cores) + `stack` (`layers: ["L1 Cache", "L2 Cache", "HBM3 VRAM"]`) + `callout` pointing to cores + `gauge` (bandwidth TB/s).
- **Motion:** `reveal` die group -> `reveal` core grid -> `flow` with `"64B Line"` packet along memory bus -> `highlight` (`emphasis: "underline"`) / `focus` (`emphasis: "bracket"`) on active block.

## 3. Networking, Cloud & Cybersecurity (`theme: "studio"`)
- **Protocol / Handshake:** `card` (`user` / `phone`) + `group` (`label: "TLS TUNNEL"`) + rock-steady `1.0x` `code` frame (`lines: ["ClientHello ->", "<- ServerHello + Cert", "Key Exchange (ECDH)", "AES-256-GCM Active"]`, `highlight_lines: [3]`) + `card` (`server` / `shield`).
- **Motion:** `connect` client-to-server -> `flow` with `packet: "ClientHello"` -> progressive `step` line highlight in `code` -> `flow` with `packet: "TLS Data"` (`style: "good"`). Use `pipeline` template for multi-hop cloud routing.

## 4. Batteries, EVs & Electronics (`theme: "studio"`)
- **Cell Cutaway:** `group` (`label: "LITHIUM-ION CELL"`) containing a `stack` (`layers: ["Anode (-)", "Electrolyte Separator", "Cathode (+)"]`) + `connect` arrows to `motor` / `bolt` card + `wave` (AC inverter output, `speed: 1.4`) + `gauge` (State of Charge %).
- **Motion:** `reveal` cutaway -> `flow` with `packet: "Li+ Ions"` -> `count` gauge -> `callout` on separator.

## 5. Aerospace, Mechanical & Physics (`theme: "studio"`)
- **Engine / Turbine / Forces:** `group` (`label: "TURBOFAN CORE"`) + two `rotor` elements (`kind: "turbine"`, `spin: 120` and `spin: -180`) + `vector` arrows (`angle: 0, label: "THRUST"`, `angle: 180, label: "INTAKE"`) + `plot` (thrust vs. RPM curve) + `callout` telemetry.
- **Custom Cutaways:** Drop any clean PNG cutaway via `{"type": "image", "asset": "<id>", "at": [4.2, 4.9], "size": [6.5, 4.6]}` on the Left Zone paired with an evolving flat architecture diagram on the Right Zone (`camera` zoom locked at `1.0x` default, max `1.05x`).

## 6. Systems, Linux & Telemetry (`theme: "studio"`)
- **Dual-View Architecture:** Rock-steady `1.0x` `code` block on Left Zone with `visible_lines` + `highlight_lines` via `step` beats, paired with flat pastel cards/stacks/connectors on Right Zone using `cut` transitions between same-chapter steps.
