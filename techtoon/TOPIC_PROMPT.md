# TechToon storyboard authoring prompt

Create a technically accurate 2D explainer about <TOPIC>, <DURATION> minutes, for <AUDIENCE>. Output valid JSON only. The framework is native-first: do not request generated images for ordinary technical objects.

## Visual direction
Build the story from native editable 2D geometry: diagrams, vector objects, labeled parts, arrows, signal paths, packet movement, waveforms, timelines, charts and step-by-step mechanism reveals. Use clean editorial technical styling, strong hierarchy, restrained palette and continuous camera movement. No people, generic slide decks, floating card collections, decorative loops or irrelevant stock art.

Google Flow is a last resort for a required subject genuinely difficult to represent with native geometry (bespoke organic artwork or unusually detailed hero artwork). Only such assets may be marked "source":"flow". Never use Flow for chips, routers, computers, servers, phones, databases, network diagrams, arrows, icons, charts or screens.

## Story structure
The JSON has meta, assets and chapters. Use 4–7 chapters for a 6–10 minute video. Each chapter explains one causal stage. Each beat contains one natural spoken sentence (normally 8–18 words), optional camera focus, and actions such as show/hide/send/highlight. Every beat must cause a visible change related to the words being spoken.

## Native diagram node
A diagram node has id, type:"diagram", at:[center_x,center_y], width, height and elements. Element coordinates are local to the diagram's top-left.
Supported elements:
- rect, rounded_rect, ellipse, circle: x/y/w/h or x/y/r, fill, stroke, stroke_width, start, duration.
- line, arrow, polyline: points as local [x,y] pairs, stroke, stroke_width, start, duration.
- text: text, x/y, color, font_size, anchor, start, word_delay. Text reveals word by word.
Theme colors: text, muted, accent, accent2; named colors include white, cyan, blue, amber, green, red and purple; hex RGB is also accepted.

## Narration-to-animation rules
1. Every beat should construct a component, reveal a label, draw a connection, move a signal, change a state, zoom to a detail or transition.
2. Time element reveals in the same causal order as narration. Do not reveal the complete diagram before it is explained.
3. Keep labels short; narration carries the explanation. Never put paragraphs inside visuals.
4. Reuse and transform objects across beats instead of replacing each scene with unrelated pictures.
5. Keep text readable at 1080p and avoid overlaps.
6. Make transitions causal; no motion merely to keep the screen moving.
7. Verify protocol steps, physical mechanisms and numerical claims. Do not invent values.
8. End with a mechanism summary and a visual callback to the opening question.

Return JSON only. Ensure ids are unique, dimensions are positive and camera focus ids exist in the chapter.
