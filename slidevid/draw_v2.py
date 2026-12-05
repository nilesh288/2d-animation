_IMG_BUFS = []
"""Universal Motion-Graphics Primitives & Multi-Domain Icons.

Adds 10 topic-agnostic engineering/motion primitives:
  group, stack, grid, plot, gauge, callout, code, rotor, vector, image
Plus:
  - 26 new vector icons across AI/ML, Hardware, Energy, Mechanics, Security (46 total)
  - Documentary chapter progress bar (`draw_progress_bar`)
"""
import math
import os
from functools import lru_cache
import cairo
from .anim import clamp, ease
from .motion import stable_hash
from .draw import (
    DRAW, ICONS, setc, mix, rrect, fit, put_lines, color_of, pastel_palette,
    draw_emphasis_overlay, glow_stroke, _begin, _glow_rr, card, text_width, set_font, poly_at, arrowhead,
)

U = 120.0


# =========================================================================
# 26 NEW MULTI-DOMAIN VECTOR ICONS (total 46 icons)
# =========================================================================
def _rr(c, x, y, w, h, r):
    rrect(c, x, y, w, h, r)


def _i_gpu(c):
    _rr(c, -0.82, -0.58, 1.64, 1.16, 0.12)
    c.set_line_width(0.10); c.stroke()
    for sx in (-0.36, 0.36):
        c.new_path(); c.arc(sx, 0, 0.32, 0, 2 * math.pi); c.stroke()
        c.new_path(); c.arc(sx, 0, 0.09, 0, 2 * math.pi); c.fill()
    for x in (-0.5, -0.2, 0.1, 0.4):
        c.rectangle(x, 0.58, 0.14, 0.22)
    c.fill()


def _i_ram(c):
    _rr(c, -0.86, -0.40, 1.72, 0.72, 0.08)
    c.set_line_width(0.10); c.stroke()
    for x in (-0.64, -0.24, 0.16, 0.50):
        _rr(c, x, -0.22, 0.24, 0.36, 0.04); c.fill()
    for i in range(7):
        c.rectangle(-0.72 + i * 0.23, 0.34, 0.10, 0.24)
    c.fill()


def _i_battery(c):
    _rr(c, -0.80, -0.45, 1.48, 0.90, 0.12)
    c.set_line_width(0.11); c.stroke()
    _rr(c, 0.70, -0.20, 0.18, 0.40, 0.05); c.fill()
    for x in (-0.62, -0.20, 0.22):
        _rr(c, x, -0.27, 0.30, 0.54, 0.05); c.fill()


def _i_antenna(c):
    c.set_line_width(0.11); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(0, -0.20); c.line_to(0, 0.85); c.stroke()
    c.move_to(-0.36, 0.85); c.line_to(0.36, 0.85); c.stroke()
    c.new_path(); c.arc(0, -0.26, 0.12, 0, 2 * math.pi); c.fill()
    for r in (0.36, 0.66):
        c.new_path(); c.arc(0, -0.26, r, -2.5, -0.64); c.stroke()
        c.new_path(); c.arc(0, -0.26, r, 0.64, 2.5); c.stroke()


def _i_sensor(c):
    c.set_line_width(0.11)
    c.new_path(); c.arc(0, 0, 0.26, 0, 2 * math.pi); c.fill()
    for r in (0.52, 0.80):
        c.new_path(); c.arc(0, 0, r, -0.7, 0.7); c.stroke()
        c.new_path(); c.arc(0, 0, r, math.pi - 0.7, math.pi + 0.7); c.stroke()


def _i_brain(c):
    c.set_line_width(0.10)
    for sx in (-1, 1):
        c.new_path(); c.arc(sx * 0.28, -0.28, 0.32, 0, 2 * math.pi); c.stroke()
        c.new_path(); c.arc(sx * 0.34, 0.18, 0.30, 0, 2 * math.pi); c.stroke()
        c.new_path(); c.arc(sx * 0.20, 0.50, 0.22, 0, 2 * math.pi); c.stroke()
    c.move_to(0, -0.60); c.line_to(0, 0.70); c.stroke()


def _i_neural(c):
    pts = [(-0.68, -0.45), (-0.68, 0.0), (-0.68, 0.45), (0.0, -0.35), (0.0, 0.35), (0.68, 0.0)]
    edges = [(0, 3), (0, 4), (1, 3), (1, 4), (2, 3), (2, 4), (3, 5), (4, 5)]
    c.set_line_width(0.07)
    for a, b in edges:
        c.move_to(*pts[a]); c.line_to(*pts[b])
    c.stroke()
    for x, y in pts:
        c.new_path(); c.arc(x, y, 0.14, 0, 2 * math.pi); c.fill()


def _i_token(c):
    _rr(c, -0.78, -0.42, 1.56, 0.84, 0.20)
    c.set_line_width(0.11); c.stroke()
    for x in (-0.42, 0.0, 0.42):
        c.new_path(); c.arc(x, 0, 0.12, 0, 2 * math.pi); c.fill()


def _i_code(c):
    c.set_line_width(0.13); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(-0.34, -0.42); c.line_to(-0.78, 0); c.line_to(-0.34, 0.42); c.stroke()
    c.move_to(0.34, -0.42); c.line_to(0.78, 0); c.line_to(0.34, 0.42); c.stroke()
    c.move_to(0.14, -0.58); c.line_to(-0.14, 0.58); c.stroke()


def _i_terminal(c):
    _rr(c, -0.82, -0.64, 1.64, 1.28, 0.14)
    c.set_line_width(0.11); c.stroke()
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(-0.48, -0.22); c.line_to(-0.18, 0.02); c.line_to(-0.48, 0.26); c.stroke()
    c.move_to(-0.02, 0.26); c.line_to(0.46, 0.26); c.stroke()


def _i_shield(c):
    c.set_line_width(0.11); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(0, -0.82); c.line_to(0.68, -0.52); c.line_to(0.60, 0.18)
    c.curve_to(0.52, 0.58, 0.22, 0.76, 0, 0.86)
    c.curve_to(-0.22, 0.76, -0.52, 0.58, -0.60, 0.18)
    c.line_to(-0.68, -0.52); c.close_path(); c.stroke()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(-0.26, 0.02); c.line_to(-0.04, 0.26); c.line_to(0.34, -0.18); c.stroke()


def _i_key(c):
    c.set_line_width(0.13); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.new_path(); c.arc(-0.42, 0, 0.34, 0, 2 * math.pi); c.stroke()
    c.move_to(-0.08, 0); c.line_to(0.78, 0); c.stroke()
    c.move_to(0.46, 0); c.line_to(0.46, 0.28); c.move_to(0.72, 0); c.line_to(0.72, 0.22); c.stroke()


def _i_packet(c):
    _rr(c, -0.78, -0.52, 1.56, 1.04, 0.12)
    c.set_line_width(0.11); c.stroke()
    c.move_to(-0.76, -0.44); c.line_to(0, 0.10); c.line_to(0.76, -0.44); c.stroke()


def _i_container(c):
    c.set_line_width(0.10); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(0, -0.78); c.line_to(0.74, -0.38); c.line_to(0.74, 0.42)
    c.line_to(0, 0.82); c.line_to(-0.74, 0.42); c.line_to(-0.74, -0.38); c.close_path(); c.stroke()
    c.move_to(-0.74, -0.38); c.line_to(0, 0.02); c.line_to(0.74, -0.38); c.stroke()
    c.move_to(0, 0.02); c.line_to(0, 0.82); c.stroke()


def _i_rocket(c):
    c.set_line_width(0.10); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(0, -0.88)
    c.curve_to(0.38, -0.45, 0.38, 0.15, 0.24, 0.55)
    c.line_to(-0.24, 0.55)
    c.curve_to(-0.38, 0.15, -0.38, -0.45, 0, -0.88)
    c.close_path(); c.stroke()
    c.new_path(); c.arc(0, -0.18, 0.14, 0, 2 * math.pi); c.fill()
    c.move_to(-0.28, 0.25); c.line_to(-0.56, 0.64); c.line_to(-0.22, 0.54); c.stroke()
    c.move_to(0.28, 0.25); c.line_to(0.56, 0.64); c.line_to(0.22, 0.54); c.stroke()


