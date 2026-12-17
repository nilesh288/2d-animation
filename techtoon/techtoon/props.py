"""Engine-drawn 2D props (flat 2.5D vector style) with parts, screens and animation states.

Every prop is drawn in its own design units, supersampled 2x, then reduced for crisp edges.
A prop is a function draw(c, st, ph) where c is a Cv canvas, st the (merged, quantised) state
and ph the idle-animation phases it asked for. Props never touch the disk, so they cost no
Google Flow images.
"""
import json
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .gfx import font


# ----------------------------------------------------------------------------- toolkit
def rgba(c, a=255):
    return (c[0], c[1], c[2], c[3] if len(c) > 3 else a)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def lighten(c, t):
    return mix(c, (255, 255, 255), t)


def darken(c, t):
    return mix(c, (8, 12, 28), t)


class Cv:
    """Supersampled RGBA canvas addressed in design units (y down)."""

    def __init__(self, w, h, k, theme):
        self.w, self.h, self.k, self.theme = w, h, k, theme
        self.im = Image.new("RGBA", (max(2, int(w * k)), max(2, int(h * k))), (0, 0, 0, 0))
        self.P = palette(theme)

    # -- low level
    def _paste(self, mask, x0, y0, fill, alpha=1.0):
        """Composite `fill` through `mask` (L image) at pixel x0,y0. fill = colour or gradient."""
        mw, mh = mask.size
        if isinstance(fill, tuple) and len(fill) == 3 and isinstance(fill[0], str):      # ("v"|"h", c1, c2)
            mode, c1, c2 = fill
            n = mh if mode == "v" else mw
            ramp = np.linspace(0, 1, n, dtype=np.float32)[:, None]
            col = np.array(c1[:3], np.float32) * (1 - ramp) + np.array(c2[:3], np.float32) * ramp
            arr = np.repeat(col[:, None, :], mw, axis=1) if mode == "v" else np.repeat(col[None, :, :], mh, axis=0)
            layer = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
            a0 = (c1[3] if len(c1) > 3 else 255)
        else:
            layer = Image.new("RGBA", (mw, mh), rgba(fill))
            a0 = rgba(fill)[3]
        m = np.asarray(mask, np.float32) * (a0 / 255.0) * alpha
        layer.putalpha(Image.fromarray(np.clip(m, 0, 255).astype(np.uint8)))
        W, H = self.im.size
        if x0 < 0 or y0 < 0 or x0 + mw > W or y0 + mh > H:                              # clip
            cx0, cy0 = max(0, x0), max(0, y0)
            cx1, cy1 = min(W, x0 + mw), min(H, y0 + mh)
            if cx1 <= cx0 or cy1 <= cy0:
                return
            layer = layer.crop((cx0 - x0, cy0 - y0, cx1 - x0, cy1 - y0))
            x0, y0 = cx0, cy0
        self.im.alpha_composite(layer, (x0, y0))

    def _shape(self, bbox, painter, fill, alpha=1.0, blur=0.0):
        k = self.k
        pad = int(blur * k * 3) + 3
        X0, Y0 = int(bbox[0] * k) - pad, int(bbox[1] * k) - pad
        X1, Y1 = int(math.ceil(bbox[2] * k)) + pad, int(math.ceil(bbox[3] * k)) + pad
        m = Image.new("L", (max(1, X1 - X0), max(1, Y1 - Y0)), 0)
        painter(ImageDraw.Draw(m), lambda x, y: ((x * k - X0), (y * k - Y0)), k)
        if blur:
            m = m.filter(ImageFilter.GaussianBlur(blur * k))
        self._paste(m, X0, Y0, fill, alpha)

    # -- shapes
    def rrect(self, x, y, w, h, r, fill, stroke=None, sw=2, alpha=1.0, blur=0.0):
        if w <= 0.01 or h <= 0.01:
            return

        def paint(d, p, k, ):
            a, b = p(x, y), p(x + w, y + h)
            d.rounded_rectangle((a[0], a[1], max(a[0], b[0] - 1), max(a[1], b[1] - 1)), max(0, min(r, w / 2, h / 2)) * k, fill=255)
        self._shape((x, y, x + w, y + h), paint, fill, alpha, blur)
        if stroke is not None:
            self.rrect_line(x, y, w, h, r, stroke, sw)

    def rrect_line(self, x, y, w, h, r, color, sw=2, alpha=1.0):
        def paint(d, p, k):
            a, b = p(x, y), p(x + w, y + h)
            d.rounded_rectangle((a[0], a[1], max(a[0], b[0] - 1), max(a[1], b[1] - 1)), max(0, min(r, w / 2, h / 2)) * k, outline=255, width=max(1, int(sw * k)))
        self._shape((x - sw, y - sw, x + w + sw, y + h + sw), paint, color, alpha)

    def ellipse(self, cx, cy, rx, ry, fill, stroke=None, sw=2, alpha=1.0, blur=0.0):
        def paint(d, p, k):
            a, b = p(cx - rx, cy - ry), p(cx + rx, cy + ry)
            d.ellipse((a[0], a[1], max(a[0], b[0] - 1), max(a[1], b[1] - 1)), fill=255)
        self._shape((cx - rx, cy - ry, cx + rx, cy + ry), paint, fill, alpha, blur)
        if stroke is not None:
            def line(d, p, k):
                a, b = p(cx - rx, cy - ry), p(cx + rx, cy + ry)
                d.ellipse((a[0], a[1], max(a[0], b[0] - 1), max(a[1], b[1] - 1)), outline=255, width=max(1, int(sw * k)))
            self._shape((cx - rx - sw, cy - ry - sw, cx + rx + sw, cy + ry + sw), line, stroke, alpha)

    def poly(self, pts, fill, alpha=1.0, blur=0.0):
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]

        def paint(d, p, k):
            d.polygon([p(*q) for q in pts], fill=255)
        self._shape((min(xs), min(ys), max(xs), max(ys)), paint, fill, alpha, blur)

    def line(self, pts, width, fill, alpha=1.0, cap=True):
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]

        def paint(d, p, k):
            q = [p(*a) for a in pts]
            d.line(q, fill=255, width=max(1, int(width * k)), joint="curve")
            if cap:
                r = width * k / 2
                for a in (q[0], q[-1]):
                    d.ellipse((a[0] - r, a[1] - r, a[0] + r, a[1] + r), fill=255)
        self._shape((min(xs) - width, min(ys) - width, max(xs) + width, max(ys) + width), paint, fill, alpha)

    def arc(self, cx, cy, r, a0, a1, width, fill, alpha=1.0):
        pts = [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
               for a in np.linspace(a0, a1, max(8, int(abs(a1 - a0) / 4)))]
        self.line(pts, width, fill, alpha)

    def text(self, x, y, s, size, fill, anchor="la", style="bold", alpha=1.0):
        if not s:
            return
        f = font(max(6, int(size * self.k)), style)
        probe = Image.new("L", (4, 4))
        l, t, r, b = ImageDraw.Draw(probe).textbbox((0, 0), s, font=f, anchor=anchor)
        w, h = r - l + 8, b - t + 8

        def paint(d, p, k):
            d.text((4 - l, 4 - t), s, font=f, fill=255, anchor=anchor)
        m = Image.new("L", (w, h), 0)
        paint(ImageDraw.Draw(m), None, None)
        self._paste(m, int(x * self.k) + l - 4, int(y * self.k) + t - 4, fill, alpha)

    def text_w(self, s, size, style="bold"):
        return font(max(6, int(size * self.k)), style).getlength(s) / self.k

    def shadow(self, x, y, w, h, r=24, strength=0.22, blur=14, dy=14):
        self.rrect(x, y + dy, w, h, r, (12, 18, 40), alpha=strength, blur=blur)

    def slab(self, x, y, w, h, r, top, side=None, depth=14, outline=None):
        """Draw a rounded object face; Pulse2Pixel can flatten the default 2.5D slab."""
        face = ("v", *top) if isinstance(top[0], tuple) else top
        if self.theme.get("flat_props", False):
            self.rrect(x, y, w, h, r, face)
            edge = outline or self.theme.get("prop_edge", (222, 232, 246))
            self.rrect_line(x, y, w, h, r, edge, 2.5)
            return
        side = side or darken(top[0] if isinstance(top[0], tuple) else top, 0.30)
        self.rrect(x, y + depth, w, h, r, side)
        self.rrect(x, y, w, h, r, face)
        self.rrect(x + 2, y + 2, w - 4, max(3, h * 0.10), r, (255, 255, 255, 70))
        if outline:
            self.rrect_line(x, y, w, h, r, outline, 2)

    def finish(self, out_px_w, out_px_h):
        return self.im.resize((max(1, int(out_px_w)), max(1, int(out_px_h))), Image.LANCZOS)


