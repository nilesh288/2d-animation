# Writing narration beats

- One idea per beat; 8–20 spoken words; plain spoken English. For 14–20 word sentences, attach `"sub_beats"` inside the single beat so 2 clean visual changes fire in sequence **without splitting spoken prose** and still pass the `5s` freeze gate!
- The sentence should name the thing it animates ("the kernel", "the router"), so the animation lands cleanly on the word.
- Reveal order = speaking order. Introduce parts first, draw `connect` arrows next, then step/spotlight behavior (`highlight` = underline/tint, `focus` = bracket + `dim_others`, `pulse` = gentle lift/ripple).
- No empty or box-only scene openings: every `scene` must have at least one hero foreground object (`image`, `prop`, `card`, `plot`, `gauge`, `stat`, `code`, `stack`, `grid`) visible within `2.5s` of scene start (`"show": "start"` or revealed in Beat 0). Never `highlight` or `pulse` an empty `group` enclosure before its inner objects are revealed.
- A scene is one visual idea (8-15 s). Change scene when the picture would need to be rebuilt.
- Pace a 6-minute video as: hook (1 scene) -> context (3-4) -> core ideas (4-6 scenes each) -> worked example (4-6) -> recap (2).
- Spoken numbers: write them as words in `text` ("thirty million") and keep numerals in the element `value`.
- Avoid on-slide sentences. Slides carry labels; the narrator carries explanations.
- Use analogies in narration, then show the real parts on screen.

Good beat:
`{"text": "When an app needs something, it sends a request called a system call.", "intent": "connect", "target": "sys", "anchor_word": "system"}`

Bad beats:
- `"text": "Now let us look at several important aspects of how the kernel handles process scheduling, memory..."` (too long, many ideas)
- an intent that does not match the sentence (a `count` on a sentence with no number).
