import os
"""Templates turn a scene spec (JSON) into positioned objects. Layout lives here, never in the AI's output."""
import math
from .scene import Scene, Obj
from .draw import ICONS, fit
from . import draw_v2  # noqa: F401  (registers icons & drawers)
from .props import PROPS, PROP_NAMES

W, H = 1920, 1080
CX0, CY0, CW, CH = 120, 210, 1680, 780          # content area (below the slide title)
CELL_W, CELL_H = CW / 12.0, CH / 6.0             # 12 x 6 grid
TEMPLATES = (
    "title", "diagram", "list", "compare", "chart", "takeaway", "scene", "pipeline", "timeline",
    "full_diagram", "big_stat", "before_after", "flow_ltr", "terminal_focus", "annotated_hero", "recap_grid",
)
DEFAULT_SIZE = {"box": (3.0, 1.6), "node": (1.5, 1.5), "icon": (1.0, 1.0), "text": (4.0, 0.6), "stat": (3.0, 1.8)}


def cell(c, r):
    return CX0 + c * CELL_W, CY0 + r * CELL_H


def _title_block(sc, spec):
    t = spec.get("title", "")
    if t:
        if spec.get("chapter_num") or spec.get("subtitle"):
            o = Obj("_title", "chapter_hdr", 104, 88, 1560, 104, show="start", sticky=True, z=0, screen=True,
                    num=spec.get("chapter_num", ""), title=t, subtitle=spec.get("subtitle", ""),
                    style=spec.get("accent", "accent"))
            o.tween("progress", 0.08, 0.75, 1.0, "out", frm=0.0)
            sc.add(o)
        else:
            sc.add(Obj("_title", "text", 120, 104, show="start", sticky=True, z=0, screen=True,
                       text=t, size=58, bold=True, color="fg", align="left", max_w=1560, max_h=84))
            sc.add(Obj("_rule", "rule", 120 + 45, 158, 90, 6, show="start", sticky=True, z=0, screen=True, color="accent"))


def _check_icon(sc, name, where):
    if name and name not in ICONS:
        sc.err(f"{where}: unknown icon '{name}'. Valid icons: {', '.join(sorted(ICONS))}")


from .geom import edge_point, route as _route, circle_intersections  # noqa: E402


# ------------------------------------------------------------- title ----
def t_title(sc, spec):
    if spec.get("icon"):
        _check_icon(sc, spec["icon"], "title icon")
        sc.add(Obj("icon", "icon", 960, 250, 130, 130, show="start", icon=spec["icon"], style="accent"))
    title_txt = spec.get("title", "")
    rule_y = 665 if len(title_txt) > 26 else 630
    sc.add(Obj("title", "text", 960, 460 if not spec.get("icon") else 505, show="start",
               text=title_txt, size=104, bold=True, color="fg", align="center", max_w=1560, max_h=240))
    if spec.get("subtitle"):
        sc.add(Obj("subtitle", "text", 960, rule_y + 72, show="start", text=spec["subtitle"], size=42, color="muted",
                   align="center", max_w=1400, max_h=140))
    sc.add(Obj("_rule", "rule", 960, rule_y, 140, 7, show="start", sticky=True, z=0, color="accent", center=True))


# ----------------------------------------------------------- diagram ----
def t_diagram(sc, spec):
    _title_block(sc, spec)
    rects = []
    for i, el in enumerate(spec.get("elements", [])):
        eid = el.get("id")
        if not eid:
            sc.err(f"elements[{i}] has no 'id'")
            continue
        typ = el.get("type", "box")
        if typ not in DEFAULT_SIZE:
            sc.err(f"element '{eid}': unknown type '{typ}' (use box, node, icon, text, stat)")
            continue
        at = el.get("at")
        if not (isinstance(at, (list, tuple)) and len(at) == 2):
            sc.err(f"element '{eid}': 'at' must be [col,row] grid centre, e.g. [6,3] (grid is 12 wide x 6 tall)")
            continue
        sz = el.get("size", DEFAULT_SIZE[typ])
        cx, cy = cell(at[0], at[1])
        w, h = sz[0] * CELL_W, sz[1] * CELL_H
        _check_icon(sc, el.get("icon"), f"element '{eid}'")
        show = el.get("show", "beat")
        common = dict(show=show)
        if typ == "box":
            o = Obj(eid, "box", cx, cy, w, h, label=el.get("label", ""), sub=el.get("sub", ""),
                    icon=el.get("icon"), style=el.get("style", "default"), **common)
            for txt, mh, base, mn, bold in ((el.get("label", ""), h * (0.46 if el.get("sub") else 0.78), 38, 18, True),):
                if txt:
                    iw = w - 2 * h * 0.16 - ((min(h * 0.52, 76) + h * 0.14) if el.get("icon") else 0)
                    _, s_, _, ovf = fit(sc.theme.font, txt, iw, mh, base, mn, bold)
                    if ovf:
                        sc.warn(f"element '{eid}': label '{txt}' is too long for its box - shorten it or make the box bigger")
        elif typ == "node":
            o = Obj(eid, "node", cx, cy, w, h, label=el.get("label", ""), icon=el.get("icon"),
                    style=el.get("style", "default"), **common)
            if el.get("icon") and el.get("label"):
                o.extra_h = 60
        elif typ == "icon":
            if not el.get("icon"):
                sc.err(f"element '{eid}': type 'icon' needs an 'icon' name")
            o = Obj(eid, "icon", cx, cy, w, h, icon=el.get("icon", "chip"), label=el.get("label", ""),
                    style=el.get("style", "accent"), **common)
            if el.get("label"):
                o.extra_h = 56
        elif typ == "text":
            o = Obj(eid, "text", cx, cy, w, h, text=el.get("text", el.get("label", "")), size=el.get("font", 34),
                    bold=el.get("bold", False), color=el.get("color", "fg"), align=el.get("align", "center"),
                    max_w=w, max_h=h, **common)
            if o.data["align"] == "left":
                o.x = cx - w / 2
        else:  # stat
            if "value" not in el:
                sc.err(f"element '{eid}': stat needs a numeric 'value'")
            o = Obj(eid, "stat", cx, cy, w, h, value=float(el.get("value", 0)), unit=el.get("unit", ""),
                    label=el.get("label", ""), decimals=el.get("decimals", 0),
                    thousands=el.get("thousands", True), **common)
        sc.add(o)
        r = o.rect()
        if typ == "text" and o.data.get("align") == "left":
            r = (cx - w / 2, cy - h / 2, w, h)
        rects.append((eid, r, at))
        if r[0] < CX0 - 12 or r[1] < CY0 - 12 or r[0] + r[2] > CX0 + CW + 12 or r[1] + r[3] > CY0 + CH + 12:
            sc.err(f"element '{eid}' sticks out of the content area (grid is cols 0-12, rows 0-6; centre {at}, size {list(sz)})")
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            a, b = rects[i][1], rects[j][1]
            if a[0] < b[0] + b[2] + 6 and b[0] < a[0] + a[2] + 6 and a[1] < b[1] + b[3] + 6 and b[1] < a[1] + a[3] + 6:
                sc.err(f"elements '{rects[i][0]}' {list(rects[i][2])} and '{rects[j][0]}' {list(rects[j][2])} overlap - move one")
    for i, cn in enumerate(spec.get("connectors", [])):
        cid = cn.get("id") or f"c_{cn.get('from')}_{cn.get('to')}"
        a, b = sc.by_id.get(cn.get("from")), sc.by_id.get(cn.get("to"))
        if a is None or b is None:
            sc.err(f"connector '{cid}': from/to must be element ids (got {cn.get('from')!r} -> {cn.get('to')!r}); known: {sc.known_targets()}")
            continue
        pts = _route(a, b, cn.get("route", "straight"))
        sc.add(Obj(cid, "connector", 0, 0, show=cn.get("show", "beat"), z=0, pts=pts, label=cn.get("label", ""),
                   dashed=cn.get("dashed", False), arrow=cn.get("arrow", "end"), style=cn.get("style", "default"),
                   **{"from": cn["from"], "to": cn["to"]}))