def palette(theme):
    light = theme.get("light", True)
    acc, acc2 = tuple(theme["accent"][:3]), tuple(theme["accent2"][:3])
    return dict(
        light=light, acc=acc, acc2=acc2,
        ink=(15, 23, 42), ink2=(51, 65, 85), muted=(100, 116, 139),
        body=((244, 247, 252), (206, 216, 232)) if light else ((92, 108, 160), (58, 70, 120)),
        edge=(148, 163, 184) if light else (120, 136, 200),
        dark=((51, 65, 85), (22, 30, 52)),
        darkflat=(30, 41, 59), screen=(10, 16, 34),
        ok=(22, 163, 74), bad=(220, 38, 38), warn=(245, 158, 11), cyan=(6, 182, 212),
        white=(255, 255, 255), gold=((252, 211, 77), (217, 119, 6)),
        blue=((96, 140, 255), (37, 80, 220)),
        green=tuple(theme.get("green", (22, 163, 74))),
        coral=tuple(theme.get("coral", (220, 38, 38))),
        cyan=tuple(theme.get("cyan", (6, 182, 212))),
        terminal_bg=tuple(theme.get("terminal_bg", (9, 13, 26))),
        terminal_text=tuple(theme.get("terminal_text", (203, 213, 225))),
        terminal_muted=tuple(theme.get("terminal_muted", (116, 129, 154))),
        terminal_prompt=tuple(theme.get("terminal_prompt", theme["accent"])),
        terminal_error=tuple(theme.get("terminal_error", (220, 38, 38))),
        terminal_success=tuple(theme.get("terminal_success", (22, 163, 74))),
        syntax_keyword=tuple(theme.get("syntax_keyword", (167, 139, 250))),
        syntax_string=tuple(theme.get("syntax_string", (134, 239, 172))),
        syntax_number=tuple(theme.get("syntax_number", (253, 186, 116))),
        syntax_comment=tuple(theme.get("syntax_comment", (148, 163, 184))),
    )


# ----------------------------------------------------------------------------- screens
def screen(c, x, y, w, h, st, ph):
    """Draw whatever is on a display into rect (x, y, w, h). st: app, page, url, load, secure, type, lines..."""
    P = c.P
    app = st.get("app", "off")
    r = min(w, h) * 0.04
    if app == "off":
        c.rrect(x, y, w, h, r, ("v", (18, 26, 48), (8, 12, 28)))
        return
    if app == "browser":
        c.rrect(x, y, w, h, r, (248, 250, 253))
        bar = h * 0.15
        c.rrect(x, y, w, bar, r, ("v", (226, 232, 241), (214, 222, 234)))
        c.rrect(x, y + bar - r, w, r, 0, (214, 222, 234))
        for i, col in enumerate(((244, 114, 109), (250, 204, 80), (88, 204, 112))):
            c.ellipse(x + w * 0.035 + i * w * 0.032, y + bar * 0.32, w * 0.0105, w * 0.0105, col)
        ux, uw = x + w * 0.035, w * 0.93
        c.rrect(ux, y + bar * 0.52, uw, bar * 0.40, bar * 0.2, (255, 255, 255), stroke=(203, 213, 225), sw=1)
        url = st.get("url", "")
        n = int(round(len(url) * float(st.get("type", 1.0))))
        sec = st.get("secure", None)
        tx = ux + uw * 0.035
        if sec is not None and n > 0:
            lw = bar * 0.15
            lx, ly = tx, y + bar * 0.72
            col = P["ok"] if sec else (148, 163, 184)
            c.rrect(lx, ly - lw * 0.1, lw * 1.0, lw * 0.85, lw * 0.15, col)
            c.arc(lx + lw * 0.5, ly - lw * 0.1, lw * 0.34, 180, 360 if sec else 320, max(1.5, lw * 0.16), col)
            tx += lw * 1.6
        c.text(tx, y + bar * 0.72, url[:n], bar * 0.31, (30, 41, 59), anchor="lm", style="regular")
        load = st.get("load", None)
        py = y + bar
        if load is not None and load < 1:
            c.rrect(x, py - 2, w * float(load), 4, 0, P["acc"])
        page = st.get("page", "none")
        cx0, cy0, cw, ch_ = x, py, w, h - bar
        if page == "search":
            dots = ((66, 133, 244), (234, 67, 53), (251, 188, 5), (52, 168, 83))
            for i, col in enumerate(dots):
                c.ellipse(cx0 + cw / 2 + (i - 1.5) * cw * 0.075, cy0 + ch_ * 0.30, cw * 0.028, cw * 0.028, col)
            c.rrect(cx0 + cw * 0.22, cy0 + ch_ * 0.46, cw * 0.56, ch_ * 0.12, ch_ * 0.06, (255, 255, 255), stroke=(203, 213, 225), sw=1.5)
            c.ellipse(cx0 + cw * 0.26, cy0 + ch_ * 0.52, ch_ * 0.022, ch_ * 0.022, (255, 255, 255), stroke=(100, 116, 139), sw=2)
            c.line([(cx0 + cw * 0.268, cy0 + ch_ * 0.536), (cx0 + cw * 0.28, cy0 + ch_ * 0.55)], 2.5, (100, 116, 139))
        elif page == "skeleton":
            for i in range(5):
                c.rrect(cx0 + cw * 0.08, cy0 + ch_ * (0.12 + i * 0.16), cw * (0.84 - (i % 3) * 0.18), ch_ * 0.07, 6, (226, 232, 240))
        elif page == "site":
            c.rrect(cx0 + cw * 0.06, cy0 + ch_ * 0.08, cw * 0.88, ch_ * 0.34, 12, ("h", P["blue"][0], P["blue"][1]))
            c.rrect(cx0 + cw * 0.10, cy0 + ch_ * 0.16, cw * 0.38, ch_ * 0.07, 6, (255, 255, 255, 230))
            c.rrect(cx0 + cw * 0.10, cy0 + ch_ * 0.28, cw * 0.26, ch_ * 0.05, 5, (255, 255, 255, 150))
            for i in range(3):
                c.rrect(cx0 + cw * (0.06 + i * 0.30), cy0 + ch_ * 0.50, cw * 0.28, ch_ * 0.40, 10, (255, 255, 255), stroke=(226, 232, 240), sw=1.5)
                c.rrect(cx0 + cw * (0.085 + i * 0.30), cy0 + ch_ * 0.55, cw * 0.23, ch_ * 0.16, 7, (199, 210, 254) if i != 1 else (186, 230, 253))
                c.rrect(cx0 + cw * (0.085 + i * 0.30), cy0 + ch_ * 0.76, cw * 0.18, ch_ * 0.04, 4, (203, 213, 225))
                c.rrect(cx0 + cw * (0.085 + i * 0.30), cy0 + ch_ * 0.83, cw * 0.12, ch_ * 0.04, 4, (226, 232, 240))
        elif page == "error":
            c.ellipse(cx0 + cw / 2, cy0 + ch_ * 0.40, ch_ * 0.14, ch_ * 0.14, (254, 226, 226), stroke=P["bad"], sw=4)
            c.line([(cx0 + cw / 2, cy0 + ch_ * 0.33), (cx0 + cw / 2, cy0 + ch_ * 0.43)], 5, P["bad"])
            c.ellipse(cx0 + cw / 2, cy0 + ch_ * 0.48, 3.5, 3.5, P["bad"])
            c.rrect(cx0 + cw * 0.30, cy0 + ch_ * 0.64, cw * 0.40, ch_ * 0.05, 5, (226, 232, 240))
        return
    if app == "terminal":
        c.rrect(x, y, w, h, r, ("v", P["terminal_bg"], (5, 10, 22)))
        lines = st.get("lines", [])
        tot = sum(len(s) for s in lines) or 1
        shown = int(round(tot * float(st.get("type", 1.0))))
        fs = h * 0.075
        yy = y + h * 0.08
        for s in lines:
            if shown <= 0:
                break
            part = s[:shown]
            shown -= len(s)
            cmd = s.startswith("$")
            if s.startswith("#") or s.startswith("WARNING:"):
                color = P["terminal_muted"] if s.startswith("#") else P["warn"]
            elif "error" in s.lower() or "failed" in s.lower():
                color = P["terminal_error"]
            elif "success" in s.lower() or "complete" in s.lower():
                color = P["terminal_success"]
            else:
                color = P["terminal_prompt"] if cmd else P["terminal_text"]
            c.text(x + w * 0.04, yy, part, fs, color, anchor="la", style="mono")
            yy += fs * 1.55
        if ph.get("cursor", 1):
            c.rrect(x + w * 0.04, yy, fs * 0.55, fs * 1.05, 2, P["acc2"])
        return
    if app == "code":
        c.rrect(x, y, w, h, r, ("v", (24, 32, 56), (12, 18, 38)))
        cols = (P["terminal_prompt"], P["syntax_keyword"], P["syntax_number"], P["syntax_string"], P["syntax_comment"])
        for i in range(9):
            indent = (0, 1, 1, 2, 2, 1, 0, 1, 0)[i]
            c.text(x + w * 0.035, y + h * (0.10 + i * 0.095), str(i + 1), h * 0.045, P["terminal_muted"], anchor="lm", style="mono")
            xx = x + w * (0.10 + indent * 0.06)
            for j, seg in enumerate((0.16, 0.22, 0.12)[: 2 + (i % 2)]):
                c.rrect(xx, y + h * (0.10 + i * 0.095) - h * 0.016, w * seg, h * 0.032, 4, cols[(i + j * 2) % 5])
                xx += w * (seg + 0.03)
        return
    if app == "files":
        c.rrect(x, y, w, h, r, (248, 250, 253))
        for i in range(6):
            fx, fy = x + w * (0.10 + (i % 3) * 0.30), y + h * (0.14 + (i // 3) * 0.42)
            c.rrect(fx, fy + h * 0.04, w * 0.22, h * 0.24, 8, P["warn"] if i % 2 else P["acc"])
            c.rrect(fx, fy, w * 0.09, h * 0.06, 5, P["warn"] if i % 2 else P["acc"])
            c.rrect(fx, fy + h * 0.10, w * 0.22, h * 0.18, 8, lighten(P["warn"] if i % 2 else P["acc"], 0.25))
            c.rrect(fx, fy + h * 0.33, w * 0.16, h * 0.035, 4, (203, 213, 225))
        return
    if app == "chat":
        c.rrect(x, y, w, h, r, (248, 250, 253))
        for i, (side, ww) in enumerate((("l", 0.5), ("r", 0.42), ("l", 0.36), ("r", 0.5))):
            bx = x + w * (0.06 if side == "l" else 0.94 - ww)
            c.rrect(bx, y + h * (0.08 + i * 0.22), w * ww, h * 0.15, h * 0.05, P["acc"] if side == "r" else (226, 232, 240))
        return
    if app == "login":
        c.rrect(x, y, w, h, r, ("v", (226, 234, 250), (199, 210, 254)))
        c.rrect(x + w * 0.24, y + h * 0.16, w * 0.52, h * 0.68, 16, (255, 255, 255))
        c.ellipse(x + w / 2, y + h * 0.30, h * 0.075, h * 0.075, P["acc"])
        c.rrect(x + w * 0.30, y + h * 0.46, w * 0.40, h * 0.085, 8, (241, 245, 249), stroke=(203, 213, 225), sw=1)
        c.rrect(x + w * 0.30, y + h * 0.60, w * 0.40, h * 0.085, 8, (241, 245, 249), stroke=(203, 213, 225), sw=1)
        for i in range(int(st.get("dots", 4))):
            c.ellipse(x + w * (0.34 + i * 0.045), y + h * 0.6425, h * 0.014, h * 0.014, P["ink2"])
        c.rrect(x + w * 0.30, y + h * 0.74, w * 0.40, h * 0.07, 8, P["acc"])
        return
    c.rrect(x, y, w, h, r, ("v", (30, 41, 80), (12, 18, 44)))            # "blank" / default glow


# ----------------------------------------------------------------------------- devices
def _screen_surface(w, h, st, ph, c0, k):
    """Draw a screen into its own small canvas so a half-open lid can squash it."""
    s = Cv(w, h, k, c0.theme)
    screen(s, 0, 0, w, h, st, ph)
    return s.im


def p_laptop(c, st, ph):
    P = c.P
    c.ellipse(500, 668, 470, 26, (12, 18, 40), alpha=0.20, blur=10)
    lid = max(0.0, min(1.0, float(st.get("lid", 1.0))))
    # base (keyboard deck)
    c.slab(40, 590, 920, 56, 26, ((226, 233, 245), (190, 202, 224)), (120, 134, 162), depth=14)
    c.rrect(380, 598, 240, 14, 7, (160, 174, 200))                         # thumb notch
    for i in range(3):
        c.rrect(120 + i * 6, 622 + i * 0, 1, 1, 0, (0, 0, 0, 0))
    lh = 520 * max(0.07, lid)
    top = 590 - lh
    c.rrect(130, top, 740, lh + 6, 28, ("v", P["dark"][0], P["dark"][1]))
    c.rrect(130, top, 740, 6, 3, (255, 255, 255, 40))
    if lid > 0.35:
        inner_h = lh - 52
        surf = _screen_surface(670, 468, st.get("screen", {}), ph, c, c.k)
        surf = surf.resize((max(1, int(670 * c.k)), max(1, int(inner_h * c.k))), Image.LANCZOS)
        c.im.alpha_composite(surf, (int(165 * c.k), int((top + 26) * c.k)))
        if st.get("glow", 1):
            c.rrect(165, top + 26, 670, inner_h, 10, (255, 255, 255, 14))
        c.ellipse(500, top + 14, 4, 4, (71, 85, 105))                       # camera
    c.rrect(40, 580, 920, 12, 6, ("v", (236, 241, 250), (214, 222, 236)))   # hinge line


def p_desktop(c, st, ph):
    P = c.P
    c.ellipse(500, 770, 300, 22, (12, 18, 40), alpha=0.20, blur=10)
    c.slab(330, 730, 340, 36, 18, ((226, 233, 245), (178, 190, 214)), (100, 114, 142), depth=10)
    c.rrect(440, 560, 120, 180, 10, ("h", (170, 182, 206), (214, 222, 236)))
    c.slab(60, 40, 880, 540, 34, P["dark"], (14, 20, 38), depth=14)
    surf = _screen_surface(810, 470, st.get("screen", {}), ph, c, c.k)
    c.im.alpha_composite(surf, (int(95 * c.k), int(75 * c.k)))
    c.rrect(95, 75, 810, 470, 10, (255, 255, 255, 12))
    c.ellipse(500, 560, 6, 6, (71, 85, 105))


def p_phone(c, st, ph):
    P = c.P
    c.ellipse(240, 892, 170, 14, (12, 18, 40), alpha=0.2, blur=8)
    c.slab(30, 20, 420, 850, 70, P["dark"], (14, 20, 38), depth=12)
    surf = _screen_surface(366, 760, st.get("screen", {}), ph, c, c.k)
    mask = Image.new("L", surf.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, surf.size[0] - 1, surf.size[1] - 1), int(46 * c.k), fill=255)
    surf.putalpha(Image.fromarray((np.asarray(surf.getchannel("A"), np.float32) * np.asarray(mask, np.float32) / 255).astype(np.uint8)))
    c.im.alpha_composite(surf, (int(57 * c.k), int(60 * c.k)))
    c.rrect(185, 38, 110, 16, 8, (8, 12, 28))


def p_browser(c, st, ph):
    c.rrect(30, 40, 940, 650, 30, (12, 18, 40), alpha=0.18, blur=16, )
    c.rrect(40, 30, 920, 640, 26, (244, 247, 252))
    s = dict(st.get("screen", {})) if st.get("screen") else dict(st)
    s.setdefault("app", "browser")
    surf = _screen_surface(920, 640, s, ph, c, c.k)
    mask = Image.new("L", surf.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, surf.size[0] - 1, surf.size[1] - 1), int(26 * c.k), fill=255)
    surf.putalpha(Image.fromarray((np.asarray(surf.getchannel("A"), np.float32) * np.asarray(mask, np.float32) / 255).astype(np.uint8)))
    c.im.alpha_composite(surf, (int(40 * c.k), int(30 * c.k)))
    c.rrect_line(40, 30, 920, 640, 26, (148, 163, 184), 2)


