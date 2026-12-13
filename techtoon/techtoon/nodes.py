"""Turn story nodes into sprites. Dynamic nodes (typing, counting) are cached by state."""
from collections import OrderedDict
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
        self.diagram_cache = OrderedDict()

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


    def diagram(self, node, elapsed=0.0, speech_words=None, speech_time=None, speech_offset=0.0):
        """Rasterize editable vector elements; no generated PNG is needed for native diagrams."""
        import re
        import math
        from PIL import ImageFont

        width = max(80, int(node.get("width", 900)))
        height = max(80, int(node.get("height", 520)))
        im = Image.new("RGBA", (width * SS, height * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        palette = {
            "text": self.theme["text"], "muted": self.theme["muted"],
            "accent": self.theme["accent"], "accent2": self.theme["accent2"],
            "panel": self.theme["panel"], "white": (255, 255, 255),
            "cyan": (34, 211, 238), "blue": (59, 130, 246),
            "amber": (245, 158, 11), "green": (34, 197, 94),
            "red": (239, 68, 68), "purple": (168, 85, 247),
        }

        def color(value, default):
            if value is None:
                return default
            if isinstance(value, str) and value.startswith("#") and len(value) == 7:
                return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))
            if isinstance(value, (list, tuple)) and len(value) in (3, 4):
                return tuple(value)
            return palette.get(value, default)

        def px(value):
            return int(round(float(value) * SS))

        def token(value):
            return re.sub(r"[^a-z0-9']+", "", str(value).lower().replace("’", "'"))

        def element_start(element):
            base = float(element.get("start", 0))
            sync_word = element.get("sync_word")
            if sync_word and speech_words:
                needle = token(sync_word)
                cue = next((item for item in speech_words if token(item.get("word", "")) == needle), None)
                if cue is not None:
                    return float(cue["start"]) - float(speech_offset) + float(element.get("sync_offset", 0.0))
            return base

        def visible_words(element):
            target_words = str(element.get("text", "")).split()
            if element.get("sync") and speech_words and speech_time is not None:
                cursor = 0
                visible = []
                delay = max(0.01, float(element.get("word_delay", 0.12)))
                for word_index, word in enumerate(target_words):
                    needle = token(word)
                    found = None
                    for j in range(cursor, len(speech_words)):
                        if token(speech_words[j].get("word", "")) == needle:
                            found = j
                            break
                    if found is not None:
                        if speech_time >= float(speech_words[found]["start"]):
                            visible.append(word)
                        cursor = found + 1
                    elif elapsed - element_start(element) >= word_index * delay:
                        visible.append(word)
                return tuple(visible)
            delay = max(0.01, float(element.get("word_delay", 0.12)))
            return tuple(word for index, word in enumerate(target_words)
                         if elapsed - float(element.get("start", 0)) >= index * delay)

        states = []
        for element in node.get("elements", []):
            start = element_start(element)
            duration = max(0.001, float(element.get("duration", 0.45)))
            progress = max(0.0, min(1.0, (elapsed - start) / duration))
            if element.get("type") == "text":
                state = (progress > 0, visible_words(element))
            else:
                state = round(progress * 30) / 30
            states.append((element.get("type"), state))
        cache_key = (id(node), tuple(states))
        cached = self.diagram_cache.get(cache_key)
        if cached is not None:
            self.diagram_cache.move_to_end(cache_key)
            return cached

        def draw_symbol(target, kind, x, y, w, h, stroke, fill, sw):
            """Reusable line-art library for common technical objects."""
            cx, cy = x + w / 2, y + h / 2
            L, T, R, B = px(x), px(y), px(x + w), px(y + h)
            Cx, Cy = px(cx), px(cy)
            ww, hh, s = px(w), px(h), max(1, px(sw))
            def line(points, width=s):
                target.line([(px(a), px(b)) for a, b in points], fill=stroke, width=width, joint="curve")
            def rect(a, b, c, e, radius=12, color_fill=None):
                target.rounded_rectangle((px(a), px(b), px(c), px(e)), radius=px(radius),
                                          outline=stroke, fill=color_fill, width=s)
            def ellipse(a, b, c, e, color_fill=None):
                target.ellipse((px(a), px(b), px(c), px(e)), outline=stroke, fill=color_fill, width=s)
            def arc(a, b, c, e, begin, end, width=s):
                target.arc((px(a), px(b), px(c), px(e)), begin, end, fill=stroke, width=width)

            if kind in ("chip", "cpu", "gpu", "microchip", "memory"):
                rect(x+w*.20, y+h*.18, x+w*.80, y+h*.82, 20, fill)
                pins = 5 if kind in ("gpu", "memory") else 4
                for i in range(pins):
                    q = (i + 1) / (pins + 1)
                    line([(x+w*.08, y+h*q), (x+w*.20, y+h*q)])
                    line([(x+w*.80, y+h*q), (x+w*.92, y+h*q)])
                    line([(x+w*q, y+h*.06), (x+w*q, y+h*.18)])
                    line([(x+w*q, y+h*.82), (x+w*q, y+h*.94)])
                if kind == "gpu":
                    ellipse(x+w*.32, y+h*.30, x+w*.57, y+h*.68)
                    ellipse(x+w*.39, y+h*.37, x+w*.50, y+h*.61)
                    rect(x+w*.62, y+h*.32, x+w*.74, y+h*.47, 4)
                    rect(x+w*.62, y+h*.54, x+w*.74, y+h*.69, 4)
                elif kind == "memory":
                    for i in range(4):
                        line([(x+w*(.32+i*.10), y+h*.34), (x+w*(.32+i*.10), y+h*.66)])
                else:
                    rect(x+w*.34, y+h*.32, x+w*.66, y+h*.68, 8)
                    line([(x+w*.42, y+h*.42), (x+w*.58, y+h*.42)])
                    line([(x+w*.42, y+h*.50), (x+w*.58, y+h*.50)])
                    line([(x+w*.42, y+h*.58), (x+w*.54, y+h*.58)])
            elif kind in ("server", "server_rack"):
                rect(x+w*.23, y+h*.06, x+w*.77, y+h*.94, 16, fill)
                for i in range(3):
                    yy = y+h*(.18+i*.25)
                    rect(x+w*.31, yy, x+w*.69, yy+h*.16, 5)
                    ellipse(x+w*.36, yy+h*.055, x+w*.39, yy+h*.105, stroke)
                    line([(x+w*.45, yy+h*.08), (x+w*.63, yy+h*.08)])
            elif kind == "router":
                rect(x+w*.16, y+h*.48, x+w*.84, y+h*.88, 18, fill)
                line([(x+w*.28,y+h*.49),(x+w*.22,y+h*.08)])
                line([(x+w*.72,y+h*.49),(x+w*.78,y+h*.08)])
                for i in range(3):
                    ellipse(x+w*(.36+i*.10), y+h*.65, x+w*(.39+i*.10), y+h*.70, stroke)
                arc(x+w*.36,y+h*.03,x+w*.64,y+h*.42,205,335)
            elif kind in ("monitor", "display"):
                rect(x+w*.10,y+h*.08,x+w*.90,y+h*.68,18,fill)
                line([(cx,y+h*.68),(cx,y+h*.87)])
                line([(x+w*.34,y+h*.88),(x+w*.66,y+h*.88)])
                line([(x+w*.18,y+h*.55),(x+w*.42,y+h*.31),(x+w*.60,y+h*.46),(x+w*.80,y+h*.24)])
            elif kind == "laptop":
                rect(x+w*.18,y+h*.08,x+w*.82,y+h*.70,14,fill)
                target.rectangle((px(x+w*.10),px(y+h*.73),px(x+w*.90),px(y+h*.85)),outline=stroke,fill=fill,width=s)
                line([(x+w*.10,y+h*.85),(x+w*.90,y+h*.85)])
            elif kind in ("phone", "smartphone"):
                rect(x+w*.29,y+h*.04,x+w*.71,y+h*.96,28,fill)
                line([(x+w*.42,y+h*.13),(x+w*.58,y+h*.13)])
                ellipse(x+w*.47,y+h*.87,x+w*.53,y+h*.93)
                rect(x+w*.34,y+h*.20,x+w*.66,y+h*.80,4)
            elif kind in ("satellite", "satellite_dish"):
                rect(x+w*.40,y+h*.34,x+w*.60,y+h*.66,8,fill)
                for side in (-1,1):
                    xa, xb = (x+w*.04,x+w*.34) if side<0 else (x+w*.66,x+w*.96)
                    rect(xa,y+h*.25,xb,y+h*.75,4)
                    for i in range(1,4):
                        line([(xa+(xb-xa)*i/4,y+h*.25),(xa+(xb-xa)*i/4,y+h*.75)])
                    line([(x+w*.34,y+h*.50),(x+w*.40,y+h*.50)])
                    line([(x+w*.60,y+h*.50),(x+w*.66,y+h*.50)])
                line([(cx,y+h*.34),(cx,y+h*.12)])
                ellipse(cx-w*.06,y+h*.04,cx+w*.06,y+h*.20)
            elif kind in ("database", "db"):
                ellipse(x+w*.18,y+h*.10,x+w*.82,y+h*.34,fill)
                target.rectangle((px(x+w*.18),px(y+h*.22),px(x+w*.82),px(y+h*.78)),outline=stroke,fill=fill,width=s)
                arc(x+w*.18,y+h*.65,x+w*.82,y+h*.90,0,180)
                arc(x+w*.18,y+h*.37,x+w*.82,y+h*.60,0,180)
                arc(x+w*.18,y+h*.10,x+w*.82,y+h*.34,0,180)
            elif kind in ("cloud", "internet_cloud"):
                for a,b,c,e in ((.20,.48,.52,.82),(.35,.25,.72,.82),(.57,.42,.88,.82)):
                    ellipse(x+w*a,y+h*b,x+w*c,y+h*e,fill)
                line([(x+w*.20,y+h*.65),(x+w*.88,y+h*.65)])
            elif kind in ("globe", "earth"):
                ellipse(x+w*.15,y+h*.08,x+w*.85,y+h*.92,fill)
                arc(x+w*.34,y+h*.08,x+w*.66,y+h*.92,80,280)
                arc(x+w*.34,y+h*.08,x+w*.66,y+h*.92,260,100)
                arc(x+w*.15,y+h*.30,x+w*.85,y+h*.70,0,180)
                arc(x+w*.15,y+h*.30,x+w*.85,y+h*.70,180,360)
            elif kind == "battery":
                rect(x+w*.12,y+h*.22,x+w*.85,y+h*.80,12,fill)
                target.rectangle((px(x+w*.85),px(y+h*.39),px(x+w*.94),px(y+h*.63)),fill=stroke)
                target.polygon([(px(x+w*.53),px(y+h*.29)),(px(x+w*.39),px(y+h*.55)),(px(x+w*.51),px(y+h*.55)),(px(x+w*.43),px(y+h*.72)),(px(x+w*.66),px(y+h*.46)),(px(x+w*.54),px(y+h*.46))],fill=stroke)
            elif kind in ("speaker", "audio_speaker"):
                target.polygon([(px(x+w*.18),px(y+h*.40)),(px(x+w*.42),px(y+h*.40)),(px(x+w*.70),px(y+h*.18)),(px(x+w*.70),px(y+h*.82)),(px(x+w*.42),px(y+h*.60)),(px(x+w*.18),px(y+h*.60))],outline=stroke,fill=fill)
                arc(x+w*.48,y+h*.22,x+w*.98,y+h*.78,-65,65)
                arc(x+w*.38,y+h*.08,x+w*1.12,y+h*.92,-65,65)
            elif kind == "headphones":
                arc(x+w*.18,y+h*.05,x+w*.82,y+h*.86,180,360)
                rect(x+w*.12,y+h*.47,x+w*.31,y+h*.86,8,fill)
                rect(x+w*.69,y+h*.47,x+w*.88,y+h*.86,8,fill)
            elif kind in ("microphone", "mic"):
                rect(x+w*.38,y+h*.08,x+w*.62,y+h*.58,22,fill)
                arc(x+w*.25,y+h*.18,x+w*.75,y+h*.75,0,180)
                line([(cx,y+h*.75),(cx,y+h*.91)])
                line([(x+w*.34,y+h*.92),(x+w*.66,y+h*.92)])
            elif kind in ("camera", "webcam"):
                rect(x+w*.12,y+h*.26,x+w*.88,y+h*.76,16,fill)
                ellipse(x+w*.39,y+h*.34,x+w*.65,y+h*.68)
                ellipse(x+w*.46,y+h*.41,x+w*.58,y+h*.61)
                rect(x+w*.28,y+h*.14,x+w*.48,y+h*.27,5)
            elif kind in ("gear", "cog"):
                ellipse(x+w*.28,y+h*.28,x+w*.72,y+h*.72,fill)
                ellipse(x+w*.43,y+h*.43,x+w*.57,y+h*.57)
                for i in range(8):
                    ang=i*math.pi/4
                    ax,ay=cx+math.cos(ang)*w*.32,cy+math.sin(ang)*h*.32
                    bx,by=cx+math.cos(ang)*w*.46,cy+math.sin(ang)*h*.46
                    line([(ax,ay),(bx,by)],max(2,s*2))
            elif kind in ("motor", "engine"):
                rect(x+w*.18,y+h*.24,x+w*.82,y+h*.78,16,fill)
                ellipse(x+w*.35,y+h*.34,x+w*.65,y+h*.68)
                line([(x+w*.50,y+h*.24),(x+w*.50,y+h*.08)])
                line([(x+w*.66,y+h*.24),(x+w*.78,y+h*.10)])
            elif kind in ("car", "vehicle"):
                rect(x+w*.10,y+h*.48,x+w*.90,y+h*.78,20,fill)
                target.polygon([(px(x+w*.25),px(y+h*.48)),(px(x+w*.38),px(y+h*.25)),(px(x+w*.68),px(y+h*.25)),(px(x+w*.80),px(y+h*.48))],outline=stroke,fill=fill)
                ellipse(x+w*.22,y+h*.68,x+w*.40,y+h*.88,fill)
                ellipse(x+w*.62,y+h*.68,x+w*.80,y+h*.88,fill)
            elif kind in ("antenna", "dish"):
                line([(cx,y+h*.90),(cx,y+h*.35)])
                line([(x+w*.30,y+h*.90),(x+w*.70,y+h*.90)])
                arc(x+w*.22,y+h*.04,x+w*.78,y+h*.60,205,335)
                arc(x+w*.34,y+h*.18,x+w*.66,y+h*.52,205,335)
                ellipse(cx-w*.035,y+h*.29,cx+w*.035,y+h*.36,fill=stroke)
            elif kind == "wifi":
                arc(x+w*.12,y+h*.08,x+w*.88,y+h*.84,220,320)
                arc(x+w*.27,y+h*.25,x+w*.73,y+h*.80,220,320)
                arc(x+w*.40,y+h*.43,x+w*.60,y+h*.83,220,320)
                ellipse(cx-w*.035,y+h*.82,cx+w*.035,y+h*.89,fill=stroke)
            elif kind in ("fan", "cooling_fan"):
                ellipse(x+w*.15,y+h*.08,x+w*.85,y+h*.92,fill)
                ellipse(cx-w*.09,cy-h*.09,cx+w*.09,cy+h*.09,fill=stroke)
                for i in range(4):
                    ang=i*math.pi/2
                    p1=(cx+math.cos(ang)*w*.09,cy+math.sin(ang)*h*.09)
                    p2=(cx+math.cos(ang+.45)*w*.35,cy+math.sin(ang+.45)*h*.35)
                    p3=(cx+math.cos(ang+1.4)*w*.31,cy+math.sin(ang+1.4)*h*.31)
                    target.polygon([(px(p1[0]),px(p1[1])),(px(p2[0]),px(p2[1])),(px(p3[0]),px(p3[1]))],fill=stroke)
            elif kind in ("packet", "data_packet"):
                rect(x+w*.12,y+h*.25,x+w*.88,y+h*.75,8,fill)
                for i in range(3):
                    line([(x+w*(.32+i*.16),y+h*.32),(x+w*(.32+i*.16),y+h*.68)])
            elif kind in ("waveform", "signal"):
                pts=[]
                for i in range(33):
                    xx=x+w*i/32
                    yy=cy-math.sin(i/32*math.pi*8)*h*.28*math.exp(-i/32*1.4)
                    pts.append((xx,yy))
                line(pts,max(2,s*2))
            elif kind == "circuit":
                pts=[(x+w*.1,cy),(x+w*.35,cy),(x+w*.48,y+h*.25),(x+w*.70,y+h*.25),(x+w*.88,y+h*.45)]
                line(pts,max(2,s*2))
                for a,b in (pts[0],pts[-1]):
                    ellipse(a-w*.025,b-h*.025,a+w*.025,b+h*.025,fill=stroke)
            else:
                raise ValueError(f"Unknown native symbol: {kind}")

        words_available = speech_words or []
        for element in node.get("elements", []):
            start = float(element.get("start", 0))
            duration = max(0.001, float(element.get("duration", 0.45)))
            progress = max(0.0, min(1.0, (elapsed - start) / duration))
            if progress <= 0:
                continue
            kind = element.get("type", "rect")
            stroke = color(element.get("stroke", "accent"), self.theme["accent"])
            fill = color(element.get("fill"), (0, 0, 0, 0))
            sw = max(1, px(element.get("stroke_width", 4)))
            x, y = float(element.get("x", 0)), float(element.get("y", 0))
            w, h = float(element.get("w", 100)), float(element.get("h", 80))
            box = (px(x), px(y), px(x + w), px(y + h))

            if kind in ("rect", "rounded_rect", "ellipse", "circle"):
                if kind == "circle":
                    radius = float(element.get("r", w / 2)) * progress
                    box = (px(x + w/2 - radius), px(y + h/2 - radius), px(x + w/2 + radius), px(y + h/2 + radius))
                elif kind == "ellipse":
                    box = (px(x + w*(1-progress)/2), px(y + h*(1-progress)/2),
                           px(x + w*(1+progress)/2), px(y + h*(1+progress)/2))
                elif kind in ("rect", "rounded_rect"):
                    box = (px(x), px(y), px(x + w * progress), px(y + h))
                if kind == "ellipse" or kind == "circle":
                    d.ellipse(box, fill=fill, outline=stroke, width=sw)
                elif kind == "rounded_rect":
                    d.rounded_rectangle(box, radius=px(element.get("radius", 18)), fill=fill, outline=stroke, width=sw)
                else:
                    d.rectangle(box, fill=fill, outline=stroke, width=sw)
            elif kind in ("line", "arrow", "polyline"):
                pts = element.get("points", [[x, y], [x + w, y + h]])
                pts = [(px(a), px(b)) for a, b in pts]
                if len(pts) >= 2:
                    if kind in ("line", "arrow") and len(pts) == 2:
                        a, b = pts
                        pts = [a, (int(a[0] + (b[0]-a[0])*progress), int(a[1] + (b[1]-a[1])*progress))]
                    elif kind == "polyline":
                        total_length = sum(math.hypot(pts[i+1][0]-pts[i][0], pts[i+1][1]-pts[i][1])
                                           for i in range(len(pts)-1))
                        remaining = total_length * progress
                        drawn = [pts[0]]
                        for point_index in range(len(pts)-1):
                            a, b = pts[point_index], pts[point_index+1]
                            length = math.hypot(b[0]-a[0], b[1]-a[1])
                            if remaining >= length:
                                drawn.append(b)
                                remaining -= length
                            else:
                                fraction = remaining / max(1.0, length)
                                drawn.append((int(a[0]+(b[0]-a[0])*fraction),
                                              int(a[1]+(b[1]-a[1])*fraction)))
                                break
                        pts = drawn
                    d.line(pts, fill=stroke, width=sw, joint="curve")
                    if kind == "arrow" and progress >= 0.98:
                        a, b = pts[-2], pts[-1]
                        ang = math.atan2(b[1]-a[1], b[0]-a[0])
                        length = px(element.get("head", 16))
                        q1 = (int(b[0]-length*math.cos(ang-.55)), int(b[1]-length*math.sin(ang-.55)))
                        q2 = (int(b[0]-length*math.cos(ang+.55)), int(b[1]-length*math.sin(ang+.55)))
                        d.polygon([b, q1, q2], fill=stroke)
            elif kind == "symbol":
                layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
                draw_symbol(ImageDraw.Draw(layer), str(element.get("name", "")), x, y, w, h, stroke, fill, element.get("stroke_width", 4))
                if progress < 1:
                    alpha = layer.getchannel("A").point(lambda a: int(a * progress))
                    layer.putalpha(alpha)
                im.alpha_composite(layer)
                d = ImageDraw.Draw(im)
            elif kind == "text":
                visible = visible_words(element)
                shown = " ".join(visible)
                if shown:
                    size = px(element.get("font_size", 30))
                    try:
                        ft = ImageFont.truetype(self.font_path or "DejaVuSans-Bold.ttf", size)
                    except OSError:
                        ft = self._font(element.get("font_size", 30))
                    d.text((px(x), px(y)), shown, font=ft,
                           fill=color(element.get("color", "text"), self.theme["text"]),
                           anchor=element.get("anchor", "lt"))
        sprite = Sprite(im, SS)
        self.diagram_cache[cache_key] = sprite
        self.diagram_cache.move_to_end(cache_key)
        while len(self.diagram_cache) > 8:
            self.diagram_cache.popitem(last=False)
        return sprite
