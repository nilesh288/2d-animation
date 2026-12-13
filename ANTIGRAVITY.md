# Antigravity Master Workflow — TechToon Native-First Studio

This repository contains two animation paths. **Use TechToon for all new technical explainer videos.** The older `slidevid` pipeline remains for existing projects only; do not scaffold new TechToon projects with slidevid commands.

## Non-negotiable visual policy
1. Draw normal technical objects natively using TechToon's diagram primitives.
2. Never generate a PNG merely because a storyboard mentions an object.
3. Google Flow is an exceptional fallback for complex organic or highly detailed artwork that native 2D cannot reasonably represent.
4. A fallback asset must be explicitly declared with `"source": "flow"`. The Flow fetch command skips native assets and does not require the Chrome bridge when no fallback assets are requested.
5. Build visuals progressively in the same order as the narration. Avoid unrelated image montages, generic cards, and static slide sequences.

## Setup
Install Python 3.10+, FFmpeg and ffprobe, then:

~~~bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r techtoon/requirements.txt
python -m techtoon new projects/<topic>
~~~

For Raspberry Pi 5 with 8 GB RAM, render with one worker initially. Use draft renders while iterating.

## Production workflow

### 1. Write the narration first
Create a technically verified, natural voiceover script for the target duration. Organize it into causal chapters. Each TechToon beat should map to one spoken sentence, normally 8–18 words. Avoid vague visual instructions; describe what physically or logically changes.

### 2. Build the storyboard
Use `techtoon/TOPIC_PROMPT.md` as the authoring contract. Create `projects/<topic>/story.json` with:
- `meta`: title, theme, fps, WPM, captions and sound settings.
- `assets`: empty by default. Add only true Flow fallback assets with `source: "flow"`.
- `chapters`: nodes and narration beats.
- Native `diagram` nodes for components, processes, devices, arrows, signals, charts and system maps.

### 3. Animate narration-led scenes
- Use `show` actions to introduce a node at the exact beat moment.
- Use each diagram element's `start` and `duration` to reveal parts in causal order.
- Use `text` elements with `word_delay` for progressive word-by-word label reveal.
- Use `send` on link nodes for moving packets/data.
- Use camera focus to move from system overview to the detail currently being explained.
- Reuse the same nodes and transform the explanation across beats rather than replacing every beat with unrelated artwork.

Element timing is relative to the moment its diagram node is shown. Word reveal is currently paced by `word_delay`; it is not yet phoneme/forced-alignment word timestamp synchronization. Keep labels short and tune timing against the actual beat audio.

### 4. Optional Google Flow fallback
If and only if a visual cannot be reasonably built natively, declare it:

~~~json
{
  "assets": {
    "rare_hero": {
      "kind": "object",
      "source": "flow",
      "prompt": "Describe one isolated subject and its materials",
      "key": "green"
    }
  }
}
~~~

Then use:

~~~bash
python -m techtoon prompts projects/<topic>
python -m techtoon fetch projects/<topic> --only rare_hero
~~~

The DeepX extension/bridge is needed only for this fallback. Never make the bridge a prerequisite for a native-only project.

### 5. Voice and render
Generate beat-level narration audio with the configured voice provider or provide recordings in `projects/<topic>/voice/<chapter>_<beat>.wav`. Check timing and audio edges, then:

~~~bash
python -m techtoon check projects/<topic>
python -m techtoon storyboard projects/<topic>
python -m techtoon render projects/<topic> --draft --jobs 1
python -m techtoon render projects/<topic> --jobs 1
~~~

### 6. YouTube quality gate
Before upload, verify:
- 16:9 frame, 1920×1080, 30 fps final output.
- No unintended blank frames, cut-off objects, overlaps or unreadable labels.
- Each visual change supports the narration at that moment.
- No Flow PNGs were used where native 2D would have been clearer.
- Narration is intelligible, correctly ordered and synchronized with chapter transitions.
- Full MP4 has been watched from beginning to end.
- Thumbnail, title, description and optional SRT are prepared separately.

Do not claim a project is YouTube-ready based only on a successful render command. It must pass a complete visual and audio review.


On Raspberry Pi, optional intermediate workspace: `python -m techtoon render projects/<topic> --jobs 1 --work-dir /dev/shm/techtoon`. This keeps temporary chapter files and the audio mix off the microSD; check available `/dev/shm` capacity first. The final MP4 remains in `projects/<topic>/out/`.


For true narration-led object entrances, add `sync_word: "packet"` (or the exact spoken word) to any diagram element. Text elements use `sync: true` for progressive word reveal. Run `python -m techtoon align projects/<topic>` before rendering. faster-whisper provides speech-derived word timestamps; without it, estimated timings are used.