# ----------------------------------------------------------------------------- infrastructure
def led(c, x, y, r, color, on=True):
    if on:
        c.ellipse(x, y, r * 2.4, r * 2.4, color, alpha=0.22, blur=r * 0.8)
        c.ellipse(x, y, r, r, color)
        c.ellipse(x - r * 0.25, y - r * 0.3, r * 0.35, r * 0.3, (255, 255, 255, 160))
    else:
        c.ellipse(x, y, r, r, (71, 85, 105))


def p_server(c, st, ph):
    P = c.P
    c.ellipse(310, 786, 280, 20, (12, 18, 40), alpha=0.22, blur=10)
    active = int(st.get("active", -1))
    for i in range(3):
        y = 30 + i * 250
        c.slab(20, y, 580, 220, 30, P["dark"], (10, 14, 28), depth=16)
        if i == active:
            c.rrect(20, y, 580, 220, 30, P["acc"], alpha=0.16)
            c.rrect(20, y + 205, 580, 8, 4, P["acc"])
        for j in range(3):
            c.rrect(52 + j * 62, y + 48, 50, 124, 8, (15, 23, 42), stroke=(71, 85, 105), sw=2)
            c.rrect(60 + j * 62, y + 142, 34, 6, 3, (71, 85, 105))
        for j in range(6):
            c.rrect(270 + j * 22, y + 52, 8, 116, 4, (15, 23, 42))
        on = ph.get("blink", 0)
        led(c, 470, y + 70, 11, P["ok"] if (i + on) % 2 == 0 or i == active else P["acc"], True)
        led(c, 510, y + 70, 11, P["acc"], (i + on) % 3 != 0)
        led(c, 550, y + 70, 11, P["warn"], (i + on) % 2 == 1)
        c.rrect(458, y + 130, 100, 14, 7, (71, 85, 105))
        c.ellipse(468, y + 137, 5, 5, P["acc"] if i == active else (100, 116, 139))


def p_rack(c, st, ph):
    P = c.P
    n = max(1, min(4, int(st.get("n", 1))))
    W = 380 * n + 20 * (n - 1) + 40
    c.ellipse(W / 2, 910, W / 2 - 10, 20, (12, 18, 40), alpha=0.22, blur=10)
    for r in range(n):
        x0 = 20 + r * 400
        c.slab(x0, 20, 380, 860, 28, ((58, 72, 98), (30, 41, 64)), (10, 14, 28), depth=14)
        c.rrect(x0 + 22, 60, 336, 780, 14, (14, 20, 38))
        for i in range(8):
            y = 76 + i * 94
            c.rrect(x0 + 34, y, 312, 80, 10, ("v", (51, 65, 85), (30, 41, 59)), stroke=(71, 85, 105), sw=1.5)
            for j in range(4):
                c.rrect(x0 + 48 + j * 30, y + 16, 22, 48, 4, (15, 23, 42))
            seed = (i * 3 + r * 5 + ph.get("blink", 0))
            led(c, x0 + 262, y + 40, 7, P["ok"], seed % 2 == 0)
            led(c, x0 + 292, y + 40, 7, P["acc"], seed % 3 != 0)
            led(c, x0 + 322, y + 40, 7, P["warn"], seed % 4 == 1)


