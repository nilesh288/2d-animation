"""Declarative 2D Vector Prop Engine.

Allows explainer2d (and Antigravity) to generate brand-new, animated 2D physical
objects for ANY tech topic on the fly as compact JSON files stored in:
  - projects/<name>/props/<prop_name>.json   (project-local props)
  - slidevid/custom_props/<prop_name>.json   (reusable cross-project props)

Coordinates live in normalized [-1.0, 1.0] space (origin at center).
Colors accept any "#RRGGBB" hex OR theme tokens:
  "$accent", "$accent2", "$good", "$warn", "$fg", "$bg", "$panel", "$muted", "$border"

Supported shape types:
  - rrect   : x, y, w, h, r
  - rect    : x, y, w, h
  - circle  : cx, cy, r
  - ellipse : cx, cy, rx, ry
  - polygon : pts: [[x, y], ...]
  - line    : pts: [[x, y], ...]  (or x1, y1, x2, y2)
  - arc     : cx, cy, r, a0 (deg), a1 (deg)
  - text    : x, y, text, size (default 0.14), bold (bool)

Supported live micro-animations (`anim` dict on any shape):
  - {"type": "spin",  "speed": 90, "cx": 0, "cy": 0}   # deg/s rotation around (cx, cy)
  - {"type": "blink", "speed": 5,  "min": 0.25}        # alpha pulse (LEDs, beacons)
  - {"type": "bob",   "amp": 0.04, "speed": 3.0}       # gentle vertical hover
  - {"type": "sweep", "dx": 0.15,  "speed": 1.5}       # horizontal oscillate (needles, pistons)
  - {"type": "pulse_scale", "amp": 0.06, "speed": 4.0} # breathing/vibrating cone
  - {"type": "wave_arcs", "cx": 0, "cy": 0, "r0": 0.12, "r1": 0.45, "a0": -35, "a1": 35, "count": 3, "speed": 1.6}
"""
import json
import math
import os
import cairo
from .anim import clamp
from .draw import setc, rrect
from .theme import hexrgb

HERE = os.path.dirname(os.path.abspath(__file__))
SHARED_PROPS_DIR = os.path.join(HERE, "custom_props")
VALID_SHAPES = ("rrect", "rect", "circle", "ellipse", "polygon", "line", "arc", "bezier", "text", "wave_arcs", "iso_box", "iso_cyl", "iso_gear")

# Active search dirs (populated per-project by templates/validate/render)
_PROJECT_PROPS_DIR = None
_CACHE = {}


def set_project_dir(project_dir):
    """Registers projects/<name>/props and assets_manifest.json for dynamic discovery."""
    global _PROJECT_PROPS_DIR
    _PROJECT_PROPS_DIR = os.path.join(os.path.abspath(project_dir), "props") if project_dir else None
    _CACHE.clear()
    try:
        from .assets_plan import set_assets_project_dir
        set_assets_project_dir(os.path.abspath(project_dir) if project_dir else None)
    except Exception:
        pass


def _resolve_color(th, c):
    if c is None:
        return None
    if isinstance(c, (list, tuple)) and len(c) == 3:
        return tuple(float(x) for x in c)
    s = str(c).strip()
    if s.startswith("$"):
        return getattr(th, s[1:], th.accent)
    if s.startswith("#") and len(s) in (7, 4):
        if len(s) == 4:
            s = "#" + "".join(ch * 2 for ch in s[1:])
        return hexrgb(s)
    return getattr(th, s, th.accent)


def list_json_props(project_dir=None):
    """Returns dict {prop_name: json_path} from shared + project props folders."""
    found = {}
    dirs = [SHARED_PROPS_DIR]
    pdir = os.path.join(os.path.abspath(project_dir), "props") if project_dir else _PROJECT_PROPS_DIR
    if pdir:
        dirs.append(pdir)
    for d in dirs:
        if d and os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.endswith(".json"):
                    found[os.path.splitext(fn)[0]] = os.path.join(d, fn)
    return found


def load_json_prop(name, project_dir=None):
    """Loads and caches a declarative JSON prop spec by name, or returns None."""
    key = (name, project_dir or _PROJECT_PROPS_DIR)
    if key in _CACHE:
        return _CACHE[key]
    paths = list_json_props(project_dir)
    p = paths.get(name)
    if not p:
        return None
    with open(p) as f:
        spec = json.load(f)
    _CACHE[key] = spec
    return spec



def has_prop_anim(spec):
    if not isinstance(spec, dict):
        return False
    for sh in spec.get("shapes", []):
        if sh.get("anim") or sh.get("type") in ("wave_arcs", "iso_gear"):
            return True
    return False

