"""All cairo drawing: text fitting, icons, and one drawer per object kind.
Everything is drawn in a fixed 1920x1080 logical space."""
import math
from functools import lru_cache
import cairo
from .anim import clamp

_M = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 8, 8))


# ---------------------------------------------------------------- text ----
def set_font(ctx, family, size, bold=False):
    ctx.select_font_face(family, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)


@lru_cache(maxsize=50000)
def text_width(family, size, bold, s):
    set_font(_M, family, size, bold)
    return _M.text_extents(s).x_advance


@lru_cache(maxsize=8000)
def wrap(family, size, bold, text, max_w):
    lines = []
    for para in str(text).split("\n"):
        cur = ""
        for w in para.split():
            t = (cur + " " + w).strip()
            if cur and text_width(family, size, bold, t) > max_w:
                lines.append(cur)
                cur = w
            else:
                cur = t
        if cur or not para:
            lines.append(cur)
    return tuple(lines)


@lru_cache(maxsize=8000)
def fit(family, text, max_w, max_h, size, min_size, bold, lh=1.22):
    """Shrink font until text fits the box. Returns (lines, size, line_height, overflow)."""
    s = int(size)
    while True:
        lines = wrap(family, s, bold, text, max_w)
        ok = all(text_width(family, s, bold, l) <= max_w for l in lines) and len(lines) * s * lh <= max_h
        if ok or s <= min_size:
            return lines, s, s * lh, (not ok)
        s -= 2


def setc(ctx, c, a=1.0):
    ctx.set_source_rgba(c[0], c[1], c[2], clamp(a))


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def put_lines(ctx, th, lines, size, lh, bold, color, alpha, x, cy, align="center"):
    set_font(ctx, th.font, size, bold)
    fe = ctx.font_extents()
    off = (fe[0] - fe[1]) / 2.0
    n = len(lines)
    y0 = cy - (n - 1) * lh / 2.0
    setc(ctx, color, alpha)
    for i, l in enumerate(lines):
        w = text_width(th.font, size, bold, l)
        px = x - w / 2.0 if align == "center" else (x - w if align == "right" else x)
        ctx.move_to(px, y0 + i * lh + off)
        ctx.show_text(l)


def rrect(ctx, x, y, w, h, r):
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def color_of(th, name):
    return {
        "fg": th.fg, "muted": th.muted, "accent": th.accent, "hero": th.accent,
        "blue": th.accent2, "accent2": th.accent2, "good": th.good, "warn": th.warn,
        "danger": (0.88, 0.11, 0.28), "rose": (0.88, 0.11, 0.28), "err": (0.88, 0.11, 0.28),
        "default": th.border, "border": th.border,
    }.get(name or "default", th.border)


_PASTEL_FILLS = {
    "accent": (0.937, 0.965, 1.000),   # sky #EFF6FF
    "hero":   (0.937, 0.965, 1.000),   # sky #EFF6FF
    "blue":   (0.937, 0.965, 1.000),   # sky #EFF6FF
    "accent2":(0.937, 0.965, 1.000),   # sky #EFF6FF
    "good":   (0.925, 0.992, 0.961),   # mint #ECFDF5
    "warn":   (1.000, 0.984, 0.922),   # amber #FFFBEB
    "danger": (1.000, 0.945, 0.949),   # rose #FFF1F2
    "rose":   (1.000, 0.945, 0.949),   # rose #FFF1F2
    "err":    (1.000, 0.945, 0.949),   # rose #FFF1F2
    "default":(0.973, 0.980, 0.988),   # slate #F8FAFC
    "muted":  (0.973, 0.980, 0.988),   # slate #F8FAFC
    "slate":  (0.973, 0.980, 0.988),   # slate #F8FAFC
}


def pastel_palette(th, style="default"):
    """Returns (fill_rgb, border_rgb, accent_rgb) for ByteByteGo flat editorial cards."""
    st = (style or "default").lower()
    ac = color_of(th, st if st not in ("default", "slate") else "accent")
    is_light = (sum(th.bg) / 3.0) > 0.55
    if not is_light:
        return mix(th.panel, ac, 0.10), mix(th.border, ac, 0.40), ac
    fill = _PASTEL_FILLS.get(st, _PASTEL_FILLS["default"])
    bdr = th.border if st in ("default", "muted", "slate") else mix(th.border, ac, 0.45)
    return fill, bdr, ac


# --------------------------------------------------------------- icons ----
def _rr(c, x, y, w, h, r):
    rrect(c, x, y, w, h, r)


def _i_chip(c):
    _rr(c, -0.55, -0.55, 1.1, 1.1, 0.12)
    c.rectangle(-0.25, -0.25, 0.5, 0.5)
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    c.fill()
    c.set_fill_rule(cairo.FILL_RULE_WINDING)
    for p in (-0.3, 0.0, 0.3):
        c.rectangle(p - 0.06, -0.88, 0.12, 0.26)
        c.rectangle(p - 0.06, 0.62, 0.12, 0.26)
        c.rectangle(-0.88, p - 0.06, 0.26, 0.12)
        c.rectangle(0.62, p - 0.06, 0.26, 0.12)
    c.fill()


def _i_database(c):
    c.set_line_width(0.12)
    rx, ry = 0.72, 0.24
    for k, y in enumerate((-0.55, -0.55 + 0.55, 0.55)):
        c.save(); c.translate(0, y); c.scale(1, ry / rx)
        if k == 0:
            c.arc(0, 0, rx, 0, 2 * math.pi)
        else:
            c.arc(0, 0, rx, 0, math.pi)
        c.restore(); c.stroke()
    c.move_to(-rx, -0.55); c.line_to(-rx, 0.55)
    c.move_to(rx, -0.55); c.line_to(rx, 0.55)
    c.stroke()