# -------------------------------------------------------------- list ----
def _item_text(it):
    return (it, "") if isinstance(it, str) else (it.get("text", ""), it.get("sub", ""))


def t_list(sc, spec):
    _title_block(sc, spec)
    items = spec.get("items", [])
    n = len(items)
    if not 1 <= n <= 7:
        sc.err(f"list needs 1-7 items (has {n})")
    n = max(1, min(n, 7))
    row_h = min(150.0, 740.0 / n)
    y0 = CY0 + (CH - n * row_h) / 2.0 - 10
    numbered = spec.get("numbered", True)
    for i, it in enumerate(items[:7]):
        text, sub = _item_text(it)
        o = Obj(f"i{i}", "item", 960, y0 + row_h * i + row_h / 2, 1560, row_h - 16, text=text, sub=sub,
                n=i + 1, badge="num" if numbered else "dot", color="accent")
        sc.add(o)
        sc.alias[str(i)] = [f"i{i}"]
        sc.step_order.append(f"i{i}")
    sc.alias["all"] = [f"i{i}" for i in range(min(n, 7))]
    sc.spotlight_steps = spec.get("spotlight_steps", True)


# ----------------------------------------------------------- compare ----
def t_compare(sc, spec):
    _title_block(sc, spec)
    sides = (("left", 120 + 390, "blue"), ("right", 1800 - 390, "accent"))
    nmax = 0
    for name, cx, col in sides:
        side = spec.get(name)
        if not isinstance(side, dict):
            sc.err(f"compare needs '{name}': {{\"title\": ..., \"items\": [...]}}")
            continue
        nmax = max(nmax, len(side.get("items", [])))
    if nmax > 6:
        sc.err("compare supports at most 6 rows per side")
    nmax = max(1, min(nmax, 6))
    row_h = min(128.0, 600.0 / nmax)
    ph = 96 + 36 + row_h * nmax + 24
    py = CY0 + 20 + ph / 2
    for name, cx, col in sides:
        side = spec.get(name) or {}
        sc.add(Obj(f"_panel_{name}", "panel", cx, py, 780, ph, show="start", z=0, title=side.get("title", name), color=col))
        ids = [f"_panel_{name}"]
        for i, it in enumerate(side.get("items", [])[:6]):
            text, sub = _item_text(it)
            o = Obj(f"{name[0]}{i}", "item", cx, py - ph / 2 + 96 + 30 + row_h * i + row_h / 2, 724, row_h - 16,
                    text=text, sub=sub, badge="dot", color=col, size=40)
            sc.add(o)
            sc.alias[f"{name}.{i}"] = [o.id]
            ids.append(o.id)
        sc.alias[name] = ids
    for i in range(nmax):
        sc.alias[str(i)] = [x for x in (f"l{i}", f"r{i}") if x in sc.by_id]
    sc.add(Obj("_vs", "badge", 960, py, 96, 96, show="start", z=3, text="VS", sticky=True))


# ------------------------------------------------------------- chart ----
def t_chart(sc, spec):
    _title_block(sc, spec)
    bars = spec.get("bars", [])
    n = len(bars)
    if not 2 <= n <= 8:
        sc.err(f"chart needs 2-8 bars (has {n})")
    n = max(1, min(n, 8))
    vmax = float(spec.get("max") or max([float(b.get("value", 0)) for b in bars] + [1.0]))
    base_y, max_h = 900.0, 520.0
    slot = 1560.0 / n
    bw = min(170.0, slot * 0.62)
    sc.add(Obj("_baseline", "rule", 960, base_y + 3, 1600, 4, show="start", sticky=True, z=0, color="border"))
    for i, b in enumerate(bars[:8]):
        cx = 180 + slot * i + slot / 2
        o = Obj(f"bar{i}", "bar", cx, base_y, bw, max_h,
                value=float(b.get("value", 0)), vmax=vmax, label=b.get("label", f"bar {i}"), unit=spec.get("unit", ""),
                decimals=spec.get("decimals", 0), style=b.get("style", "accent"), label_w=slot - 10)
        sc.add(o)
        sc.alias[str(i)] = [o.id]
    sc.alias["all"] = [f"bar{i}" for i in range(min(n, 8))]


# ---------------------------------------------------------- takeaway ----
def t_takeaway(sc, spec):
    sc.add(Obj("headline", "text", 960, 250, show="start", text=spec.get("headline", spec.get("title", "")),
               size=76, bold=True, color="accent", align="center", max_w=1560, max_h=200))
    sc.add(Obj("_rule", "rule", 960, 380, 140, 7, show="start", sticky=True, z=0, color="accent", center=True))
    pts = spec.get("points", [])
    n = len(pts)
    if n > 5:
        sc.err("takeaway supports at most 5 points")
    n = max(1, min(n, 5))
    row_h = min(104.0, 420.0 / n)
    for i, it in enumerate(pts[:5]):
        text, sub = _item_text(it)
        o = Obj(f"i{i}", "item", 960, 430 + row_h * i + row_h / 2, 1400, row_h - 16, text=text, sub=sub,
                n=i + 1, badge="num", color="accent")
        sc.add(o)
        sc.alias[str(i)] = [o.id]
        sc.step_order.append(o.id)
    sc.alias["all"] = [f"i{i}" for i in range(min(n, 5))]
    sc.spotlight_steps = spec.get("spotlight_steps", False)


# ------------------------------------------------------------- scene ----
# Free canvas. Coordinates are in "units" of 120 px: x 0-16, y 0-9 (centre = [8, 4.5]).
# Slide title (if any) occupies y < 1.5. Angles are degrees, 0 = east, 90 = north (counter-clockwise).
U = 120.0
SCENE_TYPES = ("earth", "orbit", "icon", "pin", "dot", "circle", "wave", "text", "box", "node", "stat",
               "sun", "moon", "intersection",
               "group", "stack", "grid", "plot", "gauge", "callout", "code", "rotor", "vector", "image", "prop", "pill", "card", "beam")