def p_router(c, st, ph):
    P = c.P
    c.ellipse(450, 486, 390, 24, (12, 18, 40), alpha=0.22, blur=10)
    for sx, ex in ((210, 150), (690, 750)):
        c.line([(sx, 330), (ex, 70)], 30, ("v", (88, 102, 130), (30, 41, 59)))
        c.line([(sx, 330), (ex, 70)], 8, (255, 255, 255), alpha=0.18)
        c.ellipse(ex, 66, 20, 20, P["acc"])
    c.slab(50, 300, 800, 150, 40, ((250, 252, 255), (206, 216, 234)), (128, 142, 170), depth=20, outline=(176, 188, 210))
    c.rrect(80, 330, 740, 70, 24, ("v", (30, 41, 59), (14, 20, 36)))
    for i in range(4):
        led(c, 150 + i * 70, 365, 11, P["ok"] if (i + ph.get("blink", 0)) % 2 == 0 else P["acc"], True)
    for i in range(4):
        c.rrect(520 + i * 70, 343, 54, 44, 8, (15, 23, 42), stroke=(71, 85, 105), sw=2)
    if st.get("wifi", 0):
        arc = ph.get("arc", 0)
        for i, r in enumerate((90, 160, 230)):
            lit = 1.0 if (arc >= i + 1 and arc <= i + 3) else 0.28
            c.arc(450, 210, r, 222, 318, 18, P["acc"], alpha=lit)
        c.ellipse(450, 210, 14, 14, P["acc"])


def p_switch(c, st, ph):
    P = c.P
    c.ellipse(450, 296, 400, 20, (12, 18, 40), alpha=0.22, blur=10)
    c.slab(30, 70, 840, 190, 30, ((70, 86, 120), (36, 48, 78)), (12, 18, 34), depth=18)
    c.rrect(60, 96, 150, 40, 10, P["acc"])
    c.rrect(76, 108, 70, 8, 4, (255, 255, 255, 220))
    for i in range(8):
        x = 80 + i * 92
        c.rrect(x, 156, 60, 64, 8, (12, 18, 36), stroke=(100, 116, 139), sw=2)
        c.rrect(x + 10, 170, 40, 24, 4, (30, 41, 59))
        led(c, x + 30, 136 if i >= 2 else 118, 7, P["ok"] if (i + ph.get("blink", 0)) % 2 == 0 else P["warn"], (i * 7 + ph.get("blink2", 0)) % 5 != 0)


def p_firewall(c, st, ph):
    P = c.P
    c.ellipse(400, 742, 340, 20, (12, 18, 40), alpha=0.22, blur=10)
    c.rrect(50, 190, 700, 530, 30, ((60, 20, 16)))
    c.rrect(50, 170, 700, 530, 30, ("v", (248, 113, 70), (190, 52, 34)))
    rows = 7
    for r in range(rows):
        y = 196 + r * 70
        off = 0 if r % 2 == 0 else 70
        c.rrect(66, y + 62, 668, 6, 3, (255, 214, 190, 150))
        for b in range(-1, 6):
            x = 66 + off + b * 140
            if 60 < x < 700:
                c.rrect(x + 135, y, 6, 66, 3, (255, 214, 190, 150))
    c.rrect(50, 170, 700, 30, 16, (255, 255, 255, 60))
    f = 1.0 + 0.06 * ph.get("blink", 0)
    cx, cy = 400, 160
    pts = [(0, -150), (60, -60), (95, 20), (60, 90), (0, 110), (-60, 90), (-95, 20), (-45, -50)]
    c.poly([(cx + a * f, cy + b * f) for a, b in pts], ("v", (252, 211, 77), (239, 68, 68)))
    pts2 = [(0, -70), (34, -10), (46, 50), (0, 90), (-46, 50), (-34, -10)]
    c.poly([(cx + a * f, cy + 10 + b * f) for a, b in pts2], ("v", (255, 247, 205), (253, 186, 116)))


def p_database(c, st, ph):
    P = c.P
    active = int(st.get("active", -1))
    c.ellipse(320, 770, 290, 22, (12, 18, 40), alpha=0.22, blur=10)
    for i in range(3):
        top = 40 + i * 240
        h = 200
        base = P["blue"] if i != active else ((125, 211, 252), (14, 165, 233))
        c.ellipse(320, top + h, 280, 56, darken(base[1], 0.15))
        c.rrect(40, top, 560, h, 0, ("h", darken(base[1], 0.15), base[0], ))
        c.rrect(40, top, 560, h, 0, ("h", darken(base[1], 0.10), lighten(base[0], 0.05)), alpha=0.0)
        c.ellipse(320, top, 280, 56, lighten(base[0], 0.18))
        c.ellipse(320, top, 280, 56, ("v", lighten(base[0], 0.30), base[0]), alpha=0.9)
        c.line([(60, top + 120), (580, top + 120)], 5, (255, 255, 255), alpha=0.18)
        led(c, 520, top + 160, 9, P["ok"], (i + ph.get("blink", 0)) % 2 == 0)
        led(c, 480, top + 160, 9, P["warn"], i == active)


def p_cloud(c, st, ph):
    P = c.P

    def blob(grow):
        def paint(d, p, k):
            for (cx, cy, r) in ((270, 340, 170), (470, 250, 215), (660, 335, 175), (530, 400, 150)):
                a, b = p(cx - r - grow, cy - r - grow), p(cx + r + grow, cy + r + grow)
                d.ellipse((a[0], a[1], b[0], b[1]), fill=255)
            a, b = p(160 - grow, 340 - grow), p(780 + grow, 500 + grow)
            d.rounded_rectangle((a[0], a[1], b[0], b[1]), (80 + grow) * k_ref[0], fill=255)
        return paint
    k_ref = [c.k]
    bb = (60, 20, 860, 560)
    c._shape(bb, lambda d, p, k: blob(0)(d, p, k), (12, 18, 40), alpha=0.18, blur=16)
    c._shape((bb[0], bb[1] + 14, bb[2], bb[3]), blob(0), (12, 18, 40), alpha=0.0)
    c._shape(bb, blob(5), (148, 163, 184) if P["light"] else (120, 136, 200))
    c._shape(bb, blob(0), ("v", (255, 255, 255), (210, 224, 248)) if P["light"] else ("v", (120, 138, 200), (70, 84, 150)))
    c.rrect(200, 380, 520, 60, 30, (255, 255, 255, 80))
    arrow = st.get("arrow")
    if arrow in ("up", "down"):
        sgn = -1 if arrow == "up" else 1
        cy = 340 + (ph.get("glow", 0) % 6) * 2 * sgn
        c.line([(450, cy + 70 * -sgn), (450, cy + 70 * sgn)], 28, P["acc"])
        c.line([(400, cy + 20 * sgn), (450, cy + 80 * sgn), (500, cy + 20 * sgn)], 28, P["acc"])


# ----------------------------------------------------------------------------- security
def _tone(P, tone):
    return {"gold": P["gold"], "green": ((74, 222, 128), (22, 163, 74)), "red": ((252, 165, 165), (220, 38, 38)),
            "blue": P["blue"], "teal": ((56, 189, 248), (14, 116, 144))}.get(tone, P["gold"])


def p_padlock(c, st, ph):
    P = c.P
    op = max(0.0, min(1.0, float(st.get("open", 0.0))))
    tone = _tone(P, st.get("tone", "gold"))
    lift = 90 * op
    c.ellipse(280, 700, 230, 18, (12, 18, 40), alpha=0.22, blur=9)
    ytop = 230 - lift
    sh = ("v", (226, 232, 240), (148, 163, 184))
    c.line([(140, 360), (140, ytop + 90)], 46, sh)
    c.arc(280, ytop + 90, 140, 180, 360, 46, sh)
    c.line([(420, ytop + 90), (420, 360 - 70 * op)], 46, sh)
    c.line([(140, 360), (140, ytop + 90)], 10, (255, 255, 255), alpha=0.35)
    c.slab(40, 330, 480, 340, 50, (tone[0], tone[1]), darken(tone[1], 0.35), depth=18)
    c.ellipse(280, 470, 44, 44, darken(tone[1], 0.55))
    c.poly([(256, 490), (304, 490), (316, 570), (244, 570)], darken(tone[1], 0.55))