def _i_cloud(c):
    c.new_path()
    c.arc(-0.42, 0.12, 0.34, 0, 2 * math.pi)
    c.new_sub_path(); c.arc(-0.02, -0.18, 0.46, 0, 2 * math.pi)
    c.new_sub_path(); c.arc(0.46, 0.14, 0.32, 0, 2 * math.pi)
    c.move_to(-0.42, -0.22); c.line_to(0.46, -0.18); c.line_to(0.46, 0.46); c.line_to(-0.42, 0.46); c.close_path()
    c.fill()


def _i_gear(c):
    pts = []
    for i in range(8):
        a0 = i * math.pi / 4
        for da, r in ((-0.30, 0.62), (-0.17, 0.88), (0.17, 0.88), (0.30, 0.62)):
            pts.append((math.cos(a0 + da) * r, math.sin(a0 + da) * r))
    c.new_path()
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    c.close_path()
    c.new_sub_path(); c.arc(0, 0, 0.28, 0, 2 * math.pi)
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); c.fill(); c.set_fill_rule(cairo.FILL_RULE_WINDING)


def _i_wifi(c):
    c.set_line_width(0.14)
    for r in (0.38, 0.68, 0.98):
        c.new_path(); c.arc(0, 0.62, r, -3 * math.pi / 4, -math.pi / 4); c.stroke()
    c.new_path(); c.arc(0, 0.62, 0.11, 0, 2 * math.pi); c.fill()


def _i_satellite(c):
    c.save(); c.rotate(-math.pi / 4)
    _rr(c, -0.2, -0.2, 0.4, 0.4, 0.05); c.fill()
    for sx in (-1, 1):
        c.rectangle(sx * 0.62 - 0.28, -0.17, 0.56, 0.34)
    c.fill()
    c.set_line_width(0.07)
    c.move_to(-0.34, 0); c.line_to(-0.2, 0); c.move_to(0.2, 0); c.line_to(0.34, 0); c.stroke()
    c.move_to(0, 0.2); c.line_to(0, 0.42); c.stroke()
    c.new_path(); c.arc(0, 0.5, 0.12, 0, 2 * math.pi); c.fill()
    c.restore()


def _i_user(c):
    c.new_path(); c.arc(0, -0.38, 0.3, 0, 2 * math.pi); c.fill()
    c.new_path(); c.arc(0, 0.9, 0.68, math.pi, 2 * math.pi); c.close_path(); c.fill()


def _i_lock(c):
    _rr(c, -0.5, -0.05, 1.0, 0.85, 0.1); c.fill()
    c.set_line_width(0.14)
    c.new_path(); c.move_to(-0.32, -0.05); c.line_to(-0.32, -0.3)
    c.arc(0, -0.3, 0.32, math.pi, 2 * math.pi); c.line_to(0.32, -0.05); c.stroke()


def _i_globe(c):
    c.set_line_width(0.1)
    c.new_path(); c.arc(0, 0, 0.8, 0, 2 * math.pi); c.stroke()
    c.save(); c.scale(0.36, 1); c.new_path(); c.arc(0, 0, 0.8, 0, 2 * math.pi); c.restore(); c.stroke()
    for y in (-0.4, 0, 0.4):
        w = math.sqrt(max(0.0, 0.64 - y * y))
        c.move_to(-w, y); c.line_to(w, y)
    c.stroke()


def _i_file(c):
    c.set_line_width(0.11); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(-0.5, -0.82); c.line_to(0.12, -0.82); c.line_to(0.5, -0.44); c.line_to(0.5, 0.82); c.line_to(-0.5, 0.82); c.close_path(); c.stroke()
    c.move_to(0.12, -0.82); c.line_to(0.12, -0.44); c.line_to(0.5, -0.44); c.stroke()
    for y in (0.0, 0.3, 0.55):
        c.move_to(-0.26, y); c.line_to(0.26, y)
    c.stroke()


def _i_server(c):
    c.set_line_width(0.1)
    for k, y in enumerate((-0.85, -0.28, 0.29)):
        _rr(c, -0.8, y, 1.6, 0.5, 0.1); c.stroke()
        c.new_path(); c.arc(-0.55, y + 0.25, 0.07, 0, 2 * math.pi); c.fill()
        c.move_to(0.1, y + 0.25); c.line_to(0.6, y + 0.25); c.stroke()


def _i_monitor(c):
    c.set_line_width(0.11)
    _rr(c, -0.88, -0.72, 1.76, 1.15, 0.1); c.stroke()
    c.move_to(0, 0.43); c.line_to(0, 0.72); c.move_to(-0.42, 0.76); c.line_to(0.42, 0.76); c.stroke()


def _i_bolt(c):
    c.move_to(0.18, -0.92); c.line_to(-0.46, 0.1); c.line_to(-0.04, 0.1)
    c.line_to(-0.2, 0.92); c.line_to(0.5, -0.16); c.line_to(0.08, -0.16); c.close_path(); c.fill()


def _i_clock(c):
    c.set_line_width(0.11)
    c.new_path(); c.arc(0, 0, 0.8, 0, 2 * math.pi); c.stroke()
    c.move_to(0, 0); c.line_to(0, -0.5); c.move_to(0, 0); c.line_to(0.36, 0.2); c.stroke()


def _i_check(c):
    c.set_line_width(0.2); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(-0.6, 0.05); c.line_to(-0.2, 0.45); c.line_to(0.6, -0.4); c.stroke()