def _deps(e):
    d = []
    ar = e.get("around")
    if isinstance(ar, dict) and ar.get("of"):
        d.append(ar["of"])
    for k in ("orbit", "through", "target", "from", "to"):
        if isinstance(e.get(k), str):
            d.append(e[k])
    if isinstance(e.get("center"), str):
        d.append(e["center"])
    if e.get("type") == "intersection":
        d += [x for x in e.get("of", []) if isinstance(x, str)]
    return d


def _base(o):
    return o.x, o.y


def _place(sc, e, eid):
    """Returns (x_px, y_px) or None (error recorded)."""
    ar = e.get("around")
    if isinstance(ar, dict):
        of = sc.by_id.get(ar.get("of"))
        if of is None:
            sc.err(f"element '{eid}': around.of '{ar.get('of')}' not found")
            return None
        dist = ar.get("dist", 2.0)
        if dist == "surface":
            dist = max(of.w, of.h) / 2 / U
        dist = float(dist) + float(ar.get("offset", 0.0))
        ang = math.radians(float(ar.get("angle", 90)))
        return of.x + dist * U * math.cos(ang), of.y - dist * U * math.sin(ang)
    at = e.get("at")
    if isinstance(at, (list, tuple)) and len(at) == 2:
        return at[0] * U, at[1] * U
    sc.err(f"element '{eid}': needs 'at': [x, y] (units; x 0-16, y 0-9) or 'around': {{\"of\": id, \"angle\": deg, \"dist\": units}}")
    return None