def p_key(c, st, ph):
    P = c.P
    ang = float(st.get("angle", 0.0))
    sub = Cv(c.w, c.h, c.k, c.theme)
    sub.ellipse(400, 392, 340, 12, (12, 18, 40), alpha=0.18, blur=8)
    sub.ellipse(150, 200, 136, 136, P["gold"][0])
    sub.ellipse(150, 200, 136, 136, ("v", P["gold"][0], P["gold"][1]), alpha=0.95)
    sub.ellipse(150, 200, 52, 52, (0, 0, 0, 0))
    sub.ellipse(150, 200, 48, 48, (0, 0, 0))
    mask = Image.new("L", sub.im.size, 255)
    ImageDraw.Draw(mask).ellipse(((150 - 48) * c.k, (200 - 48) * c.k, (150 + 48) * c.k, (200 + 48) * c.k), fill=0)
    a = np.asarray(sub.im.getchannel("A"), np.float32) * np.asarray(mask, np.float32) / 255
    sub.im.putalpha(Image.fromarray(a.astype(np.uint8)))
    sub.rrect(270, 176, 470, 48, 18, ("v", P["gold"][0], P["gold"][1]))
    for x, h in ((600, 100), (660, 70), (710, 100)):
        sub.rrect(x, 216, 34, h, 8, ("v", P["gold"][1], darken(P["gold"][1], 0.2)))
    img = sub.im.rotate(-ang, resample=Image.BICUBIC, center=(150 * c.k, 200 * c.k)) if ang else sub.im
    c.im.alpha_composite(img)


def _shield_pts(cx, top, w, h, n=40):
    pts = [(cx - w / 2, top + h * 0.12), (cx, top), (cx + w / 2, top + h * 0.12)]
    for i in range(1, n):
        t = i / n
        pts.append((cx + w / 2 * (1 - t * t * 0.95) * (1 - 0.0), top + h * (0.12 + 0.88 * t ** 1.5 * 0.9 + 0.0)))
    pts.append((cx, top + h))
    for i in range(n - 1, 0, -1):
        t = i / n
        pts.append((cx - w / 2 * (1 - t * t * 0.95), top + h * (0.12 + 0.88 * t ** 1.5 * 0.9)))
    return pts


def p_shield(c, st, ph):
    P = c.P
    tone = _tone(P, st.get("tone", "blue"))
    c.ellipse(320, 762, 240, 16, (12, 18, 40), alpha=0.22, blur=8)
    pts = _shield_pts(320, 20, 560, 730)
    c.poly([(x + 0, y + 14) for x, y in pts], darken(tone[1], 0.4))
    c.poly(pts, ("v", tone[0], tone[1]))
    inner = _shield_pts(320, 70, 440, 620)
    c.poly(inner, ("v", lighten(tone[0], 0.18), tone[1]), alpha=0.85)
    icon = st.get("icon", "check")
    prog = float(st.get("prog", 1.0))
    if icon == "check":
        seg = [(200, 380), (290, 470), (450, 280)]
        n = prog * 2
        pts2 = [seg[0]]
        if n > 0:
            e = min(1, n)
            pts2.append((seg[0][0] + (seg[1][0] - seg[0][0]) * e, seg[0][1] + (seg[1][1] - seg[0][1]) * e))
        if n > 1:
            e = n - 1
            pts2.append((seg[1][0] + (seg[2][0] - seg[1][0]) * e, seg[1][1] + (seg[2][1] - seg[1][1]) * e))
        if len(pts2) > 1:
            c.line(pts2, 54, (255, 255, 255))
    elif icon == "cross":
        c.line([(220, 300), (420, 500)], 50, (255, 255, 255))
        c.line([(420, 300), (220, 500)], 50, (255, 255, 255))
    elif icon == "lock":
        c.rrect(230, 340, 180, 140, 22, (255, 255, 255))
        c.arc(320, 340, 55, 180, 360, 24, (255, 255, 255))


def p_certificate(c, st, ph):
    P = c.P
    c.ellipse(450, 662, 400, 18, (12, 18, 40), alpha=0.2, blur=9)
    c.slab(40, 40, 820, 580, 30, ((255, 252, 242), (246, 238, 218)), (190, 168, 120), depth=14, outline=(214, 190, 140))
    c.rrect_line(70, 70, 760, 520, 18, P["acc2"], 3)
    c.rrect(250, 110, 400, 34, 10, P["acc"])
    for i, w in enumerate((520, 440, 480, 360)):
        c.rrect(450 - w / 2, 190 + i * 52, w, 18, 9, (203, 213, 225))
    c.rrect(120, 440, 260, 14, 7, (148, 163, 184))
    c.rrect(120, 470, 180, 10, 5, (203, 213, 225))
    s = max(0.05, float(st.get("seal", 1.0)))
    cx, cy = 690, 470
    c.poly([(cx - 40 * s, cy + 30 * s), (cx - 70 * s, cy + 140 * s), (cx - 30 * s, cy + 120 * s), (cx, cy + 150 * s), (cx, cy + 40 * s)], P["acc"])
    c.poly([(cx + 40 * s, cy + 30 * s), (cx + 70 * s, cy + 140 * s), (cx + 30 * s, cy + 120 * s), (cx, cy + 150 * s), (cx, cy + 40 * s)], darken(P["acc"], 0.2))
    pts = [(cx + (84 if i % 2 == 0 else 72) * s * math.cos(i * math.pi / 14), cy + (84 if i % 2 == 0 else 72) * s * math.sin(i * math.pi / 14)) for i in range(28)]
    c.poly(pts, ("v", P["gold"][0], P["gold"][1]))
    c.ellipse(cx, cy, 52 * s, 52 * s, darken(P["gold"][1], 0.15))
    c.line([(cx - 20 * s, cy), (cx - 5 * s, cy + 16 * s), (cx + 24 * s, cy - 16 * s)], max(2, 11 * s), (255, 255, 255))


def p_envelope(c, st, ph):
    P = c.P
    op = max(0.0, min(1.0, float(st.get("open", 0.0))))
    tone = st.get("tone", "cream")
    top = ("v", (255, 252, 242), (240, 230, 206)) if tone != "blue" else ("v", (186, 214, 255), (120, 160, 240))
    c.ellipse(360, 548, 300, 14, (12, 18, 40), alpha=0.2, blur=8)
    if op > 0.3:
        c.rrect(110, 80, 500, 300, 10, (255, 255, 255), stroke=(203, 213, 225), sw=2)
        for i in range(3):
            c.rrect(150, 120 + i * 50, 420 - i * 60, 14, 7, (203, 213, 225))
    c.slab(40, 150, 640, 380, 26, (top[1], top[2]), (176, 156, 112), depth=12, outline=(200, 184, 140))
    if op < 0.5:
        c.poly([(40, 160), (680, 160), (360, 380)], ("v", (250, 244, 226), (232, 220, 190)))
        c.ellipse(360, 340, 42, 42, P["bad"] if tone == "cream" else P["acc"])
        c.ellipse(360, 340, 28, 28, lighten(P["bad"] if tone == "cream" else P["acc"], 0.2))
    else:
        c.poly([(40, 160), (680, 160), (360, 20)], ("v", (255, 250, 236), (236, 226, 198)))
    c.poly([(40, 520), (330, 330), (360, 330), (360, 350), (60, 530)], (222, 210, 178, 120))
    c.poly([(680, 520), (390, 330), (360, 330), (360, 350), (660, 530)], (222, 210, 178, 120))
    n = st.get("n")
    if n not in (None, ""):
        c.ellipse(640, 190, 56, 56, P["acc"])
        c.ellipse(640, 190, 56, 56, ("v", lighten(P["acc"], 0.2), P["acc"]), alpha=0.9)
        c.text(640, 192, str(n), 62, (255, 255, 255), anchor="mm")


def p_wifi(c, st, ph):
    P = c.P
    arc = ph.get("arc", 0)
    for i, r in enumerate((90, 170, 250)):
        lit = 1.0 if (arc >= i + 1 and arc <= i + 3) else 0.3
        c.arc(280, 400, r, 225, 315, 32, P["acc"], alpha=lit)
    c.ellipse(280, 400, 30, 30, P["acc"])


# ----------------------------------------------------------------------------- objects and places
def p_globe(c, st, ph):
    P = c.P
    R, cx, cy = 320, 360, 360
    th = math.radians(ph.get("spin", 0) * 360 / 48)
    c.ellipse(cx, cy + 340, 260, 18, (12, 18, 40), alpha=0.2, blur=9)
    c.ellipse(cx, cy, R + 6, R + 6, (148, 163, 184, 160) if P["light"] else (140, 160, 230, 160))
    c.ellipse(cx, cy, R, R, ("v", (125, 170, 255), (30, 64, 175)))
    for i in range(6):
        lon = th + i * math.pi / 6
        rx = abs(math.cos(lon)) * R
        c.ellipse(cx, cy, rx, R, (0, 0, 0, 0), stroke=(255, 255, 255, 120), sw=3)
    for lat in (-60, -30, 0, 30, 60):
        a = math.radians(lat)
        ry = R * math.cos(a) * 0.16
        c.ellipse(cx, cy - R * math.sin(a), R * math.cos(a), ry, (0, 0, 0, 0), stroke=(255, 255, 255, 110), sw=3)
    nodes = [(20, 10), (110, 35), (200, -15), (290, 40), (60, -40), (250, 20), (160, 55)]
    vis = []
    for lon, lat in nodes:
        a, b = math.radians(lon) + th, math.radians(lat)
        x, y, z = math.cos(b) * math.sin(a), -math.sin(b), math.cos(b) * math.cos(a)
        if z > 0.1:
            vis.append((cx + x * R, cy + y * R))
    for i in range(len(vis) - 1):
        c.line([vis[i], vis[i + 1]], 5, P["acc2"], alpha=0.8)
    for x, y in vis:
        c.ellipse(x, y, 13, 13, (255, 255, 255))
        c.ellipse(x, y, 8, 8, P["acc2"])
    c.ellipse(cx - 110, cy - 130, 120, 70, (255, 255, 255), alpha=0.16, blur=12)


