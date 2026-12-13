"""Continuous-canvas renderer: a camera travels over each chapter's world."""
import hashlib
import json
import math
import os
import subprocess
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from . import audio, motion as M, story as S, voice
from .gfx import THEMES, blit, font, wrap
from .nodes import Factory

W, H = 1920, 1080
CAMERA_TIME = 1.5


def background(theme):
    """Oversized gradient with soft colour pools, so it can drift behind the camera."""
    bw, bh = 640, 360
    ys = np.linspace(0, 1, bh, dtype=np.float32)[:, None, None]
    base = np.array(theme["bg0"], np.float32) * (1 - ys) + np.array(theme["bg1"], np.float32) * ys
    base = np.repeat(base, bw, axis=1)
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    glow_strength = 0.28 if theme.get("light") else 0.20
    vig_strength = 0.035 if theme.get("light") else 0.16
    for (px, py, r), color in zip([(130, 90, 150), (520, 250, 170), (390, 30, 110)], theme["glow"]):
        k = (np.exp(-((xx - px) ** 2 + (yy - py) ** 2) / (r * r * 0.55)) * glow_strength)[..., None]
        base = base * (1 - k) + np.array(color, np.float32) * k
    d = np.sqrt(((xx - bw / 2) / (bw / 2)) ** 2 + ((yy - bh / 2) / (bh / 2)) ** 2)
    base *= (1 - vig_strength * np.clip(d - 0.45, 0, 1))[..., None]
    big = cv2.resize(base, (2304, 1296), interpolation=cv2.INTER_CUBIC)
    big += np.random.default_rng(7).uniform(-0.9, 0.9, big.shape[:2])[..., None]   # anti-banding
    return np.clip(big, 0, 255).astype(np.uint8)