def _make_scene_element(sc, e):
    eid, typ = e.get("id"), e.get("type")
    if not eid:
        sc.err("an element has no 'id'")
        return
    if typ not in SCENE_TYPES:
        sc.err(f"element '{eid}': unknown type '{typ}'. Valid scene types: {', '.join(SCENE_TYPES)}")
        return
    show = "hidden" if e.get("hidden") else e.get("show", "beat")
    style = e.get("style")
    if e.get("icon"):
        _check_icon(sc, e["icon"], f"element '{eid}'")
    # ---- intersection of circles -> dots
    if typ == "intersection":
        rings = [sc.by_id.get(i) for i in e.get("of", [])]
        if len(rings) < 2 or any(r is None or r.kind != "ring" for r in rings):
            sc.err(f"intersection '{eid}': 'of' must list 2-3 circle ids, e.g. [\"r1\", \"r2\"]")
            return
        geo = []
        for r in rings:
            c = r.data.get("center")
            cx, cy = (sc.by_id[c].x, sc.by_id[c].y) if isinstance(c, str) and c in sc.by_id else (r.x, r.y)
            if r.data.get("r_px") is not None:
                rad = r.data["r_px"]
            else:
                th_ = sc.by_id.get(r.data.get("through"))
                rad = math.hypot(th_.x - cx, th_.y - cy) if th_ else 0.0
            geo.append(((cx, cy), rad))
        pts = circle_intersections(geo[0][0], geo[0][1], geo[1][0], geo[1][1])
        if len(geo) > 2:
            pts = [p for p in pts if abs(math.hypot(p[0] - geo[2][0][0], p[1] - geo[2][0][1]) - geo[2][1]) < 6.0]
        if not pts:
            sc.err(f"intersection '{eid}': the circles do not intersect (check centres/radii)")
            return
        if "pick" in e:
            pts = [pts[int(e["pick"]) % len(pts)]]
        ids = []
        for k, (px, py) in enumerate(pts):
            did = f"{eid}_{k}"
            sc.add(Obj(did, "dot", px, py, 2 * e.get("r", 0.13) * U, 2 * e.get("r", 0.13) * U, show=show, z=4,
                       round=True, label=e.get("label", "") if k == 0 else "", style=style or "good"))
            ids.append(did)
        sc.alias[eid] = ids
        return
    if typ == "circle" or e.get("orbit") or (typ == "orbit" and e.get("center")) or (typ == "callout" and isinstance(e.get("target"), str)) or (typ == "beam" and isinstance(e.get("from"), str)):
        pos = (0.0, 0.0)          # positioned by its centre element instead
    else:
        pos = _place(sc, e, eid)
    # ---- orbit riders
    orbit_id = e.get("orbit")
    if orbit_id:
        orb = sc.by_id.get(orbit_id)
        if orb is None or orb.kind != "orbit":
            sc.err(f"element '{eid}': orbit '{orbit_id}' is not an orbit element")
            return
        pos = sc.orbit_point(orb, float(e.get("phase", 0.0)))
    if pos is None:
        return
    x, y = pos
    if not (-0.5 <= x / U <= 16.5 and -0.5 <= y / U <= 9.5) and typ not in ("orbit", "circle"):
        sc.warn(f"element '{eid}' at ({x / U:.1f}, {y / U:.1f}) is outside the stage (x 0-16, y 0-9)")
    common = dict(show=show)
    if typ == "earth":
        r = float(e.get("r", 1.8)) * U
        o = Obj(eid, "earth", x, y, 2 * r, 2 * r, z=1, round=True, lon=e.get("lon", -30), spin=e.get("spin", 0.0),
                label=e.get("label", ""), **common)
    elif typ == "orbit":
        cen = e.get("center")
        if isinstance(cen, str):
            c = sc.by_id.get(cen)
            if c is None:
                sc.err(f"orbit '{eid}': center '{cen}' not found")
                return
            cx, cy = c.x, c.y
        elif isinstance(cen, (list, tuple)):
            cx, cy = cen[0] * U, cen[1] * U
        else:
            cx, cy = x, y
        rx = float(e.get("rx", e.get("r", 3.0))) * U
        ry = float(e.get("ry", e.get("rx", e.get("r", 3.0)))) * U
        o = Obj(eid, "orbit", cx, cy, 2 * rx, 2 * ry, z=0, cx=cx, cy=cy, rx=rx, ry=ry, tilt=float(e.get("tilt", 0.0)),
                style=style or "muted", **common)
    elif typ == "icon":
        sz = e.get("size", 1.0)
        w, h = (sz[0] * U, sz[1] * U) if isinstance(sz, (list, tuple)) else (sz * U, sz * U)
        if not e.get("icon"):
            sc.err(f"element '{eid}': type 'icon' needs an 'icon' name")
        o = Obj(eid, "icon", x, y, w, h, z=3, round=True, icon=e.get("icon", "chip"), label=e.get("label", ""),
                style=style or "accent", **common)
        if e.get("label"):
            o.extra_h = 56
    elif typ == "pin":
        o = Obj(eid, "pin", x, y, 0.7 * U, float(e.get("size", 0.9)) * U, z=4, label=e.get("label", ""),
                style=style or "accent", **common)
    elif typ == "dot":
        r = float(e.get("r", 0.13)) * U
        o = Obj(eid, "dot", x, y, 2 * r, 2 * r, z=3, round=True, label=e.get("label", ""), style=style or "accent", **common)
    elif typ == "circle":
        cen = e.get("center")
        if "r" not in e and "through" not in e:
            sc.err(f"circle '{eid}': give a radius 'r' (units) or 'through': <element id> (circle passes through that element)")
            return
        if isinstance(cen, (list, tuple)):
            cx, cy = cen[0] * U, cen[1] * U
            cen = None
        elif isinstance(cen, str) and cen in sc.by_id:
            cx, cy = sc.by_id[cen].x, sc.by_id[cen].y
        else:
            if cen is None:
                sc.err(f"circle '{eid}': needs a 'center' (element id or [x, y])")
            else:
                sc.err(f"circle '{eid}': center '{cen}' not found")
            return
        o = Obj(eid, "ring", cx, cy, 0, 0, z=1, center=cen, r_px=(float(e["r"]) * U if "r" in e else None),
                through=e.get("through"), style=style or "accent", fill=e.get("fill", True), dashed=e.get("dashed", False),
                label=e.get("label", ""), **common)
    elif typ == "wave":
        L = float(e.get("length", 4.0)) * U
        A = float(e.get("amp", 0.5)) * U
        o = Obj(eid, "wave", x, y, L, 2 * abs(A), z=2, length=L, amp=A, cycles=float(e.get("cycles", 3)),
                wkind=e.get("kind", "sine"), speed=float(e.get("speed", 0.0)), style=style or "accent2",
                label=e.get("label", ""), **common)
    elif typ == "text":
        sz = e.get("size", [4, 0.6])
        w, h = sz[0] * U, sz[1] * U
        o = Obj(eid, "text", x, y, w, h, z=2, text=e.get("text", e.get("label", "")), size=e.get("font", 34),
                bold=e.get("bold", False), color=e.get("color", "fg"), align=e.get("align", "center"),
                max_w=w, max_h=h, **common)
    elif typ == "box":
        sz = e.get("size", [3, 1.3])
        o = Obj(eid, "box", x, y, sz[0] * U, sz[1] * U, z=2, label=e.get("label", ""), sub=e.get("sub", ""),
                icon=e.get("icon"), style=style or "default", **common)
    elif typ == "node":
        sz = e.get("size", [1.4, 1.4])
        o = Obj(eid, "node", x, y, sz[0] * U, sz[1] * U, z=2, round=True, label=e.get("label", ""), icon=e.get("icon"),
                style=style or "default", **common)
    elif typ == "stat":
        if "value" not in e:
            sc.err(f"element '{eid}': stat needs a numeric 'value'")
        sz = e.get("size", [4, 2.2])
        o = Obj(eid, "stat", x, y, sz[0] * U, sz[1] * U, z=2, value=float(e.get("value", 0)), unit=e.get("unit", ""),
                label=e.get("label", ""), decimals=e.get("decimals", 0), thousands=e.get("thousands", True), **common)
    elif typ == "group":
        sz = e.get("size", [5.0, 4.0])
        o = Obj(eid, "group", x, y, sz[0] * U, sz[1] * U, z=0, label=e.get("label", ""),
                style=style or "accent", dashed=e.get("dashed", True), **common)
    elif typ == "stack":
        sz = e.get("size", [4.2, 4.4])
        o = Obj(eid, "stack", x, y, sz[0] * U, sz[1] * U, z=2, layers=e.get("layers", []),
                active=e.get("active"), label=e.get("label", ""), style=style or "accent", **common)
    elif typ == "grid":
        sz = e.get("size", [4.4, 2.4])
        o = Obj(eid, "grid", x, y, sz[0] * U, sz[1] * U, z=2, rows=e.get("rows", 2), cols=e.get("cols", 4),
                cells=e.get("cells", []), active=e.get("active", []), label=e.get("label", ""),
                style=style or "accent", **common)
    elif typ == "plot":
        sz = e.get("size", [5.2, 3.4])
        o = Obj(eid, "plot", x, y, sz[0] * U, sz[1] * U, z=2, points=e.get("points", []),
                xlabel=e.get("xlabel", ""), ylabel=e.get("ylabel", ""), label=e.get("label", ""),
                style=style or "accent", **common)
    elif typ == "gauge":
        sz = e.get("size", 2.4)
        w, h = (sz[0] * U, sz[1] * U) if isinstance(sz, (list, tuple)) else (sz * U, sz * U * 0.78)
        o = Obj(eid, "gauge", x, y, w, h, z=3, value=float(e.get("value", 75)), max=float(e.get("max", 100)),
                unit=e.get("unit", "%"), decimals=int(e.get("decimals", 0)), label=e.get("label", ""),
                style=style or "accent", **common)
    elif typ == "callout":
        tgt = e.get("target")
        if isinstance(tgt, str) and tgt in sc.by_id:
            x, y = sc.by_id[tgt].x, sc.by_id[tgt].y
        off = e.get("offset", [1.3, -0.8])
        o = Obj(eid, "callout", x, y, 10, 10, z=4, target=tgt if isinstance(tgt, str) else None,
                ox=float(off[0]) * U, oy=float(off[1]) * U, label=e.get("label", ""), sub=e.get("sub", ""),
                style=style or "accent", **common)
    elif typ == "code":
        sz = e.get("size", [5.6, 3.2])
        o = Obj(eid, "code", x, y, sz[0] * U, sz[1] * U, z=2, lines=e.get("lines", []),
                highlight_lines=e.get("highlight_lines", []), visible_lines=e.get("visible_lines"),
                label=e.get("label", ""), style=style or "accent", **common)
    elif typ == "rotor":
        r = float(e.get("r", 0.9)) * U
        o = Obj(eid, "rotor", x, y, 2 * r, 2 * r, z=2, round=True, rkind=e.get("kind", "turbine"),
                spin=float(e.get("spin", 48.0)), blades=int(e.get("blades", 8)), teeth=int(e.get("teeth", 10)),
                label=e.get("label", ""), style=style or "accent", **common)
    elif typ == "vector":
        L = float(e.get("length", 2.0)) * U
        o = Obj(eid, "vector", x, y, L, 40, z=3, length=L, angle=float(e.get("angle", 0.0)),
                label=e.get("label", ""), style=style or "warn", **common)
    elif typ == "prop":
        from .prop_engine import load_json_prop, list_json_props, validate_prop_spec
        pname = e.get("prop")
        shapes = e.get("shapes")
        if shapes:
            for er in validate_prop_spec({"shapes": shapes}, eid):
                sc.err(er)
        else:
            jspec = load_json_prop(pname) if pname else None
            if jspec is not None:
                for er in validate_prop_spec(jspec, pname):
                    sc.err(er)
            elif pname not in PROPS:
                avail = sorted(set(PROP_NAMES) | set(list_json_props()))
                sc.err(f"element '{eid}': unknown prop '{pname}'. Create projects/<name>/props/{pname}.json or use: {', '.join(avail)}")
                return
        sz = e.get("size", 2.8)
        w, h = (sz[0] * U, sz[1] * U) if isinstance(sz, (list, tuple)) else (sz * U, sz * U)
        from .prop_engine import has_prop_anim
        is_anim = True if (not shapes and load_json_prop(pname) is None) else has_prop_anim({"shapes": shapes} if shapes else load_json_prop(pname))
        o = Obj(eid, "prop", x, y, w, h, z=2, prop=pname, shapes=shapes, _animated=is_anim, label=e.get("label", ""), **common)
        if e.get("label"):
            o.extra_h = 52
    elif typ == "pill":
        sz = e.get("size", [2.6, 0.58])
        w, h = (sz[0] * U, sz[1] * U) if isinstance(sz, (list, tuple)) else (sz * U, 0.58 * U)
        ptxt = str(e.get("text", e.get("label", "")))
        pfont = int(e.get("font", 23))
        if bool(e.get("auto_w", True)) and ptxt:
            from .draw import text_width
            fname = getattr(sc.theme, "mono", "JetBrains Mono") if e.get("mono", False) else sc.theme.font
            tw = text_width(fname, pfont, True, ptxt)
            w = max(w, min(1480.0, tw + h + 28.0))
            if tw > 480.0:
                h = max(h, 88.0)
        o = Obj(eid, "pill", x, y, w, h, z=4, text=ptxt,
                style=style or "accent", mono=bool(e.get("mono", False)),
                filled=bool(e.get("filled", False)), font=pfont,
                auto_w=bool(e.get("auto_w", True)), **common)
    elif typ == "card":
        if e.get("prop"):
            from .prop_engine import load_json_prop, list_json_props, validate_prop_spec
            pname = e["prop"]
            jspec = load_json_prop(pname)
            if jspec is not None:
                for er in validate_prop_spec(jspec, pname):
                    sc.err(er)
            elif pname not in PROPS:
                avail = sorted(set(PROP_NAMES) | set(list_json_props()))
                sc.err(f"element '{eid}': card uses unknown prop '{pname}'. Create projects/<name>/props/{pname}.json or use: {', '.join(avail)}")
        sz = e.get("size", [2.6, 2.9])
        w, h = (sz[0] * U, sz[1] * U) if isinstance(sz, (list, tuple)) else (sz * U, sz * U * 1.1)
        o = Obj(eid, "card", x, y, w, h, z=2, label=e.get("label", ""), sub=e.get("sub", ""),
                prop=e.get("prop"), icon=e.get("icon"), chip=e.get("chip"), style=style or "accent", **common)
    elif typ == "beam":
        o = Obj(eid, "beam", x, y, 20, 20, z=2,
                **{"from": e.get("from"), "to": e.get("to")},
                angle=float(e.get("angle", 0.0)), length=float(e.get("length", 3.5)),
                spread=float(e.get("spread", 38.0)), count=int(e.get("count", 5)),
                speed=float(e.get("speed", 0.85)), style=style or "accent", **common)
    elif typ == "image":
        sz = e.get("size", [5.0, 4.0])
        bw, bh = (sz[0] * U, sz[1] * U) if isinstance(sz, (list, tuple)) else (float(sz) * U, float(sz) * U)
        src = e.get("src", "")
        rem_bg = e.get("remove_bg")
        asset_id = e.get("asset")
        if asset_id:
            from .assets_plan import resolve_manifest_asset
            m_src, m_rem, _ = resolve_manifest_asset(asset_id)
            if not src and m_src:
                src = m_src
            if rem_bg is None:
                rem_bg = m_rem
        rem_bg = bool(rem_bg) if rem_bg is not None else False
        # Fit Obj (w, h) to the actual cropped image aspect ratio so bbox(), connectors & labels are 100% exact
        from .assets_plan import resolve_asset_path
        rpath = resolve_asset_path(src)
        if rpath and os.path.isfile(rpath):
            try:
                from .draw_v2 import _load_image_surface
                surf = _load_image_surface(os.path.abspath(rpath), rem_bg)
                iw, ih = max(1, surf.get_width()), max(1, surf.get_height())
                sc_i = min(bw / iw, bh / ih)
                bw, bh = iw * sc_i, ih * sc_i
            except Exception:
                pass
        o = Obj(eid, "image", x, y, bw, bh, z=1, src=src, asset=asset_id,
                label=e.get("label", ""), cutout=bool(e.get("cutout", False)), remove_bg=rem_bg,
                enter=e.get("enter"), breathe=bool(e.get("breathe", False)), sway=bool(e.get("sway", False)),
                style=style or "accent", **common)
    else:  # sun / moon
        r = float(e.get("r", 0.9 if typ == "sun" else 0.4)) * U
        o = Obj(eid, "body", x, y, 2 * r, 2 * r, z=1, round=True, body=typ, label=e.get("label", ""), **common)
    if e.get("label") and o.extra_h == 0.0:
        if typ in ("earth", "body", "rotor"):
            o.extra_h = 50.0
        elif typ in ("dot", "gauge", "image", "prop", "stack", "plot", "code", "grid"):
            o.extra_h = 46.0
        elif typ == "pin":
            o.extra_h = 48.0
    if orbit_id:
        o.orbit, o.phase = orbit_id, float(e.get("phase", 0.0))
        if e.get("speed") is not None:
            o.data["speed"] = float(e["speed"])
    if e.get("float"):
        o.data["float"] = True
    if e.get("allow_overlap"):
        o.data["allow_overlap"] = True
    # 16:9 safe-frame guard — prevent elements & waves from clipping outside 1920x1080
    if not e.get("allow_overflow", False) and not orbit_id and typ not in ("orbit", "circle", "earth", "body", "group", "callout", "vector", "beam"):
        MX, MY_TOP, MY_BOT = 44.0, (195.0 if sc.spec.get("title") else 40.0), 36.0
        if typ == "wave":
            L = o.data["length"]
            A = o.data["amp"]
            lh = 56.0 if o.data.get("label") else 0.0
            clipped = False
            if o.x < MX:
                o.x = MX; clipped = True
            if o.x + L > W - MX:
                avail = (W - MX) - o.x
                if avail >= 1.8 * U:
                    L = avail
                else:
                    L = min(L, W - 2.0 * MX)
                    o.x = max(MX, W - MX - L)
                o.w = L; o.data["length"] = L; clipped = True
            if o.y - A < MY_TOP:
                o.y = MY_TOP + A; clipped = True
            if o.y + A + lh > H - MY_BOT:
                o.y = H - MY_BOT - A - lh; clipped = True
            if clipped:
                sc.warn(f"wave '{eid}' extended outside 16:9 frame - auto-fitted inside safe bounds (use x + length <= 15.6)")
        else:
            bx, by, bw, bh = o.bbox()
            dx_n = dy_n = 0.0
            if bw <= W - 2.0 * MX:
                if bx < MX:
                    dx_n = MX - bx
                elif bx + bw > W - MX:
                    dx_n = (W - MX) - (bx + bw)
            if bh <= H - MY_TOP - MY_BOT:
                if by < MY_TOP:
                    dy_n = MY_TOP - by
                elif by + bh > H - MY_BOT:
                    dy_n = (H - MY_BOT) - (by + bh)
            if abs(dx_n) > 1.0 or abs(dy_n) > 1.0:
                o.x += dx_n
                o.y += dy_n
                sc.warn(f"element '{eid}' extended outside 16:9 frame - auto-clamped inside safe bounds (keep x in 0.6..15.4, y in 0.7..8.3)")
    sc.add(o)