def _i_turbine(c):
    c.set_line_width(0.10)
    c.new_path(); c.arc(0, 0, 0.20, 0, 2 * math.pi); c.fill()
    for i in range(6):
        ang = i * math.pi / 3
        c.save(); c.rotate(ang)
        c.move_to(0.18, -0.06); c.curve_to(0.45, -0.26, 0.72, -0.18, 0.84, 0.04)
        c.curve_to(0.64, 0.16, 0.38, 0.14, 0.18, 0.06); c.close_path(); c.fill()
        c.restore()


def _i_magnet(c):
    c.set_line_width(0.24); c.set_line_cap(cairo.LINE_CAP_BUTT)
    c.new_path(); c.move_to(-0.48, -0.58); c.line_to(-0.48, 0.12)
    c.arc(0, 0.12, 0.48, math.pi, 0); c.line_to(0.48, -0.58); c.stroke()


def _i_motor(c):
    c.set_line_width(0.11)
    _rr(c, -0.62, -0.52, 1.12, 1.04, 0.14); c.stroke()
    c.move_to(0.50, 0); c.line_to(0.86, 0); c.stroke()
    c.move_to(-0.26, -0.22); c.line_to(-0.26, 0.22); c.move_to(0.0, -0.22); c.line_to(0.0, 0.22)
    c.move_to(0.24, -0.22); c.line_to(0.24, 0.22); c.stroke()


def _i_solar(c):
    c.set_line_width(0.10)
    c.move_to(-0.78, 0.45); c.line_to(-0.46, -0.45); c.line_to(0.78, -0.45); c.line_to(0.46, 0.45); c.close_path(); c.stroke()
    c.move_to(-0.62, 0); c.line_to(0.62, 0)
    c.move_to(-0.08, -0.45); c.line_to(-0.34, 0.45)
    c.move_to(0.34, -0.45); c.line_to(0.08, 0.45); c.stroke()
    c.move_to(0, 0.45); c.line_to(0, 0.80); c.move_to(-0.34, 0.80); c.line_to(0.34, 0.80); c.stroke()


def _i_wave_icon(c):
    c.set_line_width(0.13); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.new_path()
    for i in range(25):
        x = -0.82 + 1.64 * i / 24.0
        y = -0.45 * math.sin(i / 24.0 * 2 * math.pi)
        c.line_to(x, y) if i else c.move_to(x, y)
    c.stroke()


def _i_phone(c):
    c.set_line_width(0.11)
    _rr(c, -0.44, -0.80, 0.88, 1.60, 0.14); c.stroke()
    c.new_path(); c.arc(0, 0.56, 0.08, 0, 2 * math.pi); c.fill()


def _i_router(c):
    c.set_line_width(0.11); c.set_line_cap(cairo.LINE_CAP_ROUND)
    _rr(c, -0.82, 0.06, 1.64, 0.58, 0.12); c.stroke()
    c.move_to(-0.44, 0.06); c.line_to(-0.44, -0.58); c.move_to(0.44, 0.06); c.line_to(0.44, -0.58); c.stroke()
    for x in (-0.42, -0.12, 0.18):
        c.new_path(); c.arc(x, 0.35, 0.07, 0, 2 * math.pi); c.fill()


def _i_car(c):
    c.set_line_width(0.11); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(-0.78, 0.25); c.line_to(-0.68, -0.10); c.line_to(-0.38, -0.44)
    c.line_to(0.38, -0.44); c.line_to(0.68, -0.10); c.line_to(0.80, 0.25); c.close_path(); c.stroke()
    for x in (-0.46, 0.46):
        c.new_path(); c.arc(x, 0.36, 0.18, 0, 2 * math.pi); c.fill()


def _i_factory(c):
    c.set_line_width(0.11); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(-0.80, 0.72); c.line_to(-0.80, -0.12); c.line_to(-0.26, 0.18)
    c.line_to(-0.26, -0.12); c.line_to(0.28, 0.18); c.line_to(0.28, -0.72)
    c.line_to(0.76, -0.72); c.line_to(0.76, 0.72); c.close_path(); c.stroke()


def _i_atom(c):
    c.set_line_width(0.09)
    c.new_path(); c.arc(0, 0, 0.15, 0, 2 * math.pi); c.fill()
    for ang in (0, math.pi / 3, 2 * math.pi / 3):
        c.save(); c.rotate(ang); c.scale(1.0, 0.38)
        c.new_path(); c.arc(0, 0, 0.80, 0, 2 * math.pi); c.restore(); c.stroke()


def _i_prism(c):
    c.set_line_width(0.11); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(0, -0.76); c.line_to(0.76, 0.62); c.line_to(-0.76, 0.62); c.close_path(); c.stroke()
    c.move_to(-0.88, 0.08); c.line_to(-0.28, -0.02); c.stroke()
    c.move_to(0.28, -0.02); c.line_to(0.88, -0.26)
    c.move_to(0.32, 0.08); c.line_to(0.88, 0.08)
    c.move_to(0.36, 0.18); c.line_to(0.88, 0.40); c.stroke()


ICONS.update({
    "gpu": _i_gpu, "ram": _i_ram, "battery": _i_battery, "antenna": _i_antenna,
    "sensor": _i_sensor, "brain": _i_brain, "neural": _i_neural, "token": _i_token,
    "code": _i_code, "terminal": _i_terminal, "shield": _i_shield, "key": _i_key,
    "packet": _i_packet, "container": _i_container, "rocket": _i_rocket, "turbine": _i_turbine,
    "magnet": _i_magnet, "motor": _i_motor, "solar": _i_solar, "wave_icon": _i_wave_icon,
    "phone": _i_phone, "router": _i_router, "car": _i_car, "factory": _i_factory,
    "atom": _i_atom, "prism": _i_prism,
})


# =========================================================================
# 10 NEW UNIVERSAL MOTION-GRAPHICS DRAWERS
# =========================================================================
def _hud_or_col(th, name, default="accent"):
    if not name or name == "default":
        return getattr(th, default, th.accent)
    return color_of(th, name)


def draw_group(ctx, th, o, v):
    """Labelled subsystem enclosure / cutaway chassis frame."""
    d = o.data
    _begin(ctx, o, v, 0.0)
    a = v.alpha
    w, h = o.w, o.h
    x, y = -w / 2, -h / 2
    col = _hud_or_col(th, d.get("style"), "accent")
    rrect(ctx, x, y, w, h, 22)
    setc(ctx, mix(th.bg, col, 0.06), a * 0.92)
    ctx.fill_preserve()
    if d.get("dashed", True):
        ctx.set_dash([14, 9])
    glow_stroke(ctx, th, col, a * (0.95 if v.glow > 0.1 else 0.58), 3.0)
    ctx.set_dash([])
    lbl = d.get("label", "")
    if lbl:
        lines, s, lh, _ = fit(th.font, lbl, w - 48, 42, 26, 15, True)
        tw = max(text_width(th.font, s, True, l) for l in lines) + 30
        th_box = lh * len(lines) + 12
        rrect(ctx, x + 22, y - th_box / 2, tw, th_box, 10)
        setc(ctx, mix(th.panel, col, 0.20), a)
        ctx.fill_preserve()
        setc(ctx, col, a * 0.9); ctx.set_line_width(2.0); ctx.stroke()
        put_lines(ctx, th, lines, s, lh, True, th.fg, a, x + 22 + tw / 2, y)
    ctx.restore()


