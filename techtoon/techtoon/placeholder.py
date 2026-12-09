"""Stand-in isometric art, used only until the generated PNG exists."""
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw

S = 900
BLUE, DEEP, CYAN, AMBER, WHITE = (76, 104, 240), (48, 58, 140), (80, 220, 245), (255, 180, 80), (225, 232, 255)


def _shade(c, k):
    return tuple(int(min(255, v * k)) for v in c)


def _iso(x, y, z):
    return (S / 2 + (x - y) * 0.866, S / 2 + (x + y) * 0.5 - z)


def _box(d, x, y, z, w, dp, h, color):
    p = lambda a, b, c: _iso(x + a, y + b, z + c)
    d.polygon([p(0, dp, 0), p(w, dp, 0), p(w, dp, h), p(0, dp, h)], fill=_shade(color, 0.78))
    d.polygon([p(w, 0, 0), p(w, dp, 0), p(w, dp, h), p(w, 0, h)], fill=_shade(color, 0.56))
    d.polygon([p(0, 0, h), p(w, 0, h), p(w, dp, h), p(0, dp, h)], fill=_shade(color, 1.12))
    d.line([p(0, dp, h), p(w, dp, h), p(w, 0, h)], fill=_shade(color, 1.45), width=3)


def _extrude(im, shape, color, depth=46, top=None):
    """shape(draw, dx, dy, fill) paints a silhouette; returns it with depth and a lit face."""
    d = ImageDraw.Draw(im)
    for i in range(depth, 0, -2):
        shape(d, i * 0.8, i * 0.55, _shade(color, 0.42 + 0.2 * (1 - i / depth)) + (255,))
    mask = Image.new("L", (S, S))
    shape(ImageDraw.Draw(mask), 0, 0, 255)
    ramp = np.linspace(1.35, 0.82, S)[:, None, None] * np.array(top or color, np.float32)[None, None, :]
    face = Image.fromarray(np.clip(np.repeat(ramp, S, axis=1), 0, 255).astype(np.uint8)).convert("RGBA")
    im.paste(face, (0, 0), mask)


def _rr(box, r):
    return lambda d, x, y, f: d.rounded_rectangle((box[0] + x, box[1] + y, box[2] + x, box[3] + y), r, fill=f)


def _poly(pts):
    return lambda d, x, y, f: d.polygon([(a + x, b + y) for a, b in pts], fill=f)


def _icon(im, art):
    d = ImageDraw.Draw(im)
    if art == "folder":
        _extrude(im, _rr((170, 230, 440, 360), 36), _shade(BLUE, 0.8))
        _extrude(im, _rr((170, 300, 720, 660), 44), BLUE)
        d.rounded_rectangle((230, 590, 460, 612), 11, fill=CYAN)
    elif art == "shield":
        _extrude(im, _poly([(450, 150), (710, 250), (680, 520), (450, 730), (220, 520), (190, 250)]), BLUE)
        d.line([(340, 430), (425, 520), (575, 345)], fill=WHITE, width=46, joint="curve")
    elif art == "gear":
        def gear(dr, x, y, f):
            pts = []
            for i in range(48):
                a = i / 48 * 2 * math.pi
                r = 290 if i % 6 in (0, 1, 2) else 225
                pts.append((450 + r * math.cos(a) + x, 440 + r * math.sin(a) + y))
            dr.polygon(pts, fill=f)
        _extrude(im, gear, BLUE)
        d.ellipse((345, 335, 555, 545), fill=DEEP, outline=CYAN, width=16)
    elif art == "box":
        _box(d, -190, -190, -200, 380, 380, 300, BLUE)
        _box(d, -40, -190, 100, 80, 380, 6, AMBER)
    elif art == "disk":
        _extrude(im, _rr((170, 260, 730, 620), 46), (92, 112, 190))
        d.ellipse((240, 310, 500, 570), fill=DEEP, outline=CYAN, width=12)
        d.ellipse((345, 415, 395, 465), fill=WHITE)
        for y in (340, 400, 460):
            d.rounded_rectangle((560, y, 680, y + 22), 11, fill=AMBER if y == 460 else WHITE)
    elif art == "ram":
        _extrude(im, _rr((110, 330, 790, 540), 20), (40, 132, 140))
        for x in range(150, 740, 122):
            d.rounded_rectangle((x, 370, x + 92, 470), 10, fill=(20, 26, 60))
        for x in range(130, 770, 36):
            d.rectangle((x, 540, x + 20, 590), fill=AMBER)
    elif art in ("terminal", "monitor"):
        _extrude(im, _rr((380, 600, 520, 700), 10), (92, 112, 190))
        _extrude(im, _rr((290, 680, 610, 715), 16), (92, 112, 190))
        _extrude(im, _rr((130, 200, 770, 610), 40), (110, 128, 200))
        d.rounded_rectangle((162, 232, 738, 578), 22, fill=(14, 19, 46))
        if art == "terminal":
            d.line([(210, 290), (270, 340), (210, 390)], fill=CYAN, width=26, joint="curve")
            d.rounded_rectangle((300, 378, 440, 400), 10, fill=AMBER)
            for y, w in ((450, 420), (505, 300)):
                d.rounded_rectangle((210, y, 210 + w, y + 20), 10, fill=(90, 104, 170))
        else:
            for i, c in enumerate((CYAN, WHITE, WHITE)):
                d.rounded_rectangle((220, 290 + i * 90, 680, 350 + i * 90), 18,
                                    fill=BLUE if i == 0 else (44, 54, 112), outline=c if i == 0 else None, width=6)
    elif art == "cloud":
        def cloud(dr, x, y, f):
            for bx in ((170, 360, 430, 620), (300, 230, 600, 540), (480, 340, 730, 600), (300, 440, 600, 620)):
                dr.ellipse((bx[0] + x, bx[1] + y, bx[2] + x, bx[3] + y), fill=f)
        _extrude(im, cloud, BLUE)
        d.line([(450, 360), (450, 530)], fill=WHITE, width=44)
        d.polygon([(380, 500), (520, 500), (450, 585)], fill=WHITE)
    elif art == "doc":
        _extrude(im, _poly([(250, 150), (550, 150), (670, 270), (670, 730), (250, 730)]), (190, 202, 245))
        d.polygon([(550, 150), (550, 270), (670, 270)], fill=(120, 140, 215))
        for i, w in enumerate((260, 320, 200, 300, 250)):
            d.rounded_rectangle((300, 340 + i * 70, 300 + w, 366 + i * 70), 13, fill=AMBER if i == 2 else DEEP)
    elif art == "key":
        _extrude(im, lambda dr, x, y, f: dr.ellipse((150 + x, 300 + y, 430 + x, 580 + y), fill=f), AMBER)
        _extrude(im, _rr((390, 410, 760, 475), 18), AMBER)
        _extrude(im, _rr((640, 460, 690, 570), 10), AMBER)
        _extrude(im, _rr((710, 460, 760, 535), 10), AMBER)
        d.ellipse((230, 380, 350, 500), fill=DEEP)
    elif art == "usb":
        _extrude(im, _rr((330, 150, 570, 340), 16), (190, 202, 232))
        _extrude(im, _rr((290, 320, 610, 740), 56), BLUE)
        for x in (375, 475):
            d.rectangle((x, 205, x + 50, 255), fill=DEEP)
        d.ellipse((420, 580, 480, 640), fill=CYAN)
    else:
        return False
    return True


