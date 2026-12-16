"""Easing curves, entrance styles and chapter transitions."""
import math

import cv2
import numpy as np


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def smooth(p):
    p = clamp(p)
    return p * p * p * (p * (p * 6 - 15) + 10)


def out_expo(p):
    p = clamp(p)
    return 1.0 if p >= 1 else 1 - 2 ** (-9 * p)


def spring(p):
    p = clamp(p)
    return 1.0 if p >= 1 else 1 - math.exp(-6.5 * p) * math.cos(9.5 * p)


def in_out(p):
    p = clamp(p)
    return 4 * p * p * p if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


ENTER_TIME = 0.9
HIDE_TIME = 0.22
# name -> f(p) returning offsets (world units), scale, alpha, blur amount, wipe reveal
ENTRANCES = {
    "rise":        lambda p: dict(dy=90 * (1 - out_expo(p)), alpha=smooth(p * 1.6)),
    "materialize": lambda p: dict(scale=1.14 - 0.14 * out_expo(p), alpha=smooth(p * 1.3)),
    "drop":        lambda p: dict(dy=-150 * (1 - spring(p)), alpha=smooth(p * 3)),
    "glide":       lambda p: dict(dx=-160 * (1 - out_expo(p)), alpha=smooth(p * 1.6)),
    "reveal":      lambda p: dict(reveal=in_out(p)),
    "bloom":       lambda p: dict(scale=0.55 + 0.45 * spring(p), alpha=smooth(p * 2.5)),
}
POOLS = {
    "image": ["materialize", "drop", "rise", "bloom", "glide"],
    "prop": ["rise", "bloom", "drop", "materialize", "glide"],
    "card": ["rise", "reveal", "glide"],
    "code": ["rise", "materialize"],
    "stat": ["bloom", "rise"],
}


class Picker:
    """Never gives the same entrance twice in a row."""

    def __init__(self):
        self.count, self.last = {}, None

    def pick(self, kind):
        pool = POOLS.get(kind, ["rise"])
        i = self.count.get(kind, 0)
        name = pool[i % len(pool)]
        if name == self.last and len(pool) > 1:
            i += 1
            name = pool[i % len(pool)]
        self.count[kind], self.last = i + 1, name
        return name


TRANSITIONS = ["dissolve", "wipe", "dissolve", "wipe"]
TRANSITION_TIME = 0.45


def transition(kind, old, new, p):
    """Blend the last frame of the previous chapter into the current frame."""
    H, W = new.shape[:2]
    e = in_out(p)
    if kind == "wipe":
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        d = (xs + ys * 0.45) / (W + H * 0.45)
        m = np.clip((e * 1.3 - d) / 0.3, 0, 1)[..., None]
        return (new * m + old * (1 - m)).astype(np.uint8)
    return cv2.addWeighted(old, 1 - e, new, e, 0)