def validate_prop_spec(spec, name="prop"):
    errors = []
    if not isinstance(spec, dict) or not isinstance(spec.get("shapes"), list) or not spec["shapes"]:
        return [f"prop '{name}': must be a JSON object with a non-empty 'shapes' list"]
    for i, sh in enumerate(spec["shapes"]):
        if not isinstance(sh, dict):
            errors.append(f"prop '{name}' shapes[{i}]: must be an object")
            continue
        t = sh.get("type")
        if t not in VALID_SHAPES:
            errors.append(f"prop '{name}' shapes[{i}]: unknown type '{t}' (valid: {', '.join(VALID_SHAPES)})")
    return errors



def _iso_pt(x, y, z, ox=0.0, oy=0.12):
    return ox + (x - y) * 0.8660254, oy + (x + y) * 0.5 - z


def _shade_col(col, factor):
    if factor >= 1.0:
        return tuple(min(1.0, c + (1.0 - c) * (factor - 1.0)) for c in col)
    return tuple(max(0.0, c * factor) for c in col)


def _draw_iso_box(ctx, th, sh, a, xray_amt, prog):
    ox, oy = float(sh.get("ox", 0.0)), float(sh.get("oy", 0.14))
    x0, y0, z0 = float(sh.get("x", -0.35)), float(sh.get("y", -0.35)), float(sh.get("z", 0.0))
    dx, dy, dz = float(sh.get("dx", 0.7)), float(sh.get("dy", 0.7)), float(sh.get("dz", 0.5))
    P = lambda x, y, z: _iso_pt(x, y, z, ox, oy)
    base = _resolve_color(th, sh.get("fill") or "#334155")
    edge = _resolve_color(th, sh.get("stroke") or "#0F172A")
    lw = float(sh.get("lw", 0.028))
    is_shell = (sh.get("layer") == "shell")
    fill_a = a * clamp((prog - 0.35) / 0.45) * (1.0 - 0.88 * xray_amt if is_shell else 1.0)
    stroke_a = a * clamp(prog / 0.55) * (1.0 - 0.45 * xray_amt if is_shell else 1.0)
    # 3 visible faces: top (lightest), right (+x, mid), left (+y, darkest)
    faces = [
        ([P(x0, y0, z0 + dz), P(x0 + dx, y0, z0 + dz), P(x0 + dx, y0 + dy, z0 + dz), P(x0, y0 + dy, z0 + dz)], _shade_col(base, 1.28)),
        ([P(x0 + dx, y0, z0), P(x0 + dx, y0 + dy, z0), P(x0 + dx, y0 + dy, z0 + dz), P(x0 + dx, y0, z0 + dz)], _shade_col(base, 0.96)),
        ([P(x0, y0 + dy, z0), P(x0 + dx, y0 + dy, z0), P(x0 + dx, y0 + dy, z0 + dz), P(x0, y0 + dy, z0 + dz)], _shade_col(base, 0.72)),
    ]
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if is_shell and xray_amt > 0.25:
        ctx.set_dash([0.06, 0.04])
    for pts, fcol in faces:
        ctx.new_path(); ctx.move_to(*pts[0])
        for q in pts[1:]:
            ctx.line_to(*q)
        ctx.close_path()
        if fill_a > 0.01:
            setc(ctx, fcol, fill_a); ctx.fill_preserve()
        if stroke_a > 0.01:
            setc(ctx, edge, stroke_a); ctx.set_line_width(lw); ctx.stroke()
    ctx.set_dash([])