def p_user(c, st, ph):
    P = c.P
    tone = _tone(P, st.get("tone", "blue"))
    c.ellipse(240, 600, 190, 14, (12, 18, 40), alpha=0.2, blur=8)
    c.rrect(40, 360, 400, 230, 120, (12, 18, 40), alpha=0.0)
    c.rrect(40, 386, 400, 214, 115, darken(tone[1], 0.35))
    c.rrect(40, 370, 400, 214, 115, ("v", tone[0], tone[1]))
    c.rrect(150, 372, 180, 40, 20, (255, 255, 255, 60))
    c.ellipse(240, 190, 118, 118, darken((234, 179, 130), 0.1))
    c.ellipse(240, 182, 118, 118, ("v", (253, 224, 190), (234, 179, 130)))
    c.ellipse(240, 296, 56, 22, (200, 150, 110), alpha=0.35)


def p_file(c, st, ph):
    P = c.P
    c.ellipse(260, 690, 190, 14, (12, 18, 40), alpha=0.2, blur=8)
    c.poly([(40, 40), (360, 40), (480, 160), (480, 660), (40, 660)], ("v", (255, 255, 255), (226, 232, 244)))
    c.poly([(360, 40), (480, 160), (360, 160)], (176, 190, 214))
    for i, w in enumerate((300, 340, 260, 320, 200)):
        c.rrect(90, 220 + i * 70, w, 20, 10, P["acc"] if i == 0 else (203, 213, 225))
    c.rrect(40, 40, 440, 14, 6, (255, 255, 255, 120))


def p_folder(c, st, ph):
    P = c.P
    c.ellipse(360, 540, 320, 16, (12, 18, 40), alpha=0.2, blur=8)
    c.rrect(40, 60, 260, 120, 26, ("v", darken(P["warn"], 0.1), darken(P["warn"], 0.25)))
    c.slab(40, 110, 640, 400, 36, (lighten(P["warn"], 0.2), P["warn"]), darken(P["warn"], 0.4), depth=14)
    c.rrect(60, 130, 600, 20, 10, (255, 255, 255, 90))


def p_chip(c, st, ph):
    P = c.P
    g = 0.5 + 0.5 * math.sin(ph.get("glow", 0) / 12 * 2 * math.pi)
    c.ellipse(320, 624, 240, 14, (12, 18, 40), alpha=0.2, blur=8)
    for i in range(8):
        for side in range(4):
            o = 130 + i * 55
            r = [(o, 40, 26, 60), (o, 540, 26, 60), (40, o, 60, 26), (540, o, 60, 26)][side]
            c.rrect(r[0], r[1], r[2], r[3], 6, ("v", P["gold"][0], P["gold"][1]))
    c.slab(90, 90, 460, 460, 44, ((70, 86, 120), (36, 48, 78)), (10, 14, 28), depth=16)
    c.rrect(190, 190, 260, 260, 26, ("v", lighten(P["acc"], 0.25), P["acc"]))
    c.rrect(190, 190, 260, 260, 26, P["cyan"], alpha=0.25 * g)
    c.rrect(230, 230, 180, 180, 16, (255, 255, 255, int(70 + 60 * g)))


