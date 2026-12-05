"""Regression tests for deterministic output and non-destructive project planning."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch
from pathlib import Path

from slidevid.anim import stable_id_hash
from slidevid.assets_plan import build_assets_manifest
from slidevid.timeline import load_words
from slidevid.post import _srt_ts, append_audio_mux_args
from slidevid.gates import check_stage_4


class DeterminismTests(unittest.TestCase):
    def test_stable_id_hash_is_repeatable(self):
        values = ["hero_gpu", "signal_wave", "cpu"]
        first = [stable_id_hash(value) for value in values]
        self.assertEqual(first, [stable_id_hash(value) for value in values])

    def test_stable_id_hash_ignores_python_hash_seed(self):
        code = (
            "from slidevid.anim import stable_id_hash; "
            "print(stable_id_hash('hero_gpu'))"
        )
        outputs = []
        for seed in ("1", "17", "random"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            result = subprocess.run(
                [sys.executable, "-c", code],
                check=True, capture_output=True, text=True, env=env,
            )
            outputs.append(result.stdout.strip())
        self.assertEqual(len(set(outputs)), 1)


class AssetManifestTests(unittest.TestCase):
    def test_regeneration_preserves_curated_and_manual_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            project.mkdir()
            (project / "scenes.json").write_text(
                json.dumps({
                    "scenes": [{
                        "id": "s01",
                        "title": "Satellite navigation",
                        "beats": [{"text": "A satellite sends timing signals."}],
                    }]
                }),
                encoding="utf-8",
            )
            manifest_path = project / "assets_manifest.json"
            manifest_path.write_text(
                json.dumps({
                    "project": "demo",
                    "style_profile": "custom_profile",
                    "assets": [
                        {
                            "id": "gps_satellite",
                            "filename": "projects/demo/assets/gps_satellite.png",
                            "flow_prompt": "USER-CURATED PROMPT",
                            "used_in_scenes": ["legacy_scene"],
                            "custom_note": "keep this",
                        },
                        {
                            "id": "manual_cutaway",
                            "filename": "projects/demo/assets/manual_cutaway.png",
                            "flow_prompt": "Manual asset not found by keyword scanner",
                            "used_in_scenes": ["s99"],
                        },
                    ],
                }),
                encoding="utf-8",
            )

            _, result = build_assets_manifest(project)
            by_id = {item["id"]: item for item in result["assets"]}

            self.assertIn("gps_satellite", by_id)
            self.assertEqual(by_id["gps_satellite"]["flow_prompt"], "USER-CURATED PROMPT")
            self.assertEqual(by_id["gps_satellite"]["custom_note"], "keep this")
            self.assertEqual(
                by_id["gps_satellite"]["used_in_scenes"],
                ["legacy_scene", "s01"],
            )
            self.assertIn("manual_cutaway", by_id)
            self.assertEqual(result["style_profile"], "custom_profile")



class DeliveryQualityTests(unittest.TestCase):
    def test_srt_millisecond_rounding_carries_into_next_minute(self):
        self.assertEqual(_srt_ts(59.9999), "00:01:00,000")
        self.assertEqual(_srt_ts(3599.9999), "01:00:00,000")

    def test_music_mix_uses_voice_sidechain_ducking(self):
        with tempfile.TemporaryDirectory() as tmp:
            voice = Path(tmp) / "voice.mp3"
            music = Path(tmp) / "music.mp3"
            voice.write_bytes(b"placeholder")
            music.write_bytes(b"placeholder")
            command = ["ffmpeg"]
            append_audio_mux_args(command, audio=str(voice), music=str(music))
            graph = command[command.index("-filter_complex") + 1]
            self.assertIn("sidechaincompress", graph)
            self.assertIn("[ducked_music]", graph)
            self.assertIn("[v]", graph)



class TimelineInputTests(unittest.TestCase):
    def test_rejects_empty_word_timestamps(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "words.json"
            path.write_text(json.dumps({"words": []}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no word timestamps"):
                load_words(path)

    def test_rejects_non_monotonic_word_timestamps(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "words.json"
            path.write_text(
                json.dumps([
                    {"word": "first", "start": 1.0, "end": 1.2},
                    {"word": "second", "start": 0.5, "end": 0.8},
                ]),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "out of order"):
                load_words(path)



class FinalGateTests(unittest.TestCase):
    def test_draft_video_cannot_pass_stage_four(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            (project / "out").mkdir(parents=True)
            (project / "out" / "demo_draft.mp4").write_bytes(b"preview")
            output = StringIO()
            with redirect_stdout(output):
                passed = check_stage_4(project)
            self.assertFalse(passed)
            self.assertIn("Draft MP4s are previews", output.getvalue())

    def test_stage_four_checks_expected_resolution_and_fps(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            (project / "out").mkdir(parents=True)
            (project / "out" / "demo.mp4").write_bytes(b"final")
            (project / "scenes.json").write_text(
                json.dumps({"meta": {"resolution": [1920, 1080], "fps": 30}, "scenes": []}),
                encoding="utf-8",
            )
            qa = {
                "ok": True, "black_segments": [], "warnings": [],
                "resolution": "1280x720", "frame_rate": "24/1",
            }
            output = StringIO()
            with patch("slidevid.gates.run_qa", return_value=qa):
                with redirect_stdout(output):
                    passed = check_stage_4(project)
            self.assertFalse(passed)
            self.assertIn("expected 1920x1080", output.getvalue())
            self.assertIn("expected 30 fps", output.getvalue())


    def test_stage_four_rejects_final_render_older_than_project_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            (project / "out").mkdir(parents=True)
            video = project / "out" / "demo.mp4"
            video.write_bytes(b"final")
            os.utime(video, (1, 1))
            (project / "scenes.json").write_text(
                json.dumps({"meta": {"resolution": [1920, 1080], "fps": 30}, "scenes": []}),
                encoding="utf-8",
            )
            qa = {
                "ok": True, "black_segments": [], "warnings": [],
                "resolution": "1920x1080", "frame_rate": "30/1",
            }
            output = StringIO()
            with patch("slidevid.gates.run_qa", return_value=qa):
                with redirect_stdout(output):
                    passed = check_stage_4(project)
            self.assertFalse(passed)
            self.assertIn("older than one or more project inputs", output.getvalue())


if __name__ == "__main__":
    unittest.main()
