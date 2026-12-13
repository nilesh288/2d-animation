# TechToon — native-first 2D explainer engine

TechToon creates continuous-canvas technical explainers from story.json. Native diagrams and vector objects are the default. Google Flow is an opt-in fallback for exceptional artwork, never the normal way to create every object.

## What the engine draws itself
Use native diagram nodes for devices, chips, servers, routers, databases, screens, network paths, arrows, waveforms, timelines, charts, signal paths and other geometric/technical objects. Editable primitives: rect, rounded_rect, ellipse, circle, line, arrow, polyline and text. Elements use local coordinates and optional start/duration; text reveals word by word.

Use Flow only when a required subject needs bespoke organic artwork or detail unreasonable to build natively. Mark only that asset with "source": "flow".

## Install
Python 3.10+, FFmpeg and ffprobe on PATH:
~~~bash
pip install -r requirements.txt
~~~

## Create and render
~~~bash
python -m techtoon new projects/<topic>
python -m techtoon check projects/<topic>
python -m techtoon storyboard projects/<topic>
python -m techtoon render projects/<topic> --draft --jobs 1
python -m techtoon render projects/<topic> --jobs 1
~~~

## Optional Google Flow fallback
~~~bash
python -m techtoon prompts projects/<topic>
python -m techtoon fetch projects/<topic> --only <asset_id>
~~~
The DeepX Chrome bridge is required only for explicitly marked Flow assets. Native diagram projects do not need Chrome, Google Flow, generated PNGs or the extension.

## Narration and timing
Each beat's say field is one spoken sentence. Provide beat audio in voice/<chapter>_<beat>.wav or use the voice command. Actual audio duration drives beat timing when available; otherwise duration is estimated from meta.wpm. Diagram element start/duration values are relative to the beat start. Keep each beat focused on one causal explanation.

## Production defaults
- 16:9, 1920x1080, 30 fps.
- No burned-in captions unless explicitly enabled.
- One render worker on Raspberry Pi 5 to begin; benchmark before increasing.
- Use draft renders for iteration; inspect the complete final MP4 before upload.


On Raspberry Pi, optional intermediate workspace: `python -m techtoon render projects/<topic> --jobs 1 --work-dir /dev/shm/techtoon`. This keeps temporary chapter files and the audio mix off the microSD; check available `/dev/shm` capacity first. The final MP4 remains in `projects/<topic>/out/`.


For true narration-led object entrances, add `sync_word: "packet"` (or the exact spoken word) to any diagram element. Text elements use `sync: true` for progressive word reveal. Run `python -m techtoon align projects/<topic>` before rendering. faster-whisper provides speech-derived word timestamps; without it, estimated timings are used.
