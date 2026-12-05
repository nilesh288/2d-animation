"""Drawers for the free-canvas `scene` template: earth, orbit, ring (circle), pin, dot, wave, body (sun/moon),
plus expanding signal rings. Imported by render.py, which registers them into draw.DRAW."""
import math
import cairo
from .anim import clamp
from .draw import (DRAW, setc, mix, rrect, fit, put_lines, color_of, glow_stroke, _begin, _glow_rr)

U = 120.0

# (lon, lat, radius in degrees): stylised continent blobs, enough to read as "Earth"
CONTINENTS = [
    (-100, 45, 22), (-98, 30, 13), (-120, 56, 11), (-42, 72, 9),
    (-60, -12, 17), (-68, -35, 9),
    (15, 50, 12), (-3, 40, 7), (20, 8, 22), (24, -18, 14),
    (85, 48, 27), (105, 28, 17), (78, 22, 9), (125, 55, 15), (134, -25, 13), (0, -84, 16),
]
LAND = (0.30, 0.62, 0.42)
HUD_LAND = (0.20, 0.85, 0.80)


def _label(ctx, th, text, x, y, a, size=30, color=None):
    if not text:
        return
    from .draw import text_width
    lines, s, lh, _ = fit(th.font, text, 420, 90, size, 16, True)
    tw = max((text_width(th.font, s, True, ln) for ln in lines), default=0.0)
    th_h = len(lines) * lh
    if tw > 4.0:
        rrect(ctx, x - tw / 2.0 - 10.0, y - 3.0, tw + 20.0, th_h + 6.0, 8.0)
        setc(ctx, th.bg, 0.78 * a)
        ctx.fill()
    put_lines(ctx, th, lines, s, lh, True, color or th.fg, a, x, y + th_h / 2.0)


def draw_earth(ctx, th, o, v):
    d = o.data
    R = o.w / 2
    _begin(ctx, o, v, 0.03)
    a = v.alpha
    hud = th.look == "hud"
    lon0 = d.get("lon", -30) + d.get("spin", 0.0) * v.t
    for wd, al in ((28, 0.05), (16, 0.09), (7, 0.16)):
        ctx.new_path(); ctx.arc(0, 0, R + wd / 2, 0, 2 * math.pi)
        setc(ctx, th.accent2 if not hud else th.accent, al * a); ctx.set_line_width(wd); ctx.stroke()
    if v.glow > 0.01:
        ctx.new_path(); ctx.arc(0, 0, R + 18, 0, 2 * math.pi)
        setc(ctx, th.accent, 0.35 * v.glow * a); ctx.set_line_width(5); ctx.stroke()
    ocean_hi, ocean_lo = ((0.05, 0.22, 0.34), (0.01, 0.07, 0.15)) if hud else ((0.22, 0.52, 0.86), (0.05, 0.16, 0.38))
    g = cairo.RadialGradient(-0.35 * R, -0.35 * R, 0.1 * R, 0, 0, R)
    g.add_color_stop_rgba(0, *ocean_hi, a)
    g.add_color_stop_rgba(1, *ocean_lo, a)
    ctx.new_path(); ctx.arc(0, 0, R, 0, 2 * math.pi)
    ctx.set_source(g); ctx.fill_preserve()
    ctx.save(); ctx.clip()
    land = HUD_LAND if hud else LAND
    for lon, lat, rad in CONTINENTS:
        dl, la = math.radians(lon - lon0), math.radians(lat)
        cosc = math.cos(la) * math.cos(dl)
        if cosc < -0.25:
            continue
        x, y = R * math.cos(la) * math.sin(dl), -R * math.sin(la)
        rr = R * math.sin(math.radians(rad))
        ang = math.atan2(y, x)
        ctx.save(); ctx.translate(x, y); ctx.rotate(ang); ctx.scale(max(cosc, 0.12), 1.0)
        ctx.new_path(); ctx.arc(0, 0, rr, 0, 2 * math.pi); ctx.restore()
        setc(ctx, land, a * (0.30 if hud else 0.95)); ctx.fill()
    sh = cairo.RadialGradient(-0.45 * R, -0.45 * R, 0.2 * R, 0, 0, 1.05 * R)
    sh.add_color_stop_rgba(0, 1, 1, 1, 0.10 * a)
    sh.add_color_stop_rgba(0.6, 0, 0, 0, 0.0)
    sh.add_color_stop_rgba(1, 0, 0, 0, 0.55 * a)
    ctx.new_path(); ctx.arc(0, 0, R, 0, 2 * math.pi); ctx.set_source(sh); ctx.fill()
    if hud:   # latitude/longitude wire lines
        setc(ctx, th.accent, 0.20 * a); ctx.set_line_width(1.4)
        for lat in (-60, -30, 0, 30, 60):
            yy = -R * math.sin(math.radians(lat)); ww = R * math.cos(math.radians(lat))
            ctx.move_to(-ww, yy); ctx.line_to(ww, yy)
        for k in range(-3, 4):
            ctx.save(); ctx.scale(abs(math.sin(math.radians(k * 25 - (lon0 % 25)))) + 0.02, 1)
            ctx.new_path(); ctx.arc(0, 0, R, 0, 2 * math.pi); ctx.restore()
        ctx.stroke()
    ctx.restore()
    ctx.new_path(); ctx.arc(0, 0, R, 0, 2 * math.pi)
    glow_stroke(ctx, th, th.accent if hud else th.accent2, 0.55 * a, 3)
    _label(ctx, th, d.get("label", ""), 0, R + 18, a)
    ctx.restore()