def _i_cross(c):
    c.set_line_width(0.2); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(-0.5, -0.5); c.line_to(0.5, 0.5); c.move_to(0.5, -0.5); c.line_to(-0.5, 0.5); c.stroke()


def _i_tower(c):
    c.set_line_width(0.1); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(0, -0.3); c.line_to(-0.45, 0.9); c.move_to(0, -0.3); c.line_to(0.45, 0.9)
    c.move_to(-0.25, 0.4); c.line_to(0.25, 0.4); c.stroke()
    c.new_path(); c.arc(0, -0.35, 0.1, 0, 2 * math.pi); c.fill()
    for r in (0.4, 0.75):
        c.new_path(); c.arc(0, -0.35, r, -math.pi / 3, math.pi / 3); c.stroke()
        c.new_path(); c.arc(0, -0.35, r, 2 * math.pi / 3, 4 * math.pi / 3); c.stroke()


def _i_magnifier(c):
    c.set_line_width(0.13); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.new_path(); c.arc(-0.14, -0.14, 0.52, 0, 2 * math.pi); c.stroke()
    c.move_to(0.24, 0.24); c.line_to(0.78, 0.78); c.stroke()


def _i_terminal(c):
    c.set_line_width(0.1); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    _rr(c, -0.88, -0.68, 1.76, 1.36, 0.12); c.stroke()
    c.move_to(-0.55, -0.28); c.line_to(-0.2, 0.0); c.line_to(-0.55, 0.28); c.stroke()
    c.move_to(-0.05, 0.3); c.line_to(0.42, 0.3); c.stroke()


def _i_phone(c):
    c.set_line_width(0.11)
    _rr(c, -0.42, -0.85, 0.84, 1.7, 0.14); c.stroke()
    c.new_path(); c.arc(0, 0.6, 0.07, 0, 2 * math.pi); c.fill()


ICONS = {
    "chip": _i_chip, "database": _i_database, "cloud": _i_cloud, "gear": _i_gear, "wifi": _i_wifi,
    "satellite": _i_satellite, "user": _i_user, "lock": _i_lock, "globe": _i_globe, "file": _i_file,
    "server": _i_server, "monitor": _i_monitor, "bolt": _i_bolt, "clock": _i_clock, "check": _i_check,
    "cross": _i_cross, "tower": _i_tower, "magnifier": _i_magnifier, "terminal": _i_terminal, "phone": _i_phone,
}
ICON_NAMES = sorted(ICONS)


def draw_icon(ctx, name, cx, cy, size, color, alpha):
    fn = ICONS.get(name)
    if not fn:
        return
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(size / 2.0, size / 2.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    setc(ctx, color, alpha)
    fn(ctx)
    ctx.restore()


# ----------------------------------------------------------- polylines ----
def poly_len(pts):
    return sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))


def poly_partial(pts, p):
    total = poly_len(pts)
    target = total * clamp(p)
    out = [pts[0]]
    acc = 0.0
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if acc + seg >= target:
            f = 0 if seg == 0 else (target - acc) / seg
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
            return out
        out.append(b)
        acc += seg
    return out


def poly_at(pts, s):
    part = poly_partial(pts, s)
    a, b = (part[-2], part[-1]) if len(part) > 1 else (pts[0], pts[1])
    return b[0], b[1], math.atan2(b[1] - a[1], b[0] - a[0])


def arrowhead(ctx, x, y, ang, size=12):
    """Crisp solid filled vector arrowhead."""
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang)
    ctx.new_path()
    ctx.move_to(0, 0)
    ctx.line_to(-size, -size * 0.44)
    ctx.line_to(-size * 0.78, 0)
    ctx.line_to(-size, size * 0.44)
    ctx.close_path()
    ctx.fill()
    ctx.restore()


# -------------------------------------------------------------- drawers ----
class V:
    """Per-frame resolved values for one object."""
    __slots__ = ("alpha", "dx", "dy", "scale", "progress", "dim", "focus", "glow", "scan", "emph_mode", "emph_prog", "t", "sc")

    def __init__(self, alpha, dx, dy, scale, progress, dim, focus, glow, scan=1.0, emph_mode="", emph_prog=0.0, strength=0.62):
        self.alpha = alpha * (1 - strength * dim)
        self.dx, self.dy, self.scale, self.progress = dx, dy, scale, progress
        self.dim, self.focus, self.glow, self.scan = dim, focus, glow, scan
        self.emph_mode, self.emph_prog = emph_mode, emph_prog
        self.t, self.sc = 0.0, None


