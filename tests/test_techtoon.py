"""Focused regression tests for the TechToon native-first renderer."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np
from PIL import Image

from techtoon.techtoon import audio, flow, images, story, voice
from techtoon.techtoon.gfx import THEMES
from techtoon.techtoon.nodes import Factory
from techtoon.techtoon.render import Chapter


class TechToonValidationTests(unittest.TestCase):
    def valid_story(self):
        return {
            "meta": {"theme": "midnight", "wpm": 150, "beat_gap": 0.3, "fps": 30},
            "assets": {},
            "chapters": [{
                "id": "c1",
                "nodes": [{
                    "id": "diagram", "type": "diagram", "at": [960, 540],
                    "width": 600, "height": 400,
                    "elements": [{"type": "symbol", "name": "cpu", "x": 180, "y": 80, "w": 240, "h": 240}],
                }],
                "beats": [{"say": "The processor executes instructions.", "do": [{"show": "diagram"}]}],
            }],
        }

    def test_valid_native_story_passes(self):
        self.assertEqual(story.validate(self.valid_story()), [])

    def test_invalid_timing_and_diagram_values_fail_without_crashing(self):
        payload = self.valid_story()
        payload["meta"]["wpm"] = 0
        payload["meta"]["fps"] = 0
        payload["chapters"][0]["nodes"][0]["elements"][0]["duration"] = "not-a-number"
        errors = story.validate(payload)
        self.assertTrue(any("wpm" in item for item in errors))
        self.assertTrue(any("fps" in item for item in errors))
        self.assertTrue(any("duration" in item for item in errors))

    def test_malformed_top_level_and_chapter_are_reported(self):
        self.assertTrue(story.validate([]))
        self.assertTrue(story.validate({"meta": {}, "assets": {}, "chapters": [None]}))


class NativeDrawingTests(unittest.TestCase):
    def test_procedural_symbols_render_without_asset_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            factory = Factory(tmp, {"assets": {}}, THEMES["midnight"])
            node = {
                "id": "hardware", "type": "diagram", "width": 480, "height": 320,
                "elements": [
                    {"type": "symbol", "name": "cpu", "x": 20, "y": 30, "w": 180, "h": 180,
                     "stroke": "cyan", "fill": "panel", "start": 0},
                    {"type": "symbol", "name": "server", "x": 250, "y": 30, "w": 150, "h": 230,
                     "stroke": "amber", "start": 0},
                ],
            }
            sprite = factory.diagram(node, 1.0)
            self.assertEqual(sprite.size, (480, 320))
            self.assertGreater(int(sprite.mips[0][..., 3].sum()), 1000)

    def test_sync_text_uses_word_cues_when_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            factory = Factory(tmp, {"assets": {}}, THEMES["midnight"])
            node = {
                "id": "labels", "type": "diagram", "width": 420, "height": 160,
                "elements": [{"type": "text", "x": 20, "y": 70,
                              "text": "processor executes", "sync": True, "font_size": 28}],
            }
            cues = [{"word": "processor", "start": 0.4, "end": 0.8},
                    {"word": "executes", "start": 1.0, "end": 1.3}]
            early = factory.diagram(node, 2.0, speech_words=cues, speech_time=0.2)
            late = factory.diagram(node, 2.0, speech_words=cues, speech_time=1.2)
            self.assertEqual(int(early.mips[0][..., 3].sum()), 0)
            self.assertGreater(int(late.mips[0][..., 3].sum()), 0)

    def test_native_object_can_enter_on_a_spoken_word(self):
        with tempfile.TemporaryDirectory() as tmp:
            factory = Factory(tmp, {"assets": {}}, THEMES["midnight"])
            node = {
                "id": "cpu_sync", "type": "diagram", "width": 300, "height": 240,
                "elements": [{"type": "symbol", "name": "cpu", "x": 50, "y": 30, "w": 200, "h": 180,
                              "sync_word": "processor", "duration": 0.5}],
            }
            cues = [{"word": "This", "start": 0.0, "end": 0.1},
                    {"word": "processor", "start": 0.4, "end": 0.8}]
            before = factory.diagram(node, 0.2, speech_words=cues, speech_time=0.2, speech_offset=0.0)
            during = factory.diagram(node, 0.6, speech_words=cues, speech_time=0.6, speech_offset=0.0)
            self.assertEqual(int(before.mips[0][..., 3].sum()), 0)
            self.assertGreater(int(during.mips[0][..., 3].sum()), 0)


class AlignmentAndAudioTests(unittest.TestCase):
    def test_estimated_word_alignment_is_monotonic_and_bounded(self):
        words = voice._estimated_word_spans("A processor executes instructions.", 2.0)
        self.assertEqual(len(words), 4)
        self.assertTrue(all(0 <= item["start"] < item["end"] <= 2.0 for item in words))
        self.assertTrue(all(words[i]["start"] <= words[i + 1]["start"] for i in range(len(words) - 1)))

    def test_audio_mix_writes_in_blocks_and_produces_expected_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "mix.wav"
            story_data = {
                "meta": {"music": None, "sfx": False},
                "chapters": [{"beats": [{"say": "No audio source", "do": []}]}],
            }
            info = audio.build(story_data, [([(0.0, 2.0, None)], 2.0)], [60], 30, output)
            self.assertFalse(info["has_voice"])
            with wave.open(str(output), "rb") as wav:
                self.assertEqual(wav.getframerate(), audio.SR)
                self.assertGreaterEqual(wav.getnframes(), audio.SR * 2)

    def test_native_assets_are_not_sent_to_google_flow(self):
        payload = {"meta": {}, "assets": {
            "native_cpu": {"kind": "object", "source": "native", "prompt": "unused"},
            "flow_hero": {"kind": "object", "source": "flow", "prompt": "complex hero artwork"},
        }}
        jobs = list(flow.jobs(payload))
        self.assertEqual([job["id"] for job in jobs], ["flow_hero"])

    def test_transparent_empty_asset_is_rejected_by_quality_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.png"
            Image.new("RGBA", (800, 800), (0, 0, 0, 0)).save(path)
            score, problems = images.score(path, "object")
            self.assertLess(score, 70)
            self.assertTrue(any("visible subject" in problem or "too small" in problem for problem in problems))



class TimelineEventTests(unittest.TestCase):
    def test_repeated_show_hide_cycles_restore_node_visibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            factory = Factory(tmp, {"assets": {}}, THEMES["midnight"])
            spec = {
                "id": "events",
                "nodes": [{"id": "core", "type": "stat", "at": [960, 540], "value": 1}],
                "beats": [
                    {"say": "Show the object.", "do": [{"show": "core"}]},
                    {"say": "Hide the object.", "do": [{"hide": "core"}]},
                    {"say": "Show the object again.", "do": [{"show": "core"}]},
                ],
            }
            chapter = Chapter(spec, [(0, 1, None), (1, 2, None), (2, 3, None)],
                              3.0, factory, THEMES["midnight"], {"captions": False})
            self.assertGreater(chapter.presence("core", 0.5)[0], 0.9)
            self.assertLess(chapter.presence("core", 1.5)[0], 0.01)
            self.assertGreater(chapter.presence("core", 2.5)[0], 0.9)

    def test_spotlight_respects_its_action_delay(self):
        with tempfile.TemporaryDirectory() as tmp:
            factory = Factory(tmp, {"assets": {}}, THEMES["midnight"])
            spec = {
                "id": "spot",
                "nodes": [
                    {"id": "a", "type": "stat", "at": [700, 540], "value": 1},
                    {"id": "b", "type": "stat", "at": [1200, 540], "value": 2},
                ],
                "beats": [
                    {"say": "Focus on A.", "do": [{"spotlight": "a", "delay": 0.4}]},
                    {"say": "Continue.", "do": []},
                ],
            }
            chapter = Chapter(spec, [(0, 1, None), (1, 2, None)],
                              2.0, factory, THEMES["midnight"], {"captions": False})
            self.assertLess(chapter.focus_level("b", 0.2), 0.01)
            self.assertGreater(chapter.focus_level("b", 0.8), 0.5)

if __name__ == "__main__":
    unittest.main()