def draw_orbit(ctx, th, o, v):
    d = o.data
    a = v.alpha
    p = v.progress
    col = color_of(th, d.get("style", "muted")) if d.get("style", "muted") != "muted" else (th.accent if th.look == "hud" else th.muted)
    ctx.save()
    ctx.translate(d["cx"] + v.dx, d["cy"] + v.dy)
    ctx.rotate(-math.radians(d.get("tilt", 0.0)))
    ctx.scale(1.0, d["ry"] / d["rx"])
    ctx.new_path()
    ctx.arc(0, 0, d["rx"], -math.pi / 2, -math.pi / 2 + 2 * math.pi * max(p, 0.001))
    ctx.restore()
    ctx.set_dash([14, 12])
    glow_stroke(ctx, th, col, a * (0.9 if v.glow > 0.2 else 0.6), 2.6 if th.look == "hud" else 3)
    ctx.set_dash([])


def draw_ring(ctx, th, o, v):
    d = o.data
    sc, t = v.sc, v.t
    cid = d.get("center")
    if isinstance(cid, str) and cid in sc.by_id:
        cx, cy = sc.pos(sc.by_id[cid], t)
    else:
        cx, cy = o.x + v.dx, o.y + v.dy
    if d.get("r_px") is not None:
        r = d["r_px"]
    elif d.get("through") in sc.by_id:
        px, py = sc.pos(sc.by_id[d["through"]], t)
        r = math.hypot(px - cx, py - cy)
    else:
        r = 100.0
    r *= max(v.progress, 0.0)
    if r < 1:
        return
    a = v.alpha
    col = color_of(th, d.get("style", "accent")) if d.get("style", "accent") != "default" else th.accent
    ctx.save()
    if d.get("fill", True):
        ctx.new_path(); ctx.arc(cx, cy, r, 0, 2 * math.pi); setc(ctx, col, 0.09 * a); ctx.fill()
    ctx.new_path(); ctx.arc(cx, cy, r, 0, 2 * math.pi)
    if d.get("dashed"):
        ctx.set_dash([16, 11])
    if v.glow > 0.01:
        setc(ctx, col, 0.25 * v.glow * a); ctx.set_line_width(16); ctx.stroke_preserve()
    glow_stroke(ctx, th, col, a, 4.5)
    ctx.set_dash([])
    if d.get("label"):
        _label(ctx, th, d["label"], cx, cy - r - 44, a, 26, col)
    ctx.restore()


def draw_pin(ctx, th, o, v):
    d = o.data
    H = o.h
    rr = H * 0.32
    dd = H - rr
    al = math.asin(rr / dd)
    _begin(ctx, o, v, 0.06)
    a = v.alpha
    col = color_of(th, d.get("style", "accent")) if d.get("style", "accent") != "default" else th.accent
    ctx.new_path(); ctx.save(); ctx.translate(0, 0); ctx.scale(1.0, 0.35)
    ctx.arc(0, 0, rr * 0.9, 0, 2 * math.pi); ctx.restore(); setc(ctx, (0, 0, 0), 0.35 * a); ctx.fill()   # ground shadow
    if v.glow > 0.01:
        ctx.new_path(); ctx.arc(0, -dd, rr + 26, 0, 2 * math.pi); setc(ctx, col, 0.18 * v.glow * a); ctx.fill()
    ctx.new_path()
    ctx.move_to(0, 0)
    ctx.line_to(dd * math.cos(al) * math.sin(al), -dd * math.cos(al) ** 2)
    ctx.arc_negative(0, -dd, rr, al, math.pi - al - 2 * math.pi)
    ctx.close_path()
    setc(ctx, col, a); ctx.fill_preserve()
    setc(ctx, mix(col, (1, 1, 1), 0.5), a); ctx.set_line_width(2.5); ctx.stroke()
    ctx.new_path(); ctx.arc(0, -dd, rr * 0.4, 0, 2 * math.pi); setc(ctx, th.bg, a); ctx.fill()
    _label(ctx, th, d.get("label", ""), 0, 22, a)
    ctx.restore()


def draw_dot(ctx, th, o, v):
    d = o.data
    r = o.w / 2
    _begin(ctx, o, v, 0.1)
    a = v.alpha
    col = color_of(th, d.get("style", "accent")) if d.get("style", "accent") != "default" else th.accent
    for wd, al in ((r * 3.2, 0.10), (r * 2.2, 0.18)):
        ctx.new_path(); ctx.arc(0, 0, wd, 0, 2 * math.pi); setc(ctx, col, al * (1 + v.glow) * a); ctx.fill()
    ctx.new_path(); ctx.arc(0, 0, r, 0, 2 * math.pi); setc(ctx, col, a); ctx.fill_preserve()
    setc(ctx, (1, 1, 1), 0.9 * a); ctx.set_line_width(2.5); ctx.stroke()
    _label(ctx, th, d.get("label", ""), 0, r + 14, a, 26)
    ctx.restore()