def draw_emphasis_overlay(ctx, th, x, y, w, h, rad, col, alpha, mode, prog, t=0.0):
    """Render distinct ByteByteGo emphasis overlays: underline, bracket, looping ripple, lift, tint."""
    if not mode or prog <= 0.01:
        return
    p = clamp(prog)
    ctx.save()
    if mode == "underline":
        uw = max(24.0, w - 44.0) * p
        ux0 = x + (w - uw) * 0.5
        uy = y + h - 8.5
        rrect(ctx, ux0, uy, uw, 3.5, 1.75)
        setc(ctx, col, 0.94 * alpha)
        ctx.fill()
    elif mode == "bracket":
        arm = min(16.0, w * 0.16, h * 0.24)
        off = 5.0 + (1.0 - p) * 10.0
        setc(ctx, col, 0.95 * p * alpha)
        ctx.set_line_width(2.2)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_CAP_ROUND)
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            cx = (x + w + off) if sx > 0 else (x - off)
            cy = (y + h + off) if sy > 0 else (y - off)
            ctx.move_to(cx - sx * arm, cy)
            ctx.line_to(cx, cy)
            ctx.line_to(cx, cy - sy * arm)
        ctx.stroke()
    elif mode == "ripple":
        # Clamp ring expansion inside the visible canvas bounds
        ux0, uy0 = ctx.user_to_device(x, y)
        ux1, uy1 = ctx.user_to_device(x + w, y + h)
        min_x, max_x = min(ux0, ux1), max(ux0, ux1)
        min_y, max_y = min(uy0, uy1), max(uy0, uy1)
        headroom = max(4.0, min(min_x - 10.0, 1910.0 - max_x, min_y - 10.0, 1070.0 - max_y))
        max_pad = min(24.0, headroom)
        phase = (t * 1.15) if t > 0.0 else prog
        for k in (0.0, 0.5):
            rk = (phase + k) % 1.0
            pad = 3.0 + rk * max_pad
            al_r = (1.0 - rk) * 0.58 * alpha
            if al_r > 0.02:
                rrect(ctx, x - pad, y - pad, w + 2.0 * pad, h + 2.0 * pad, rad + pad * 0.45)
                setc(ctx, col, al_r)
                ctx.set_line_width(2.0)
                ctx.stroke()
    elif mode == "lift":
        # Subtle crisp highlight rim on lifted card (elevated shadow rendered beneath card fill)
        rrect(ctx, x, y, w, h, rad)
        setc(ctx, col, 0.72 * p * alpha)
        ctx.set_line_width(1.8)
        ctx.stroke()
    ctx.restore()


def card(ctx, th, x, y, w, h, r=13.0, style=None, alpha=1.0, active=False, shadow=True, emph_mode="", emph_prog=0.0):
    """ByteByteGo-style flat editorial card path; if style is passed, renders fill, border & shadow."""
    def _path():
        if th.look == "hud":
            c = min(18.0, h * 0.3, w * 0.3)
            ctx.new_path()
            ctx.move_to(x, y)
            ctx.line_to(x + w - c, y)
            ctx.line_to(x + w, y + c)
            ctx.line_to(x + w, y + h)
            ctx.line_to(x + c, y + h)
            ctx.line_to(x, y + h - c)
            ctx.close_path()
        else:
            rrect(ctx, x, y, w, h, r)

    if style is None:
        _path()
        return

    rad = max(12.0, min(14.0, float(r)))
    fill_c, bdr_c, ac_c = pastel_palette(th, style)
    if emph_mode == "tint" and emph_prog > 0.01:
        fill_c = mix(fill_c, ac_c, 0.14 * clamp(emph_prog))
    if shadow and th.look != "hud":
        if emph_mode == "lift" and emph_prog > 0.01:
            lp = clamp(emph_prog)
            for sp, oy, sa in ((5.0 * lp, 10.0 * lp, 0.07), (2.0 * lp, 6.0 * lp, 0.10)):
                rrect(ctx, x - sp * 0.5, y + oy, w + sp, h + sp * 0.35, rad + sp * 0.25)
                setc(ctx, (0, 0, 0), sa * alpha)
                ctx.fill()
        else:
            rrect(ctx, x, y + 2.0, w, h, rad)
            setc(ctx, (0, 0, 0), 0.06 * alpha)
            ctx.fill()
    _path()
    setc(ctx, fill_c, alpha * (0.84 if th.look == "hud" else 1.0))
    ctx.fill_preserve()
    setc(ctx, ac_c if active else bdr_c, alpha)
    ctx.set_line_width(2.4 if active else 1.5)
    ctx.stroke()


def glow_stroke(ctx, th, color, alpha, width):
    """Strokes the current path; in the hud look it gets a soft glow (wide low-alpha passes + bright core)."""
    if th.look == "hud":
        setc(ctx, color, alpha * 0.10); ctx.set_line_width(width * 5); ctx.stroke_preserve()
        setc(ctx, color, alpha * 0.22); ctx.set_line_width(width * 2.4); ctx.stroke_preserve()
    setc(ctx, color, alpha)
    ctx.set_line_width(width)
    ctx.stroke()


def _begin(ctx, o, v, grow=0.05):
    ctx.save()
    ctx.translate(o.x + v.dx, o.y + v.dy)
    s = v.scale * (1 + grow * v.focus)
    if s != 1.0:
        ctx.scale(s, s)


def _glow_rr(ctx, th, x, y, w, h, r, g, a):
    if g <= 0.01:
        return
    if th.look == "hud":      # target lock: corner brackets snap inward
        off = 14 + (1 - g) * 22
        L = min(34.0, w * 0.25, h * 0.45)
        setc(ctx, th.accent, a * min(1.0, g * 1.3))
        ctx.set_line_width(4)
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            cx = x + w / 2 + sx * (w / 2 + off)
            cy = y + h / 2 + sy * (h / 2 + off)
            ctx.move_to(cx - sx * L, cy)
            ctx.line_to(cx, cy)
            ctx.line_to(cx, cy - sy * L)
        ctx.stroke()
        return
    # Flat editorial focus: crisp accent border without neon blur halos
    rrect(ctx, x, y, w, h, r)
    setc(ctx, th.accent, 0.92 * g * a)
    ctx.set_line_width(2.4)
    ctx.stroke()


