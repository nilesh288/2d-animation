---
description: Create a narrated YouTube technical explainer using TechToon native 2D, optional Flow fallback, voice, storyboard review and final QA.
---

1. **Prepare narration:** write a technically verified pure voiceover script, split it into causal chapters and one-sentence beats.
2. **Create TechToon project:** run `python -m techtoon new projects/<name>` and author `story.json` using `techtoon/TOPIC_PROMPT.md`.
3. **Design native visuals first:** use diagram primitives for devices, components, systems, arrows, signals, charts and process flows. Do not create image assets for ordinary objects.
4. **Optional Flow fallback:** only if native 2D cannot reasonably represent a specific visual, add that one asset with `"source":"flow"`, then run `python -m techtoon fetch projects/<name> --only <asset_id>`. Do not request or require the DeepX bridge for native-only projects.
5. **Create narration audio:** use `python -m techtoon voice projects/<name>` or provide beat-level recordings in the project voice folder. Check beat order, durations and audio edges.
6. **Validate and preview:**
   ~~~bash
   python -m techtoon check projects/<name>
   python -m techtoon storyboard projects/<name>
   python -m techtoon render projects/<name> --draft --jobs 1
   ~~~
   Visually inspect the storyboard and draft before final rendering.
7. **Final render and YouTube QA:**
   ~~~bash
   python -m techtoon render projects/<name> --jobs 1
   ~~~
   Verify 16:9 1920x1080 30fps output, full narration sync, no cut-off or overlapping objects, readable labels, clean transitions, correct audio and complete playback. Prepare thumbnail/title/description separately. Do not claim YouTube-ready until full audio-visual review is complete.

8. **Word synchronization:** set `sync:true` on narration-matched diagram labels and run `python -m techtoon align projects/<name>`. Install faster-whisper for speech-derived word timestamps; without it, estimated timing is used.
9. **Raspberry Pi scratch workspace:** when RAM permits, use `--work-dir /dev/shm/techtoon` to keep intermediate chapter renders and audio mixes off the microSD. Keep the final MP4 in the project's `out/` folder.


For true narration-led object entrances, add `sync_word: "packet"` (or the exact spoken word) to any diagram element. Text elements use `sync: true` for progressive word reveal. Run `python -m techtoon align projects/<topic>` before rendering. faster-whisper provides speech-derived word timestamps; without it, estimated timings are used.
