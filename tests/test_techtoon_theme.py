"""Regression tests for the opt-in Pulse2Pixel TechToon visual theme."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "techtoon"))

from techtoon.gfx import THEMES
from techtoon.props import PROPS, merge, phases, render as render_prop
from techtoon.story import validate


class Pulse2PixelThemeTests(unittest.TestCase):
    def test_theme_is_opt_in_and_has_required_palette(self):
        self.assertIn("porcelain", THEMES)
        self.assertIn("midnight", THEMES)
        theme = THEMES["pulse2pixel"]
        self.assertEqual(theme["bg0"], (7, 13, 30))
        self.assertEqual(theme["accent"], (54, 190, 244))
        self.assertEqual(theme["green"], (67, 220, 166))
        self.assertEqual(theme["coral"], (255, 126, 119))
        self.assertTrue(theme["flat_props"])

    def test_reference_demo_story_validates(self):
        path = ROOT / "techtoon" / "projects" / "pulse2pixel_preview" / "story.json"
        story = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(story["meta"]["theme"], "pulse2pixel")
        self.assertEqual(validate(story), [])

    def test_flat_prop_and_terminal_screen_render(self):
        theme = THEMES["pulse2pixel"]
        folder = render_prop("folder", merge(PROPS["folder"][3], {}), phases("folder", 0.4), theme, 220)
        laptop_state = {"lid": 1.0, "screen": {"app": "terminal", "lines": ["$ ls -la", "build complete"], "type": 1.0}}
        laptop = render_prop("laptop", merge(PROPS["laptop"][3], laptop_state), phases("laptop", 0.8), theme, 260)
        self.assertEqual(folder.mode, "RGBA")
        self.assertGreater(folder.width, 0)
        self.assertEqual(laptop.mode, "RGBA")
        self.assertGreater(laptop.height, 0)


if __name__ == "__main__":
    unittest.main()