def draw_text(ctx, th, o, v):
    d = o.data
    col = color_of(th, d.get("color", "fg")) if d.get("color", "fg") != "default" else th.fg
    raw_txt = d["text"]
    if (d.get("word_reveal") or v.progress < 0.999) and raw_txt:
        words = raw_txt.split()
        if len(words) > 1:
            n_show = max(1, min(len(words), int(math.ceil(len(words) * clamp(v.progress)))))
            raw_txt = " ".join(words[:n_show])
    lines, size, lh, _ = fit(th.font, raw_txt, d.get("max_w", 1500), d.get("max_h", 200),
                             d.get("size", 40), d.get("min_size", 20), bool(d.get("bold", False)))
    _begin(ctx, o, v)
    put_lines(ctx, th, lines, size, lh, bool(d.get("bold", False)), col, v.alpha, 0, 0, d.get("align", "center"))
    ctx.restore()


def draw_rule(ctx, th, o, v):
    _begin(ctx, o, v, 0)
    setc(ctx, color_of(th, o.data.get("color", "accent")), v.alpha)
    rrect(ctx, -o.w / 2 * v.progress if o.data.get("center") else -o.w / 2, -o.h / 2,
          o.w * (v.progress if o.data.get("center") else 1), o.h, o.h / 2)
    ctx.fill()
    ctx.restore()


def draw_box(ctx, th, o, v):
    d = o.data
    style = d.get("style", "default")
    sc = color_of(th, style)
    hero = style in ("hero", "accent")
    _begin(ctx, o, v, 0.0)
    w, h = o.w, o.h
    x, y = -w / 2, -h / 2
    a = v.alpha
    rad = 13.0
    card(ctx, th, x, y, w, h, rad, style=style, alpha=a, active=(v.glow > 0.15), shadow=True, emph_mode=v.emph_mode, emph_prog=v.emph_prog)
    if v.emph_mode:
        draw_emphasis_overlay(ctx, th, x, y, w, h, rad, sc if sc != th.border else th.accent, a, v.emph_mode, v.emph_prog, t=v.t)
    pad = h * 0.16
    left, right = x + pad, x + w - pad
    if d.get("icon"):
        isz = min(h * 0.52, 70)
        ic_col = th.accent if hero or style == "default" else sc
        bsz = isz * 1.18
        rrect(ctx, left, -bsz / 2, bsz, bsz, 12)
        setc(ctx, mix(th.panel, ic_col, 0.12), a); ctx.fill_preserve()
        setc(ctx, mix(th.panel, ic_col, 0.28), a); ctx.set_line_width(1.1); ctx.stroke()
        draw_icon(ctx, d["icon"], left + bsz / 2, 0, isz * 0.68, ic_col, a)
        left += bsz + pad * 0.85
    tw = right - left
    cx = (left + right) / 2
    label, sub = d.get("label", ""), d.get("sub", "")
    if label and sub:
        l1, s1, lh1, _ = fit(th.font, label, tw, h * 0.46, 42, 18, True)
        l2, s2, lh2, _ = fit(th.font, sub, tw, h * 0.30, 26, 15, False)
        hh1, hh2 = len(l1) * lh1, len(l2) * lh2
        top = -(hh1 + hh2 + 6) / 2
        put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, cx, top + hh1 / 2)
        put_lines(ctx, th, l2, s2, lh2, False, th.muted, a, cx, top + hh1 + 6 + hh2 / 2)
    elif label:
        l1, s1, lh1, _ = fit(th.font, label, tw, h * 0.78, 44, 18, True)
        put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, cx, 0)
    ctx.restore()


def draw_node(ctx, th, o, v):
    d = o.data
    r = min(o.w, o.h) / 2
    style = d.get("style", "default")
    sc = color_of(th, style)
    hero = style in ("hero", "accent")
    _begin(ctx, o, v)
    a = v.alpha
    if v.glow > 0.01:
        for wd, al in ((18, 0.08), (10, 0.14), (4, 0.24)):
            ctx.new_path(); ctx.arc(0, 0, r + wd / 2, 0, 2 * math.pi)
            setc(ctx, th.accent, al * v.glow * a); ctx.set_line_width(wd); ctx.stroke()
    ctx.new_path(); ctx.arc(0, 8, r, 0, 2 * math.pi); setc(ctx, (0, 0, 0), 0.3 * a); ctx.fill()
    ctx.new_path(); ctx.arc(0, 0, r, 0, 2 * math.pi)
    setc(ctx, mix(th.panel, th.accent, 0.13) if hero else th.panel, a); ctx.fill_preserve()
    setc(ctx, th.accent if v.glow > 0.3 else sc, a); ctx.set_line_width(3); ctx.stroke()
    label = d.get("label", "")
    if d.get("icon"):
        draw_icon(ctx, d["icon"], 0, 0, r * 1.15, th.accent if style == "default" or hero else sc, a)
        if label:
            l1, s1, lh1, _ = fit(th.font, label, max(o.w * 1.6, 220), 80, 30, 16, True)
            put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, 0, r + 14 + len(l1) * lh1 / 2)
    elif label:
        l1, s1, lh1, _ = fit(th.font, label, r * 1.55, r * 1.3, 34, 14, True)
        put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, 0, 0)
    ctx.restore()


def draw_iconobj(ctx, th, o, v):
    d = o.data
    style = d.get("style", "accent")
    col = th.accent if style in ("accent", "hero", "default") else color_of(th, style)
    sz = min(o.w, o.h)
    _begin(ctx, o, v)
    a = v.alpha
    if v.glow > 0.01:
        for wd, al in ((50, 0.06), (30, 0.10), (14, 0.16)):
            ctx.new_path(); ctx.arc(0, 0, sz / 2 + wd / 2, 0, 2 * math.pi)
            setc(ctx, th.accent, al * v.glow * a); ctx.fill()
    draw_icon(ctx, d.get("icon", "chip"), 0, 0, sz, col, a)
    if d.get("label"):
        l1, s1, lh1, _ = fit(th.font, d["label"], max(o.w * 1.8, 260), 80, 30, 16, True)
        put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, 0, sz / 2 + 22 + len(l1) * lh1 / 2)
    ctx.restore()