def draw_stack(ctx, th, o, v):
    """Animated layered architecture stack (OSI, Transformer, GPU memory, battery layers)."""
    d = o.data
    _begin(ctx, o, v, 0.03)
    a = v.alpha
    layers = d.get("layers") or ["Layer 1", "Layer 2", "Layer 3"]
    n = max(1, len(layers))
    w, h = o.w, o.h
    gap = 12.0
    lh_box = (h - gap * (n - 1)) / n
    y_top = -h / 2
    active = d.get("active")
    for tw, av in d.get("_active_windows", []):
        if v.t >= tw:
            active = av
    prog = clamp(v.progress)
    base_col = _hud_or_col(th, d.get("style"), "accent")
    palette = [base_col, th.accent2, th.good, th.warn]
    for i, item in enumerate(layers):
        # cascade bottom-to-top or top-to-bottom
        t_layer = clamp((prog * n) - i)
        if t_layer <= 0.01:
            continue
        lbl = item if isinstance(item, str) else item.get("label", "")
        sub = "" if isinstance(item, str) else item.get("sub", "")
        st = None if isinstance(item, str) else item.get("style")
        col = _hud_or_col(th, st, "accent") if st else palette[i % len(palette)]
        is_act = (active is not None and (active == i or active == lbl))
        dy_in = (1.0 - ease("out", t_layer)) * 12.0
        yy = y_top + i * (lh_box + gap) + dy_in
        la = a * clamp(t_layer * 1.4)
        st_name = st or (["blue", "accent", "good", "warn"][i % 4])
        fill_col, bdr_col, ac_col = pastel_palette(th, st_name)
        if not is_act and (sum(th.bg) / 3.0) > 0.55:
            fill_col = mix(th.panel, fill_col, 0.85)
        # subtle flat 2px bottom shadow (6% opacity)
        rrect(ctx, -w / 2, yy + 2.0, w, lh_box, 13)
        setc(ctx, (0, 0, 0), 0.06 * la); ctx.fill()
        card(ctx, th, -w / 2, yy, w, lh_box, 13)
        setc(ctx, fill_col, la); ctx.fill_preserve()
        setc(ctx, ac_col if (is_act or v.glow > 0.2) else bdr_col, la)
        ctx.set_line_width(2.4 if is_act else 1.5); ctx.stroke()
        # crisp left indicator bar
        rrect(ctx, -w / 2 + 12, yy + 10, 6, max(8.0, lh_box - 20), 3)
        setc(ctx, ac_col, la if is_act else 0.72 * la); ctx.fill()
        # text
        if sub:
            l1, s1, lh1, _ = fit(th.font, lbl, w - 60, lh_box * 0.52, 30, 16, True)
            l2, s2, lh2, _ = fit(th.font, sub, w - 60, lh_box * 0.38, 22, 13, False)
            put_lines(ctx, th, l1, s1, lh1, True, th.fg, la, 6, yy + lh_box * 0.36)
            put_lines(ctx, th, l2, s2, lh2, False, th.muted, la, 6, yy + lh_box * 0.74)
        else:
            l1, s1, lh1, _ = fit(th.font, lbl, w - 60, lh_box * 0.72, 32, 16, True)
            put_lines(ctx, th, l1, s1, lh1, True, th.fg, la, 6, yy + lh_box * 0.5)
    if d.get("label"):
        l0, s0, lh0, _ = fit(th.font, d["label"], w + 40, 50, 28, 16, True)
        put_lines(ctx, th, l0, s0, lh0, True, th.muted, a, 0, h / 2 + 28)
    ctx.restore()


def draw_grid(ctx, th, o, v):
    """Animated cell grid / matrix / token strip (AI tokens, GPU cores, RAM, weights)."""
    d = o.data
    _begin(ctx, o, v, 0.03)
    a = v.alpha
    rows, cols = max(1, int(d.get("rows", 2))), max(1, int(d.get("cols", 4)))
    cells = d.get("cells") or []
    active = set(d.get("active") or [])
    w, h = o.w, o.h
    gap = 10.0
    cw = (w - gap * (cols - 1)) / cols
    ch = (h - gap * (rows - 1)) / rows
    x0, y0 = -w / 2, -h / 2
    col = _hud_or_col(th, d.get("style"), "accent")
    total = rows * cols
    prog = clamp(v.progress)
    pulse_wave = 0.5 + 0.5 * math.sin(v.t * 3.8)
    for r in range(rows):
        for c_ in range(cols):
            idx = r * cols + c_
            t_cell = clamp(prog * total - idx + 0.35)
            if t_cell <= 0.01:
                continue
            cx = x0 + c_ * (cw + gap)
            cy = y0 + r * (ch + gap)
            is_act = (idx in active) or ([r, c_] in (d.get("active") or []))
            sc_c = 0.85 + 0.15 * ease("back", t_cell)
            ctx.save()
            ctx.translate(cx + cw / 2, cy + ch / 2)
            ctx.scale(sc_c, sc_c)
            rrect(ctx, -cw / 2, -ch / 2, cw, ch, min(12.0, cw * 0.18, ch * 0.18))
            if is_act:
                setc(ctx, mix(th.panel, col, 0.35 + 0.18 * pulse_wave), a * t_cell)
            else:
                setc(ctx, mix(th.panel, col, 0.07), a * t_cell)
            ctx.fill_preserve()
            glow_stroke(ctx, th, col if is_act else mix(th.border, col, 0.35),
                        a * t_cell, 3.2 if is_act else 1.8)
            txt = str(cells[idx]) if idx < len(cells) else ""
            if txt:
                l1, s1, lh1, _ = fit(th.mono if len(txt) <= 8 else th.font, txt, cw - 12, ch - 10, 26, 12, True)
                put_lines(ctx, th, l1, s1, lh1, True, th.fg if is_act else mix(th.fg, th.muted, 0.25), a * t_cell, 0, 0)
            ctx.restore()
    if d.get("label"):
        l0, s0, lh0, _ = fit(th.font, d["label"], w + 40, 50, 28, 16, True)
        put_lines(ctx, th, l0, s0, lh0, True, th.fg, a, 0, h / 2 + 28)
    ctx.restore()


def draw_plot(ctx, th, o, v):
    """Animated XY curve / scaling graph with axes, area fill, and live tracking dot."""
    d = o.data
    _begin(ctx, o, v, 0.02)
    a = v.alpha
    w, h = o.w, o.h
    pad_l, pad_r, pad_t, pad_b = 58.0, 26.0, 26.0, 52.0
    pw, ph = max(40.0, w - pad_l - pad_r), max(40.0, h - pad_t - pad_b)
    x0, y0 = -w / 2 + pad_l, h / 2 - pad_b
    # card backdrop
    card(ctx, th, -w / 2, -h / 2, w, h, 18)
    setc(ctx, mix(th.panel, th.bg, 0.25), a * 0.92); ctx.fill_preserve()
    setc(ctx, th.border, a * 0.8); ctx.set_line_width(2.0); ctx.stroke()
    # grid lines
    setc(ctx, th.muted, 0.18 * a); ctx.set_line_width(1.2)
    for k in range(1, 5):
        yy = y0 - ph * k / 4.0
        ctx.move_to(x0, yy); ctx.line_to(x0 + pw, yy)
    ctx.stroke()
    # axes
    setc(ctx, th.muted, 0.75 * a); ctx.set_line_width(2.2)
    ctx.move_to(x0, y0 - ph); ctx.line_to(x0, y0); ctx.line_to(x0 + pw, y0); ctx.stroke()
    # curve points: accept list of [x,y] or y values in 0..100
    raw = d.get("points") or [[0, 10], [20, 18], [40, 32], [60, 54], [80, 78], [100, 95]]
    pts = []
    if raw and isinstance(raw[0], (int, float)):
        mx = max(raw) or 1.0
        for i, yv in enumerate(raw):
            pts.append((x0 + pw * i / max(1, len(raw) - 1), y0 - ph * clamp(yv / mx)))
    else:
        xs = [p[0] for p in raw]; ys = [p[1] for p in raw]
        xmin, xmax = min(xs), max(xs)
        ymin, ymax = min(0.0, min(ys)), max(ys) or 1.0
        xr = (xmax - xmin) or 1.0
        yr = (ymax - ymin) or 1.0
        for px, py in raw:
            pts.append((x0 + pw * (px - xmin) / xr, y0 - ph * (py - ymin) / yr))
    col = _hud_or_col(th, d.get("style"), "accent")
    prog = clamp(v.progress)
    if len(pts) >= 2 and prog > 0.01:
        # partial polyline
        nseg = len(pts) - 1
        pos = prog * nseg
        idx = min(nseg - 1, int(pos))
        frac = pos - idx
        shown = pts[:idx + 1]
        lx = pts[idx][0] + (pts[idx + 1][0] - pts[idx][0]) * frac
        ly = pts[idx][1] + (pts[idx + 1][1] - pts[idx][1]) * frac
        shown.append((lx, ly))
        # area fill
        ctx.new_path()
        ctx.move_to(shown[0][0], y0)
        for q in shown:
            ctx.line_to(*q)
        ctx.line_to(lx, y0); ctx.close_path()
        g = cairo.LinearGradient(0, y0 - ph, 0, y0)
        g.add_color_stop_rgba(0, *col, 0.28 * a)
        g.add_color_stop_rgba(1, *col, 0.02 * a)
        ctx.set_source(g); ctx.fill()
        # glowing stroke
        ctx.new_path(); ctx.move_to(*shown[0])
        for q in shown[1:]:
            ctx.line_to(*q)
        glow_stroke(ctx, th, col, a, 4.5)
        # live head dot
        for rr, al in ((14, 0.22), (7, 1.0)):
            ctx.new_path(); ctx.arc(lx, ly, rr, 0, 2 * math.pi)
            setc(ctx, col, al * a); ctx.fill()
    if d.get("xlabel"):
        put_lines(ctx, th, (d["xlabel"],), 20, 24, False, th.muted, a, x0 + pw / 2, y0 + 26)
    if d.get("ylabel"):
        ctx.save(); ctx.translate(x0 - 34, y0 - ph / 2); ctx.rotate(-math.pi / 2)
        put_lines(ctx, th, (d["ylabel"],), 20, 24, False, th.muted, a, 0, 0); ctx.restore()
    if d.get("label"):
        put_lines(ctx, th, (d["label"],), 24, 28, True, th.fg, a, x0 + pw / 2, -h / 2 + 24)
    ctx.restore()


