# TechToon — native-first 2D technical explainer framework

TechToon is the native 2D animation engine in this repository. It turns a structured storyboard and narration into a continuous-canvas, 16:9 video. The default workflow draws objects, diagrams, labels, arrows, signals and transitions in Python; it does not require Google Flow images.

Google Flow is an optional fallback for a specific visual asset only when native primitives cannot represent it well. A Flow asset must be explicitly marked with "source": "flow". No Flow generation should happen for native assets.

## Design principles
- Native 2D first: build scenes from editable vector primitives and reusable diagram components.
- Narration-led motion: node entry, diagram construction, text reveal, packet movement, camera focus and transitions are timed against beat audio.
- Word-paced labels: native diagram text is revealed word by word; narration carries the explanation.
- Flow is exceptional: use it for genuinely hard-to-draw bespoke artwork, not routine routers, servers, chips, phones, screens, arrows, waveforms or diagrams.
- YouTube output: 1920x1080, 30 fps, 16:9, H.264 MP4, AAC audio, no forced captions.

## Layout
- techtoon/: native-first engine, prompt specification and project format.
- slidevid/: legacy renderer retained for backwards compatibility; it is not the TechToon entry point.
- .agents/: Antigravity planning, narration and production instructions.
- tests/: regression tests.

## Raspberry Pi 5 / Debian
Use Python 3.10+, FFmpeg/ffprobe and techtoon/requirements.txt. On an 8 GB Pi, start with one render worker and benchmark peak RAM before increasing.

## Quick start
~~~bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r techtoon/requirements.txt
python -m techtoon new projects/my_topic
python -m techtoon check projects/my_topic
python -m techtoon storyboard projects/my_topic
python -m techtoon render projects/my_topic --draft --jobs 1
python -m techtoon render projects/my_topic --jobs 1
~~~

Optional Flow fallback: add an asset with "source": "flow", then run python -m techtoon fetch projects/my_topic. Native assets are skipped by fetch.

See techtoon/TOPIC_PROMPT.md for the storyboard authoring contract and techtoon/README.md for production workflow. A final MP4 is not production-ready until the full video, narration sync and visual continuity have been reviewed.


On Raspberry Pi, optional intermediate workspace: `python -m techtoon render projects/<topic> --jobs 1 --work-dir /dev/shm/techtoon`. This keeps temporary chapter files and the audio mix off the microSD; check available `/dev/shm` capacity first. The final MP4 remains in `projects/<topic>/out/`.


For true narration-led object entrances, add `sync_word: "packet"` (or the exact spoken word) to any diagram element. Text elements use `sync: true` for progressive word reveal. Run `python -m techtoon align projects/<topic>` before rendering. faster-whisper provides speech-derived word timestamps; without it, estimated timings are used.