def draw_wave(ctx, th, o, v):
    d = o.data
    L, A = d["length"], d["amp"]
    cyc = d.get("cycles", 3.0)
    ph = d.get("speed", 0.0) * v.t * 2 * math.pi
    _begin(ctx, o, v, 0)
    a = v.alpha
    col = color_of(th, d.get("style", "accent2")) if d.get("style", "accent2") != "default" else th.accent2
    n = max(2, int(L * clamp(v.progress) / 4))
    ctx.new_path()
    for i in range(n + 1):
        x = L * clamp(v.progress) * i / n
        ang = 2 * math.pi * cyc * x / L - ph
        wk = d.get("wkind", "sine")
        if wk == "am":
            env = 0.55 + 0.45 * math.sin(2 * math.pi * 1.5 * x / L - ph * 0.28)
            y = -A * env * math.sin(ang)
        elif wk == "fm":
            mod = 2.6 * math.sin(2 * math.pi * 1.5 * x / L - ph * 0.28)
            y = -A * math.sin(ang + mod)
        elif wk == "sine":
            y = -A * math.sin(ang)
        else:
            y = -A * (1.0 if math.sin(ang) >= 0 else -1.0)
        ctx.line_to(x, y) if i else ctx.move_to(x, y)
    glow_stroke(ctx, th, col, a, 5)
    _label(ctx, th, d.get("label", ""), L / 2, abs(A) + 26, a, 28)
    ctx.restore()


def draw_body(ctx, th, o, v):
    d = o.data
    R = o.w / 2
    _begin(ctx, o, v, 0.03)
    a = v.alpha
    if d.get("body") == "sun":
        for wd, al in ((R * 1.9, 0.07), (R * 1.5, 0.12), (R * 1.2, 0.2)):
            ctx.new_path(); ctx.arc(0, 0, wd, 0, 2 * math.pi); setc(ctx, (1.0, 0.75, 0.2), al * a); ctx.fill()
        g = cairo.RadialGradient(-0.3 * R, -0.3 * R, 0.1 * R, 0, 0, R)
        g.add_color_stop_rgba(0, 1.0, 0.95, 0.6, a); g.add_color_stop_rgba(1, 1.0, 0.62, 0.15, a)
    else:
        g = cairo.RadialGradient(-0.3 * R, -0.3 * R, 0.1 * R, 0, 0, R)
        g.add_color_stop_rgba(0, 0.92, 0.92, 0.94, a); g.add_color_stop_rgba(1, 0.50, 0.52, 0.58, a)
    ctx.new_path(); ctx.arc(0, 0, R, 0, 2 * math.pi); ctx.set_source(g); ctx.fill()
    if d.get("body") != "sun":
        setc(ctx, (0.4, 0.42, 0.48), 0.35 * a)
        for cx_, cy_, rr in ((-0.3, -0.2, 0.18), (0.25, 0.1, 0.24), (-0.1, 0.45, 0.12)):
            ctx.new_path(); ctx.arc(cx_ * R, cy_ * R, rr * R, 0, 2 * math.pi); ctx.fill()
    if v.glow > 0.01:
        ctx.new_path(); ctx.arc(0, 0, R + 14, 0, 2 * math.pi); setc(ctx, th.accent, 0.35 * v.glow * a); ctx.set_line_width(5); ctx.stroke()
    _label(ctx, th, d.get("label", ""), 0, R + 18, a)
    ctx.restore()


def draw_emitters(ctx, th, sc, t, emitters):
    """Expanding signal rings. Radius grows with time; rings vanish at the target distance."""
    for e in emitters:
        src = sc.by_id.get(e["src"])
        if src is None:
            continue
        sx, sy = sc.pos(src, t)
        if e.get("to") in sc.by_id:
            tx, ty = sc.pos(sc.by_id[e["to"]], t)
            R = math.hypot(tx - sx, ty - sy)
        else:
            R = e.get("reach_px", 3.2 * U)
        R = min(R, max(24.0, sx - 16.0), max(24.0, 1904.0 - sx), max(24.0, sy - 16.0), max(24.0, 1064.0 - sy))
        col = color_of(th, e.get("style", "accent")) if e.get("style", "accent") != "default" else th.accent
        k = 0
        while True:
            ts = e["t0"] + k * e["gap"]
            if ts > e["t1"] or ts > t:
                break
            r = (t - ts) * e["speed"]
            if 4 < r < R:
                fade = (1 - r / R) ** 0.7
                a = min(1.0, (t - ts) / 0.25) * fade * 0.85
                ctx.new_path(); ctx.arc(sx, sy, r, 0, 2 * math.pi)
                glow_stroke(ctx, th, col, a, 4)
            k += 1


DRAW.update({"earth": draw_earth, "orbit": draw_orbit, "ring": draw_ring, "pin": draw_pin, "dot": draw_dot,
             "wave": draw_wave, "body": draw_body})