def draw_gauge(ctx, th, o, v):
    """Animated semicircular telemetry dial / meter (supports count intent)."""
    d = o.data
    _begin(ctx, o, v, 0.05)
    a = v.alpha
    R = min(o.w, o.h) * 0.44
    cy = R * 0.22
    val = float(d.get("value", 75.0)) * clamp(v.progress)
    vmax = float(d.get("max", 100.0)) or 100.0
    frac = clamp(val / vmax)
    col = _hud_or_col(th, d.get("style"), "accent")
    arc_w = max(10.0, min(18.0, R * 0.16))
    # background track
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.new_path(); ctx.arc(0, cy, R, math.pi, 2 * math.pi)
    setc(ctx, th.border, 0.55 * a); ctx.set_line_width(arc_w); ctx.stroke()
    # active arc
    if frac > 0.005:
        ctx.new_path(); ctx.arc(0, cy, R, math.pi, math.pi + math.pi * frac)
        glow_stroke(ctx, th, col, a, arc_w)
    # sleek rim indicator pointer + arc-tip marker (stays completely clear of centered numeric readout)
    ang = math.pi + math.pi * frac
    r_in = max(12.0, R - arc_w * 0.85)
    r_out = R + arc_w * 0.48
    ctx.new_path()
    ctx.move_to(math.cos(ang) * r_in, cy + math.sin(ang) * r_in)
    ctx.line_to(math.cos(ang) * r_out, cy + math.sin(ang) * r_out)
    setc(ctx, th.fg, a); ctx.set_line_width(max(3.0, min(4.5, R * 0.045))); ctx.stroke()
    tip_x, tip_y = math.cos(ang) * R, cy + math.sin(ang) * R
    dot_r = max(5.5, min(9.5, arc_w * 0.56))
    ctx.new_path(); ctx.arc(tip_x, tip_y, dot_r, 0, 2 * math.pi)
    setc(ctx, col, a); ctx.fill_preserve()
    setc(ctx, th.panel, a); ctx.set_line_width(2.2); ctx.stroke()
    # numeric readout centered cleanly inside the open semicircle vault
    u = d.get("unit", "%")
    dec = int(d.get("decimals", 0))
    txt = (f"{val:,.{dec}f}" if dec else f"{int(round(val)):,}") + (u if u == "%" else (" " + u if u else ""))
    lv, sv, lhv, _ = fit(th.font, txt, max(60.0, R * 1.40), max(28.0, R * 0.54), int(min(38, max(20, R * 0.36))), 14, True)
    put_lines(ctx, th, lv, sv, lhv, True, th.fg, a, 0, cy - R * 0.24)
    if d.get("label"):
        l1, s1, lh1, _ = fit(th.font, d["label"], o.w + 40, 56, 26, 15, True)
        put_lines(ctx, th, l1, s1, lh1, True, th.muted, a, 0, cy + 34)
    ctx.restore()


def draw_callout(ctx, th, o, v):
    """Engineering leader line + telemetry badge pointing at an element or coordinate."""
    d = o.data
    sc, t = v.sc, v.t
    tx, ty = o.x + v.dx, o.y + v.dy
    if sc is not None and d.get("target") in sc.by_id:
        tx, ty = sc.pos(sc.by_id[d["target"]], t)
    ox, oy = d.get("ox", 140.0), d.get("oy", -90.0)
    bx, by = tx + ox, ty + oy
    col = _hud_or_col(th, d.get("style"), "accent")
    a = v.alpha
    p = clamp(v.progress)
    lbl = d.get("label", "")
    sub = d.get("sub", "")
    l1, s1, lh1, _ = fit(th.font, lbl, 300, 44, 24, 14, True)
    sub_w = text_width(th.font, 17, False, sub) if sub else 0.0
    tw = max([text_width(th.font, s1, True, l) for l in l1] + [sub_w, 120]) + 38
    bh = lh1 * len(l1) + (28 if sub else 16)
    sx = clamp(bx if ox >= 0 else bx - tw, 36.0, 1920.0 - tw - 36.0)
    cy_b = clamp(by, bh / 2.0 + 24.0, 1080.0 - bh / 2.0 - 24.0)
    ex = sx if tx < sx else (sx + tw if tx > sx + tw else sx + tw / 2.0)
    mx = tx + (ex - tx) * 0.45
    ctx.save()
    # target dot
    ctx.new_path(); ctx.arc(tx, ty, 7, 0, 2 * math.pi); setc(ctx, col, a); ctx.fill()
    ctx.new_path(); ctx.arc(tx, ty, 15, 0, 2 * math.pi); setc(ctx, col, 0.28 * a); ctx.set_line_width(2.5); ctx.stroke()
    # elbow leader connected cleanly to the clamped card edge
    if p > 0.02:
        p1 = min(1.0, p * 2.0)
        p2 = max(0.0, (p - 0.5) * 2.0)
        ctx.new_path(); ctx.move_to(tx, ty)
        ctx.line_to(tx + (mx - tx) * p1, ty + (cy_b - ty) * p1)
        if p2 > 0.0:
            ctx.line_to(mx + (ex - mx) * p2, cy_b)
        glow_stroke(ctx, th, col, a, 3.0)
    if p > 0.55:
        ba = a * clamp((p - 0.55) / 0.45)
        card(ctx, th, sx, cy_b - bh / 2, tw, bh, 12)
        setc(ctx, mix(th.panel, col, 0.16), ba); ctx.fill_preserve()
        setc(ctx, col, ba); ctx.set_line_width(2.2); ctx.stroke()
        if sub:
            put_lines(ctx, th, l1, s1, lh1, True, th.fg, ba, sx + tw / 2, cy_b - bh * 0.18)
            put_lines(ctx, th, (sub,), 17, 20, False, th.muted, ba, sx + tw / 2, cy_b + bh * 0.24)
        else:
            put_lines(ctx, th, l1, s1, lh1, True, th.fg, ba, sx + tw / 2, cy_b)
    ctx.restore()


def _code_state(d, t, n):
    """Compute (vis_float, active_hl_indices, hl_y0_idx, hl_span_idx, new_line_alpha_map) for draw_code."""
    vis_n = d.get("visible_lines")
    vis_n = n if vis_n is None else max(0, min(n, int(vis_n)))
    line_fade = {}
    for t0, cnt in (d.get("_line_windows") or []):
        if t >= t0:
            prev_n = vis_n
            vis_n = max(vis_n, min(n, int(cnt)))
            u = clamp((t - t0) / 0.28)
            for idx in range(prev_n, vis_n):
                line_fade[idx] = ease("out", u)
    hl_wins = d.get("_hl_windows") or []
    base_hl = list(d.get("highlight_lines") or [])
    cur_hl = base_hl
    prev_hl = base_hl
    t_switch = -1.0
    for t0, hlist in hl_wins:
        if t >= t0:
            prev_hl = cur_hl
            cur_hl = list(hlist)
            t_switch = t0
    if not cur_hl:
        return vis_n, set(), None, 0.0, line_fade
    cur_top = float(min(cur_hl))
    cur_span = float(max(cur_hl) - min(cur_hl) + 1)
    if t_switch >= 0.0 and prev_hl:
        u = ease("out", clamp((t - t_switch) / 0.34))
        p_top = float(min(prev_hl))
        p_span = float(max(prev_hl) - min(prev_hl) + 1)
        hl_top = p_top + (cur_top - p_top) * u
        hl_span = p_span + (cur_span - p_span) * u
    else:
        hl_top, hl_span = cur_top, cur_span
    return vis_n, set(cur_hl), hl_top, hl_span, line_fade