def p_gear(c, st, ph):
    P = c.P
    ang = (ph.get("spin", 0) * (30 / 24)) if st.get("spin", 0) else 0
    c.ellipse(320, 624, 220, 14, (12, 18, 40), alpha=0.2, blur=8)
    pts = []
    for i in range(48):
        a = math.radians(i * 7.5 + ang)
        r = 290 if (i // 2) % 2 == 0 else 228
        pts.append((320 + r * math.cos(a), 300 + r * math.sin(a)))
    c.poly([(x, y + 14) for x, y in pts], darken(P["blue"][1], 0.4))
    c.poly(pts, ("v", P["blue"][0], P["blue"][1]))
    c.ellipse(320, 300, 160, 160, lighten(P["blue"][0], 0.15), alpha=0.6)
    c.ellipse(320, 300, 100, 100, (255, 255, 255) if P["light"] else (20, 28, 52))
    c.ellipse(320, 300, 100, 100, (0, 0, 0, 0), stroke=darken(P["blue"][1], 0.3), sw=6)


def p_book(c, st, ph):
    P = c.P
    c.ellipse(450, 600, 400, 18, (12, 18, 40), alpha=0.2, blur=9)
    c.poly([(50, 120), (450, 150), (450, 570), (50, 540)], (190, 160, 110))
    c.poly([(850, 120), (450, 150), (450, 570), (850, 540)], (170, 140, 96))
    c.poly([(60, 90), (450, 120), (450, 550), (60, 520)], ("h", (255, 253, 246), (240, 232, 214)))
    c.poly([(840, 90), (450, 120), (450, 550), (840, 520)], ("h", (240, 232, 214), (255, 253, 246)))
    c.rrect(440, 118, 20, 432, 0, (120, 100, 70), alpha=0.25, blur=6)
    for i in range(7):
        y = 160 + i * 52
        c.line([(100, y - 6 + i * 0), (400, y + 14)], 10, (203, 213, 225))
        c.line([(500, y + 14), (800, y - 6)], 10, (203, 213, 225))
    for i, col in enumerate((P["acc"], P["acc2"], P["ok"], P["bad"], P["cyan"])):
        c.rrect(836, 150 + i * 70, 54, 44, 10, col)


def p_house(c, st, ph):
    P = c.P
    c.ellipse(360, 646, 310, 16, (12, 18, 40), alpha=0.2, blur=8)
    c.slab(90, 290, 540, 330, 22, ((255, 250, 238), (238, 226, 200)), (170, 150, 112), depth=12)
    c.poly([(40, 300), (360, 60), (680, 300)], ("v", lighten(P["acc"], 0.1), darken(P["acc"], 0.25)))
    c.poly([(60, 300), (360, 82), (660, 300), (620, 320), (100, 320)], ("v", P["acc"], darken(P["acc"], 0.2)), alpha=0.0)
    c.rrect(150, 360, 130, 130, 12, (186, 230, 253), stroke=(100, 116, 139), sw=4)
    c.line([(215, 360), (215, 490)], 4, (100, 116, 139))
    c.line([(150, 425), (280, 425)], 4, (100, 116, 139))
    c.rrect(330, 400, 110, 220, 14, ("v", P["acc2"], darken(P["acc2"], 0.3)))
    c.rrect(480, 400, 110, 78, 10, (12, 18, 40))
    c.text(535, 440, str(st.get("plate", "42")), 54, (255, 255, 255), anchor="mm")


def p_building(c, st, ph):
    P = c.P
    v = st.get("variant", "exchange")
    c.ellipse(380, 838, 320, 16, (12, 18, 40), alpha=0.2, blur=8)
    if v == "campus":
        c.slab(60, 300, 640, 500, 20, ((250, 246, 238), (226, 214, 190)), (160, 140, 104), depth=14)
        c.poly([(40, 310), (380, 190), (720, 310)], ("v", lighten(P["acc2"], 0.1), darken(P["acc2"], 0.25)))
        c.slab(300, 30, 160, 280, 10, ((236, 228, 210), (210, 196, 168)), (150, 130, 96), depth=10)
        c.ellipse(380, 120, 44, 44, (255, 255, 255), stroke=(100, 116, 139), sw=5)
        c.line([(380, 120), (380, 92)], 5, (30, 41, 59))
        c.line([(380, 120), (400, 128)], 5, (30, 41, 59))
        for i in range(5):
            c.rrect(110 + i * 112, 560, 40, 240, 8, (255, 255, 255), alpha=0.9)
        for i in range(4):
            c.rrect(130 + i * 130, 380, 80, 110, 10, (186, 230, 253))
    elif v == "datacenter":
        c.slab(40, 380, 700, 420, 24, ((226, 232, 244), (176, 190, 214)), (110, 124, 152), depth=14)
        for i in range(9):
            c.rrect(80 + i * 72, 440, 40, 150, 8, (100, 116, 139))
        for i in range(5):
            led(c, 120 + i * 130, 700, 9, P["ok"] if (i + ph.get("blink", 0)) % 2 == 0 else P["acc"], True)
        c.rrect(300, 620, 180, 180, 14, ("v", P["acc"], darken(P["acc"], 0.3)))
    else:
        c.slab(120, 170, 520, 630, 22, ((236, 241, 250), (196, 208, 230)), (120, 134, 162), depth=14)
        c.line([(380, 170), (380, 30)], 12, (71, 85, 105))
        c.ellipse(380, 24, 20, 20, P["bad"] if ph.get("blink", 0) else (254, 202, 202))
        for r in range(6):
            for q in range(4):
                lit = (r * 3 + q * 5 + 1) % 4 != 0
                c.rrect(170 + q * 112, 220 + r * 90, 70, 58, 8, (253, 224, 71) if lit else (148, 163, 184))
        c.rrect(310, 700, 140, 100, 10, ("v", P["acc"], darken(P["acc"], 0.3)))


def p_cable(c, st, ph):
    P = c.P
    cx = cy = 400
    c.ellipse(cx, 790, 300, 12, (12, 18, 40), alpha=0.18, blur=8)
    c.ellipse(cx, cy + 10, 384, 384, (8, 12, 28))
    c.ellipse(cx, cy, 380, 380, ("v", (71, 85, 105), (30, 41, 59)))
    for i in range(24):
        a = math.radians(i * 15)
        c.ellipse(cx + 300 * math.cos(a), cy + 300 * math.sin(a), 24, 24, ("v", (226, 232, 240), (148, 163, 184)))
    c.ellipse(cx, cy, 262, 262, ("v", (51, 65, 85), (15, 23, 42)))
    c.ellipse(cx, cy, 210, 210, ("v", (14, 116, 144), (8, 51, 68)))
    g = ph.get("glow", 0)
    pos = [(0, 0)] + [(110 * math.cos(math.radians(60 * i)), 110 * math.sin(math.radians(60 * i))) for i in range(6)]
    for i, (dx, dy) in enumerate(pos):
        on = 0.55 + 0.45 * math.sin((g / 12 + i / 7) * 2 * math.pi)
        c.ellipse(cx + dx, cy + dy, 64, 64, P["cyan"], alpha=0.25 * on, blur=10)
        c.ellipse(cx + dx, cy + dy, 40, 40, mix((103, 232, 249), (255, 255, 255), on * 0.7))


def p_balancer(c, st, ph):
    P = c.P
    c.ellipse(430, 612, 350, 16, (12, 18, 40), alpha=0.2, blur=8)
    c.slab(40, 60, 780, 480, 50, ((250, 252, 255), (206, 216, 234)), (128, 142, 170), depth=18, outline=(176, 188, 210))
    c.ellipse(150, 300, 36, 36, P["acc"])
    c.line([(186, 300), (400, 300)], 12, P["acc"])
    for i, y in enumerate((150, 300, 450)):
        c.line([(400, 300), (500, y), (680, y)], 12, P["acc"] if (i + ph.get("blink", 0)) % 2 == 0 else lighten(P["acc"], 0.4))
        c.poly([(680, y - 28), (730, y), (680, y + 28)], P["acc"])
    c.ellipse(400, 300, 30, 30, P["acc2"])


def p_magnifier(c, st, ph):
    P = c.P
    c.ellipse(260, 500, 200, 12, (12, 18, 40), alpha=0.18, blur=8)
    c.line([(340, 340), (470, 470)], 60, ("v", P["gold"][0], P["gold"][1]))
    c.ellipse(220, 220, 180, 180, P["acc"])
    c.ellipse(220, 220, 140, 140, (219, 234, 254))
    c.ellipse(190, 190, 60, 36, (255, 255, 255), alpha=0.6, blur=4)


def p_handshake(c, st, ph):
    P = c.P
    skin1, skin2 = ((253, 224, 190), (234, 179, 130)), ((246, 205, 160), (222, 160, 112))
    c.ellipse(450, 492, 340, 14, (12, 18, 40), alpha=0.2, blur=8)
    c.line([(30, 300), (300, 296)], 150, ("v", P["blue"][0], P["blue"][1]))
    c.line([(870, 300), (600, 296)], 150, ("v", P["gold"][0], P["gold"][1]))
    c.rrect(262, 218, 64, 160, 14, (255, 255, 255))
    c.rrect(574, 218, 64, 160, 14, (255, 255, 255))
    c.rrect(262, 218, 64, 160, 14, (203, 213, 225), alpha=0.35)
    c.ellipse(420, 306, 170, 92, ("v", *skin1))
    c.ellipse(490, 312, 170, 88, ("v", *skin2))
    c.ellipse(455, 236, 92, 40, ("v", skin1[0], skin1[1]))
    for i in range(4):
        c.rrect(352 + i * 46, 340, 40, 74, 18, ("v", skin2[0], skin2[1]))
        c.rrect(352 + i * 46, 340, 40, 74, 18, (0, 0, 0, 0))
    c.line([(360, 352), (540, 352)], 3, (190, 140, 100), alpha=0.5)


def p_parent(c, st, ph):
    """2D stylized parent figure/process icon (larger indigo-blue silhouette with 'P' badge)."""
    P = c.P
    tone = _tone(P, st.get("tone", "blue"))
    g = 0.5 + 0.5 * math.sin(ph.get("glow", 0) / 12 * 2 * math.pi)
    c.ellipse(320, 712, 230, 16, (12, 18, 40), alpha=0.22, blur=8)
    # Torso with 2.5D depth
    c.rrect(80, 384, 480, 316, 150, darken(tone[1], 0.35))
    c.rrect(80, 366, 480, 316, 150, ("v", tone[0], tone[1]))
    c.rrect(190, 370, 260, 36, 18, (255, 255, 255, 65))
    # Chest 'P' badge
    c.ellipse(320, 526, 72, 72, (255, 255, 255), alpha=0.2 + 0.12 * g)
    c.ellipse(320, 526, 54, 54, (255, 255, 255))
    c.text(320, 528, str(st.get("badge", "P")), 64, darken(tone[1], 0.25), anchor="mm")
    # Head + parent crown accent
    c.ellipse(320, 204, 128, 128, darken(tone[1], 0.25))
    c.ellipse(320, 194, 128, 128, ("v", (253, 224, 190), (234, 179, 130)))
    c.poly([(248, 86), (272, 42), (320, 74), (368, 42), (392, 86)], ("v", P["gold"][0], P["gold"][1]))
    c.rrect(246, 82, 148, 22, 10, P["gold"][1])


def p_child(c, st, ph):
    """2D stylized child figure/process icon (smaller cyan-teal silhouette with 'C' badge)."""
    P = c.P
    tone = _tone(P, st.get("tone", "teal"))
    g = 0.5 + 0.5 * math.sin(ph.get("glow", 0) / 12 * 2 * math.pi)
    c.ellipse(260, 594, 175, 13, (12, 18, 40), alpha=0.2, blur=8)
    # Smaller rounded torso
    c.rrect(75, 326, 370, 254, 120, darken(tone[1], 0.35))
    c.rrect(75, 312, 370, 254, 120, ("v", tone[0], tone[1]))
    c.rrect(165, 316, 190, 28, 14, (255, 255, 255, 65))
    # Chest 'C' badge
    c.ellipse(260, 444, 56, 56, (255, 255, 255), alpha=0.2 + 0.12 * g)
    c.ellipse(260, 444, 42, 42, (255, 255, 255))
    c.text(260, 446, str(st.get("badge", "C")), 50, darken(tone[1], 0.2), anchor="mm")
    # Head
    c.ellipse(260, 176, 108, 108, darken(tone[1], 0.25))
    c.ellipse(260, 168, 108, 108, ("v", (253, 224, 190), (234, 179, 130)))


def p_zombie(c, st, ph):
    """2D stylized zombie illustration (outstretched arms, sage-green body, glowing 'Z' defunct badge)."""
    P = c.P
    g = 0.5 + 0.5 * math.sin(ph.get("glow", 0) / 12 * 2 * math.pi)
    skin = ((166, 220, 174), (92, 152, 106))
    coat = ((116, 136, 148), (64, 80, 96))
    c.ellipse(310, 712, 220, 16, (12, 18, 40), alpha=0.22, blur=8)
    # Outstretched zombie arms reaching right
    c.line([(360, 430), (575, 370)], 56, darken(skin[1], 0.25))
    c.line([(360, 418), (575, 358)], 56, ("v", skin[0], skin[1]))
    c.line([(350, 490), (545, 442)], 52, darken(skin[1], 0.35))
    c.line([(350, 478), (545, 430)], 52, ("v", skin[0], skin[1]))
    # Torso (slightly hollow/faded bottom to show freed memory)
    c.rrect(80, 384, 370, 310, 130, darken(coat[1], 0.35))
    c.rrect(80, 368, 370, 310, 130, ("v", coat[0], coat[1]))
    c.rrect_line(106, 394, 318, 258, 110, (203, 213, 225, 130), sw=5)
    # Pulsing amber/red 'Z' defunct badge
    c.ellipse(265, 526, 68, 68, P["warn"], alpha=0.22 + 0.25 * g)
    c.ellipse(265, 526, 52, 52, P["bad"])
    c.text(265, 528, "Z", 62, (255, 255, 255), anchor="mm")
    # Zombie head with stylized 'X' eyes and stitch mark
    c.ellipse(265, 206, 122, 122, darken(skin[1], 0.3))
    c.ellipse(265, 196, 122, 122, ("v", skin[0], skin[1]))
    for ex in (225, 305):
        c.line([(ex - 16, 180), (ex + 16, 212)], 10, (30, 41, 59))
        c.line([(ex + 16, 180), (ex - 16, 212)], 10, (30, 41, 59))
    c.line([(235, 248), (295, 248)], 8, (48, 72, 56))
    c.line([(245, 122), (285, 146)], 7, (48, 72, 56))
    for sx, sy in ((253, 127), (265, 134), (277, 141)):
        c.line([(sx - 6, sy + 9), (sx + 6, sy - 9)], 5, (48, 72, 56))


def p_pipe(c, st, ph):
    """Simple 2D pipe illustration: two parallel horizontal lines with circles on both ends."""
    P = c.P
    g = ph.get("glow", 0)
    c.ellipse(420, 394, 330, 14, (12, 18, 40), alpha=0.18, blur=8)
    # Inner channel body between the two parallel lines
    c.rrect(150, 126, 540, 176, 10, ("v", (219, 234, 254), (186, 230, 253)), alpha=0.85)
    # Animated flow dots inside the pipe channel
    for i in range(4):
        fx = 220 + ((i * 125 + g * 18) % 440)
        c.ellipse(fx, 214, 16, 16, P["acc"], alpha=0.75)
    # Two bold parallel horizontal lines (top & bottom walls)
    wall = P["darkflat"] if P["light"] else P["edge"]
    c.line([(150, 126), (690, 126)], 22, wall)
    c.line([(150, 126), (690, 126)], 6, (255, 255, 255), alpha=0.45)
    c.line([(150, 302), (690, 302)], 22, wall)
    # Left end circle (input port)
    c.ellipse(150, 214, 98, 98, wall)
    c.ellipse(150, 214, 72, 72, ("v", (51, 65, 85), (15, 23, 42)))
    c.ellipse(150, 214, 44, 44, P["cyan"], alpha=0.35)
    # Right end circle (output port)
    c.ellipse(690, 214, 98, 98, wall)
    c.ellipse(690, 214, 72, 72, ("v", P["blue"][0], P["blue"][1]))
    c.ellipse(690, 214, 44, 44, (219, 234, 254))


def p_fork_tree(c, st, ph):
    """2D exponential binary fork tree of parent/child figures (depth 1..3 -> 2, 4, 8 nodes)."""
    P = c.P
    depth = max(1.0, min(3.0, float(st.get("depth", 3.0))))
    g = 0.5 + 0.5 * math.sin(ph.get("glow", 0) / 12 * 2 * math.pi)
    c.ellipse(430, 594, 360, 14, (12, 18, 40), alpha=0.18, blur=8)

    def mini_node(cx, cy, r, is_parent=False, alpha=1.0):
        col = P["blue"] if is_parent else ((56, 189, 248), (14, 116, 144))
        c.rrect(cx - r * 0.95, cy + r * 0.15, r * 1.9, r * 1.05, r * 0.5, ("v", col[0], col[1]), alpha=alpha)
        c.ellipse(cx, cy - r * 0.35, r * 0.55, r * 0.55, ("v", (253, 224, 190), (234, 179, 130)), alpha=alpha)
        if not is_parent:
            c.ellipse(cx, cy + r * 0.65, r * 0.25, r * 0.25, (255, 255, 255), alpha=alpha * (0.65 + 0.35 * g))

    levels = [
        [(430, 74, True)],
        [(230, 220, True), (630, 220, False)],
        [(130, 368, True), (330, 368, False), (530, 368, False), (730, 368, False)],
        [(80 + i * 100, 520, i == 0) for i in range(8)],
    ]
    radii = (36, 30, 25, 20)
    # Draw branches first so nodes sit cleanly on top
    for lv in range(1, 4):
        vis = max(0.0, min(1.0, depth - (lv - 1)))
        if vis <= 0.02:
            continue
        for idx, (px, py, _) in enumerate(levels[lv - 1]):
            for child_idx in (2 * idx, 2 * idx + 1):
                cx_, cy_, _ = levels[lv][child_idx]
                c.line([(px, py + radii[lv - 1] * 1.05), (cx_, cy_ - radii[lv] * 0.85)], 6, P["acc"], alpha=0.65 * vis)
    # Draw root + level nodes
    rx, ry, ris_p = levels[0][0]
    mini_node(rx, ry, radii[0], is_parent=ris_p, alpha=1.0)
    for lv in range(1, 4):
        vis = max(0.0, min(1.0, depth - (lv - 1)))
        if vis <= 0.02:
            continue
        for cx_, cy_, is_p in levels[lv]:
            mini_node(cx_, cy_, radii[lv], is_parent=is_p, alpha=vis)


# ----------------------------------------------------------------------------- registry
# kind -> (draw function, (design width, design height), idle phases it uses, default state)
PROPS = {
    "laptop": (p_laptop, (1000, 700), ("cursor",), {"lid": 1.0, "screen": {"app": "blank"}}),
    "desktop": (p_desktop, (1000, 800), ("cursor",), {"screen": {"app": "blank"}}),
    "phone": (p_phone, (480, 900), ("cursor",), {"screen": {"app": "blank"}}),
    "browser": (p_browser, (1000, 700), (), {"screen": {"app": "browser", "page": "site"}}),
    "server": (p_server, (620, 810), ("blink",), {}),
    "rack": (p_rack, (None, 930), ("blink",), {"n": 1}),
    "router": (p_router, (900, 510), ("blink", "arc"), {}),
    "switch": (p_switch, (900, 310), ("blink", "blink2"), {}),
    "firewall": (p_firewall, (800, 760), ("blink",), {}),
    "database": (p_database, (640, 800), ("blink",), {}),
    "cloud": (p_cloud, (920, 580), ("glow",), {}),
    "padlock": (p_padlock, (560, 720), (), {"open": 0.0}),
    "key": (p_key, (800, 420), (), {}),
    "shield": (p_shield, (640, 780), (), {"icon": "check"}),
    "certificate": (p_certificate, (900, 680), (), {}),
    "envelope": (p_envelope, (720, 560), (), {}),
    "wifi": (p_wifi, (560, 440), ("arc",), {}),
    "globe": (p_globe, (720, 720), ("spin",), {}),
    "user": (p_user, (480, 620), (), {}),
    "parent": (p_parent, (640, 740), ("glow",), {}),
    "child": (p_child, (520, 620), ("glow",), {}),
    "zombie": (p_zombie, (640, 740), ("glow",), {}),
    "pipe": (p_pipe, (840, 420), ("glow",), {}),
    "fork_tree": (p_fork_tree, (860, 620), ("glow",), {"depth": 3}),
    "file": (p_file, (520, 700), (), {}),
    "folder": (p_folder, (720, 560), (), {}),
    "chip": (p_chip, (640, 640), ("glow",), {}),
    "gear": (p_gear, (640, 640), ("spin",), {}),
    "book": (p_book, (900, 620), (), {}),
    "house": (p_house, (720, 670), (), {}),
    "building": (p_building, (760, 840), ("blink",), {"variant": "exchange"}),
    "cable": (p_cable, (800, 810), ("glow",), {}),
    "balancer": (p_balancer, (860, 620), ("blink",), {}),
    "magnifier": (p_magnifier, (520, 520), (), {}),
    "handshake": (p_handshake, (900, 520), (), {}),
}
KINDS = sorted(PROPS)


def design_size(kind, st):
    w, h = PROPS[kind][1]
    if kind == "rack":
        n = max(1, min(4, int(st.get("n", 1))))
        w = 400 * n + 20
    return w, h


def phases(kind, t):
    table = {"blink": int(t * 2.0) % 2, "blink2": int(t * 3.1) % 2, "cursor": int(t * 2.0) % 2,
             "arc": int(t * 5.0) % 6, "glow": int(t * 6.0) % 12, "spin": int(t * 8.0) % 48}
    return {u: table[u] for u in PROPS[kind][2]}


def render(kind, st, ph, theme, size, ss=2):
    """-> (PIL RGBA, world_height). `size` is the prop's height in world units."""
    w, h = design_size(kind, st)
    pxu = ss * size / h                                  # final pixels per design unit
    k = pxu * 2                                          # supersampled
    c = Cv(w, h, k, theme)
    PROPS[kind][0](c, st, ph)
    return c.finish(w * pxu, h * pxu)


def merge(base, over):
    out = dict(base)
    for key, val in (over or {}).items():
        out[key] = merge(out[key], val) if isinstance(val, dict) and isinstance(out.get(key), dict) else val
    return out


def lerp_state(a, b, p):
    """Blend two states: numbers move smoothly, anything else flips when p > 0."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for key, val in b.items():
            out[key] = lerp_state(a.get(key), val, p) if key in a else val
        return out
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return a + (b - a) * p
    return b if p > 0 else a


def quantise(st):
    if isinstance(st, dict):
        return {k: quantise(v) for k, v in sorted(st.items())}
    if isinstance(st, float):
        return round(round(st / 0.04) * 0.04, 3)
    if isinstance(st, list):
        return [quantise(v) for v in st]
    return st


def key_of(kind, st, ph, size):
    return (kind, json.dumps(quantise(st), sort_keys=True), tuple(sorted(ph.items())), size)


def gallery(theme_name="porcelain", out="props.png", kinds=None, height=300, cols=5):
    """Contact sheet of every drawn prop in its default state."""
    from .gfx import THEMES
    th = THEMES[theme_name]
    kinds = kinds or KINDS
    cw, ch = 360, height + 70
    rows = (len(kinds) + cols - 1) // cols
    sheet = Image.new("RGB", (cw * cols, ch * rows), tuple(th["bg0"]) if "bg0" in th else (250, 249, 246))
    d = ImageDraw.Draw(sheet)
    for i, k in enumerate(kinds):
        im = render(k, merge(PROPS[k][3], {}), phases(k, 0.3), th, height)
        s = min((cw - 30) / im.width, height / im.height)
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
        r, c = divmod(i, cols)
        sheet.paste(im, (c * cw + (cw - im.width) // 2, r * ch + 40), im)
        d.text((c * cw + 14, r * ch + 12), k, fill=(90, 100, 120) if th.get("light", True) else (210, 220, 245))
    sheet.save(out)
    return out
