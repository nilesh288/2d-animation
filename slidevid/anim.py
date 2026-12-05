"""Easing and interpolation curves for calm editorial 2D motion."""
import math
import zlib


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ss(x):
    x = clamp(x)
    return x * x * (3.0 - 2.0 * x)


def expo_out(x):
    x = clamp(x)
    if x >= 1.0:
        return 1.0
    if x <= 0.0:
        return 0.0
    return 1.0 - 2.0 ** (-10.0 * x)


def spring(x, zeta=0.6, cycles=2.0):
    """Damped spring step response settling cleanly to 1.0 at x >= 1.0."""
    x = clamp(x)
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    zeta = max(0.15, min(0.98, float(zeta)))
    wd = 2.0 * math.pi * float(cycles)
    wn = wd / math.sqrt(max(1e-4, 1.0 - zeta * zeta))
    env = math.exp(-zeta * wn * x)
    val = 1.0 - env * (math.cos(wd * x) + (zeta / math.sqrt(1.0 - zeta * zeta)) * math.sin(wd * x))
    # Ensure smooth settle to exact 1.0 near end
    end_val = 1.0 - math.exp(-zeta * wn) * (math.cos(wd) + (zeta / math.sqrt(1.0 - zeta * zeta)) * math.sin(wd))
    if abs(end_val) > 1e-4:
        val = val / end_val if x > 0.7 else val
    return val * (1.0 - x) + 1.0 * x if x > 0.85 else val


def cubic_bezier(x1, y1, x2, y2):
    """Returns a callable cubic-bezier easing function f(x) in [0, 1]."""
    ax = 3.0 * x1 - 3.0 * x2 + 1.0
    bx = 3.0 * x2 - 6.0 * x1
    cx = 3.0 * x1
    ay = 3.0 * y1 - 3.0 * y2 + 1.0
    by = 3.0 * y2 - 6.0 * y1
    cy = 3.0 * y1

    def _sample_x(t):
        return ((ax * t + bx) * t + cx) * t

    def _sample_dx(t):
        return (3.0 * ax * t + 2.0 * bx) * t + cx

    def _sample_y(t):
        return ((ay * t + by) * t + cy) * t

    def _fn(x):
        x = clamp(x)
        if x <= 0.0 or x >= 1.0:
            return x
        t = x
        for _ in range(6):
            err = _sample_x(t) - x
            if abs(err) < 1e-5:
                break
            dx = _sample_dx(t)
            if abs(dx) < 1e-5:
                break
            t = clamp(t - err / dx)
        lo, hi = 0.0, 1.0
        for _ in range(12):
            xm = _sample_x(t)
            if abs(xm - x) < 1e-5:
                break
            if xm < x:
                lo = t
            else:
                hi = t
            t = 0.5 * (lo + hi)
        return _sample_y(t)

    return _fn


EASE = {
    'linear': lambda x: clamp(x),
    'out': lambda x: 1.0 - (1.0 - clamp(x)) ** 3,
    'inout': lambda x: 4.0 * clamp(x) ** 3 if clamp(x) < 0.5 else 1.0 - (-2.0 * clamp(x) + 2.0) ** 3 / 2.0,
    'back': lambda x: 1.0 + 2.70158 * (clamp(x) - 1.0) ** 3 + 1.70158 * (clamp(x) - 1.0) ** 2,
    'quint': lambda x: 1.0 - (1.0 - clamp(x)) ** 5,
    'expo_out': expo_out,
    'spring': spring,
    'bezier_smooth': cubic_bezier(0.16, 1.0, 0.3, 1.0),
    'editorial': cubic_bezier(0.16, 1.0, 0.3, 1.0),
    'bounce': lambda x: (
        7.5625 * clamp(x) * clamp(x) if clamp(x) < 1 / 2.75
        else 7.5625 * (clamp(x) - 1.5 / 2.75) ** 2 + 0.75 if clamp(x) < 2 / 2.75
        else 7.5625 * (clamp(x) - 2.25 / 2.75) ** 2 + 0.9375 if clamp(x) < 2.5 / 2.75
        else 7.5625 * (clamp(x) - 2.625 / 2.75) ** 2 + 0.984375
    ),
}


def ease(name, x):
    return EASE.get(name, EASE['out'])(clamp(x))


def stable_id_hash(value):
    """Return a process-independent 32-bit hash for deterministic animation variation."""
    return zlib.crc32(str(value).encode("utf-8")) & 0xFFFFFFFF
