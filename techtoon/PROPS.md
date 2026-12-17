# Drawn props (engine-made 2D objects)

Most objects are drawn by the engine in flat 2.5D vector style, so they animate (screens change, locks close, lights blink). The opt-in `pulse2pixel` theme switches slab-like prop faces to a flatter outlined treatment
and need no Google Flow image. Use Flow images only for things that are too complex to draw.

Preview every prop: `python -m techtoon props --out props.png` (add `--theme midnight` or `--theme pulse2pixel` for dark themes).

## Node

```json
{"id": "pc", "type": "prop", "kind": "laptop", "at": [450, 600], "size": 380, "label": "Your laptop",
 "state": {"lid": 0.0, "screen": {"app": "browser", "url": "google.com", "type": 0.0, "page": "none"}}}
```

- `kind`: one of the kinds below. `size` is the height in world units (260 to 480 is typical).
- `state`: starting state (all fields optional). `idle: false` switches off the gentle hover.
- Everything else works like an image node: `show`, `hide`, links, labels, `highlight`, `spotlight`, camera focus.

## Actions

| Action | Example | Effect |
|---|---|---|
| set | `{"set": "pc", "state": {"lid": 1.0}, "time": 0.9, "pos": 0.1}` | Changes the state. Numbers glide over `time` seconds, everything else switches at once. Nested `screen` fields merge. |
| play | `{"play": "pc", "anim": "pop", "pos": 0.5}` | One-off effect: `pop` (scale bounce), `shake`, `bounce`. |

## Kinds and their state

| Kind | State fields |
|---|---|
| laptop | `lid` 0 to 1, `screen` |
| desktop, phone | `screen` |
| browser | `screen` (a stand-alone browser window) |
| server | `active` -1 to 2 (which unit glows) |
| rack | `n` 1 to 4 (cabinets side by side) |
| router | `wifi` 0 or 1 (animated arcs) |
| switch, firewall, magnifier, file, folder, book, cable, balancer, handshake | none |
| database | `active` -1 to 2 |
| cloud | `arrow` "up" or "down" |
| padlock | `open` 0 to 1, `tone` gold, green, red, blue |
| key | `angle` degrees (turns the key) |
| shield | `icon` check, cross, lock; `prog` 0 to 1 (draws the tick); `tone` |
| certificate | `seal` 0 to 1 |
| envelope | `open` 0 to 1, `n` (number badge), `tone` cream or blue |
| wifi, globe, chip | none (animate on their own) |
| gear | `spin` 0 or 1 |
| user | `tone` |
| parent | `tone` (blue, teal, gold, green, red), `badge` (default "P") |
| child | `tone` (teal, blue, gold, green, red), `badge` (default "C") |
| zombie | none (2D zombie illustration with pulsing `Z` defunct badge) |
| pipe | none (two parallel lines with end circles and animated flow) |
| fork_tree | `depth` (1, 2, or 3 — binary tree of child process nodes: 2 -> 4 -> 8) |
| house | `plate` (text on the number plate) |
| building | `variant` exchange, campus, datacenter |

Screen (`laptop`, `desktop`, `phone`, `browser`):

| Field | Values |
|---|---|
| app | off, blank, browser, terminal, code, files, chat, login |
| page (browser) | none, skeleton, search, site, error |
| url, type | address text, and how much of it is typed (0 to 1; animate it with `set`) |
| secure | 1 closed padlock in the address bar, 0 open padlock, omit for none |
| load | 0 to 1 loading bar |
| lines, type (terminal) | list of strings; lines starting with `$` are coloured as commands |
| dots (login) | number of password dots |

## Idle animation (automatic)

Blinking LEDs (server, rack, router, switch, database, building), Wi-Fi arcs, spinning globe, glowing cable fibres and chip,
blinking cursor, flame flicker, gentle hover on every prop.

## When to use Flow instead

Real-world scenes and complex objects: ocean or landscape plates, hands and people, ships, satellites, a photographic cable cutaway.
Give each Flow asset a short reason in the production notes. Typical video: 0 to 6 Flow assets.

## Notes

- Props are drawn at 2x and cached (a small LRU keeps memory low). Animated states cost a little extra render time.
- The check (`python -m techtoon check`) validates prop kinds, `set` and `play` targets.
