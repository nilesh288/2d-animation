"""Sprites (premultiplied RGBA arrays), sub-pixel compositing, fonts and themes."""
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SS = 2  # text and panels are drawn at 2x so camera zooms stay sharp

_PORCELAIN = {
    "bg0": (250, 249, 246), "bg1": (235, 241, 250),
    "glow": [(214, 228, 255), (210, 242, 236), (254, 232, 212)],
    "text": (15, 23, 42), "muted": (71, 85, 105),
    "panel": (255, 255, 255, 246), "edge": (203, 213, 225, 220),
    "accent": (37, 99, 235), "accent2": (217, 119, 6),
    "dot": (182, 194, 214), "shadow": 0.14, "light": True,
}

THEMES = {
    "porcelain": _PORCELAIN,
    "studio": _PORCELAIN,
    "midnight": {"bg0": (10, 14, 30), "bg1": (22, 28, 58), "glow": [(70, 90, 255), (0, 200, 200), (170, 80, 255)],
                 "text": (240, 244, 255), "muted": (150, 162, 200), "panel": (28, 36, 70, 232),
                 "edge": (110, 130, 210, 140), "accent": (90, 220, 255), "accent2": (255, 184, 77),
                 "dot": (120, 140, 220), "shadow": 0.55, "light": False},
    # Reference-inspired dark editorial theme: navy atmosphere, restrained cyan/green/coral accents.
    "pulse2pixel": {
        "bg0": (7, 13, 30), "bg1": (13, 24, 48),
        "glow": [(22, 62, 104), (10, 83, 82), (65, 39, 91)],
        "text": (246, 248, 255), "muted": (151, 169, 198),
        "panel": (12, 24, 45, 244), "edge": (65, 91, 127, 180),
        "accent": (54, 190, 244), "accent2": (255, 126, 119),
        "dot": (43, 67, 103), "shadow": 0.62, "light": False,
        "green": (67, 220, 166), "cyan": (73, 202, 247),
        "coral": (255, 126, 119), "yellow": (255, 198, 92),
        "terminal_bg": (8, 16, 32), "terminal_text": (202, 216, 237),
        "terminal_muted": (116, 137, 169), "terminal_prompt": (76, 204, 248),
        "terminal_error": (255, 126, 119), "terminal_success": (67, 220, 166),
        "syntax_keyword": (191, 154, 255), "syntax_string": (153, 224, 174),
        "syntax_number": (255, 198, 122), "syntax_comment": (116, 137, 169),
        "flat_props": True, "prop_edge": (225, 235, 248),
    },
}

FONTS = {
    "bold": ["/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf", "Inter-Bold.otf", "seguisb.ttf",
             "segoeuib.ttf", "Poppins-Bold.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "regular": ["/usr/share/fonts/opentype/inter/Inter-Medium.otf", "Inter-Medium.otf", "segoeui.ttf",
                "arial.ttf", "DejaVuSans.ttf"],
    "mono": ["JetBrainsMono-Regular.ttf", "consola.ttf", "Menlo.ttc", "DejaVuSansMono.ttf"],
}


@lru_cache(maxsize=256)
def font(size, style="bold", path=None):
    for name in ([path] if path else []) + FONTS[style]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


