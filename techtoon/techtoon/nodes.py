"""Turn story nodes into sprites. Dynamic nodes (typing, counting) are cached by state."""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

from . import images, placeholder, props as P
from .gfx import SS, Sprite, font, panel, wrap, wrap_mono


class Factory:
    def __init__(self, project, story, theme, font_path=None):
        self.dir = Path(project) / "assets"
        self.assets = story.get("assets", {})
        self.theme, self.font_path = theme, font_path
        self.cache, self.missing = {}, set()

    def _font(self, size, style="bold"):
        return font(int(size * SS), style, self.font_path if style != "mono" else None)

    def _get(self, key, make):
        if key not in self.cache:
            self.cache[key] = make()
        return self.cache[key]

    # ---- images ----------------------------------------------------------
    def image(self, aid, height):
        def make():
            path = self.dir / f"{aid}.png"
            if path.is_file():
                im = images.matte(Image.open(path))
            else:
                self.missing.add(f"{aid}.png")
                im = placeholder.draw(self.assets[aid].get("art", "chip"), light=self.theme.get("light", False))
            return Sprite(im, im.height / height)
        return self._get(("img", aid, height), make)

    def prop(self, node, st, ph):
        """Sprite of a drawn prop in state `st` (LRU cache: animated states would otherwise pile up)."""
        size = node.get("size", 360)
        key = P.key_of(node["kind"], st, ph, size)
        lru = self.__dict__.setdefault("_prop_lru", {})
        if key in lru:
            lru[key] = lru.pop(key)
            return lru[key]
        im = P.render(node["kind"], P.quantise(st), ph, self.theme, size)
        sp = Sprite(im, im.height / size)
        lru[key] = sp
        while len(lru) > 40:
            lru.pop(next(iter(lru)))
        return sp

    def halo(self, w, h):
        """Soft accent glow that sits behind a highlighted object (replaces the old amber ring)."""
        import numpy as np
        wb, hb = max(40, int(round(w / 20.0)) * 20), max(40, int(round(h / 20.0)) * 20)

        def make():
            W, H = int(wb * SS), int(hb * SS)
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            dx, dy = (xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)
            a = np.exp(-(dx * dx + dy * dy) * 2.4) * 0.55
            col = self.theme["accent"]
            rgba = np.zeros((H, W, 4), np.uint8)
            rgba[..., 0], rgba[..., 1], rgba[..., 2] = col[0], col[1], col[2]
            rgba[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
            return Sprite(Image.fromarray(rgba, "RGBA"), SS)
        return self._get(("halo", wb, hb), make)

    def prop_size(self, node):
        w, h = P.design_size(node["kind"], node.get("state") or {})
        size = node.get("size", 360)
        return size * w / h, size

    def shadow(self, width):
        """Soft elliptical contact shadow that grounds an object on the canvas."""
        import numpy as np
        wb = int(round(width / 20.0)) * 20 or 20
        def make():
            W, H = int(wb * SS * 1.3), int(wb * SS * 0.30)
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            dx, dy = (xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)
            a = np.exp(-(dx * dx + dy * dy) * 3.2) * min(0.6, self.theme.get("shadow", 0.14) * 2.2)
            rgba = np.zeros((H, W, 4), np.uint8)
            rgba[..., 0], rgba[..., 1], rgba[..., 2] = 22, 30, 60
            rgba[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
            return Sprite(Image.fromarray(rgba, "RGBA"), SS)
        return self._get(("shadow", wb), make)

    def plate(self, aid, size):
        def make():
            path = self.dir / f"{aid}.png"
            if not path.is_file():
                self.missing.add(f"{aid}.png")
                return None
            return Image.open(path).convert("RGB")
        return self._get(("plate", aid), make)

    # ---- text ------------------------------------------------------------
    def label(self, text, sub=None):
        def make():
            f, g = self._font(36), self._font(24, "regular")
            w = max(f.getlength(text), g.getlength(sub or "")) / SS + 64
            h = 66 if not sub else 104
            im, pad = panel(w, h, self.theme, radius=22)
            d = ImageDraw.Draw(im)
            cx = (pad + w / 2) * SS
            d.text((cx, (pad + 33) * SS), text, font=f, fill=self.theme["text"], anchor="mm")
            if sub:
                d.text((cx, (pad + 75) * SS), sub, font=g, fill=self.theme["muted"], anchor="mm")
            return Sprite(im, SS)
        return self._get(("label", text, sub), make)

    def chip(self, text, color):
        def make():
            f = self._font(30)
            w = f.getlength(text) / SS + 46
            edge_c = (255, 255, 255, 200) if not self.theme.get("light") else (15, 23, 42, 45)
            im, pad = panel(w, 56, self.theme, radius=28, fill=color + (255,), edge=edge_c)
            lum = 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]
            txt_c = (15, 23, 42) if lum > 155 else (255, 255, 255)
            ImageDraw.Draw(im).text(((pad + w / 2) * SS, (pad + 28) * SS), text, font=f,
                                    fill=txt_c, anchor="mm")
            return Sprite(im, SS)
        return self._get(("chip", text, color), make)

    def word(self, text, size, color):
        def make():
            f = self._font(size)
            im = Image.new("RGBA", (int(f.getlength(text)) + 8 * SS, int(size * 1.45 * SS)))
            ImageDraw.Draw(im).text((4 * SS, size * SS), text, font=f, fill=color, anchor="ls")
            return Sprite(im, SS)
        return self._get(("word", text, size, color), make)

    def card(self, node, rows):
        """`rows` = how many bullet lines are visible (they arrive one by one)."""
        def make():
            width = node.get("width", 520)
            f, g = self._font(40), self._font(29, "regular")
            title = wrap(node["title"], f, (width - 76) * SS)
            body = [wrap(x, g, (width - 112) * SS) for x in node.get("lines", [])]
            h = 56 + 52 * len(title) + sum(18 + 40 * len(r) for r in body) + (16 if body else 0)
            im, pad = panel(width, h, self.theme)
            d = ImageDraw.Draw(im)
            x, y = pad + 38, pad + 28
            d.rounded_rectangle(((pad + 38) * SS, (pad + 14) * SS, (pad + 98) * SS, (pad + 20) * SS), 3 * SS,
                                fill=self.theme["accent"])
            for t in title:
                d.text((x * SS, (y + 26) * SS), t, font=f, fill=self.theme["text"], anchor="lm")
                y += 52
            y += 16
            for i, r in enumerate(body):
                y += 18
                if i < rows:
                    d.ellipse(((x + 2) * SS, (y + 14) * SS, (x + 14) * SS, (y + 26) * SS), fill=self.theme["accent2"])
                    for k, t in enumerate(r):
                        d.text(((x + 34) * SS, (y + 20 + 40 * k) * SS), t, font=g, fill=self.theme["muted"], anchor="lm")
                y += 40 * len(r)
            return Sprite(im, SS)
        return self._get(("card", node["id"], node["title"], rows), make)

    def code(self, node, chars, cursor):
        def make():
            f = self._font(28, "mono")
            lines = node["text"].split("\n")
            auto_w = max((f.getlength(t) for t in lines), default=0.0) / SS + 84
            width = max(float(node.get("width") or 0.0), auto_w)
            h = 92 + 44 * len(lines)
            im, pad = panel(width, h, self.theme, radius=22, fill=tuple(self.theme.get("terminal_bg", (11, 15, 34))) + (248,))
            d = ImageDraw.Draw(im)
            for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
                d.ellipse(((pad + 26 + i * 30) * SS, (pad + 24) * SS, (pad + 42 + i * 30) * SS, (pad + 40) * SS), fill=c)
            left = chars
            for i, t in enumerate(lines):
                part = t[:max(0, left)]
                y = (pad + 82 + 44 * i) * SS
                d.text(((pad + 40) * SS, y), part, font=f, anchor="lm",
                       fill=self.theme.get("terminal_prompt", (120, 230, 255)) if t.startswith("$") else self.theme.get("terminal_text", (206, 216, 245)))
                if cursor and 0 <= left <= len(t):
                    x = (pad + 40) * SS + f.getlength(part)
                    d.rectangle((x + 4, y - 17 * SS, x + 18, y + 17 * SS), fill=self.theme.get("yellow", (255, 184, 77)))
                left -= len(t) + 1
            return Sprite(im, SS)
        return self._get(("code", node["id"], chars, cursor), make)

    def terminal(self, node, lines, cursor):
        """Fixed-size window; wraps lines inside width and keeps only the latest rows."""
        width, rows = node.get("width", 1040), node.get("rows", 11)
        f = self._font(27, "mono")
        do_wrap = node.get("wrap", True)
        usable_ss = max(120.0, width - 68.0) * SS
        wrapped = []
        for text, kind in lines:
            parts = wrap_mono(text, f, usable_ss) if (do_wrap and text) else [text]
            for part in (parts or [""]):
                wrapped.append((part, kind))
        shown = wrapped[-rows:]
        key = (tuple(shown), cursor)
        slot = ("term", node["id"], id(node))
        if self.cache.get(slot, (None,))[0] != key:
            h = 96 + 42 * rows
            blank = ("termbg", width, rows)
            if blank not in self.cache:
                im, pad = panel(width, h, self.theme, radius=22, fill=tuple(self.theme.get("terminal_bg", (9, 13, 30))) + (250,))
                d = ImageDraw.Draw(im)
                for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
                    d.ellipse(((pad + 26 + i * 30) * SS, (pad + 22) * SS, (pad + 42 + i * 30) * SS, (pad + 38) * SS), fill=c)
                self.cache[blank] = (im, pad)
            base, pad = self.cache[blank]
            im = base.copy()
            d = ImageDraw.Draw(im)
            d.text(((pad + width / 2) * SS, (pad + 30) * SS), node.get("title", "Terminal"),
                   font=self._font(22, "regular"), fill=self.theme.get("terminal_muted", (140, 152, 190)), anchor="mm")
            for i, (text, kind) in enumerate(shown):
                y = (pad + 82 + 42 * i) * SS
                color = {"cmd": self.theme.get("terminal_prompt", (125, 232, 255)), "out": self.theme.get("terminal_text", (188, 198, 228)), "note": self.theme.get("yellow", (255, 196, 105))}[kind]
                d.text(((pad + 34) * SS, y), text, font=f, fill=color, anchor="lm")
                if cursor and i == len(shown) - 1:
                    x = (pad + 34) * SS + f.getlength(text)
                    d.rectangle((x + 4, y - 16 * SS, x + 18, y + 16 * SS), fill=self.theme.get("yellow", (255, 184, 77)))
            self.cache[slot] = (key, Sprite(im, SS))
        return self.cache[slot][1]

    def stat(self, node, value):
        def make():
            f, g = self._font(96), self._font(30, "regular")
            text = f"{node.get('prefix', '')}{value}{node.get('suffix', '')}"
            full = f"{node.get('prefix', '')}{node['value']}{node.get('suffix', '')}"
            cap = node.get("caption", "")
            w = max(f.getlength(full), g.getlength(cap)) / SS + 90
            im, pad = panel(w, 210, self.theme)
            d = ImageDraw.Draw(im)
            cx = (pad + w / 2) * SS
            d.text((cx, (pad + 84) * SS), text, font=f, fill=self.theme["accent"], anchor="mm")
            d.text((cx, (pad + 164) * SS), cap, font=g, fill=self.theme["muted"], anchor="mm")
            return Sprite(im, SS)
        return self._get(("stat", node["id"], value), make)