def _fmt(val, dec, thousands):
    return f"{val:,.{dec}f}" if thousands else f"{val:.{dec}f}"


def draw_stat(ctx, th, o, v):
    d = o.data
    _begin(ctx, o, v)
    a = v.alpha
    val = d.get("value", 0) * v.progress
    num = _fmt(val, d.get("decimals", 0), d.get("thousands", True))
    unit = d.get("unit", "")
    sep = "" if unit == "%" else " "
    full = num + (sep + unit if unit else "")
    size = 120
    while size > 40 and text_width(th.font, size, True, full) > o.w:
        size -= 4
    set_font(ctx, th.font, size, True)
    fe = ctx.font_extents()
    off = (fe[0] - fe[1]) / 2
    wnum = text_width(th.font, size, True, num)
    usize = max(28, int(size * 0.42))
    wunit = text_width(th.font, usize, False, sep + unit) if unit else 0
    x0 = -(wnum + wunit) / 2
    ty = -18 if d.get("label") else 0
    setc(ctx, th.accent, a)
    ctx.move_to(x0, ty + off); ctx.show_text(num)
    if unit:
        set_font(ctx, th.font, usize, False)
        setc(ctx, th.muted, a)
        ctx.move_to(x0 + wnum, ty + off); ctx.show_text(sep + unit)
    if d.get("label"):
        l1, s1, lh1, _ = fit(th.font, d["label"], o.w, 70, 30, 16, False)
        put_lines(ctx, th, l1, s1, lh1, False, th.muted, a, 0, size * 0.5 + 18 + len(l1) * lh1 / 2)
    ctx.restore()


def draw_item(ctx, th, o, v):
    d = o.data
    _begin(ctx, o, v, 0.03)
    a = v.alpha
    w, h = o.w, o.h
    x, y = -w / 2, -h / 2
    col = color_of(th, d.get("color", "accent"))
    _glow_rr(ctx, th, x, y, w, h, 16, v.glow, a)
    card(ctx, th, x, y, w, h, 16); setc(ctx, th.panel, a * (0.8 if th.look == "hud" else 0.95)); ctx.fill_preserve()
    setc(ctx, th.accent if v.glow > 0.3 else th.border, a); ctx.set_line_width(2); ctx.stroke()
    br = min(h * 0.32, 30)
    bx = x + br + h * 0.28
    badge = d.get("badge", "num")
    if badge != "none":
        ctx.new_path(); ctx.arc(bx, 0, br, 0, 2 * math.pi)
        setc(ctx, col, a); ctx.fill()
        if badge == "num":
            set_font(ctx, th.font, int(br * 1.05), True)
            fe = ctx.font_extents(); txt = str(d.get("n", ""))
            tw_ = ctx.text_extents(txt).x_advance
            setc(ctx, th.bg, a)
            ctx.move_to(bx - tw_ / 2, (fe[0] - fe[1]) / 2); ctx.show_text(txt)
        left = bx + br + h * 0.28
    else:
        left = x + h * 0.4
    tw_avail = x + w - h * 0.3 - left
    text, sub = d.get("text", ""), d.get("sub", "")
    if sub:
        l1, s1, lh1, _ = fit(th.font, text, tw_avail, h * 0.5, d.get('size', 44), 20, True)
        l2, s2, lh2, _ = fit(th.font, sub, tw_avail, h * 0.32, int(d.get('size', 44) * 0.64), 16, False)
        hh1, hh2 = len(l1) * lh1, len(l2) * lh2
        top = -(hh1 + hh2 + 4) / 2
        put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, left, top + hh1 / 2, "left")
        put_lines(ctx, th, l2, s2, lh2, False, th.muted, a, left, top + hh1 + 4 + hh2 / 2, "left")
    else:
        l1, s1, lh1, _ = fit(th.font, text, tw_avail, h * 0.82, d.get('size', 44), 20, True)
        put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, left, 0, "left")
    ctx.restore()


def draw_panel(ctx, th, o, v):
    d = o.data
    _begin(ctx, o, v, 0)
    a = v.alpha
    w, h = o.w, o.h
    x, y = -w / 2, -h / 2
    col = color_of(th, d.get("color", "accent"))
    if th.look != "hud":
        rrect(ctx, x, y + 8, w, h, 22); setc(ctx, (0, 0, 0), 0.25 * a); ctx.fill()
    card(ctx, th, x, y, w, h, 22); setc(ctx, mix(th.bg, th.panel, 0.55), a); ctx.fill_preserve()
    setc(ctx, th.border, a); ctx.set_line_width(2.5); ctx.stroke()
    rrect(ctx, x, y, w, 96, 22); setc(ctx, mix(th.panel, col, 0.22), a); ctx.fill()
    ctx.rectangle(x, y + 60, w, 36); setc(ctx, mix(th.panel, col, 0.22), a); ctx.fill()
    l1, s1, lh1, _ = fit(th.font, d.get("title", ""), w - 60, 80, 44, 22, True)
    put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, 0, y + 48)
    ctx.restore()