def t_scene(sc, spec):
    if spec.get("title"):
        _title_block(sc, spec)
    cam = Obj("_camera", "camera", 960, 540, show="hidden")
    cam.init["dx"], cam.init["dy"] = 960.0, 540.0
    sc.add(cam)
    sc.cam = cam
    # Delegate to named semantic layout builder when 'layout' is set and no manual 'elements' are provided
    lay = spec.get("layout")
    if lay in LAYOUT_BUILDERS and not spec.get("elements"):
        LAYOUT_BUILDERS[lay](sc, spec, with_title=False)
        return
    pending = [dict(e) for e in spec.get("elements", [])]
    for _ in range(6):
        nxt = []
        for e in pending:
            if all(d in sc.by_id for d in _deps(e)):
                _make_scene_element(sc, e)
            else:
                nxt.append(e)
        if len(nxt) == len(pending):
            break
        pending = nxt
    for e in pending:
        miss = [d for d in _deps(e) if d not in sc.by_id]
        sc.err(f"element '{e.get('id')}' refers to unknown id(s) {miss}. Known: {sc.known_targets()}")
    for cn in spec.get("connectors", []):
        cid = cn.get("id") or f"c_{cn.get('from')}_{cn.get('to')}"
        a, b = sc.by_id.get(cn.get("from")), sc.by_id.get(cn.get("to"))
        if a is None or b is None:
            sc.err(f"connector '{cid}': from/to must be element ids (got {cn.get('from')!r} -> {cn.get('to')!r}); known: {sc.known_targets()}")
            continue
        sc.add(Obj(cid, "connector", 0, 0, show=cn.get("show", "beat"), z=0, pts=_route(a, b, cn.get("route", "straight")),
                   label=cn.get("label", ""), dashed=cn.get("dashed", False), arrow=cn.get("arrow", "end"),
                   route=cn.get("route", "straight"), style=cn.get("style", "default"), **{"from": cn["from"], "to": cn["to"]}))



