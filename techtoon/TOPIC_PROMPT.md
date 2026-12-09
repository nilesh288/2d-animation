# Turn a tech topic into story.json

Paste the text below into an AI assistant, save the reply as `projects/<name>/story.json`,
then run `check` and `storyboard`.

---

Write a story.json for a cinematic 2D explainer about **<TOPIC>** (<N> minutes, audience: <WHO>).
No people or characters. Reply with JSON only.

{"meta": {"title", "theme": "porcelain|studio|midnight", "style": "iso3d|clay|glass|flat", "fps": 30, "wpm": 150, "captions": false, "progress_bar": false, "music": "ambient", "music_gain": 0.05, "sfx": true, "outro_video": "<optional path to outro mp4>"},
 "assets": {"<id>": {"kind": "object|plate", "prompt": "subject only", "key": "green|magenta|white",
                     "aspect": "1:1|16:9", "art": "laptop|server|database|globe|chip"}},
 "chapters": [{"id": "c1", "kicker": "short name", "transition": "auto|zoom|whip|wipe|dissolve",
   "plate": "<plate asset id, optional>", "nodes": [...], "beats": [...]}]}

Canvas: world units; 1920x1080 is one screen at zoom 1, but a chapter may spread far wider
(x from 0 to 3000, y from 0 to 1400). The camera frames whatever you focus on.

Nodes (all have id, type):
- image: asset, at [x,y], size (height, about 300-440), label, sublabel
- link: from, to (node ids), bend, label
- card: at, title, lines[], width
- code: at, text (\n for lines), speed
- stat: at, value (number or string), prefix, suffix, caption
- headline: text, y, align "center|left" (fixed to the screen)
Optional "enter": rise|materialize|drop|glide|reveal|bloom (leave out for automatic).

Beats: {"say": "...", "camera": {"focus": ["id", ...] or "all", "max_zoom": 1.45}, "do": [actions]}
Actions (add "delay" seconds if needed): {"show": id} {"hide": id}
{"send": linkId, "label": "short", "reverse": true, "time": 1.4}
{"spotlight": [ids]} (lasts for this beat) {"highlight": id}

Rules:
- 3-5 chapters; one journey or system per chapter, laid out spatially (about 700 apart).
- Beats are one sentence, under 20 words. Move the camera or change something meaningful each beat.
- Animate only what the sentence is about. Headlines sparingly (opening and closing). No bullet-list chapters.
- At most 6 objects visible. Keep labels under 4 words.
- Asset prompts describe one physical, recognisable object in detail (shape, materials, key parts).
  Use a visual metaphor for abstract ideas. No text or screens full of text inside images.
- Plates are calm environments without foreground objects.
- Check technical facts; do not invent numbers.