def compute_code_layout(lines, w, h, mono_font="JetBrains Mono", hl=()):
    """Compute line height and optimal readable font size (targeting 28px+ when lines fit)."""
    hdr = 38.0
    n = max(1, len(lines))
    body_h = h - hdr - 22.0
    lh = min(44.0, body_h / n)
    fsize = max(14, min(29, int(lh * 0.68)))
    max_text_w = max(80.0, w - 56.0)
    hl_set = set(hl or ())
    if lines:
        while fsize > 11:
            widest = max(text_width(mono_font, fsize, i in hl_set, ln) for i, ln in enumerate(lines))
            if widest <= max_text_w:
                break
            fsize -= 1
    return lh, fsize


def draw_code(ctx, th, o, v):
    """Rock-steady 1.0x terminal block with progressive line reveal & smoothly sliding highlight bar."""
    d = o.data
    ctx.save()
    ctx.translate(o.x + v.dx, o.y + v.dy)  # strictly scale 1.0 (zero zoom/pulse/breathe)
    a = v.alpha
    w, h = o.w, o.h
    x, y = -w / 2, -h / 2
    col = _hud_or_col(th, d.get("style"), "accent")
    rrect(ctx, x, y + 2.0, w, h, 13); setc(ctx, (0, 0, 0), 0.08 * a); ctx.fill()
    card(ctx, th, x, y, w, h, 13)
    bg_code = (0.04, 0.08, 0.14) if th.look != "studio" else (0.07, 0.11, 0.18)
    setc(ctx, bg_code, a); ctx.fill_preserve()
    setc(ctx, mix(th.border, col, 0.25), 0.85 * a); ctx.set_line_width(1.5); ctx.stroke()
    # header bar
    hdr = 38.0
    ctx.save()
    card(ctx, th, x, y, w, h, 14); ctx.clip()
    ctx.rectangle(x, y, w, hdr); setc(ctx, mix(bg_code, (1, 1, 1), 0.05), a); ctx.fill()
    ctx.restore()
    for i, dc in enumerate(((0.95, 0.36, 0.36), (0.96, 0.74, 0.26), (0.28, 0.82, 0.48))):
        ctx.new_path(); ctx.arc(x + 22 + i * 20, y + hdr / 2, 5.5, 0, 2 * math.pi)
        setc(ctx, dc, a * 0.9); ctx.fill()
    if d.get("label"):
        put_lines(ctx, th, (d["label"],), 18, 22, True, (0.72, 0.82, 0.92), a, 0, y + hdr / 2)
    lines = d.get("lines") or []
    n = max(1, len(lines))
    prog = clamp(v.progress)
    vis_n, hl, hl_top, hl_span, line_fade = _code_state(d, v.t, len(lines))
    lh, fsize = compute_code_layout(lines, w, h, th.mono, hl)
    y_top = y + hdr + max(16.0, (h - hdr - n * lh) * 0.36)
    ctx.save()
    ctx.rectangle(x + 8, y + hdr, w - 16, h - hdr - 4)
    ctx.clip()
    # Smoothly sliding active-line highlight bar + glowing left accent indicator
    if hl_top is not None and hl_span > 0.1:
        hy = y_top + hl_top * lh
        hh = hl_span * lh
        rrect(ctx, x + 12, hy, w - 24, hh, 7)
        setc(ctx, col, 0.20 * a); ctx.fill()
        rrect(ctx, x + 12, hy + 3, 4.0, max(6.0, hh - 6), 2.0)
        setc(ctx, col, 0.95 * a); ctx.fill()
    for i, raw_ln in enumerate(lines):
        if i >= vis_n:
            continue
        t_ln = clamp(prog * n - i + 0.15) if d.get("visible_lines") is None and not d.get("_line_windows") else 1.0
        if t_ln <= 0.01:
            continue
        fa = line_fade.get(i, 1.0)
        ly = y_top + i * lh + lh / 2
        shown = raw_ln if fa >= 0.99 and t_ln >= 0.99 else raw_ln[:max(1, int(len(raw_ln) * clamp(min(t_ln, fa) * 1.35)))]
        set_font(ctx, th.mono, fsize, i in hl)
        c_txt = (0.38, 0.92, 0.98) if raw_ln.strip().startswith(("$", ">", "#")) else (0.92, 0.96, 1.0)
        setc(ctx, c_txt, a * clamp(t_ln * 1.5) * fa)
        ctx.move_to(x + 28, ly + fsize * 0.35)
        ctx.show_text(shown)
    ctx.restore()
    ctx.restore()


def draw_rotor(ctx, th, o, v):
    """Continuously spinning mechanical gear / turbine / fan rotor."""
    d = o.data
    _begin(ctx, o, v, 0.04)
    a = v.alpha
    R = min(o.w, o.h) / 2
    col = _hud_or_col(th, d.get("style"), "accent")
    ang = math.radians(d.get("spin", 45.0) * v.t)
    kind = d.get("rkind", "turbine")
    ctx.save()
    ctx.rotate(ang)
    if kind == "gear":
        teeth = int(d.get("teeth", 10))
        pts = []
        for i in range(teeth):
            a0 = i * 2 * math.pi / teeth
            step = 2 * math.pi / teeth
            for da, rr in ((-0.32 * step, R * 0.72), (-0.18 * step, R), (0.18 * step, R), (0.32 * step, R * 0.72)):
                pts.append((math.cos(a0 + da) * rr, math.sin(a0 + da) * rr))
        ctx.new_path(); ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.close_path()
        ctx.new_sub_path(); ctx.arc(0, 0, R * 0.30, 0, 2 * math.pi)
        ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        setc(ctx, mix(th.panel, col, 0.35), a); ctx.fill_preserve()
        ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
        glow_stroke(ctx, th, col, a, 3.0)
    else:
        # turbine blades inside shroud ring
        ctx.new_path(); ctx.arc(0, 0, R, 0, 2 * math.pi)
        setc(ctx, mix(th.panel, col, 0.12), a); ctx.fill_preserve()
        glow_stroke(ctx, th, col, a, 3.2)
        blades = int(d.get("blades", 8))
        for i in range(blades):
            ctx.save(); ctx.rotate(i * 2 * math.pi / blades)
            ctx.move_to(R * 0.22, -R * 0.07)
            ctx.curve_to(R * 0.50, -R * 0.28, R * 0.78, -R * 0.16, R * 0.88, R * 0.06)
            ctx.curve_to(R * 0.65, R * 0.16, R * 0.40, R * 0.14, R * 0.22, R * 0.07)
            ctx.close_path()
            setc(ctx, col, 0.85 * a); ctx.fill()
            ctx.restore()
        ctx.new_path(); ctx.arc(0, 0, R * 0.22, 0, 2 * math.pi)
        setc(ctx, th.fg, a); ctx.fill()
    ctx.restore()
    if d.get("label"):
        l1, s1, lh1, _ = fit(th.font, d["label"], R * 2.8, 56, 26, 15, True)
        put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, 0, R + 28)
    ctx.restore()


def draw_vector(ctx, th, o, v):
    """Animated engineering force / thrust / field vector arrow."""
    d = o.data
    _begin(ctx, o, v, 0.0)
    a = v.alpha
    L = d["length"] * clamp(v.progress)
    ang = math.radians(-d.get("angle", 0.0))
    col = _hud_or_col(th, d.get("style"), "warn")
    if L > 4:
        ex, ey = math.cos(ang) * L, math.sin(ang) * L
        ctx.new_path(); ctx.move_to(0, 0); ctx.line_to(ex, ey)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        glow_stroke(ctx, th, col, a, 6.0)
        setc(ctx, col, a)
        arrowhead(ctx, ex, ey, ang, 20.0)
        if d.get("label"):
            lx, ly = ex * 0.5, ey * 0.5 - 28
            put_lines(ctx, th, (d["label"],), 24, 28, True, col, a, lx, ly)
    ctx.restore()