def _draw_iso_cyl(ctx, th, sh, a, xray_amt, prog):
    ox, oy = float(sh.get("ox", 0.0)), float(sh.get("oy", 0.14))
    cx, cy, z0 = float(sh.get("x", 0.0)), float(sh.get("y", 0.0)), float(sh.get("z", 0.0))
    r, h = float(sh.get("r", 0.34)), float(sh.get("h", 0.45))
    P = lambda x, y, z: _iso_pt(x, y, z, ox, oy)
    base = _resolve_color(th, sh.get("fill") or "$accent")
    edge = _resolve_color(th, sh.get("stroke") or "#0F172A")
    lw = float(sh.get("lw", 0.026))
    is_shell = (sh.get("layer") == "shell")
    fill_a = a * clamp((prog - 0.35) / 0.45) * (1.0 - 0.88 * xray_amt if is_shell else 1.0)
    stroke_a = a * clamp(prog / 0.55)
    # Build top and bottom projected ellipses
    n = 32
    top_pts = [P(cx + r * math.cos(k * 2 * math.pi / n), cy + r * math.sin(k * 2 * math.pi / n), z0 + h) for k in range(n)]
    bot_pts = [P(cx + r * math.cos(k * 2 * math.pi / n), cy + r * math.sin(k * 2 * math.pi / n), z0) for k in range(n)]
    # Side silhouette: front half of cylinder (x + y >= cx + cy)
    i_min = min(range(n), key=lambda k: top_pts[k][0])
    i_max = max(range(n), key=lambda k: top_pts[k][0])
    # Collect front arc from i_min to i_max along bottom (larger y)
    side = [top_pts[i_min], bot_pts[i_min]]
    k = i_min
    for _ in range(n):
        k = (k + 1) % n
        if bot_pts[k][1] >= (bot_pts[i_min][1] + bot_pts[i_max][1]) * 0.45 or k == i_max:
            side.append(bot_pts[k])
        if k == i_max:
            break
    side.append(top_pts[i_max])
    ctx.new_path(); ctx.move_to(*side[0])
    for q in side[1:]:
        ctx.line_to(*q)
    ctx.close_path()
    if fill_a > 0.01:
        setc(ctx, _shade_col(base, 0.82), fill_a); ctx.fill_preserve()
    if stroke_a > 0.01:
        setc(ctx, edge, stroke_a); ctx.set_line_width(lw); ctx.stroke()
    # Top cap
    ctx.new_path(); ctx.move_to(*top_pts[0])
    for q in top_pts[1:]:
        ctx.line_to(*q)
    ctx.close_path()
    if fill_a > 0.01:
        setc(ctx, _shade_col(base, 1.25), fill_a); ctx.fill_preserve()
    if stroke_a > 0.01:
        setc(ctx, edge, stroke_a); ctx.set_line_width(lw); ctx.stroke()


def _draw_iso_gear(ctx, th, sh, t, a, prog):
    ox, oy = float(sh.get("ox", 0.0)), float(sh.get("oy", 0.14))
    gx, gy, gz = float(sh.get("x", 0.0)), float(sh.get("y", 0.0)), float(sh.get("z", 0.25))
    R = float(sh.get("r", 0.24))
    teeth = int(sh.get("teeth", 10))
    spd = float(sh.get("speed", 65.0))
    face = sh.get("face", "xz")
    rot = math.radians(spd * t)
    P = lambda x, y, z: _iso_pt(x, y, z, ox, oy)
    def g_pt(rad, th_a):
        c_, s_ = rad * math.cos(th_a), rad * math.sin(th_a)
        if face == "xy":
            return P(gx + c_, gy + s_, gz)
        elif face == "yz":
            return P(gx, gy + c_, gz + s_)
        return P(gx + c_, gy, gz + s_)
    pts = []
    step = 2 * math.pi / teeth
    for k in range(teeth):
        a0 = rot + k * step
        for da, rr in ((-0.32 * step, R * 0.78), (-0.16 * step, R * 1.05), (0.16 * step, R * 1.05), (0.32 * step, R * 0.78)):
            pts.append(g_pt(rr, a0 + da))
    col = _resolve_color(th, sh.get("fill") or "$accent")
    edge = _resolve_color(th, sh.get("stroke") or "#0F172A")
    fa = a * clamp(prog)
    ctx.new_path(); ctx.move_to(*pts[0])
    for q in pts[1:]:
        ctx.line_to(*q)
    ctx.close_path()
    setc(ctx, col, fa); ctx.fill_preserve()
    setc(ctx, edge, fa); ctx.set_line_width(float(sh.get("lw", 0.024))); ctx.stroke()
    # center hub
    hub = [g_pt(R * 0.30, k * 2 * math.pi / 16) for k in range(16)]
    ctx.new_path(); ctx.move_to(*hub[0])
    for q in hub[1:]:
        ctx.line_to(*q)
    ctx.close_path()
    setc(ctx, th.bg, fa); ctx.fill_preserve()
    setc(ctx, edge, fa); ctx.set_line_width(0.02); ctx.stroke()