def draw(art, light=False):
    im = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(im)
    if _icon(im, art):
        pass
    elif art == "server":
        for i in range(3):
            z = -190 + i * 150
            _box(d, -140, -140, z, 280, 280, 112, DEEP if i % 2 else BLUE)
            for k in range(4):
                a, b = _iso(-110 + k * 42, 141, z + 52), _iso(-88 + k * 42, 141, z + 52)
                d.line([a, b], fill=AMBER if k == 3 else CYAN, width=14)
    elif art == "laptop":
        _box(d, -200, -170, -120, 400, 300, 28, (150, 164, 215))
        _box(d, -170, -120, -92, 340, 190, 6, DEEP)
        _box(d, -200, -190, -92, 400, 24, 290, (120, 134, 195))
        d.polygon([_iso(-176, -165, -66), _iso(176, -165, -66), _iso(176, -165, 170), _iso(-176, -165, 170)], fill=(28, 36, 82))
        for k, (w, c) in enumerate([(220, CYAN), (150, WHITE), (260, WHITE), (110, AMBER)]):
            d.line([_iso(-140, -164, 125 - k * 48), _iso(-140 + w, -164, 125 - k * 48)], fill=c, width=16)
    elif art == "database":
        for i in range(3):
            y = 560 - i * 135
            d.rectangle((230, y - 90, 670, y), fill=_shade(BLUE, 0.7))
            d.ellipse((230, y - 70, 670, y + 70), fill=_shade(BLUE, 0.7))
            d.ellipse((230, y - 160, 670, y - 20), fill=_shade(BLUE, 1.15))
            d.arc((230, y - 70, 670, y + 70), 20, 160, fill=CYAN, width=10)
    elif art == "globe":
        for r in range(260, 0, -6):
            k = 1 - r / 260
            off = int(k * 80)
            d.ellipse((450 - r - off, 450 - r - off, 450 + r - off, 450 + r - off),
                      fill=tuple(int(DEEP[i] + (CYAN[i] - DEEP[i]) * k * 0.8) for i in range(3)))
        for w in (90, 180, 260):
            d.ellipse((450 - w, 190, 450 + w, 710), outline=(190, 235, 255), width=5)
        for y in (320, 450, 580):
            d.arc((190, y - 70, 710, y + 70), 0, 180, fill=(190, 235, 255), width=5)
    else:                                                  # chip / generic block
        _box(d, -180, -180, -80, 360, 360, 80, DEEP)
        _box(d, -110, -110, 0, 220, 220, 55, BLUE)
        _box(d, -55, -55, 55, 110, 110, 16, CYAN)
        for k in range(-140, 160, 56):
            _box(d, k, 180, -60, 22, 55, 14, AMBER)
            _box(d, 180, k, -60, 55, 22, 14, AMBER)
    a = np.array(im)
    glow = cv2.GaussianBlur(a, (0, 0), 22 if light else 28)
    glow[..., :3] = (30, 41, 59) if light else CYAN
    glow[..., 3] = (glow[..., 3] * (0.14 if light else 0.28)).astype(np.uint8)
    base = Image.fromarray(glow)
    base.alpha_composite(im)
    return base.crop(base.getchannel("A").point(lambda v: 255 if v > 6 else 0).getbbox())
