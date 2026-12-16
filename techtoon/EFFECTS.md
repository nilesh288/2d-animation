# Focus, Highlight, Transitions, and Exit Effects

## Focus (what happens to objects that are not in the spotlight)

`meta.focus_style`:

| Value | Look |
|---|---|
| `dim` (default) | Other objects step back: they fade to about 40%, shrink 5% and sink 10 units. Zero blur (including during `materialize` and `glide` entrances). |
| `none` | Nothing happens to the other objects. |
| `blur` | Blur is applied only when `focus_style` is explicitly `"blur"`. |

- A `spotlight` starts at its action's own `pos` (or `delay`), easing in over `0.35 s`.
- **Callout visibility rule:** When using `spotlight` (with `focus_style: "dim"`), always include any active `card`, `code`, or `stat` node explaining the current sentence in the `spotlight` array so readable text is never dimmed.

## Highlight (drawing attention to one object)

`meta.highlight_style` sets the default; an action can override it: `{"highlight": "router", "style": "brackets", "pos": 0.4}`.

| Style | Look |
|---|---|
| `glow` (default) | A soft glow in the theme accent colour behind the object, with a small pop. |
| `brackets` | Four corner brackets close in around the object, hold, then fade. |
| `pop` | A scale bounce on the object, nothing else. |
| `ring` | The old amber circle that draws itself around the object. |

## Synchronized `hide` & Re-Shown Nodes

- `hide` actions without `pos` or `delay` execute together at the start of the beat in lockstep (`0.22 s` snappy exponential fade-out with subtle `0.92x` scale-down).
- Clear superseded objects **together at the start of the next beat** (`{"hide": "..."}` with no `pos`) instead of dropping individual items mid-sentence.
- Links and packets automatically lock to their endpoint visibility (`from` and `to`), so arrows never linger in empty space when an endpoint disappears.
- Nodes can be hidden mid-chapter and shown again later cleanly via the chronological visibility timeline.

## Chapter Transitions

- `transition`: `"auto"` (alternates `dissolve` and `wipe`), `"dissolve"`, or `"wipe"` over `0.45 s` (no zoom/whip edge smears or ghost overlays).

## Framing & Collision Checks

`python -m techtoon check` automatically warns about:
- Objects cut by the frame edge (`"is cut by the frame edge"`),
- Headlines overlapping visible nodes (`y - 60` to `y + 70`),
- Link shaft clearance `< 60px` between connected node bounding boxes,
- `send` actions using `"reverse": true` or fractional `bend` values (`0 < |bend| < 5`),
- Mid-beat `hide` actions (`0.2 <= pos <= 0.9`) while sibling nodes remain visible,
- Active `card`, `code`, or `stat` nodes omitted from a beat's `spotlight` list.