def draw_json_prop(ctx, th, spec, t, alpha, prog=1.0, xray=0.0):
    """Draws a declarative JSON prop in normalized [-1, 1] space."""
    shapes = spec.get("shapes", [])
    n_sh = max(1, len(shapes))
    for idx_s, sh in enumerate(shapes):
        kind = sh.get("type")
        sp_prog = clamp(prog * n_sh - idx_s + 0.65) if prog < 0.999 else 1.0
        if sp_prog <= 0.01:
            continue
        if kind == "iso_box":
            _draw_iso_box(ctx, th, sh, alpha * float(sh.get("alpha", 1.0)), xray, sp_prog)
            continue
        if kind == "iso_cyl":
            _draw_iso_cyl(ctx, th, sh, alpha * float(sh.get("alpha", 1.0)), xray, sp_prog)
            continue
        if kind == "iso_gear":
            _draw_iso_gear(ctx, th, sh, t, alpha * float(sh.get("alpha", 1.0)), sp_prog)
            continue
        anim = sh.get("anim") or {}
        atype = anim.get("type")
        a = alpha * float(sh.get("alpha", 1.0))

        # Special animated radiating arcs primitive
        if kind == "wave_arcs" or atype == "wave_arcs":
            cfg = sh if kind == "wave_arcs" else anim
            cx, cy = float(cfg.get("cx", 0)), float(cfg.get("cy", 0))
            r0, r1 = float(cfg.get("r0", 0.10)), float(cfg.get("r1", 0.45))
            a0 = math.radians(float(cfg.get("a0", -35)))
            a1 = math.radians(float(cfg.get("a1", 35)))
            cnt = max(1, int(cfg.get("count", 3)))
            spd = float(cfg.get("speed", 1.5))
            col = _resolve_color(th, sh.get("stroke") or sh.get("color") or "$accent")
            lw = float(sh.get("lw", 0.03))
            ctx.set_line_width(lw); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            for k in range(cnt):
                ph = (t * spd + k / float(cnt)) % 1.0
                r = r0 + (r1 - r0) * ph
                ctx.new_path(); ctx.arc(cx, cy, r, a0, a1)
                setc(ctx, col, a * (1.0 - ph) * 0.9); ctx.stroke()
            continue

        ctx.save()
        if atype == "blink":
            mn = float(anim.get("min", 0.25))
            spd = float(anim.get("speed", 5.0))
            a *= mn + (1.0 - mn) * (0.5 + 0.5 * math.sin(t * spd))
        elif atype == "bob":
            amp = float(anim.get("amp", 0.04))
            spd = float(anim.get("speed", 3.0))
            ctx.translate(0, math.sin(t * spd) * amp)
        elif atype == "sweep":
            dx = float(anim.get("dx", 0.14))
            dy = float(anim.get("dy", 0.0))
            spd = float(anim.get("speed", 1.6))
            s = math.sin(t * spd)
            ctx.translate(dx * s, dy * s)
        elif atype == "spin":
            cx, cy = float(anim.get("cx", sh.get("cx", 0))), float(anim.get("cy", sh.get("cy", 0)))
            spd = float(anim.get("speed", 90.0))
            ctx.translate(cx, cy); ctx.rotate(math.radians(t * spd)); ctx.translate(-cx, -cy)
        elif atype == "pulse_scale":
            cx, cy = float(anim.get("cx", sh.get("cx", 0))), float(anim.get("cy", sh.get("cy", 0)))
            amp = float(anim.get("amp", 0.06))
            spd = float(anim.get("speed", 6.0))
            sc = 1.0 + amp * math.sin(t * spd)
            ctx.translate(cx, cy); ctx.scale(sc, sc); ctx.translate(-cx, -cy)

        if sh.get("rot"):
            cx = float(sh.get("cx", sh.get("x", 0)))
            cy = float(sh.get("cy", sh.get("y", 0)))
            ctx.translate(cx, cy); ctx.rotate(math.radians(float(sh["rot"]))); ctx.translate(-cx, -cy)

        fill = _resolve_color(th, sh.get("fill"))
        stroke = _resolve_color(th, sh.get("stroke"))
        lw = float(sh.get("lw", 0.03))
        if sh.get("dashed"):
            ctx.set_dash([0.08, 0.05])

        if kind == "text":
            txt = str(sh.get("text", ""))
            sz = float(sh.get("size", 0.13))
            ctx.select_font_face(th.font, cairo.FONT_SLANT_NORMAL,
                                 cairo.FONT_WEIGHT_BOLD if sh.get("bold", True) else cairo.FONT_WEIGHT_NORMAL)
            ctx.set_font_size(sz)
            ext = ctx.text_extents(txt)
            col = _resolve_color(th, sh.get("color") or sh.get("fill") or "$fg")
            setc(ctx, col, a)
            x, y = float(sh.get("x", 0)), float(sh.get("y", 0))
            ctx.move_to(x - ext.width / 2.0 - ext.x_bearing, y - ext.height / 2.0 - ext.y_bearing)
            ctx.show_text(txt)
            ctx.restore()
            continue

        ctx.new_path()
        if kind == "rrect":
            rrect(ctx, float(sh["x"]), float(sh["y"]), float(sh["w"]), float(sh["h"]), float(sh.get("r", 0.06)))
        elif kind == "rect":
            ctx.rectangle(float(sh["x"]), float(sh["y"]), float(sh["w"]), float(sh["h"]))
        elif kind == "circle":
            ctx.arc(float(sh.get("cx", 0)), float(sh.get("cy", 0)), float(sh["r"]), 0, 2 * math.pi)
        elif kind == "ellipse":
            cx, cy = float(sh.get("cx", 0)), float(sh.get("cy", 0))
            rx, ry = float(sh["rx"]), float(sh["ry"])
            ctx.save(); ctx.translate(cx, cy); ctx.scale(rx, ry); ctx.arc(0, 0, 1.0, 0, 2 * math.pi); ctx.restore()
        elif kind == "polygon":
            pts = sh.get("pts") or []
            if len(pts) >= 2:
                ctx.move_to(float(pts[0][0]), float(pts[0][1]))
                for px, py in pts[1:]:
                    ctx.line_to(float(px), float(py))
                ctx.close_path()
        elif kind == "line":
            pts = sh.get("pts")
            if not pts and "x1" in sh:
                pts = [[sh["x1"], sh["y1"]], [sh["x2"], sh["y2"]]]
            if pts and len(pts) >= 2:
                ctx.move_to(float(pts[0][0]), float(pts[0][1]))
                for px, py in pts[1:]:
                    ctx.line_to(float(px), float(py))
        elif kind == "arc":
            ctx.arc(float(sh.get("cx", 0)), float(sh.get("cy", 0)), float(sh["r"]),
                    math.radians(float(sh.get("a0", 0))), math.radians(float(sh.get("a1", 180))))
        elif kind == "bezier":
            pts = sh.get("pts") or []
            if len(pts) >= 4:
                ctx.move_to(float(pts[0][0]), float(pts[0][1]))
                i = 1
                while i + 2 < len(pts):
                    ctx.curve_to(float(pts[i][0]), float(pts[i][1]),
                                 float(pts[i + 1][0]), float(pts[i + 1][1]),
                                 float(pts[i + 2][0]), float(pts[i + 2][1]))
                    i += 3
                if sh.get("close"):
                    ctx.close_path()

        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        grad = sh.get("grad")
        if grad and isinstance(grad, (list, tuple)) and len(grad) >= 2:
            c1, c2 = _resolve_color(th, grad[0]), _resolve_color(th, grad[1])
            g = cairo.LinearGradient(0, -0.8, 0, 0.8)
            g.add_color_stop_rgba(0, *c1, a)
            g.add_color_stop_rgba(1, *c2, a)
            ctx.set_source(g)
            if stroke is not None:
                ctx.fill_preserve(); setc(ctx, stroke, a); ctx.set_line_width(lw); ctx.stroke()
            else:
                ctx.fill()
        elif fill is not None and stroke is not None:
            setc(ctx, fill, a); ctx.fill_preserve()
            setc(ctx, stroke, a); ctx.set_line_width(lw); ctx.stroke()
        elif fill is not None:
            setc(ctx, fill, a); ctx.fill()
        elif stroke is not None:
            setc(ctx, stroke, a); ctx.set_line_width(lw); ctx.stroke()
        ctx.set_dash([])
        ctx.restore()


def render_prop_preview(prop_path, out_png, theme_name="hud", size=512):
    """Renders a standalone PNG preview of any custom JSON prop for quick inspection."""
    from .theme import load_theme
    th = load_theme(theme_name)
    spec = json.load(open(prop_path))
    errs = validate_prop_spec(spec, os.path.basename(prop_path))
    if errs:
        return errs
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surf)
    setc(ctx, th.bg, 1.0); ctx.paint()
    # subtle reference grid
    setc(ctx, th.accent, 0.08); ctx.set_line_width(1.0)
    for k in range(1, 4):
        p = size * k / 4.0
        ctx.move_to(p, 0); ctx.line_to(p, size)
        ctx.move_to(0, p); ctx.line_to(size, p)
    ctx.stroke()
    ctx.save()
    ctx.translate(size / 2.0, size / 2.0)
    R = size * 0.42
    ctx.scale(R, R)
    draw_json_prop(ctx, th, spec, 0.8, 1.0)
    ctx.restore()
    surf.write_to_png(out_png)
    return []