@lru_cache(maxsize=32)
def _load_image_surface(path, remove_bg=False):
    from PIL import Image, ImageDraw
    import numpy as np
    im = Image.open(path).convert("RGBA")
    if remove_bg:
        # Fast C-speed border flood-fill via Pillow ImageDraw.floodfill (keeps white interiors opaque!)
        w_i, h_i = im.size
        # Downscale huge assets gently for instant Pi-5 performance
        if max(w_i, h_i) > 1280:
            sc_r = 1280.0 / max(w_i, h_i)
            im = im.resize((int(w_i * sc_r), int(h_i * sc_r)), Image.Resampling.LANCZOS)
            w_i, h_i = im.size
        rgb_im = im.convert("RGB")
        # Flood-fill from all 4 corners with a sentinel magenta color, then mask it to transparent
        sentinel = (255, 0, 255)
        for sx, sy in ((0, 0), (w_i - 1, 0), (0, h_i - 1), (w_i - 1, h_i - 1)):
            ImageDraw.floodfill(rgb_im, (sx, sy), sentinel, thresh=36)
        rgb_arr = np.array(rgb_im, dtype=np.uint8)
        bg_mask = (rgb_arr[:, :, 0] == 255) & (rgb_arr[:, :, 1] == 0) & (rgb_arr[:, :, 2] == 255)
        arr = np.array(im, dtype=np.uint8)
        arr[bg_mask, 3] = 0
        # Auto-crop transparent margins cleanly
        ys, xs = np.where(arr[:, :, 3] > 12)
        if len(xs) > 16 and len(ys) > 16:
            pad_c = 6
            y0, y1 = max(0, int(ys.min()) - pad_c), min(h_i, int(ys.max()) + pad_c)
            x0, x1 = max(0, int(xs.min()) - pad_c), min(w_i, int(xs.max()) + pad_c)
            arr = arr[y0:y1, x0:x1]
    else:
        arr = np.array(im, dtype=np.uint8)
    arr_u = arr.astype(np.uint16)
    alpha = arr_u[:, :, 3:4]
    rgb = (arr_u[:, :, :3] * alpha + 127) // 255
    bgra = np.empty((arr.shape[0], arr.shape[1], 4), dtype=np.uint8)
    bgra[:, :, 0] = rgb[:, :, 2]
    bgra[:, :, 1] = rgb[:, :, 1]
    bgra[:, :, 2] = rgb[:, :, 0]
    bgra[:, :, 3] = arr[:, :, 3]
    buf = bytearray(bgra.tobytes())
    surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, arr.shape[1], arr.shape[0])
    _IMG_BUFS.append(buf)
    return surf

def draw_beam(ctx, th, o, v):
    """Animated directional curved signal/airflow beam aimed from source toward target or angle."""
    d = o.data
    sc, t = v.sc, v.t
    a = v.alpha * clamp(v.progress)
    if a <= 0.01:
        return
    sx, sy = o.x + v.dx, o.y + v.dy
    if sc is not None and d.get("from") in sc.by_id:
        sx, sy = sc.pos(sc.by_id[d["from"]], t)
    if sc is not None and d.get("to") in sc.by_id:
        tx, ty = sc.pos(sc.by_id[d["to"]], t)
        ang = math.atan2(ty - sy, tx - sx)
        dist = max(80.0, math.hypot(tx - sx, ty - sy) - 70.0)
    else:
        ang = math.radians(float(d.get("angle", 0.0)))
        dist = float(d.get("length", 3.5)) * U
    spread = math.radians(float(d.get("spread", 36.0))) / 2.0
    col = _hud_or_col(th, d.get("style"), "accent")
    count = max(3, int(d.get("count", 5)))
    spd = float(d.get("speed", 0.85))
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(count):
        u = ((t * spd) + k / float(count)) % 1.0
        r = 36.0 + u * (dist - 36.0)
        fade = math.sin(u * math.pi) ** 0.65
        ctx.new_path()
        ctx.arc(sx, sy, r, ang - spread, ang + spread)
        glow_stroke(ctx, th, col, a * fade * 0.92, 4.5 + 2.5 * (1.0 - u))
    ctx.restore()


def draw_image(ctx, th, o, v):
    """Loads a local PNG/JPG schematic or cutaway cleanly onto the Cairo stage with smooth motion."""
    d = o.data
    from .assets_plan import resolve_asset_path
    path = resolve_asset_path(d.get("src", "")) or ""
    _begin(ctx, o, v, 0.02)
    a = v.alpha
    w, h = o.w, o.h
    dw, dh = w, h
    # Smooth idle breathing, gentle sway, and active focus/highlight lift
    live_sc = 1.0
    sh = stable_hash(o.id) % 7
    if d.get("breathe"):
        live_sc *= 1.0 + 0.024 * math.sin(v.t * 2.1 + sh)
    if live_sc != 1.0:
        ctx.scale(live_sc, live_sc)
    if d.get("sway"):
        ctx.rotate(math.radians(1.6 * math.sin(v.t * 1.65 + sh)))
    if path and os.path.isfile(path):
        try:
            surf = _load_image_surface(os.path.abspath(path), bool(d.get("remove_bg", False)))
            iw, ih = surf.get_width(), surf.get_height()
            sc_i = min(w / max(1, iw), h / max(1, ih))
            dw, dh = iw * sc_i, ih * sc_i
            if v.glow > 0.08 and th.look == "hud":
                col = _hud_or_col(th, d.get("style"), "accent")
                rad = max(dw, dh) * 0.56
                pat = cairo.RadialGradient(0, 0, rad * 0.25, 0, 0, rad)
                pat.add_color_stop_rgba(0, col[0], col[1], col[2], 0.18 * v.glow * a)
                pat.add_color_stop_rgba(1, col[0], col[1], col[2], 0.0)
                ctx.set_source(pat)
                ctx.arc(0, 0, rad, 0, 2 * math.pi)
                ctx.fill()
            if d.get("cutout"):
                pad = 14.0
                rrect(ctx, -dw / 2 - pad, -dh / 2 - pad + 8, dw + 2 * pad, dh + 2 * pad, 18)
                setc(ctx, (0, 0, 0), 0.16 * a); ctx.fill()
                rrect(ctx, -dw / 2 - pad, -dh / 2 - pad, dw + 2 * pad, dh + 2 * pad, 18)
                setc(ctx, (1, 1, 1), a); ctx.fill()
            ctx.save()
            ctx.translate(-dw / 2, -dh / 2)
            ctx.scale(sc_i, sc_i)
            ctx.set_source_surface(surf, 0, 0)
            ctx.paint_with_alpha(a)
            ctx.restore()
        except Exception:
            card(ctx, th, -w / 2, -h / 2, w, h, 16)
            setc(ctx, th.panel, a); ctx.fill_preserve()
            setc(ctx, th.warn, a); ctx.set_line_width(2.5); ctx.stroke()
            put_lines(ctx, th, ("Image load error",), 24, 28, True, th.warn, a, 0, 0)
    else:
        card(ctx, th, -w / 2, -h / 2, w, h, 16)
        setc(ctx, th.panel, a); ctx.fill_preserve()
        setc(ctx, th.border, a); ctx.set_line_width(2.5); ctx.stroke()
        put_lines(ctx, th, (d.get("label") or "Image Asset",), 24, 28, True, th.muted, a, 0, 0)
    if d.get("label") and path and os.path.isfile(path):
        put_lines(ctx, th, (d["label"],), 24, 28, True, th.fg, a, 0, dh / 2 + 22)
    ctx.restore()


# =========================================================================
# CONTINUOUS PARTICLE STREAMS & DOCUMENTARY PROGRESS BAR
# =========================================================================
def _resolve_morph(th, d, t, base_col):
    """Smooth in-place status morph (border/accent color & optional label/sub/text)."""
    morphs = d.get("_morphs") or []
    col = base_col
    lbl = d.get("label", "")
    sub = d.get("sub", "")
    txt = d.get("text", lbl)
    morphed = False
    for m in morphs:
        t0 = m["t"]
        if t >= t0:
            u = ease("out", clamp((t - t0) / 0.45))
            to_col = _hud_or_col(th, m.get("style"), "good")
            col = mix(col, to_col, u)
            if u > 0.45:
                if m.get("label") is not None:
                    lbl = m["label"]
                if m.get("sub") is not None:
                    sub = m["sub"]
                if m.get("text") is not None:
                    txt = m["text"]
            morphed = True
    return col, lbl, sub, txt, morphed