class Sprite:
    """Premultiplied RGBA with a lazy mip chain. `scale` = sprite pixels per world unit."""

    def __init__(self, image, scale=1.0):
        a = np.array(image.convert("RGBA"), np.float32)
        a[..., :3] *= a[..., 3:] / 255.0
        self.mips = [np.clip(a + 0.5, 0, 255).astype(np.uint8)]
        self.scale = scale
        self.h, self.w = a.shape[:2]
        self.size = (self.w / scale, self.h / scale)      # world units
        self._blur = None

    def level(self, ratio):
        """Pick a mip for `ratio` = screen pixels per sprite pixel."""
        n = 0
        while ratio < 0.5 and n < 4:
            ratio *= 2
            n += 1
        while len(self.mips) <= n:
            m = self.mips[-1]
            self.mips.append(cv2.resize(m, (max(1, m.shape[1] // 2), max(1, m.shape[0] // 2)),
                                        interpolation=cv2.INTER_AREA))
        return self.mips[n]

    def blurred(self):
        if self._blur is None:
            pad = int(14 * self.scale)
            a = cv2.copyMakeBorder(self.mips[0], pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
            b = Sprite.__new__(Sprite)
            b.mips = [cv2.GaussianBlur(a, (0, 0), 5 * self.scale)]
            b.scale, b.h, b.w = self.scale, a.shape[0], a.shape[1]
            b.size = (b.w / b.scale, b.h / b.scale)
            b._blur = b
            self._blur = b
        return self._blur


def blit(canvas, sprite, cx, cy, zoom, alpha=1.0, reveal=1.0):
    """Composite `sprite` centred at screen (cx, cy); zoom = screen px per world unit."""
    if alpha <= 0.004 or zoom <= 0:
        return
    ratio = zoom / sprite.scale
    src = sprite.level(ratio)
    sh, sw = src.shape[:2]
    kx = sprite.w * ratio / sw
    ky = sprite.h * ratio / sh
    left, top = cx - sw * kx / 2, cy - sh * ky / 2
    H, W = canvas.shape[:2]
    x0, y0 = max(0, int(left)), max(0, int(top))
    x1, y1 = min(W, int(np.ceil(left + sw * kx)) + 1), min(H, int(np.ceil(top + sh * ky)) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    M = np.float32([[kx, 0, left - x0], [0, ky, top - y0]])
    patch = cv2.warpAffine(src, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_CONSTANT, borderValue=0).astype(np.float32)
    if reveal < 1.0:                                      # soft left-to-right wipe
        xs = (np.arange(x0, x1) - left) / max(1.0, sw * kx)
        patch *= np.clip((reveal * 1.25 - xs) / 0.25, 0, 1)[None, :, None]
    patch *= min(1.0, alpha)
    roi = canvas[y0:y1, x0:x1]
    roi[:] = np.clip(patch[..., :3] + roi * (1 - patch[..., 3:] / 255.0), 0, 255)


def panel(w, h, theme, radius=28, fill=None, edge=None):
    """Rounded glass panel with soft shadow, w/h in world units. Returns (image, pad)."""
    pad = 40
    W, H = int((w + 2 * pad) * SS), int((h + 2 * pad) * SS)
    shadow = np.zeros((H, W), np.uint8)
    sd = Image.fromarray(shadow)
    ImageDraw.Draw(sd).rounded_rectangle(
        (pad * SS, (pad + 14) * SS, (pad + w) * SS, (pad + h + 14) * SS), radius * SS,
        fill=int(255 * theme["shadow"]))
    soft = cv2.GaussianBlur(np.array(sd), (0, 0), 14 * SS)
    img = Image.new("RGBA", (W, H))
    img.putalpha(Image.fromarray(soft))
    top = Image.new("RGBA", (W, H))
    ImageDraw.Draw(top).rounded_rectangle(
        (pad * SS, pad * SS, (pad + w) * SS, (pad + h) * SS), radius * SS,
        fill=fill or theme["panel"], outline=edge or theme["edge"], width=2 * SS)
    img.alpha_composite(top)
    return img, pad


def wrap(text, f, width):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and f.getlength(trial) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


def wrap_mono(text, f, width):
    """Wrap monospace terminal text within `width` px while preserving indent on fitting lines."""
    if not text or f.getlength(text) <= width:
        return [text]
    lines, cur = [], ""
    lead = text[:len(text) - len(text.lstrip(" "))]
    for token in text.split(" "):
        cand = f"{cur} {token}" if cur else f"{lead}{token}"
        if f.getlength(cand) <= width:
            cur = cand
            continue
        if cur:
            lines.append(cur)
            cur = ""
        if f.getlength(token) <= width:
            cur = token
        else:
            chunk = ""
            for ch in token:
                if chunk and f.getlength(chunk + ch) > width:
                    lines.append(chunk)
                    chunk = ch
                else:
                    chunk += ch
            cur = chunk
    if cur or not lines:
        lines.append(cur)
    return lines
