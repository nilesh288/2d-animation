"""Turn story nodes into sprites. Dynamic nodes (typing, counting) are cached by state."""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

from . import images, placeholder
from .gfx import SS, Sprite, font, panel, wrap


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
            width = node.get("width") or max(f.getlength(t) for t in lines) / SS + 84
            h = 92 + 44 * len(lines)
            im, pad = panel(width, h, self.theme, radius=22, fill=(11, 15, 34, 248))
            d = ImageDraw.Draw(im)
            for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
                d.ellipse(((pad + 26 + i * 30) * SS, (pad + 24) * SS, (pad + 42 + i * 30) * SS, (pad + 40) * SS), fill=c)
            left = chars
            for i, t in enumerate(lines):
                part = t[:max(0, left)]
                y = (pad + 82 + 44 * i) * SS
                d.text(((pad + 40) * SS, y), part, font=f, anchor="lm",
                       fill=(120, 230, 255) if t.startswith("$") else (206, 216, 245))
                if cursor and 0 <= left <= len(t):
                    x = (pad + 40) * SS + f.getlength(part)
                    d.rectangle((x + 4, y - 17 * SS, x + 18, y + 17 * SS), fill=(255, 184, 77))
                left -= len(t) + 1
            return Sprite(im, SS)
        return self._get(("code", node["id"], chars, cursor), make)

    def terminal(self, node, lines, cursor):
        """Fixed-size window; only the latest state of each terminal is kept in memory."""
        width, rows = node.get("width", 1040), node.get("rows", 11)
        key = (tuple(lines[-rows:]), cursor)
        slot = ("term", node["id"], id(node))
        if self.cache.get(slot, (None,))[0] != key:
            h = 96 + 42 * rows
            blank = ("termbg", width, rows)
            if blank not in self.cache:
                im, pad = panel(width, h, self.theme, radius=22, fill=(9, 13, 30, 250))
                d = ImageDraw.Draw(im)
                for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
                    d.ellipse(((pad + 26 + i * 30) * SS, (pad + 22) * SS, (pad + 42 + i * 30) * SS, (pad + 38) * SS), fill=c)
                self.cache[blank] = (im, pad)
            base, pad = self.cache[blank]
            im = base.copy()
            d = ImageDraw.Draw(im)
            f = self._font(27, "mono")
            d.text(((pad + width / 2) * SS, (pad + 30) * SS), node.get("title", "Terminal"),
                   font=self._font(22, "regular"), fill=(140, 152, 190), anchor="mm")
            shown = lines[-rows:]
            for i, (text, kind) in enumerate(shown):
                y = (pad + 82 + 42 * i) * SS
                color = {"cmd": (125, 232, 255), "out": (188, 198, 228), "note": (255, 196, 105)}[kind]
                d.text(((pad + 34) * SS, y), text, font=f, fill=color, anchor="lm")
                if cursor and i == len(shown) - 1:
                    x = (pad + 34) * SS + f.getlength(text)
                    d.rectangle((x + 4, y - 16 * SS, x + 18, y + 16 * SS), fill=(255, 184, 77))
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


    def diagram(self, node, elapsed=0.0):
        """Draw an editable, narration-timed 2D diagram without external artwork."""
        from PIL import ImageFont
        width = max(80, int(node.get("width", 900)))
        height = max(80, int(node.get("height", 520)))
        key = ("diagram", node["id"], int(max(0.0, elapsed) * 15))
        def make():
            im = Image.new("RGBA", (width * SS, height * SS), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            palette = {"text": self.theme["text"], "muted": self.theme["muted"], "accent": self.theme["accent"],
                       "accent2": self.theme["accent2"], "white": (255,255,255), "cyan": (34,211,238),
                       "blue": (59,130,246), "amber": (245,158,11), "green": (34,197,94),
                       "red": (239,68,68), "purple": (168,85,247)}
            def col(v, default):
                if v is None: return default
                if isinstance(v, (list, tuple)): return tuple(v)
                if isinstance(v, str) and v.startswith("#"):
                    h=v[1:]; return tuple(int(h[i:i+2],16) for i in (0,2,4))
                return palette.get(v, default)
            def px(v): return int(float(v)*SS)
            for e in node.get("elements", []):
                start=float(e.get("start",0)); dur=max(.001,float(e.get("duration",.45)))
                p=max(0.0,min(1.0,(elapsed-start)/dur))
                if p <= 0: continue
                typ=e.get("type","rect"); stroke=col(e.get("stroke","accent"),self.theme["accent"])
                fill=col(e.get("fill"),(0,0,0,0)); sw=max(1,px(e.get("stroke_width",4)))
                x,y=float(e.get("x",0)),float(e.get("y",0)); w,h=float(e.get("w",100)),float(e.get("h",80))
                box=(px(x),px(y),px(x+w),px(y+h))
                if typ in ("rect","rounded_rect","ellipse","circle"):
                    if typ=="circle":
                        rad=float(e.get("r",w/2)); box=(px(x-rad),px(y-rad),px(x+rad),px(y+rad))
                    if typ in ("ellipse","circle"): d.ellipse(box,fill=fill,outline=stroke,width=sw)
                    elif typ=="rounded_rect": d.rounded_rectangle(box,radius=px(e.get("radius",18)),fill=fill,outline=stroke,width=sw)
                    else: d.rectangle(box,fill=fill,outline=stroke,width=sw)
                elif typ in ("line","arrow","polyline"):
                    pts=[(px(a),px(b)) for a,b in e.get("points",[[x,y],[x+w,y+h]])]
                    if len(pts)>=2:
                        if typ in ("line","arrow") and len(pts)==2 and p<1:
                            a,b=pts; pts=[a,(int(a[0]+(b[0]-a[0])*p),int(a[1]+(b[1]-a[1])*p))]
                        d.line(pts,fill=stroke,width=sw,joint="curve")
                        if typ=="arrow" and p>=.98:
                            import math
                            a,b=pts[-2],pts[-1]; ang=math.atan2(b[1]-a[1],b[0]-a[0]); L=px(e.get("head",16))
                            q1=(int(b[0]-L*math.cos(ang-.55)),int(b[1]-L*math.sin(ang-.55)))
                            q2=(int(b[0]-L*math.cos(ang+.55)),int(b[1]-L*math.sin(ang+.55)))
                            d.polygon([b,q1,q2],fill=stroke)
                elif typ=="text":
                    words=str(e.get("text","")).split(); delay=max(.01,float(e.get("word_delay",.12)))
                    count=min(len(words),max(0,int((elapsed-start)/delay)+1))
                    shown=" ".join(words[:count]); size=px(e.get("font_size",30))
                    try: ft=ImageFont.truetype(self.font_path or "DejaVuSans-Bold.ttf",size)
                    except OSError: ft=self._font(e.get("font_size",30))
                    d.text((px(x),px(y)),shown,font=ft,fill=col(e.get("color","text"),self.theme["text"]),anchor=e.get("anchor","lt"))
            return Sprite(im,SS)
        return self._get(key,make)
