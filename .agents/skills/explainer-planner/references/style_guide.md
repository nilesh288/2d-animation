# Looks, themes and readability

Choose one look per video: `meta.theme`.
| theme | feel | use for |
|---|---|---|
| `dark` | clean dark cards, orange accent | software, explainers, most topics |
| `hud` | holographic HUD: navy, cyan glow, clipped-corner panels, target-lock brackets on highlight, scan-in reveals | space, GPS, signals, chips, AI, future tech |
| `blueprint` | blue technical drawing, amber accent | engineering, how-it-works |
| `light` | warm paper, high contrast | daytime/educational |
Custom: copy `slidevid/themes/dark.json` and point `meta.theme` at your file.

Rules that make videos look professional (adopted from established explainer-style guides):
- Resting objects stay neutral; only what the narrator is talking about is bright (that is what `highlight`/`focus` do: everything else dims).
- One accent colour means "active now". Do not colour things decoratively.
- Labels are 1-3 words; the narrator carries the explanation. No tiny text.
- Motion explains cause and effect: draw the connection when it is mentioned, send the signal when it is described.
- Use `camera` zoom for detail, not for decoration. Avoid constant motion; let scenes rest while the narrator explains.
- Do not show invented specifications. Numbers on screen come from the script.

Looks not in this engine yet (different drawing systems): isometric line art, map journeys with real geography, cut-out/collage, stick-figure characters.