# ---------------------------------------------------------- pipeline ----
def t_pipeline(sc, spec):
    """Animated left-to-right engineering/data stages with auto connectors for flow/stream."""
    _title_block(sc, spec)
    stages = spec.get("stages", [])
    n = len(stages)
    if not 2 <= n <= 6:
        sc.err(f"pipeline needs 2-6 stages (has {n})")
    n = max(1, min(n, 6))
    gap = 78.0
    bw = min(310.0, (1640.0 - gap * (n - 1)) / n)
    bh = 250.0
    tot = n * bw + (n - 1) * gap
    x0 = 960.0 - tot / 2.0 + bw / 2.0
    cy = 560.0
    ids = []
    for i, st in enumerate(stages[:6]):
        sid = st.get("id") or f"s{i}"
        ic = st.get("icon")
        _check_icon(sc, ic, f"stage '{sid}'")
        o = Obj(sid, "box", x0 + i * (bw + gap), cy, bw, bh, show=st.get("show", "beat"), z=2,
                label=st.get("label", f"Stage {i+1}"), sub=st.get("sub", ""), icon=ic,
                style=st.get("style", "accent" if i == n - 1 else "default"))
        sc.add(o)
        ids.append(sid)
        sc.alias[str(i)] = [sid]
        sc.step_order.append(sid)
    cids = []
    for i in range(len(ids) - 1):
        a, b = sc.by_id[ids[i]], sc.by_id[ids[i + 1]]
        cid = f"c{i}"
        c = Obj(cid, "connector", 0, 0, show="beat", z=1, pts=_route(a, b, "straight"),
                label="", dashed=False, arrow="end", style="accent", **{"from": ids[i], "to": ids[i + 1]})
        sc.add(c)
        cids.append(cid)
    sc.alias["all"] = ids
    sc.alias["connectors"] = cids


# ---------------------------------------------------------- timeline ----
def t_timeline(sc, spec):
    """Horizontal animated milestone track with glowing spine and alternating callout cards."""
    _title_block(sc, spec)
    events = spec.get("events", [])
    n = len(events)
    if not 2 <= n <= 6:
        sc.err(f"timeline needs 2-6 events (has {n})")
    n = max(1, min(n, 6))
    x0, x1, cy = 220.0, 1700.0, 560.0
    sc.add(Obj("_spine", "rule", 960, cy, x1 - x0 + 60, 6, show="start", sticky=True, z=0, color="accent", center=True))
    ids = []
    cw = min(330.0, (x1 - x0) / max(1, n - 1) * 1.15)
    for i, ev in enumerate(events[:6]):
        eid = ev.get("id") or f"e{i}"
        ex = x0 + (x1 - x0) * i / max(1, n - 1)
        up = (i % 2 == 0)
        dy = -165.0 if up else 165.0
        dot = Obj(f"_d_{eid}", "dot", ex, cy, 28, 28, show="beat", z=3, round=True, style=ev.get("style", "accent"))
        card_o = Obj(eid, "box", ex, cy + dy, cw, 165, show="beat", z=2,
                     label=ev.get("title", ""), sub=ev.get("sub", ev.get("year", "")),
                     icon=ev.get("icon"), style=ev.get("style", "default"))
        _check_icon(sc, ev.get("icon"), f"event '{eid}'")
        yr = Obj(f"_y_{eid}", "text", ex, cy + (48 if up else -48), 160, 44, show="beat", z=3,
                 text=str(ev.get("year", f"#{i+1}")), size=28, bold=True, color="accent", align="center", max_w=180, max_h=44)
        sc.add(dot); sc.add(card_o); sc.add(yr)
        sc.alias[str(i)] = [dot.id, card_o.id, yr.id]
        sc.alias[f"{eid}_full"] = [dot.id, card_o.id, yr.id]
        # map eid to all 3? Keep eid on card_o so highlights work, auto-show dot & yr with alias
        ids.append(eid)
        sc.step_order.append(str(i))
    sc.alias["all"] = [x for i in range(n) for x in sc.alias[str(i)]]


# ---------------------------------------------------------- v8.1 Layout Library ----
def _init_layout_cam(sc, spec, with_title=True):
    if with_title and spec.get("title"):
        _title_block(sc, spec)
    if sc.cam is None:
        cam = Obj("_camera", "camera", 960, 540, show="hidden")
        cam.init["dx"], cam.init["dy"] = 960.0, 540.0
        sc.add(cam)
        sc.cam = cam