def draw_badge(ctx, th, o, v):
    _begin(ctx, o, v)
    r = min(o.w, o.h) / 2
    ctx.new_path(); ctx.arc(0, 0, r, 0, 2 * math.pi)
    setc(ctx, th.bg, v.alpha); ctx.fill_preserve()
    setc(ctx, th.border, v.alpha); ctx.set_line_width(3); ctx.stroke()
    put_lines(ctx, th, (o.data.get("text", "VS"),), int(r * 0.7), r, True, th.muted, v.alpha, 0, 0)
    ctx.restore()


def draw_bar(ctx, th, o, v):
    d = o.data
    a = v.alpha
    val = d["value"] * v.progress
    full_h = o.h
    bh = full_h * clamp(d["value"] and (d["value"] / d["vmax"])) * v.progress
    col = color_of(th, d.get("style", "accent"))
    ctx.save()
    ctx.translate(o.x + v.dx, o.y + v.dy)
    x = -o.w / 2
    if bh > 1:
        rrect(ctx, x, -bh, o.w, bh + 10, 12); setc(ctx, col, a)
        ctx.save(); ctx.rectangle(x - 5, -bh - 5, o.w + 10, bh + 5); ctx.clip()
        rrect(ctx, x, -bh, o.w, bh + 14, 12); ctx.fill(); ctx.restore()
    if v.glow > 0.01 and bh > 1:
        for wd, al in ((18, 0.08), (10, 0.14), (4, 0.24)):
            rrect(ctx, x - wd / 2, -bh - wd / 2, o.w + wd, bh + wd, 12)
            setc(ctx, th.accent, al * v.glow * a); ctx.set_line_width(wd); ctx.stroke()
    u = d.get("unit", "")
    txt = _fmt(val, d.get("decimals", 0), True) + (u if u == "%" else (" " + u if u else ""))
    put_lines(ctx, th, (txt,), 38, 44, True, th.fg, a, 0, -bh - 34)
    l1, s1, lh1, _ = fit(th.font, d.get("label", ""), d.get("label_w", o.w + 60), 90, 32, 16, False)
    put_lines(ctx, th, l1, s1, lh1, False, th.muted, a, 0, 14 + len(l1) * lh1 / 2 + 6)
    ctx.restore()


def draw_banner(ctx, th, o, v):
    _begin(ctx, o, v, 0)
    a = v.alpha
    w, h = o.w, o.h
    x, y = -w / 2, -h / 2
    if th.look != "hud":
        rrect(ctx, x, y + 8, w, h, 22); setc(ctx, (0, 0, 0), 0.3 * a); ctx.fill()
    card(ctx, th, x, y, w, h, 22); setc(ctx, mix(th.panel, th.accent, 0.16), a); ctx.fill_preserve()
    setc(ctx, th.accent, a); ctx.set_line_width(3); ctx.stroke()
    rrect(ctx, x + 18, y + 22, 10, h - 44, 5); setc(ctx, th.accent, a); ctx.fill()
    l1, s1, lh1, _ = fit(th.font, o.data.get("text", ""), w - 120, h - 26, 42, 20, True)
    put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, 14, 0)
    ctx.restore()


def draw_connector(ctx, th, o, v):
    d = o.data
    pts = v.sc.conn_pts(o, v.t) if v.sc is not None else d["pts"]
    p = v.progress
    a = v.alpha
    st_name = d.get("style", "default")
    if st_name in ("accent", "hero"):
        col = th.accent
    elif st_name in ("blue", "accent2"):
        col = th.accent2
    elif st_name == "good":
        col = th.good
    elif st_name == "warn":
        col = th.warn
    elif st_name in ("danger", "rose", "err"):
        col = color_of(th, st_name)
    else:
        col = mix(th.muted, th.border, 0.25)
    part = poly_partial(pts, p)
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    arrow = d.get("arrow", "end")
    # Shorten drawn stroke tip slightly when arrowhead is visible so stroke cap never pokes past tip
    stroke_pts = list(part)
    if p > 0.03 and len(stroke_pts) > 1 and arrow in ("end", "both"):
        a0, b0 = stroke_pts[-2], stroke_pts[-1]
        seg_l = math.hypot(b0[0] - a0[0], b0[1] - a0[1])
        if seg_l > 10.0:
            ux, uy = (b0[0] - a0[0]) / seg_l, (b0[1] - a0[1]) / seg_l
            stroke_pts[-1] = (b0[0] - ux * 6.0, b0[1] - uy * 6.0)
    if len(stroke_pts) > 1:
        ctx.move_to(*stroke_pts[0])
        for q in stroke_pts[1:]:
            ctx.line_to(*q)
        if d.get("dashed"):
            ctx.set_dash([10, 8])
        setc(ctx, col, a * 0.92)
        ctx.set_line_width(2.4 if v.glow < 0.1 else 2.8)
        ctx.stroke()
        ctx.set_dash([])
    setc(ctx, col, a * 0.98)
    if p > 0.03 and len(part) > 1 and arrow in ("end", "both"):
        a0, b0 = part[-2], part[-1]
        arrowhead(ctx, b0[0], b0[1], math.atan2(b0[1] - a0[1], b0[0] - a0[0]), 12)
    if arrow == "both" and p > 0.03:
        a0, b0 = pts[1], pts[0]
        arrowhead(ctx, b0[0], b0[1], math.atan2(b0[1] - a0[1], b0[0] - a0[0]), 12)
    if d.get("label") and p > 0.5:
        la = a * clamp((p - 0.5) / 0.5)
        mx, my, ang = poly_at(pts, 0.5)
        l1, s1, lh1, _ = fit(th.font, d["label"], 340.0, 60, 20, 13, True)
        wtxt = max(text_width(th.font, s1, True, l) for l in l1) + 24
        hh = len(l1) * lh1 + 10
        dx_tot = pts[-1][0] - pts[0][0]
        dy_tot = pts[-1][1] - pts[0][1]
        if abs(dx_tot) >= abs(dy_tot) * 1.4:
            # Horizontal arrow: center label cleanly above the line
            px = max(48.0 + wtxt * 0.5, min(1872.0 - wtxt * 0.5, mx))
            py = max(126.0 + hh * 0.5, min(1024.0 - hh * 0.5, my - (hh * 0.5 + 14.0)))
        else:
            # Vertical or diagonal curve between stacked elements: stay centered vertically at my, offset cleanly sideways
            sx = -1.0 if (mx + wtxt + 26.0 > 1872.0) else 1.0
            px = max(48.0 + wtxt * 0.5, min(1872.0 - wtxt * 0.5, mx + sx * (wtxt * 0.5 + 18.0)))
            py = max(126.0 + hh * 0.5, min(1024.0 - hh * 0.5, my))
        lx, ly = px - wtxt / 2.0, py - hh / 2.0
        # Opaque background cushion + clean editorial pill border
        rrect(ctx, lx - 3, ly - 3, wtxt + 6, hh + 6, 12); setc(ctx, th.bg, 0.96 * la); ctx.fill()
        rrect(ctx, lx, ly + 1.5, wtxt, hh, 9); setc(ctx, (0, 0, 0), 0.05 * la); ctx.fill()
        rrect(ctx, lx, ly, wtxt, hh, 9); setc(ctx, th.panel, 1.0 * la); ctx.fill_preserve()
        setc(ctx, mix(th.border, col, 0.45), 0.95 * la); ctx.set_line_width(1.4); ctx.stroke()
        put_lines(ctx, th, l1, s1, lh1, True, th.fg if st_name == "default" else col, la, px, py)
    ctx.restore()