def draw_streams(ctx, th, sc, t, streams):
    """Slides solid labeled packet badges smoothly along connectors (ease-in-out; zero marching dots)."""
    from .draw import poly_len
    for st in streams:
        if not st.get("packet"):
            continue
        c = sc.by_id.get(st["id"])
        if c is None:
            continue
        pts = sc.conn_pts(c, t)
        if poly_len(pts) < 4.0:
            continue
        st_name = st.get("style") or c.data.get("style", "accent")
        col = _hud_or_col(th, st_name, "accent")
        fill_c, _, _ = pastel_palette(th, st_name)
        spd = float(st.get("speed", 0.55))
        fade_in = clamp((t - st["t0"]) / 0.28)
        fade_out = clamp((st["t1"] - t) / 0.28)
        al_base = min(fade_in, fade_out)
        if al_base <= 0.01:
            continue
        s = ease("inout", ((t - st["t0"]) * spd) % 1.0)
        x, y, ang = poly_at(pts, s)
        pkt = str(st["packet"])
        l1, s1_f, lh1, _ = fit(th.font, pkt, 240, 40, 18, 13, True)
        wtxt = max(text_width(th.font, s1_f, True, l) for l in l1) + 22
        hh = lh1 * len(l1) + 10
        is_h = abs(math.cos(ang)) > 0.5
        px = x if is_h else (x - wtxt * 0.5 - 16.0)
        py = (y + hh * 0.5 + 14.0) if is_h else y
        lx, ly = px - wtxt / 2.0, py - hh / 2.0
        ctx.save()
        rrect(ctx, lx, ly + 2.0, wtxt, hh, hh / 2.0); setc(ctx, (0, 0, 0), 0.06 * al_base); ctx.fill()
        rrect(ctx, lx, ly, wtxt, hh, hh / 2.0); setc(ctx, fill_c, 0.98 * al_base); ctx.fill_preserve()
        setc(ctx, col, 0.92 * al_base); ctx.set_line_width(1.5); ctx.stroke()
        put_lines(ctx, th, l1, s1_f, lh1, True, col, al_base, px, py)
        ctx.restore()


def draw_progress_bar(ctx, th, frac, chapter="", milestones=None):
    """Clean bottom segmented milestone progress bar with sliding ring cursor (zero corner text)."""
    f = clamp(frac)
    x0, x1, y = 72.0, 1848.0, 1054.0
    span = x1 - x0
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    # base track
    ctx.new_path(); ctx.move_to(x0, y); ctx.line_to(x1, y)
    setc(ctx, th.border, 0.75); ctx.set_line_width(4.0); ctx.stroke()
    # milestone dots
    pts = milestones if (milestones and len(milestones) >= 2) else [i / 8.0 for i in range(9)]
    for m in pts:
        mx = x0 + span * clamp(m)
        ctx.new_path(); ctx.arc(mx, y, 4.5, 0, 2 * math.pi)
        setc(ctx, th.accent if m <= f + 0.002 else th.border, 0.92); ctx.fill()
    # active fill line
    cx = x0 + span * f
    if cx > x0 + 1.0:
        ctx.new_path(); ctx.move_to(x0, y); ctx.line_to(cx, y)
        setc(ctx, th.accent, 0.96); ctx.set_line_width(5.0); ctx.stroke()
    # sliding hollow ring cursor
    ctx.new_path(); ctx.arc(cx, y, 8.5, 0, 2 * math.pi)
    setc(ctx, th.panel, 1.0); ctx.fill_preserve()
    setc(ctx, th.accent, 1.0); ctx.set_line_width(3.2); ctx.stroke()
    ctx.restore()


def draw_pill(ctx, th, o, v):
    """Crisp modern rounded pill badge with subtle two-layer elevation and optional status morph."""
    d = o.data
    _begin(ctx, o, v, 0.04)
    a = v.alpha
    base_col = _hud_or_col(th, d.get("style"), "accent")
    col, _, _, txt, morphed = _resolve_morph(th, d, v.t, base_col)
    txt = str(txt or d.get("label", ""))
    mono = bool(d.get("mono", False))
    font = getattr(th, "mono", "JetBrains Mono") if mono else th.font
    fsize = int(d.get("font", 22 if not mono else 20))
    fit_w = max(560.0, o.w) if d.get("auto_w", True) else max(120.0, o.w - 44.0)
    l1, s1, lh1, _ = fit(font, txt, fit_w, 92.0, fsize, 14, not mono)
    set_font(ctx, font, s1, not mono)
    line_ws = []
    for ln in l1:
        ext = ctx.text_extents(ln)
        line_ws.append(max(ext.width, ext.x_advance, text_width(font, s1, not mono, ln)))
    tw = max(line_ws, default=60.0)
    ph = max(48.0, len(l1) * lh1 + 20.0)
    rad = ph / 2.0
    pw = max(120.0, tw + ph + 26.0) if d.get("auto_w", True) else max(o.w, tw + ph + 18.0)
    pw = min(pw, 1780.0)
    cx_off = 0.0
    if o.x + v.dx - pw / 2.0 < 40.0:
        cx_off = 40.0 - (o.x + v.dx - pw / 2.0)
    elif o.x + v.dx + pw / 2.0 > 1880.0:
        cx_off = 1880.0 - (o.x + v.dx + pw / 2.0)
    if abs(cx_off) > 0.5:
        ctx.translate(cx_off, 0.0)
    # subtle flat 2px bottom shadow (or elevated shadow during 'lift' emphasis)
    if v.emph_mode == "lift" and v.emph_prog > 0.01:
        lp = clamp(v.emph_prog)
        for sp, oy, sa in ((5.0 * lp, 9.0 * lp, 0.08), (2.0 * lp, 5.0 * lp, 0.11)):
            rrect(ctx, -pw / 2.0 - sp * 0.5, -ph / 2.0 + oy, pw + sp, ph + sp * 0.3, rad + sp * 0.25)
            setc(ctx, (0, 0, 0), sa * a); ctx.fill()
    else:
        rrect(ctx, -pw / 2.0, -ph / 2.0 + 2.0, pw, ph, rad)
        setc(ctx, (0, 0, 0), 0.06 * a); ctx.fill()
    # fill & crisp 1.5px flat editorial border
    rrect(ctx, -pw / 2.0, -ph / 2.0, pw, ph, rad)
    filled = bool(d.get("filled", False))
    if filled:
        fill_f = mix(col, th.fg, 0.12 * clamp(v.emph_prog)) if (v.emph_mode == "tint" and v.emph_prog > 0.01) else col
        setc(ctx, fill_f, a); ctx.fill_preserve()
        txt_col = (1.0, 1.0, 1.0)
        b_col = mix(col, th.fg, 0.14)
    else:
        bg_c, bdr_p, ac_p = pastel_palette(th, d.get("style") or "default")
        if v.emph_mode == "tint" and v.emph_prog > 0.01:
            bg_c = mix(bg_c, col or ac_p, 0.14 * clamp(v.emph_prog))
        setc(ctx, bg_c, a); ctx.fill_preserve()
        txt_col = th.fg
        b_col = col if (v.glow > 0.08 or morphed) else bdr_p
    setc(ctx, b_col, 0.96 * a)
    ctx.set_line_width(2.2 if (v.glow > 0.08 or morphed) else 1.5); ctx.stroke()
    if v.emph_mode:
        draw_emphasis_overlay(ctx, th, -pw / 2.0, -ph / 2.0, pw, ph, rad, col, a, v.emph_mode, v.emph_prog, t=v.t)
    set_font(ctx, font, s1, not mono)
    cy0 = -(len(l1) - 1) * lh1 / 2.0
    for i, ln in enumerate(l1):
        ext = ctx.text_extents(ln)
        wln = max(ext.width, ext.x_advance)
        setc(ctx, txt_col, a)
        ctx.move_to(-wln / 2.0 - ext.x_bearing * 0.5, cy0 + i * lh1 - ext.y_bearing / 2.0)
        ctx.show_text(ln)
    ctx.restore()