class Chapter:
    def __init__(self, spec, spans, length, factory, theme, meta):
        self.spec, self.spans, self.length = spec, spans, length
        self.f, self.theme, self.meta = factory, theme, meta
        self.nodes = {n["id"]: n for n in spec.get("nodes", [])}
        self.word_cues = [
            voice.read_alignment(factory.dir.parent, spec["id"], index)
            for index, _beat in enumerate(spec.get("beats", []))
        ]
        self.shows, self.hides, self.sends, self.spots, self.marks = {}, {}, [], [], []
        picker = M.Picker()
        self.enter, self.runs, extra_cams = {}, {}, []
        for beat, (start, end, _) in zip(spec["beats"], spans):
            acts = beat.get("do", [])
            step = min(0.55, (end - start) * 0.55 / max(1, len(acts)))   # stagger within the beat
            for k, a in enumerate(acts):
                at = start + (a["pos"] * (end - start) if "pos" in a else a.get("delay", k * step))
                if "show" in a:
                    nid = a["show"]
                    self.shows.setdefault(nid, []).append(at)
                    node = self.nodes[nid]
                    name = a.get("how") or node.get("enter", "auto")
                    self.enter[nid] = picker.pick(node["type"]) if name == "auto" else name
                elif "hide" in a:
                    self.hides.setdefault(a["hide"], []).append(at)
                elif "send" in a:
                    dur = a.get("time", max(1.1, min(2.2, (end - at) * 0.75)))
                    self.sends.append((a["send"], at, dur, a.get("label"), a.get("reverse", False)))
                elif "spotlight" in a:
                    selected = a["spotlight"] if isinstance(a["spotlight"], list) else [a["spotlight"]]
                    self.spots.append((at, selected))
                elif "highlight" in a:
                    self.marks.append((a["highlight"], at))
                elif "run" in a:
                    self.runs.setdefault(a["run"], []).append((at, a["text"]))
                elif "camera" in a:
                    extra_cams.append((at, a["camera"]))
            self.spots.append((end, None))
        self.spots.sort(key=lambda item: item[0])
        self.cameras = self._plan_camera(extra_cams)

    # ---- camera ------------------------------------------------------------
    def _box(self, nid):
        n = self.nodes[nid]
        x, y = n["at"]
        kind = n["type"]
        if kind == "diagram":
            sp = self.f.diagram(n, 10.0)
        elif kind == "image":
            sp = self.f.image(n["asset"], n.get("size", 360))
            w, h = sp.size
            extra = (130 if n.get("sublabel") else 95) if n.get("label") else 0
            return x - w / 2, y - h / 2, x + w / 2, y + h / 2 + extra
        elif kind == "card":
            sp = self.f.card(n, len(n.get("lines", [])))
        elif kind == "terminal":
            sp = self.f.terminal(n, [], False)
        elif kind == "code":
            sp = self.f.code(n, len(n["text"]), False)
        else:
            sp = self.f.stat(n, n["value"])
        w, h = sp.size[0] - 80, sp.size[1] - 80
        return x - w / 2, y - h / 2, x + w / 2, y + h / 2

    def _plan_camera(self, extra):
        placed = [i for i, n in self.nodes.items() if "at" in n]
        wanted = [(start - 0.25, beat["camera"]) for beat, (start, _, _) in
                  zip(self.spec["beats"], self.spans) if beat.get("camera")] + extra
        keys = [(self.spans[0][0] - 0.25, (W / 2, H / 2, 1.0))]
        for when, cam in sorted(wanted, key=lambda c: c[0]):
            ids = cam.get("focus", "all")
            ids = placed if ids == "all" else ids
            if not ids:
                continue
            boxes = [self._box(i) for i in ids]
            x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
            x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
            cap_on = bool(self.meta.get("captions", False))
            h_frac = 0.68 if cap_on else 0.78
            z = min(W * 0.86 / (x1 - x0), H * h_frac / (y1 - y0), cam.get("max_zoom", 1.35))
            z *= cam.get("zoom", 1.0)
            y_off = (30 / z) if cap_on else 0.0
            target = (when, ((x0 + x1) / 2, (y0 + y1) / 2 + y_off, z))
            if when <= keys[0][0] + 0.01:
                keys[0] = target
            else:
                keys.append(target)
        return keys

    def terminal_state(self, node, t):
        lines, typing = [], False
        for at, text in self.runs.get(node["id"], []):
            if t < at:
                break
            if text == "clear":
                lines = []
                continue
            clock = at
            for row in text.split("\n"):
                if t < clock:
                    typing = True
                    break
                if row.startswith(("$ ", "> ")):
                    n = int((t - clock) * node.get("speed", 38))
                    lines.append((row[:max(2, n)], "cmd"))
                    clock += len(row) / node.get("speed", 38) + 0.25
                    typing = n < len(row)
                else:
                    lines.append((row, "note" if row.startswith("#") else "out"))
                    clock += 0.12
        return lines, typing or int(t * 2) % 2 == 0

    def camera(self, t):
        pos = self.cameras[0][1]
        pos = (pos[0], pos[1], pos[2] * 0.93)          # opening push-in
        for start, target in self.cameras:
            if t < start:
                break
            p = M.in_out((t - start) / CAMERA_TIME)
            dist = math.hypot(target[0] - pos[0], target[1] - pos[1])
            dip = min(0.28, max(0.0, dist - 500) / 4000) * math.sin(math.pi * p)   # pull back on long trips
            pos = (pos[0] + (target[0] - pos[0]) * p, pos[1] + (target[1] - pos[1]) * p,
                   math.exp(math.log(pos[2]) * (1 - p) + math.log(target[2]) * p) * (1 - dip))
        return pos[0], pos[1], pos[2] * (1 + 0.025 * t / self.length)

    # ---- state ---------------------------------------------------------------
    def presence(self, nid, t):
        # Resolve the most recent show event, then only its following hide event.
        borns = [at for at in self.shows.get(nid, []) if at <= t]
        if not borns:
            return 0.0, 0.0
        born = max(borns)
        gone = next((at for at in sorted(self.hides.get(nid, [])) if at >= born), None)
        fade = 1.0 if gone is None or t < gone else 1 - M.smooth((t - gone) / 0.5)
        return fade, t - born

    def focus_level(self, nid, t):
        """0 = sharp, 1 = pushed back because something else is in the spotlight."""
        level = 0.0
        for start, spot in self.spots:
            if t < start:
                break
            target = 0.0 if spot is None or nid in spot else 1.0
            level += (target - level) * M.smooth((t - start) / 0.6)
        return level

    # ---- links ---------------------------------------------------------------
    def curve(self, link):
        a, b = self.nodes[link["from"]], self.nodes[link["to"]]

        def reach(node, ux, uy):
            x0, y0, x1, y1 = self._box(node["id"])
            cx, cy = node["at"]
            hw = max(x1 - cx, cx - x0)
            hh = (y1 - cy) if uy > 0 else (cy - y0)
            return min(hw / max(abs(ux), 1e-6), hh / max(abs(uy), 1e-6)) + 18

        (x0, y0), (x1, y1) = a["at"], b["at"]
        bend = link.get("bend", 0)
        d = math.hypot(x1 - x0, y1 - y0) or 1
        ux, uy = (x1 - x0) / d, (y1 - y0) / d
        mx, my = (x0 + x1) / 2 - uy * bend, (y0 + y1) / 2 + ux * bend
        e0 = math.hypot(mx - x0, my - y0) or 1
        e1 = math.hypot(mx - x1, my - y1) or 1
        r0 = reach(a, (mx - x0) / e0, (my - y0) / e0)
        r1 = reach(b, (mx - x1) / e1, (my - y1) / e1)
        p0 = (x0 + (mx - x0) / e0 * r0, y0 + (my - y0) / e0 * r0)
        p2 = (x1 + (mx - x1) / e1 * r1, y1 + (my - y1) / e1 * r1)
        s = np.linspace(0, 1, 80)[:, None]
        return (1 - s) ** 2 * np.array(p0) + 2 * (1 - s) * s * np.array((mx, my)) + s ** 2 * np.array(p2)

    def draw_lines(self, canvas, t, project):
        """Links, packets and highlight rings: crisp core plus a blurred glow."""
        h, w = canvas.shape[:2]
        z = project.zoom
        core = np.zeros((h, w, 4), np.uint8)
        accent, warm = self.theme["accent"], self.theme["accent2"]
        chips, used = [], False

        def stroke(pts, color, width, alpha):
            nonlocal used
            if len(pts) < 2 or alpha <= 0.01:
                return
            used = True
            ints = np.round(pts * 16).astype(np.int32)
            cv2.polylines(core, [ints], False, (*color, int(255 * alpha)), max(1, int(round(width * z))), cv2.LINE_AA, 4)

        def dot(p, color, radius, alpha=1.0):
            nonlocal used
            used = True
            cv2.circle(core, (int(p[0] * 16), int(p[1] * 16)), max(1, int(radius * z * 16)),
                       (*color, int(255 * alpha)), -1, cv2.LINE_AA, 4)

        light = bool(self.theme.get("light", False))
        for nid, node in self.nodes.items():
            if node["type"] != "link":
                continue
            fade, age = self.presence(nid, t)
            if not fade:
                continue
            fade *= 1 - 0.75 * self.focus_level(nid, t)
            pts = np.array([project(*p) for p in self.curve(node)], np.float64)
            grow = M.in_out(age / 0.9)
            n = max(2, int(grow * len(pts)))
            stroke(pts[:n], accent, 4, (0.82 if light else 0.5) * fade)
            if grow < 1:
                dot(pts[n - 1], accent if light else (255, 255, 255), 8, fade)
            else:
                a, b = pts[-6], pts[-1]
                ang = math.atan2(b[1] - a[1], b[0] - a[0])
                for side in (2.55, -2.55):
                    tip = np.array([b, b + 24 * z * np.array((math.cos(ang + side), math.sin(ang + side)))])
                    stroke(tip, accent, 4, (0.92 if light else 0.8) * fade)
            if node.get("label") and grow >= 1:
                chips.append((self.f.label(node["label"]), pts[len(pts) // 2], 0.62, fade))

        for nid, start, dur, label, reverse in self.sends:
            p = (t - start) / dur
            if not 0 <= p <= 1.35:
                continue
            link = self.nodes[nid]
            pts = np.array([project(*q) for q in self.curve(link)], np.float64)
            if reverse:
                pts = pts[::-1]
            if p <= 1:
                head = M.in_out(p) * (len(pts) - 1)
                i = int(head)
                here = pts[i] + (pts[min(i + 1, len(pts) - 1)] - pts[i]) * (head - i)
                for k in range(6):                                  # comet trail
                    lo, hi = max(0, i - (k + 1) * 4), max(1, i - k * 4 + 1)
                    stroke(pts[lo:hi], warm, 10 - k * 1.3, 1 - k * 0.17)
                dot(here, warm if light else (255, 244, 220), 12)
                if light:
                    dot(here, (255, 255, 255), 5)
                if label:
                    chips.append((self.f.chip(label, warm), here - np.array((0, 52 * z)), 1.0,
                                  min(1.0, p * 7, (1 - p) * 7 + 0.35)))
            else:                                                   # arrival ripple
                q = (p - 1) / 0.35
                cv2.circle(core, (int(pts[-1][0]), int(pts[-1][1])), int((14 + 70 * M.out_expo(q)) * z),
                           (*warm, int(220 * (1 - q))), max(1, int(4 * z)), cv2.LINE_AA)
                used = True

        for nid, start in self.marks:
            p = (t - start) / 2.2
            if not 0 <= p <= 1:
                continue
            x0, y0, x1, y1 = self._box(nid)
            c = project((x0 + x1) / 2, (y0 + y1) / 2)
            axes = (int((x1 - x0) * 0.64 * z), int((y1 - y0) * 0.6 * z))
            alpha = int(255 * min(1.0, (1 - p) * 3))
            cv2.ellipse(core, (int(c[0]), int(c[1])), axes, 0, -90, -90 + 360 * M.in_out(p * 1.8),
                        (*warm, alpha), max(2, int(5 * z)), cv2.LINE_AA)
            used = True

        if used and core[..., 3].any():
            bx, by, bw, bh = cv2.boundingRect(core[..., 3])
            bx, by = max(0, bx - 48) // 4 * 4, max(0, by - 48) // 4 * 4
            bw, bh = (min(w, bx + bw + 100) - bx) // 4 * 4, (min(h, by + bh + 100) - by) // 4 * 4
            core, canvas = core[by:by + bh, bx:bx + bw], canvas[by:by + bh, bx:bx + bw]
            small = cv2.resize(core, (bw // 4, bh // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
            glow = cv2.resize(cv2.GaussianBlur(small, (0, 0), 4), (bw, bh))
            sharp = core.astype(np.float32)
            base = canvas.astype(np.float32)
            ga = (glow[..., 3:] / 255.0) * (0.28 if light else 0.9)
            if light:
                base = base * (1 - ga) + glow[..., :3] * ga
            else:
                base += glow[..., :3] * ga
            a = sharp[..., 3:] / 255.0
            canvas[:] = np.clip(base * (1 - a) + sharp[..., :3] * a, 0, 255)
        return chips

    # ---- frame ---------------------------------------------------------------
    def frame(self, t, size, bg):
        cx, cy, zoom = self.camera(t)
        w, h = size
        k = w / W
        z = zoom * k

        def project(x, y):
            return np.array(((x - cx) * z + w / 2, (y - cy) * z + h / 2))

        project.zoom = z
        canvas = self.backdrop(t, size, bg, cx, cy, zoom)
        chips = self.draw_lines(canvas, t, project)

        active_beat = None
        for beat_index, (beat_start, beat_end, _audio) in enumerate(self.spans):
            if beat_start <= t <= beat_end:
                active_beat = beat_index
                break
        if active_beat is None:
            earlier = [i for i, (beat_start, _beat_end, _audio) in enumerate(self.spans) if beat_start <= t]
            active_beat = earlier[-1] if earlier else 0
        speech_start = self.spans[active_beat][0] if self.spans else 0.0
        speech_words = self.word_cues[active_beat] if active_beat < len(self.word_cues) else []
        speech_time = max(0.0, t - speech_start)

        for nid, node in self.nodes.items():
            kind = node["type"]
            if kind in ("link", "headline"):
                continue
            fade, age = self.presence(nid, t)
            if not fade:
                continue
            name = self.enter.get(nid, "rise")
            m = {"dx": 0, "dy": 0, "scale": 1.0, "alpha": 1.0, "blur": 0.0, "reveal": 1.0}
            m.update(M.ENTRANCES[name](age / M.ENTER_TIME))
            back = self.focus_level(nid, t)
            alpha = m["alpha"] * fade * (1 - 0.6 * back)
            if kind == "diagram":
                sprite = self.f.diagram(node, age, speech_words=speech_words, speech_time=speech_time, speech_offset=(t - age) - speech_start)
            elif kind == "image":
                sprite = self.f.image(node["asset"], node.get("size", 360))
            elif kind == "card":
                sprite = self.f.card(node, max(0, int((age - 0.5) / node.get("line_delay", 0.7)) + 1) if age > 0.5 else 0)
            elif kind == "terminal":
                sprite = self.f.terminal(node, *self.terminal_state(node, t))
            elif kind == "code":
                chars = min(len(node["text"]), int(max(0, age - 0.4) * node.get("speed", 32)))
                sprite = self.f.code(node, chars, chars < len(node["text"]) or int(t * 2) % 2 == 0)
            else:
                value = node["value"]
                if isinstance(value, (int, float)):
                    cur = value * M.out_expo((age - 0.2) / 1.8)
                    value = int(round(cur)) if isinstance(node["value"], int) else round(cur, 1)
                sprite = self.f.stat(node, value)
            x, y = node["at"]
            pos = project(x + m["dx"], y + m["dy"])
            blur = max(m["blur"], back)
            if blur > 0.02:
                blit(canvas, sprite.blurred(), *pos, z * m["scale"], alpha * min(1.0, blur), m["reveal"])
            if blur < 0.98:
                blit(canvas, sprite, *pos, z * m["scale"], alpha * (1 - blur), m["reveal"])
            if kind == "image" and node.get("label"):
                lab = self.f.label(node["label"], node.get("sublabel"))
                late = M.out_expo((age - 0.35) / 0.7)
                inner = lab.size[1] - 80
                below = project(x, y + sprite.size[1] / 2 + inner / 2 + 14 + 24 * (1 - late))
                blit(canvas, lab, *below, z, late * fade * (1 - 0.65 * back))

        for sprite, pos, scale, alpha in chips:
            blit(canvas, sprite, pos[0], pos[1], z * scale, alpha)
        self.overlay(canvas, t, k)
        return canvas

    def backdrop(self, t, size, bg, cx, cy, zoom):
        """Gradient (or plate image) plus a dot grid, each moving at its own depth."""
        w, h = size
        k = w / W
        plate_id = self.spec.get("plate")
        plate = self.f.plate(plate_id, size) if plate_id else None
        if plate is not None:
            key = ("platebig", plate_id)
            if key not in self.f.cache:
                s = max(2304 / plate.width, 1296 / plate.height)
                im = plate.resize((round(plate.width * s), round(plate.height * s)), Image.LANCZOS)
                arr = np.array(im)[:1296, :2304]
                arr = cv2.GaussianBlur(arr, (0, 0), 2.2).astype(np.float32)
                shade = np.array(self.theme["bg0"], np.float32)
                self.f.cache[key] = (arr * 0.5 + shade * 0.5).astype(np.uint8)
            bg = self.f.cache[key]
        bh, bw = bg.shape[:2]
        bz = 1 + (zoom - 1) * 0.12
        ox = min(max((cx - W / 2) * 0.07, -180), 180) + 10 * math.sin(t * 0.21)
        oy = min(max((cy - H / 2) * 0.07, -100), 100) + 8 * math.cos(t * 0.17)
        vw, vh = W / max(bz, 0.92), H / max(bz, 0.92)
        left = min(max((bw - vw) / 2 + ox, 0), bw - vw)
        top = min(max((bh - vh) / 2 + oy, 0), bh - vh)
        s = w / vw
        canvas = cv2.warpAffine(bg, np.float32([[s, 0, -left * s], [0, s, -top * s]]), (w, h),
                                flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        if self.meta.get("grid", True):
            depth = zoom ** 0.6
            gap = 96 * depth * k
            x0 = (-(cx * 0.45) * depth * k + w / 2) % gap
            y0 = (-(cy * 0.45) * depth * k + h / 2) % gap
            dots = canvas.copy()
            for x in np.arange(x0, w, gap):
                for y in np.arange(y0, h, gap):
                    cv2.circle(dots, (int(x * 16), int(y * 16)), int(2.2 * depth * k * 16), self.theme["dot"], -1, cv2.LINE_AA, 4)
            canvas = cv2.addWeighted(dots, 0.3, canvas, 0.7, 0)
        return canvas

    def overlay(self, canvas, t, k):
        """Screen-space headline words, chapter kicker and captions."""
        for nid, node in self.nodes.items():
            if node["type"] != "headline":
                continue
            fade, age = self.presence(nid, t)
            if not fade:
                continue
            size = node.get("size", 68)
            words = node["text"].split()
            sprites = [self.f.word(x, size, self.theme["text"]) for x in words]
            space = size * 0.28
            total = sum(s.size[0] for s in sprites) + space * (len(words) - 1)
            x = (W - total) / 2 if node.get("align", "center") == "center" else 96
            y = node.get("y", 118)
            for i, s in enumerate(sprites):
                p = (age - i * 0.09) / 0.7
                if p > 0:
                    blit(canvas, s, (x + s.size[0] / 2) * k, (y + 40 * (1 - M.out_expo(p))) * k, k,
                         M.smooth(p * 1.5) * fade)
                x += s.size[0] + space
        if self.spec.get("kicker"):
            s = self.f.word(self.spec["kicker"].upper(), 26, self.theme["accent"])
            p = M.out_expo((t - 0.4) / 1.0)
            blit(canvas, s, (64 + s.size[0] / 2) * k, 50 * k, k, p)
            cv2.line(canvas, (int(66 * k), int(74 * k)), (int((66 + 70 * p) * k), int(74 * k)),
                     self.theme["accent"], max(1, int(3 * k)), cv2.LINE_AA)
        step, total = self.spec.get("step"), self.meta.get("steps")
        if self.meta.get("progress_bar", False) and step and total:
            for i in range(total):
                x = W - 64 - (total - i) * 58
                fill = 1.0 if i < step - 1 else (M.out_expo((t - 0.6) / 1.2) if i == step - 1 else 0.0)
                cv2.line(canvas, (int(x * k), int(52 * k)), (int((x + 44) * k), int(52 * k)),
                         self.theme["dot"], max(1, int(6 * k)), cv2.LINE_AA)
                if fill > 0:
                    cv2.line(canvas, (int(x * k), int(52 * k)), (int((x + 44 * fill) * k), int(52 * k)),
                             self.theme["accent"], max(1, int(6 * k)), cv2.LINE_AA)
        if self.meta.get("captions", False):
            self.caption(canvas, t, k)

    def caption(self, canvas, t, k):
        for beat, (a, b, _) in zip(self.spec["beats"], self.spans):
            if not a <= t < b:
                continue
            f = font(36, "regular", self.meta.get("font"))
            rows = wrap(beat["say"], f, 1400)
            chunks = [rows[i:i + 2] for i in range(0, len(rows), 2)]
            n = min(len(chunks) - 1, int((t - a) / (b - a) * len(chunks)))
            key = ("caption", beat["say"], n)
            if key not in self.f.cache:
                from .gfx import Sprite, panel
                chunk = chunks[n]
                w = max(f.getlength(r) for r in chunk) + 56
                ph = 50 * len(chunk) + 22
                im, pad = panel(w, ph, self.theme, radius=18)
                im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
                d = ImageDraw.Draw(im)
                for i, row in enumerate(chunk):
                    d.text((pad + w / 2, pad + 36 + 50 * i), row, font=f, fill=self.theme["text"], anchor="mm")
                self.f.cache[key] = (Sprite(im, 1.0), ph)
            sprite, ph = self.f.cache[key]
            alpha = min(1.0, (t - a) / 0.18, (b - t) / 0.18)
            blit(canvas, sprite, W / 2 * k, (H - 34 - ph / 2) * k, k, alpha)
            return


class Video:
    def __init__(self, project, story, size):
        meta = story.get("meta", {})
        self.theme = THEMES[meta.get("theme", "porcelain")]
        self.factory = Factory(project, story, self.theme, meta.get("font"))
        self.tl = S.timeline(project, story)
        self.size = size
        self.bg = background(self.theme)
        self.chapters = [Chapter(spec, spans, length, self.factory, self.theme, meta)
                         for spec, (spans, length) in zip(story["chapters"], self.tl)]

    def frame(self, n, t):
        ch = self.chapters[n]
        img = ch.frame(t, self.size, self.bg)
        if n and t < M.TRANSITION_TIME:
            kind = ch.spec.get("transition", "auto")
            if kind == "auto":
                kind = M.TRANSITIONS[(n - 1) % len(M.TRANSITIONS)]
            prev = self.chapters[n - 1]
            key = ("last", n - 1, self.size)
            if key not in self.factory.cache:
                self.factory.cache[key] = prev.frame(prev.length, self.size, self.bg)
            img = M.transition(kind, self.factory.cache[key], img, t / M.TRANSITION_TIME)
        if n == 0 and t < 0.5:
            img = (img * M.smooth(t / 0.5)).astype(np.uint8)
        if n == len(self.chapters) - 1 and ch.length - t < 0.6:
            img = (img * M.smooth((ch.length - t) / 0.6)).astype(np.uint8)
        return img


def _prepare_word_sync(project, story):
    needs_sync = any(
        element.get("type") == "text" and element.get("sync")
        for chapter in story.get("chapters", [])
        for node in chapter.get("nodes", []) if node.get("type") == "diagram"
        for element in node.get("elements", [])
    )
    if needs_sync:
        voice.ensure_word_alignments(project, story)


def storyboard(project, story):
    """A contact sheet: one frame near the end of every beat."""
    _prepare_word_sync(project, story)
    v = Video(project, story, (640, 360))
    shots = [(ch.spec["id"], i, v.frame(n, max(a, b - 0.1)))
             for n, ch in enumerate(v.chapters) for i, (a, b, _) in enumerate(ch.spans)]
    cols = 3
    sheet = Image.new("RGB", (cols * 652 + 12, math.ceil(len(shots) / cols) * 404 + 12), (60, 60, 70))
    d = ImageDraw.Draw(sheet)
    for n, (cid, i, img) in enumerate(shots):
        x, y = 12 + n % cols * 652, 12 + n // cols * 404
        d.text((x, y), f"{cid} beat {i}", font=font(24), fill="white")
        sheet.paste(Image.fromarray(img), (x, y + 32))
    out = Path(project) / "out"
    out.mkdir(exist_ok=True)
    sheet.save(out / "storyboard.png")
    return out / "storyboard.png", v.factory


def _chapter_hash(ch, spans, size, fps, crf, meta, project=None, previous_hash=None):
    h = hashlib.sha256()
    assets = {}
    if project is not None:
        root = Path(project) / "assets"
        ids = {n.get("asset") for n in ch.nodes.values() if n.get("type") == "image"}
        if ch.spec.get("plate"):
            ids.add(ch.spec["plate"])
        for aid in sorted(x for x in ids if x):
            path = root / f"{aid}.png"
            if path.is_file():
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                assets[aid] = digest
            else:
                assets[aid] = "missing"
    alignments = {}
    if project is not None:
        for index, _beat in enumerate(ch.spec.get("beats", [])):
            path = Path(project) / "voice" / f"{ch.spec['id']}_{index:02d}.words.json"
            if path.is_file():
                alignments[index] = hashlib.sha256(path.read_bytes()).hexdigest()
    key = ["techtoon-render-v3", ch.spec,
           [(round(a, 4), round(b, 4), str(p) if p else None) for a, b, p in spans],
           list(size), int(fps), int(crf), assets, alignments, previous_hash,
           {k: meta.get(k) for k in ("theme", "captions", "progress_bar", "grid", "font", "steps", "topic_badge", "title")}]
    h.update(json.dumps(key, sort_keys=True, default=str).encode("utf-8"))
    return h.hexdigest()


def _encode(video, idx, fps, part, crf, ch_hash=None):
    ch = video.chapters[idx]
    n = round(ch.length * fps)
    tmp = part.with_name(part.stem + ".tmp.mp4")
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{video.size[0]}x{video.size[1]}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
         "-preset", "veryfast", "-crf", str(crf), "-threads", "1", "-pix_fmt", "yuv420p", str(tmp)],
        stdin=subprocess.PIPE)
    for i in range(n):
        proc.stdin.write(video.frame(idx, i / fps).tobytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg failed")
    tmp.replace(part)
    if ch_hash:
        part.with_name(part.name + ".hash").write_text(ch_hash, encoding="utf-8")
    print(f"chapter {ch.spec['id']}: {n} frames done", flush=True)


def _worker(args):
    project, story, size, idx, fps, part, crf, ch_hash = args
    cv2.setNumThreads(1)
    _encode(Video(project, story, size), idx, fps, part, crf, ch_hash)


def append_clip(main, clip, out, fps, size):
    """Concatenate an outro MP4 onto the rendered video, normalizing video geometry and stereo -14 LUFS audio."""
    w, h = size
    has_audio = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(clip)],
        capture_output=True, text=True,
    ).stdout.strip()
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(main), "-i", str(clip)]
    if has_audio:
        a1 = "[1:a]aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=-14:TP=-1.5:LRA=11[a1];"
    else:
        dur = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(clip)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        cmd += ["-f", "lavfi", "-t", dur, "-i", "anullsrc=r=48000:cl=stereo"]
        a1 = "[2:a]aresample=48000,aformat=channel_layouts=stereo[a1];"
    graph = (
        f"[0:v]scale={w}:{h},fps={fps},setsar=1,format=yuv420p[v0];"
        f"[1:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,fps={fps},setsar=1,format=yuv420p[v1];"
        f"[0:a]aresample=48000,aformat=channel_layouts=stereo[a0];"
        f"{a1}[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
    )
    cmd += ["-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
            "-threads", "2", "-crf", "18", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)


def verify_youtube_output(path, size, fps, expect_audio=True):
    """Fail the render if the encoded MP4 does not match the requested delivery profile."""
    from fractions import Fraction

    path = Path(path)
    if not path.is_file() or path.stat().st_size < 1000:
        raise RuntimeError(f"Render output is missing or unexpectedly small: {path}")
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    payload = json.loads(probe.stdout)
    streams = payload.get("streams", [])
    video = next((item for item in streams if item.get("codec_type") == "video"), None)
    audio_stream = next((item for item in streams if item.get("codec_type") == "audio"), None)
    if video is None:
        raise RuntimeError("Final MP4 has no video stream")
    actual_fps = float(Fraction(video.get("r_frame_rate", "0/1")))
    if (int(video.get("width", 0)), int(video.get("height", 0))) != tuple(size):
        raise RuntimeError(f"Encoded resolution mismatch: expected {size}, got {(video.get('width'), video.get('height'))}")
    if abs(actual_fps - float(fps)) > 0.01:
        raise RuntimeError(f"Encoded frame-rate mismatch: expected {fps}, got {actual_fps}")
    if video.get("codec_name") != "h264":
        raise RuntimeError(f"Expected H.264 video, got {video.get('codec_name')}")
    if expect_audio and (audio_stream is None or audio_stream.get("codec_name") != "aac"):
        raise RuntimeError("Expected an AAC audio stream in the final MP4")
    return {"resolution": f"{size[0]}x{size[1]}", "fps": actual_fps,
            "video_codec": video.get("codec_name"),
            "audio_codec": audio_stream.get("codec_name") if audio_stream else None,
            "duration": float(payload.get("format", {}).get("duration", 0.0))}


def render(project, story, draft=False, only=None, jobs=None, crf=20, size=None, fps=None, force=False, outro_video=None, work_dir=None):
    meta = story.get("meta", {})
    fps = fps or (15 if draft else int(meta.get("fps", 30)))
    if size is None:
        if meta.get("resolution"):
            size = tuple(int(x) for x in meta["resolution"])
        else:
            size = (960, 540) if draft else (W, H)
    _prepare_word_sync(project, story)
    v = Video(project, story, size)
    out = Path(project) / "out"
    scratch_root = Path(work_dir).expanduser().resolve() if work_dir else out
    parts_dir = scratch_root / Path(project).resolve().name / ("parts_draft" if draft else f"parts_{size[0]}x{size[1]}")
    parts_dir.mkdir(parents=True, exist_ok=True)
    parts, counts, todo = [], [], []
    previous_hash = None
    selected_index = next((i for i, ch in enumerate(v.chapters) if ch.spec["id"] == only), None) if only else None
    if only and selected_index is None:
        raise SystemExit(f"Unknown chapter id for --chapter: {only}")
    for idx, ch in enumerate(v.chapters):
        cid = ch.spec["id"]
        part = parts_dir / f"{cid}.mp4"
        parts.append(part)
        counts.append(round(ch.length * fps))
        ch_hash = _chapter_hash(ch, v.tl[idx][0], size, fps, crf, meta, project=project, previous_hash=previous_hash)
        previous_hash = ch_hash
        hp = part.with_name(part.name + ".hash")
        if only and idx < selected_index:
            if not part.is_file():
                raise SystemExit(f"--chapter needs preceding chapters rendered first ({part.name} is missing)")
            if not hp.is_file() or hp.read_text(encoding="utf-8").strip() != ch_hash:
                raise SystemExit(f"Previous chapter {cid} is stale; render preceding chapters before --chapter {only}.")
            continue
        if not force and part.is_file() and part.stat().st_size > 1000 and hp.is_file() and hp.read_text(encoding="utf-8").strip() == ch_hash:
            print(f"chapter {cid}: cached", flush=True)
            continue
        todo.append((str(project), story, size, idx, fps, part, crf, ch_hash))
    todo.sort(key=lambda a: -counts[a[3]])                 # longest first keeps workers busy
    jobs = max(1, int(jobs or 1))
    if todo:
        with ProcessPoolExecutor(max_workers=min(jobs, max(1, len(todo))), mp_context=multiprocessing.get_context("spawn")) as pool:
            list(pool.map(_worker, todo))
    for nid in (n for ch in v.chapters for n in ch.nodes.values() if n["type"] == "image"):
        v.factory.image(nid["asset"], nid.get("size", 360))      # records placeholder use
    tl = v.tl
    factory = v.factory
    del v
    import gc; gc.collect()
    listing = parts_dir / "list.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    tag = "_draft" if draft else (f"_{size[1]}p" if size != (W, H) else "")
    name = Path(project).resolve().name + tag + ".mp4"
    mix_wav = parts_dir / "mix.wav"
    audio_info = audio.build(story, tl, counts, fps, mix_wav, project=project)
    outro = outro_video if outro_video is not None else meta.get("outro_video")
    if outro in (False, "", "none", "off"):
        outro = None
    outro_path = None
    if outro and not only:
        cand = Path(outro)
        outro_path = (cand if cand.is_absolute() else Path(project) / cand).resolve()
        if not outro_path.is_file():
            raise SystemExit(f"outro_video not found: {outro_path}")
    target = (parts_dir / "body.mp4") if outro_path else (out / name)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing)]
    if audio_info["has_audio"]:
        cmd += ["-i", str(mix_wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy"]
        if audio_info["has_voice"]:
            stats = audio.measure_loudnorm(mix_wav)
            cmd += ["-af", audio.loudnorm_expr(stats)]
        cmd += ["-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    else:
        cmd += ["-c:v", "copy"]
    cmd += ["-movflags", "+faststart", str(target)]
    subprocess.run(cmd, check=True)
    final_path = out / name
    if outro_path:
        append_clip(target, outro_path, final_path, fps, size)
    qa = verify_youtube_output(final_path, size, fps, expect_audio=audio_info["has_audio"])
    print(f"output QA: {qa['resolution']} @ {qa['fps']:.2f} fps, {qa['video_codec']}, "
          f"audio={qa['audio_codec'] or 'none'}, {qa['duration']:.2f}s", flush=True)
    return final_path, factory
