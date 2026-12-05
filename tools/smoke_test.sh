#!/usr/bin/env bash
# End-to-end smoke test: dependency checks, example validation, regression tests and a tiny draft render.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m slidevid doctor
python3 -m unittest discover -s tests -v
python3 -m slidevid validate .agents/skills/explainer-planner/examples/gps.scenes.json
python3 -m slidevid validate .agents/skills/explainer-planner/examples/os_kernel.scenes.json

# Keep temporary render output in RAM on Raspberry Pi when /dev/shm is available.
tmp_root="${TMPDIR:-/tmp}"
if [ -d /dev/shm ]; then
  tmp_root="/dev/shm"
fi
project="$(mktemp -d "${tmp_root%/}/slidevid-smoke.XXXXXX")"
trap 'rm -rf "$project"' EXIT

python3 - "$project" <<'PY'
import json
import pathlib
import sys

project = pathlib.Path(sys.argv[1])
spec = {
    "meta": {
        "title": "Renderer Smoke Test",
        "theme": "studio",
        "fps": 30,
        "resolution": [1920, 1080],
        "wpm": 150,
        "captions": False,
        "topic_badge": False,
        "progress_bar": False,
        "sfx": False,
    },
    "scenes": [{
        "id": "s01",
        "template": "title",
        "title": "Renderer Smoke Test",
        "subtitle": "A short deterministic draft",
        "beats": [{
            "text": "This short scene verifies the complete rendering pipeline.",
            "intent": "highlight",
            "target": "title",
            "anchor_word": "verifies",
        }],
    }],
}
(project / "scenes.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
PY

python3 -m slidevid render "$project" --draft --jobs 1
video="$(find "$project/out" -maxdepth 1 -type f -name '*_draft.mp4' -print -quit)"
test -n "$video" && test -s "$video"
ffprobe -v error -show_entries format=duration:stream=codec_type,width,height -of default=noprint_wrappers=1 "$video"
echo "Smoke test passed: $video"