def draw_flow(ctx, th, pts, s, packet, alpha=1.0):
    """Slides a crisp, solid labeled packet badge smoothly beside a connector (zero marching dots)."""
    if not packet:
        return
    col = th.accent
    fill_c, bdr_c, _ = pastel_palette(th, "accent")
    ctx.save()
    x, y, ang = poly_at(pts, s)
    l1, s1, lh1, _ = fit(th.font, packet, 260, 44, 19, 13, True)
    wtxt = max(text_width(th.font, s1, True, l) for l in l1) + 24
    hh = lh1 * len(l1) + 10
    is_horiz = abs(math.cos(ang)) > 0.5
    px = x if is_horiz else (x - wtxt * 0.5 - 16.0)
    py = (y + hh * 0.5 + 16.0) if is_horiz else y
    lx, ly = px - wtxt / 2.0, py - hh / 2.0
    rrect(ctx, lx, ly + 2.0, wtxt, hh, hh / 2.0); setc(ctx, (0, 0, 0), 0.06 * alpha); ctx.fill()
    rrect(ctx, lx, ly, wtxt, hh, hh / 2.0); setc(ctx, fill_c, 0.98 * alpha); ctx.fill_preserve()
    setc(ctx, col, 0.9 * alpha); ctx.set_line_width(1.5); ctx.stroke()
    put_lines(ctx, th, l1, s1, lh1, True, col, alpha, px, py)
    ctx.restore()


DRAW = {
    "text": draw_text, "rule": draw_rule, "box": draw_box, "node": draw_node, "icon": draw_iconobj,
    "stat": draw_stat, "item": draw_item, "panel": draw_panel, "badge": draw_badge, "bar": draw_bar,
    "banner": draw_banner, "connector": draw_connector,
}


def make_background(th, W, H, backdrop=None):
    import random
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(s)
    setc(c, th.bg); c.paint()
    space = backdrop == "space"
    is_light = (sum(th.bg) / 3.0) > 0.55
    top = mix(th.bg, (0.0, 0.01, 0.04), 0.65) if space else (mix(th.bg, (1.0, 1.0, 1.0), 0.20) if is_light else mix(th.bg, th.fg, 0.045))
    g = cairo.RadialGradient(W / 2, H * 0.45, 100, W / 2, H * 0.45, W * 0.75)
    g.add_color_stop_rgba(0, *top, 1)
    g.add_color_stop_rgba(1, *mix(th.bg, (0, 0, 0), 0.35 if space else 0.0), 1)
    c.set_source(g); c.paint()
    if space:
        rnd = random.Random(7)
        for _ in range(170):
            x, y, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.choice((0.8, 1.0, 1.3, 1.8))
            setc(c, th.fg, rnd.uniform(0.25, 0.9)); c.new_path(); c.arc(x, y, r, 0, 2 * math.pi); c.fill()
    elif backdrop == "grid" or (th.look == "hud" and backdrop in (None, "dots")):
        step = 60
        for gx in range(0, W + 1, step):
            setc(c, th.accent if th.look == "hud" else th.fg, 0.07 if gx % (step * 4) == 0 else 0.03)
            c.set_line_width(1); c.move_to(gx, 0); c.line_to(gx, H); c.stroke()
        for gy in range(0, H + 1, step):
            setc(c, th.accent if th.look == "hud" else th.fg, 0.07 if gy % (step * 4) == 0 else 0.03)
            c.set_line_width(1); c.move_to(0, gy); c.line_to(W, gy); c.stroke()
    elif th.dots and backdrop in (None, "dots"):
        setc(c, th.fg, 0.07)
        for gx in range(60, W, 60):
            for gy in range(60, H, 60):
                c.new_path(); c.arc(gx, gy, 1.7, 0, 2 * math.pi); c.fill()
    return s