def draw_stripe_card(ctx, th, o, v):
    """ByteByteGo-style flat editorial block: pastel semantic fill, 13px corners, 1.5px border, subtle 2px shadow."""
    d = o.data
    _begin(ctx, o, v, 0.0)
    a = v.alpha
    w, h = o.w, o.h
    x, y = -w / 2.0, -h / 2.0
    rad = 13.0
    st_name = d.get("style") or "default"
    base_col = _hud_or_col(th, st_name, "accent")
    col, lbl, sub, _, morphed = _resolve_morph(th, d, v.t, base_col)
    fill_c, bdr_c, _ = pastel_palette(th, "good" if (morphed and col == th.good) else st_name)
    if morphed and base_col != col:
        fill_c = mix(fill_c, col, 0.09)
        bdr_c = col
    if v.emph_mode == "tint" and v.emph_prog > 0.01:
        tint_target = th.accent if st_name in ("slate", "default") else col
        fill_c = mix(fill_c, tint_target, 0.16 * clamp(v.emph_prog))
    # 1. Subtle flat bottom shadow (or soft elevated shadow during 'lift' emphasis)
    if v.emph_mode == "lift" and v.emph_prog > 0.01:
        lp = clamp(v.emph_prog)
        for sp, oy, sa in ((5.0 * lp, 10.0 * lp, 0.08), (2.0 * lp, 6.0 * lp, 0.11)):
            rrect(ctx, x - sp * 0.5, y + oy, w + sp, h + sp * 0.35, rad + sp * 0.25)
            setc(ctx, (0, 0, 0), sa * a); ctx.fill()
    else:
        rrect(ctx, x, y + 2.0, w, h, rad); setc(ctx, (0, 0, 0), 0.06 * a); ctx.fill()
    # 2. Semantic pastel surface + crisp 1.5px stroke (2.4px accent border when active/spotlighted)
    rrect(ctx, x, y, w, h, rad); setc(ctx, fill_c, a); ctx.fill_preserve()
    active = v.glow > 0.08 or morphed
    b_col = col if active else bdr_c
    setc(ctx, b_col, (0.98 if active else 0.90) * a)
    ctx.set_line_width(2.4 if active else 1.5); ctx.stroke()
    if v.emph_mode:
        draw_emphasis_overlay(ctx, th, x, y, w, h, rad, col, a, v.emph_mode, v.emph_prog, t=v.t)
    # 4. Optional monospace chip badge in top-right
    chip = d.get("chip")
    if chip:
        ct = str(chip)
        c1, cs1, clh1, _ = fit(th.mono, ct, w * 0.42, 28, 13, 10, True)
        cw = max(text_width(th.mono, cs1, True, l) for l in c1) + 16.0
        ch = 24.0
        cx_c = x + w - cw - 14.0
        cy_c = y + 14.0
        rrect(ctx, cx_c, cy_c, cw, ch, ch / 2.0)
        setc(ctx, mix(th.panel, col, 0.12), a); ctx.fill_preserve()
        setc(ctx, mix(th.panel, col, 0.30), a); ctx.set_line_width(1.0); ctx.stroke()
        set_font(ctx, th.mono, cs1, True)
        setc(ctx, col, a)
        ctx.move_to(cx_c + 8.0, cy_c + 16.5); ctx.show_text(c1[0])
    # 5. Embedded prop or tinted rounded-square icon badge in upper area
    vis_drawn = False
    if d.get("prop"):
        from .props import PROPS
        from .prop_engine import load_json_prop, draw_json_prop
        pname = d["prop"]
        p_sz = min(w * 0.56, h * 0.44)
        cy_p = y + 16.0 + p_sz * 0.54
        js = load_json_prop(pname)
        if js is not None or pname in PROPS:
            bz_w = p_sz * 1.18
            rrect(ctx, -bz_w / 2.0, cy_p - p_sz * 0.54, bz_w, p_sz * 1.08, 12.0)
            setc(ctx, mix(th.panel, col, 0.06), a); ctx.fill()
            ctx.save(); ctx.translate(0, cy_p)
            ctx.scale(p_sz * 0.48, p_sz * 0.48)
            if js is not None:
                draw_json_prop(ctx, th, js, v.t, a, 1.0, 0.0)
            else:
                PROPS[pname](ctx, th, v.t, a)
            ctx.restore()
            vis_drawn = True
    if not vis_drawn and d.get("icon") and d["icon"] in ICONS:
        bsz = min(w * 0.28, h * 0.34, 62.0)
        cy_i = y + h * 0.32
        rrect(ctx, -bsz / 2.0, cy_i - bsz / 2.0, bsz, bsz, 12.0)
        setc(ctx, mix(th.panel, col, 0.12), a); ctx.fill_preserve()
        setc(ctx, mix(th.panel, col, 0.28), a); ctx.set_line_width(1.1); ctx.stroke()
        ic_r = bsz * 0.30
        ctx.save(); ctx.translate(0, cy_i); ctx.scale(ic_r, ic_r)
        setc(ctx, col, a); ICONS[d["icon"]](ctx); ctx.restore()
        vis_drawn = True
    # 6. Refined typography hierarchy (bold #0F172A title + muted #475569 subtitle, clamped safely)
    ty = (y + h * 0.67) if vis_drawn else (y + h * (0.39 if sub else 0.50))
    if lbl:
        l1, s1, lh1, _ = fit(th.font, lbl, w - 36.0, h * 0.24, 28, 15, True)
        put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, 0, ty)
    if sub:
        l2, s2, lh2, _ = fit(th.font, sub, w - 36.0, h * 0.18, 18, 12, False)
        sub_y = min(ty + 30.0, y + h - 18.0 - (len(l2) - 1) * lh2 * 0.5)
        put_lines(ctx, th, l2, s2, lh2, False, th.muted, a, 0, sub_y)
    ctx.restore()


def draw_chapter_hdr(ctx, th, o, v):
    """Minimal left-aligned editorial header: Inter Bold title, regular subtitle, thin divider (zero number badge)."""
    d = o.data
    a = v.alpha
    p = clamp(v.progress)
    x0, y0 = o.x + v.dx, o.y + v.dy
    title = str(d.get("title", "")).strip()
    sub = str(d.get("subtitle", "")).strip()
    ctx.save()
    tx = x0
    if title:
        l1, s1, lh1, _ = fit(th.font, title, 1620, 68, 46, 26, True)
        put_lines(ctx, th, l1, s1, lh1, True, th.fg, a, tx, y0 - 10.0, align="left")
    if sub:
        sub_l, sub_s, sub_lh, _ = fit(th.font, sub, 1620, 36, 22, 14, False)
        sub_col = (0.392, 0.455, 0.545) if (sum(th.bg) / 3.0) > 0.55 else th.muted  # #64748B
        put_lines(ctx, th, sub_l[:1], sub_s, sub_lh, False, sub_col, 0.96 * a, tx, y0 + 28.0, align="left")
    # Subtle thin bottom divider line
    div_w = 1712.0 * clamp(p)
    if div_w > 4.0:
        dy = y0 + 54.0
        ctx.new_path()
        ctx.move_to(tx, dy)
        ctx.line_to(tx + div_w, dy)
        setc(ctx, th.border, 0.72 * a)
        ctx.set_line_width(1.5)
        ctx.stroke()
    ctx.restore()


DRAW.update({
    "group": draw_group,
    "stack": draw_stack,
    "grid": draw_grid,
    "plot": draw_plot,
    "gauge": draw_gauge,
    "callout": draw_callout,
    "code": draw_code,
    "rotor": draw_rotor,
    "vector": draw_vector,
    "image": draw_image,
    "pill": draw_pill,
    "card": draw_stripe_card,
    "chapter_hdr": draw_chapter_hdr,
    "beam": draw_beam,
})

from . import draw as _draw
_draw.ICON_NAMES = tuple(sorted(ICONS))


def draw_topic_pill(ctx, th, text, side="left"):
    """Sleek 2-3 word lower-left (or auto-dodged lower-right) YouTube documentary topic pill."""
    if not text:
        return
    words = str(text).strip().split()
    short = " ".join(words[:4]).upper()
    l1, s1, lh1, _ = fit(th.font, short, 480, 36, 22, 14, True)
    tw = max(text_width(th.font, s1, True, l) for l in l1)
    pw, ph = tw + 68, 50
    x = (1920 - pw - 64) if side == "right" else ((1920 - pw) / 2.0 if side == "center" else 64)
    y = 988
    # subtle shadow
    rrect(ctx, x, y + 4, pw, ph, 25); setc(ctx, (0, 0, 0), 0.12); ctx.fill()
    rrect(ctx, x, y, pw, ph, 25)
    setc(ctx, th.panel, 0.94); ctx.fill_preserve()
    setc(ctx, th.border, 0.9); ctx.set_line_width(2.0); ctx.stroke()
    # glowing accent indicator dot
    ctx.new_path(); ctx.arc(x + 26, y + ph / 2.0, 7, 0, 2 * math.pi)
    setc(ctx, th.accent, 1.0); ctx.fill()
    put_lines(ctx, th, l1, s1, lh1, True, th.fg, 0.98, x + 46 + tw / 2.0, y + ph / 2.0)
