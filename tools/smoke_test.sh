#!/usr/bin/env bash
# End-to-end smoke test: dependency checks, example/demo validation, regression tests and a short draft render.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m slidevid doctor
python3 -m unittest discover -s tests -v
python3 -m slidevid validate .agents/skills/explainer-planner/examples/how_cdn_works.scenes.json
python3 -m slidevid check projects/demo_studio --stage 1
python3 -m slidevid check projects/demo_studio --stage 2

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
    "scenes": [
        {
            "id": "s01",
            "template": "title",
            "title": "Renderer Smoke Test",
            "subtitle": "Deterministic draft verification",
            "icon": "chip",
            "beats": [{
                "text": "This short scene verifies the complete rendering pipeline.",
                "intent": "highlight",
                "target": "title",
                "anchor_word": "verifies",
            }],
        },
        {
            "id": "s02",
            "template": "scene",
            "layout": "before_after",
            "title": "Cold Start vs Ready State",
            "subtitle": "verifies progressive card reveal and arrow draw-on",
            "elements": [
                {"id": "c1", "type": "card", "icon": "clock", "at": [4.2, 5.0], "size": [4.8, 2.8], "label": "Before", "sub": "idle state", "style": "warn", "show": "start"},
                {"id": "c2", "type": "card", "icon": "check", "at": [11.8, 5.0], "size": [4.8, 2.8], "label": "After", "sub": "active output", "style": "good", "show": "beat"},
            ],
            "connectors": [
                {"id": "a1", "from": "c1", "to": "c2", "label": "Ready", "route": "straight", "style": "good", "show": "beat"},
            ],
            "beats": [{
                "text": "Progressive motion transitions cleanly to active output.",
                "intent": "reveal",
                "targets": ["c2", "a1"],
                "stagger": 0.25,
                "style": "pop",
            }],
        },
    ],
}
(project / "scenes.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
PY

python3 -m slidevid render "$project" --draft --jobs 1
video="$(find "$project/out" -maxdepth 1 -type f -name '*_draft.mp4' -print -quit)"
test -n "$video" && test -s "$video"
ffprobe -v error -show_entries format=duration:stream=codec_type,width,height,r_frame_rate -of default=noprint_wrappers=1 "$video"
echo "Smoke test passed: $video"

# Native-first TechToon smoke: must render without any Google Flow assets or Chrome bridge.
techtoon_project="$(mktemp -d "${tmp_root%/}/techtoon-smoke.XXXXXX")"
trap 'rm -rf "$project" "$techtoon_project"' EXIT
python3 -m techtoon new "$techtoon_project"
python3 -m techtoon check "$techtoon_project"
python3 -m techtoon storyboard "$techtoon_project"
python3 -m techtoon render "$techtoon_project" --draft --jobs 1
techtoon_video="$(find "$techtoon_project/out" -maxdepth 1 -type f -name '*_draft.mp4' -print -quit)"
test -n "$techtoon_video" && test -s "$techtoon_video"
ffprobe -v error -show_entries format=duration:stream=codec_type,width,height,r_frame_rate -of default=noprint_wrappers=1 "$techtoon_video"
echo "TechToon native-first smoke test passed: $techtoon_video"
