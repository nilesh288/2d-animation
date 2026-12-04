# Visual Recipes (Multi-Domain Motion Graphics)

Pick the recipe matching your tech domain, combine primitives on the 16×9 `scene` canvas, and pair reveals with continuous motion (`stream`, `rotor`, `wave`, `pulse`, `camera`).

## 1. AI / LLMs & Neural Networks (`theme: "hud"`)
- **Tokenization & Attention:** `grid` (1×5 token strip, `cells: ["How", "AI", "sees", "text", "?"]`, `active: [1, 2]`) -> connector to `stack` (`layers: ["Embedding", "Self-Attention", "Feed-Forward", "Logits"]`, `active: 1`) -> connector to `gauge` (next-token probability) or `plot` (scaling curve).
- **Motion:** `reveal` grid -> `stream` tokens into stack -> `camera` zoom (`zoom: 1.45`, `focus: "stack"`) -> `count` gauge.

## 2. CPUs, GPUs & Silicon Architecture (`theme: "hud"` or `"studio"`)
- **Die Cutaway:** `group` (`label: "GPU DIE"`, `size: [7.5, 5.2]`) containing a `grid` (`rows: 3, cols: 4`, active compute cores) + `stack` (`layers: ["L1 Cache", "L2 Cache", "HBM3 VRAM"]`) + `callout` pointing to cores + `gauge` (bandwidth TB/s).
- **Motion:** `reveal` die group -> `reveal` core grid -> `stream` along memory bus connector -> `callout` pop-out -> `camera` zoom into memory stack.

## 3. Networking, Cloud & Cybersecurity (`theme: "hud"` or `"dark"`)
- **Protocol / Handshake:** `icon` (`user` / `phone`) + `group` (`label: "TLS TUNNEL"`) + `code` (`lines: ["ClientHello ->", "<- ServerHello + Cert", "Key Exchange (ECDH)", "AES-256-GCM Active"]`, `highlight_lines: [3]`) + `icon` (`server` / `shield`).
- **Motion:** `connect` client-to-server -> `flow` with `packet: "ClientHello"` -> `reveal` code frame -> `stream` encrypted packets (`style: "good"`). Use `pipeline` template for multi-hop cloud routing.

## 4. Batteries, EVs & Electronics (`theme: "studio"` or `"blueprint"`)
- **Cell Cutaway:** `group` (`label: "LITHIUM-ION CELL"`) containing a `stack` (`layers: ["Anode (-)", "Electrolyte Separator", "Cathode (+)"]`) + external circuit connectors to a `motor` / `bolt` icon + `wave` (AC inverter output, `speed: 1.4`) + `gauge` (State of Charge %).
- **Motion:** `reveal` cutaway -> `stream` electrons/ions (`count: 7, speed: 0.7`) -> `count` gauge -> `callout` on separator.

## 5. Aerospace, Mechanical & Physics (`theme: "studio"` or `"blueprint"`)
- **Engine / Turbine / Forces:** `group` (`label: "TURBOFAN CORE"`) + two `rotor` elements (`kind: "turbine"`, `spin: 120` and `spin: -180`) + `vector` arrows (`angle: 0, label: "THRUST"`, `angle: 180, label: "INTAKE"`) + `plot` (thrust vs. RPM curve) + `callout` telemetry.
- **Custom Cutaways:** Drop any clean PNG diagram via `{"type": "image", "src": "projects/<name>/assets/cutaway.png", "at": [6.5, 4.8], "size": [7.5, 5.0]}` and overlay animated `callout`, `vector`, `stream`, and `camera` zoom directly on top!

## 6. GPS, Space, Orbits & Radio (`theme: "hud"`)
- All v1.1 primitives (`earth`, `orbit`, `circle`, `intersection`, `pin`, `wave`, `sun`, `moon`, `pulse`) work identically. Combine with `callout` and `gauge` for modern aerospace telemetry.