def _add_card_obj(sc, eid, x, y, w, h, item, default_style="default", show="beat"):
    ic = item.get("icon") or "check"
    _check_icon(sc, ic, f"card '{eid}'")
    o = Obj(
        eid, "card", x * U, y * U, w * U, h * U, show=item.get("show", show), z=2,
        label=item.get("label", eid), sub=item.get("sub", ""), icon=ic,
        chip=item.get("chip", ""), style=item.get("style", default_style),
    )
    sc.add(o)
    return o


def t_full_diagram(sc, spec, with_title=True):
    """Full-width 2-to-6 node card topology spanning the 16:9 canvas with clean connectors."""
    _init_layout_cam(sc, spec, with_title=with_title)
    nodes = spec.get("nodes") or spec.get("cards") or []
    if not nodes:
        sc.err("full_diagram needs 'nodes' or 'cards' list")
        return
    n = min(len(nodes), 6)
    cols = min(3, n)
    rows = (n + cols - 1) // cols
    cw = 4.2 if cols <= 3 else 3.4
    ch = 2.05 if rows <= 2 else 1.75
    gx = 1.15 if cols == 3 else 1.8
    gy = 0.85
    tot_w = cols * cw + (cols - 1) * gx
    x0 = 8.0 - tot_w / 2.0 + cw / 2.0
    y0 = 5.35 - ((rows - 1) * (ch + gy)) / 2.0
    ids = []
    for i, item in enumerate(nodes[:n]):
        r, c = divmod(i, cols)
        nid = item.get("id") or f"n{i}"
        _add_card_obj(sc, nid, x0 + c * (cw + gx), y0 + r * (ch + gy), cw, ch, item,
                      default_style="accent" if i == 0 else "default", show="start" if i == 0 else "beat")
        ids.append(nid)
        sc.step_order.append(nid)
    for cn in spec.get("connectors", []):
        cid = cn.get("id") or f"c_{cn.get('from')}_{cn.get('to')}"
        a, b = sc.by_id.get(cn.get("from")), sc.by_id.get(cn.get("to"))
        if a and b:
            sc.add(Obj(cid, "connector", 0, 0, show=cn.get("show", "beat"), z=1,
                       pts=_route(a, b, cn.get("route", "straight")), label=cn.get("label", ""),
                       dashed=cn.get("dashed", False), arrow=cn.get("arrow", "end"),
                       route=cn.get("route", "straight"), style=cn.get("style", "accent"),
                       **{"from": cn["from"], "to": cn["to"]}))
    sc.alias["all"] = ids


def t_big_stat(sc, spec, with_title=True):
    """Hero KPI/stat focal callout centered above 2-3 supporting insight cards."""
    _init_layout_cam(sc, spec, with_title=with_title)
    st = spec.get("hero_stat") or spec.get("stat") or {}
    val = float(st.get("value", 99))
    st_o = Obj(
        st.get("id", "hero_stat"), "stat", 8.0 * U, 3.85 * U, 5.4 * U, 2.2 * U, show=st.get("show", "beat"), z=3,
        value=val, unit=st.get("unit", "%"), label=st.get("label", "Key Metric"),
        decimals=int(st.get("decimals", 0)), thousands=bool(st.get("thousands", True)),
        style=st.get("style", "accent"),
    )
    sc.add(st_o)
    cards = (spec.get("cards") or spec.get("points") or [])[:3]
    if cards:
        cw, ch, gap = 4.3, 1.9, 0.75
        tot = len(cards) * cw + (len(cards) - 1) * gap
        x0 = 8.0 - tot / 2.0 + cw / 2.0
        for i, item in enumerate(cards):
            cid = item.get("id") or f"k{i}"
            c_o = _add_card_obj(sc, cid, x0 + i * (cw + gap), 6.95, cw, ch, item, show="beat")
            cn_id = f"c_stat_{cid}"
            sc.add(Obj(cn_id, "connector", 0, 0, show="beat", z=1, pts=_route(st_o, c_o, "ortho"),
                       label=item.get("link", ""), arrow="end", route="ortho", style="accent", auto_sync=True,
                       **{"from": st_o.id, "to": cid}))
            sc.alias[cid] = [cid, cn_id]
            sc.step_order.append(cid)


def t_before_after(sc, spec, with_title=True):
    """Split semantic Before vs After cards connected by a central transition arrow."""
    _init_layout_cam(sc, spec, with_title=with_title)
    bef = spec.get("before") or {}
    aft = spec.get("after") or {}
    b_o = _add_card_obj(sc, bef.get("id", "before_card"), 4.2, 5.3, 5.1, 3.3,
                        {"icon": bef.get("icon", "cross"), "label": bef.get("label", "Before"),
                         "sub": bef.get("sub", ""), "chip": bef.get("chip", "OLD"), "style": bef.get("style", "warn")},
                        show="start")
    a_o = _add_card_obj(sc, aft.get("id", "after_card"), 11.8, 5.3, 5.1, 3.3,
                        {"icon": aft.get("icon", "check"), "label": aft.get("label", "After"),
                         "sub": aft.get("sub", ""), "chip": aft.get("chip", "NEW"), "style": aft.get("style", "good")},
                        show="beat")
    c_id = spec.get("connector_id", "c_upgrade")
    sc.add(Obj(c_id, "connector", 0, 0, show="beat", z=2, pts=_route(b_o, a_o, "straight"),
               label=spec.get("bridge_label", "Upgrade"), arrow="end", style="good",
               **{"from": b_o.id, "to": a_o.id}))


def t_flow_ltr(sc, spec, with_title=True):
    """Left-to-right 2-to-4 stage pastel card pipeline with labeled flow connectors."""
    _init_layout_cam(sc, spec, with_title=with_title)
    stages = spec.get("stages") or spec.get("cards") or []
    n = max(1, min(len(stages), 4))
    gap = 1.05
    cw = min(3.45, (13.8 - gap * (n - 1)) / n)
    ch = 3.05 if n <= 3 else 2.65
    tot = n * cw + (n - 1) * gap
    x0 = 8.0 - tot / 2.0 + cw / 2.0
    ids = []
    for i, st in enumerate(stages[:n]):
        sid = st.get("id") or f"s{i}"
        _add_card_obj(sc, sid, x0 + i * (cw + gap), 5.25, cw, ch, st,
                      default_style="accent" if i == n - 1 else "blue", show="start" if i == 0 else "beat")
        ids.append(sid)
        sc.step_order.append(sid)
    for i in range(len(ids) - 1):
        a, b = sc.by_id[ids[i]], sc.by_id[ids[i + 1]]
        lbl = (stages[i + 1].get("edge") or stages[i].get("edge") or "")
        cn_id = f"c{i}"
        sc.add(Obj(cn_id, "connector", 0, 0, show="beat", z=1, pts=_route(a, b, "straight"),
                   label=lbl, arrow="end", style="accent", auto_sync=True, **{"from": ids[i], "to": ids[i + 1]}))
        sc.alias[ids[i + 1]] = [ids[i + 1], cn_id]
    sc.alias["all"] = ids


