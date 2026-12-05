"""Regression suite covering determinism, manifest merge, timing guards, audio ducking, layouts, and QA."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from slidevid.anim import stable_id_hash
from slidevid.assets_plan import build_assets_manifest
from slidevid.gates import check_stage_3, check_stage_4
from slidevid.motion import stable_hash
from slidevid.post import _srt_ts, append_audio_mux_args, run_qa
from slidevid.templates import TEMPLATES
from slidevid.timeline import build_timeline, load_words, resolve_anchor
from slidevid.validate import validate_spec


class DeterminismTests(unittest.TestCase):
    def test_stable_id_hash_is_repeatable_and_matches_motion_hash(self):
        values = ["hero_gpu", "signal_wave", "cpu"]
        first = [stable_id_hash(value) for value in values]
        self.assertEqual(first, [stable_id_hash(value) for value in values])
        self.assertEqual(first, [stable_hash(value) for value in values])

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
            self.assertEqual(by_id["gps_satellite"]["used_in_scenes"], ["legacy_scene", "s01"])
            self.assertIn("manual_cutaway", by_id)
            self.assertEqual(result["style_profile"], "custom_profile")

    def test_regeneration_handles_malformed_existing_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            project.mkdir()
            (project / "scenes.json").write_text(
                json.dumps({
                    "scenes": [{
                        "id": "s01",
                        "title": "CPU architecture",
                        "beats": [{"text": "A CPU fetches instructions."}],
                    }]
                }),
                encoding="utf-8",
            )
            (project / "assets_manifest.json").write_text("{corrupt-json", encoding="utf-8")
            _, result = build_assets_manifest(project)
            self.assertEqual(result["project"], "demo")
            self.assertIsInstance(result["assets"], list)


class DeliveryQualityTests(unittest.TestCase):
    def test_srt_millisecond_rounding_boundaries(self):
        self.assertEqual(_srt_ts(0.9995), "00:00:01,000")
        self.assertEqual(_srt_ts(59.9999), "00:01:00,000")
        self.assertEqual(_srt_ts(3599.9999), "01:00:00,000")

    def test_music_mix_uses_voice_sidechain_ducking_with_asplit(self):
        with tempfile.TemporaryDirectory() as tmp:
            voice = Path(tmp) / "voice.mp3"
            music = Path(tmp) / "music.mp3"
            voice.write_bytes(b"placeholder")
            music.write_bytes(b"placeholder")
            command = ["ffmpeg"]
            append_audio_mux_args(command, audio=str(voice), music=str(music))
            graph = command[command.index("-filter_complex") + 1]
            self.assertIn("sidechaincompress", graph)
            self.assertIn("asplit=2[v][v_sc]", graph)
            self.assertIn("[ducked_music]", graph)
            self.assertIn("TP=-1.5", graph)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
    def test_sidechain_audio_mux_filtergraph_runs_cleanly_in_ffmpeg(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            vid = tmp_dir / "v.mp4"
            voice = tmp_dir / "voice.wav"
            music = tmp_dir / "music.wav"
            out = tmp_dir / "muxed.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=white:s=320x180:r=30:d=1.5",
                 "-pix_fmt", "yuv420p", str(vid)],
                check=True,
            )
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1.2", str(voice)],
                check=True,
            )
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=220:duration=1.5", str(music)],
                check=True,
            )
            cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(vid)]
            append_audio_mux_args(cmd, audio=str(voice), music=str(music), loudnorm=True)
            cmd.append(str(out))
            subprocess.run(cmd, check=True)
            qa = run_qa(str(out), check_motion=True)
            self.assertTrue(qa["ok"])
            self.assertTrue(qa["has_audio"])
            self.assertEqual(qa["resolution"], "320x180")
            self.assertIsNotNone(qa["idle_pct"])
            self.assertIsNotNone(qa["idle_run_p90_sec"])


class TimelineInputTests(unittest.TestCase):
    def test_rejects_empty_word_timestamps(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "words.json"
            path.write_text(json.dumps({"words": []}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no word timestamps"):
                load_words(path)

    def test_rejects_non_finite_negative_zero_len_and_out_of_order(self):
        bad_payloads = [
            ([{"word": "bad", "start": float("nan"), "end": 0.5}], "invalid time range"),
            ([{"word": "neg", "start": -0.2, "end": 0.5}], "invalid time range"),
            ([{"word": "zero", "start": 0.5, "end": 0.5}], "invalid time range"),
            ([{"word": "first", "start": 1.0, "end": 1.2}, {"word": "second", "start": 0.5, "end": 0.8}], "out of order"),
        ]
        for payload, pattern in bad_payloads:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "words.json"
                Path(path).write_text(json.dumps(payload).replace("NaN", '"nan"'), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "numeric|invalid time range|out of order"):
                    load_words(path)

    def test_rejects_unreadable_audio_and_clamps_anchor_nth(self):
        scene = {"id": "s01", "elements": [], "beats": []}
        beat = {"text": "First token and second token", "anchor_word": "token", "anchor_nth": -3}
        idx, err = resolve_anchor(scene, beat, ["first", "token", "and", "second", "token"])
        self.assertIsNone(err)
        self.assertEqual(idx, 1)

        with tempfile.TemporaryDirectory() as tmp:
            bad_audio = Path(tmp) / "broken.mp3"
            bad_audio.write_bytes(b"not-real-audio")
            spec = {"scenes": [{"id": "s01", "beats": [{"text": "Hello world.", "intent": "reveal", "target": "c1"}]}]}
            _, problems = build_timeline(spec, audio=str(bad_audio))
            self.assertTrue(any("valid audio duration" in p for p in problems))


class LayoutAndRichnessTests(unittest.TestCase):
    def test_all_seven_modular_layouts_present_and_demo_studio_valid(self):
        for layout in ("full_diagram", "big_stat", "before_after", "flow_ltr", "terminal_focus", "annotated_hero", "recap_grid"):
            self.assertIn(layout, TEMPLATES)
        spec = json.loads(Path("projects/demo_studio/scenes.json").read_text(encoding="utf-8"))
        errs, warns, _ = validate_spec(spec)
        self.assertEqual(errs, [])
        self.assertFalse(any("W-LAYOUT-MONOTONY" in w for w in warns))

    def test_richness_accepts_beam_and_reveal_compare_flow(self):
        spec = {
            "meta": {"title": "Rich", "theme": "studio", "captions": False},
            "scenes": [
                {
                    "id": f"s{i}",
                    "template": "scene",
                    "title": f"Scene {i}",
                    "elements": [{"id": f"b{i}", "type": "beam", "from": [3.0, 5.0], "to": [12.0, 5.0], "show": "beat"}],
                    "beats": [{"text": "Beam moves forward cleanly.", "intent": "reveal" if i % 2 else "compare", "target": f"b{i}"}],
                }
                for i in range(4)
            ],
        }
        errs, _, _ = validate_spec(spec)
        self.assertFalse(any("Anti-Scaffold Gate" in e for e in errs))


class StageAndQaTests(unittest.TestCase):
    def test_stage_three_rejects_stale_storyboard_against_timeline_or_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            (project / "out").mkdir(parents=True)
            (project / "assets").mkdir()
            img = project / "assets" / "hero.png"
            img.write_bytes(b"png")
            (project / "scenes.json").write_text(
                json.dumps({"scenes": [{"id": "s01", "elements": [{"id": "e1", "type": "image", "src": "hero.png"}], "beats": []}]}),
                encoding="utf-8",
            )
            sb = project / "out" / "demo_storyboard.png"
            sb.write_bytes(b"sb")
            os.utime(sb, (1000, 1000))
            os.utime(img, (2000, 2000))
            output = StringIO()
            with redirect_stdout(output):
                passed = check_stage_3(project)
            self.assertFalse(passed)
            self.assertIn("Storyboard is older", output.getvalue())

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
            qa = {"ok": True, "black_segments": [], "warnings": [], "resolution": "1280x720", "frame_rate": "24/1"}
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
            qa = {"ok": True, "black_segments": [], "warnings": [], "resolution": "1920x1080", "frame_rate": "30/1"}
            output = StringIO()
            with patch("slidevid.gates.run_qa", return_value=qa):
                with redirect_stdout(output):
                    passed = check_stage_4(project)
            self.assertFalse(passed)
            self.assertIn("older than one or more project inputs", output.getvalue())

    def test_run_qa_fails_closed_on_ffprobe_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_mp4 = Path(tmp) / "bad.mp4"
            bad_mp4.write_bytes(b"corrupt")
            qa = run_qa(str(bad_mp4), check_motion=False)
            self.assertFalse(qa["ok"])
            self.assertIn("ffprobe failed", qa["error"])


if __name__ == "__main__":
    unittest.main()