def t_terminal_focus(sc, spec, with_title=True):
    """Wide 1.0x locked terminal (8.2u) sized to its line count, paired with a right annotation card."""
    _init_layout_cam(sc, spec, with_title=with_title)
    lines = spec.get("lines") or []
    term_h = max(2.35, min(4.7, (38.0 + 34.0 + max(2, len(lines)) * 46.0) / U))
    term_o = Obj(
        spec.get("terminal_id", "term"), "code", 5.2 * U, 5.25 * U, 8.2 * U, term_h * U,
        show="start", z=2, lines=lines, label=spec.get("terminal_label", "terminal"),
        highlight_lines=spec.get("highlight_lines", []), visible_lines=spec.get("visible_lines"),
        style="accent",
    )
    sc.add(term_o)
    note = spec.get("note") or spec.get("card") or {"icon": "terminal", "label": "Command Output", "sub": "verified at runtime"}
    _add_card_obj(sc, note.get("id", "note_card"), 12.6, 5.25, 4.4, 2.55, note, default_style="blue", show="beat")


def t_annotated_hero(sc, spec, with_title=True):
    """Centered large prop, hero card, or image surrounded by clean radial callout/explanation cards."""
    _init_layout_cam(sc, spec, with_title=with_title)
    hero = spec.get("hero") or {}
    hid = hero.get("id", "hero_obj")
    if hero.get("asset") or hero.get("src"):
        from .assets_plan import resolve_manifest_asset
        src = hero.get("src") or resolve_manifest_asset(hero["asset"])[0]
        h_o = Obj(hid, "image", 8.0 * U, 5.2 * U, 4.4 * U, 3.1 * U, show="start", z=2, src=src, float=True)
    else:
        from .prop_engine import load_json_prop
        pname = hero.get("prop", "computer")
        if pname in PROPS or load_json_prop(pname) is not None:
            h_o = Obj(hid, "prop", 8.0 * U, 5.2 * U, 3.6 * U, 3.0 * U, show="start", z=2, prop=pname, float=True)
        elif pname in ICONS or hero.get("icon"):
            ic = hero.get("icon") or pname
            h_o = Obj(hid, "card", 8.0 * U, 5.2 * U, 3.4 * U, 2.5 * U, show="start", z=2,
                      icon=ic, label=hero.get("label", ic.title()), sub=hero.get("sub", "Core Component"), style="accent")
        else:
            sc.err(f"annotated_hero: unknown prop '{pname}'")
            return
    sc.add(h_o)
    spots = [[3.1, 3.9], [12.9, 3.9], [3.1, 6.9], [12.9, 6.9]]
    for i, item in enumerate((spec.get("notes") or spec.get("cards") or [])[:4]):
        cid = item.get("id") or f"ann{i}"
        cx, cy = spots[i]
        c_o = _add_card_obj(sc, cid, cx, cy, 4.0, 1.85, item, default_style="blue", show="beat")
        cn_id = f"c_ann_{i}"
        sc.add(Obj(cn_id, "connector", 0, 0, show="beat", z=1, pts=_route(h_o, c_o, "straight"),
                   label=item.get("link", ""), arrow="end", style="accent", auto_sync=True, **{"from": hid, "to": cid}))
        sc.alias[cid] = [cid, cn_id]
        sc.step_order.append(cid)


def t_recap_grid(sc, spec, with_title=True):
    """Balanced 2x2 or 2x3 technical recap cards (never a channel logo or Subscribe card)."""
    _init_layout_cam(sc, spec, with_title=with_title)
    items = (spec.get("cards") or spec.get("items") or [])[:6]
    if not items:
        sc.err("recap_grid needs 'cards' list")
        return
    cols = 2 if len(items) <= 4 else 3
    rows = (len(items) + cols - 1) // cols
    cw = 5.4 if cols == 2 else 4.3
    ch = 2.3 if rows == 2 else 3.2
    gx, gy = 0.85, 0.75
    tot_w = cols * cw + (cols - 1) * gx
    x0 = 8.0 - tot_w / 2.0 + cw / 2.0
    y0 = 5.35 - ((rows - 1) * (ch + gy)) / 2.0
    ids = []
    for i, it in enumerate(items):
        r, c = divmod(i, cols)
        cid = it.get("id") or f"r{i}"
        _add_card_obj(sc, cid, x0 + c * (cw + gx), y0 + r * (ch + gy), cw, ch, it,
                      default_style="good" if i == len(items) - 1 else "blue", show="start" if i == 0 else "beat")
        ids.append(cid)
        sc.step_order.append(cid)
    sc.alias["all"] = ids


LAYOUT_BUILDERS = {
    "full_diagram": t_full_diagram,
    "big_stat": t_big_stat,
    "before_after": t_before_after,
    "flow_ltr": t_flow_ltr,
    "terminal_focus": t_terminal_focus,
    "annotated_hero": t_annotated_hero,
    "recap_grid": t_recap_grid,
}


def infer_scene_layout(sc_spec):
    """Classify a scene's structural layout for episode diversity reporting."""
    tpl = sc_spec.get("template", "scene")
    if sc_spec.get("layout"):
        return str(sc_spec["layout"])
    if tpl != "scene":
        return tpl
    els = sc_spec.get("elements") or []
    kinds = {el.get("type") for el in els}
    if "code" in kinds:
        code_el = next((el for el in els if el.get("type") == "code"), {})
        cw = (code_el.get("size") or [5.6])[0]
        return "terminal_focus" if cw >= 7.5 else "dual_terminal"
    if "stat" in kinds:
        return "big_stat"
    xs = [float((el.get("at") or [8.0])[0]) for el in els if el.get("type") not in ("pill", "text")]
    if xs and max(xs) - min(xs) >= 6.0 and len(els) <= 3:
        return "before_after"
    if "stack" in kinds and len(els) >= 4:
        return "recap_grid"
    if len(els) >= 4:
        return "full_diagram"
    if "image" in kinds or "prop" in kinds:
        return "annotated_hero"
    return "scene"


BUILDERS = {
    "title": t_title, "diagram": t_diagram, "list": t_list, "compare": t_compare,
    "chart": t_chart, "takeaway": t_takeaway, "scene": t_scene, "pipeline": t_pipeline, "timeline": t_timeline,
    **LAYOUT_BUILDERS,
}


def build_scene(spec, theme, duration):
    sc = Scene(spec, theme, duration, W, H)
    sc.spotlight_steps = False
    tpl = spec.get("template")
    if tpl not in BUILDERS:
        sc.err(f"unknown template '{tpl}'. Valid: {', '.join(TEMPLATES)}")
        return sc
    BUILDERS[tpl](sc, spec)
    return sc
