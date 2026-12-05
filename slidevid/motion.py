"""Role-aware Motion Director & ByteByteGo Editorial Emphasis Engine.

Supports:
- Element roles: hero, support, data, label, connector, background
- 3-4 calm ByteByteGo entrance variants per role with deterministic no-repeat selection
- 6 distinct emphasis modes: underline, bracket, tint, lift, dim_others, ripple
- Rock-steady 1.0x lock for terminal/code elements
"""
import zlib
from .anim import clamp, expo_out


def stable_hash(s: str) -> int:
    """Deterministic unsigned 32-bit hash independent of PYTHONHASHSEED."""
    return zlib.crc32(str(s).encode("utf-8"))

ROLES = ("hero", "support", "data", "label", "connector", "background")

ROLE_MAP = {
    "image": "hero",
    "prop": "hero",
    "earth": "hero",
    "rotor": "hero",
    "card": "support",
    "box": "support",
    "panel": "support",
    "stack": "support",
    "group": "support",
    "node": "support",
    "code": "data",
    "plot": "data",
    "gauge": "data",
    "grid": "data",
    "stat": "data",
    "bar": "data",
    "wave": "data",
    "pill": "label",
    "text": "label",
    "callout": "label",
    "badge": "label",
    "item": "label",
    "chapter_hdr": "label",
    "banner": "label",
    "connector": "connector",
    "vector": "connector",
    "beam": "connector",
    "orbit": "background",
    "circle": "background",
}

ROLE_ENTRANCES = {
    "hero": ("slide_up_settle", "scale_anchor", "mask_wipe", "fade_settle"),
    "support": ("slide_up_settle", "mask_wipe", "scale_anchor", "slide_left_soft"),
    "data": ("mask_wipe", "draw_on", "slide_up_settle", "fade_settle"),
    "label": ("slide_up_settle", "scale_anchor", "fade_settle", "mask_wipe"),
    "connector": ("draw_on",),
    "background": ("fade_settle",),
}

EXPLICIT_STYLE_MAP = {
    "slide_left": "left",
    "slide_right": "right",
    "slide_up": "up",
    "slide_down": "down",
}

EMPHASIS_MODES = ("underline", "bracket", "tint", "lift", "dim_others", "ripple")


def infer_role(o):
    """Return explicit or inferred semantic role for an element."""
    r = o.data.get("role")
    if r in ROLES:
        return r
    return ROLE_MAP.get(o.kind, "support")


def pick_entrance(sc, o, explicit_style=None):
    """Pick a calm entrance variant for element `o`, avoiding back-to-back repeats in a scene."""
    if o.kind == "code":
        return "draw_on" if explicit_style in ("draw", "construct") else "fade_settle"
    raw = explicit_style or o.data.get("enter")
    if raw:
        mapped = EXPLICIT_STYLE_MAP.get(raw, raw)
        sc._last_entrance = mapped
        return mapped
    role = infer_role(o)
    pool = ROLE_ENTRANCES.get(role, ("slide_up_settle",))
    if len(pool) == 1:
        sc._last_entrance = pool[0]
        return pool[0]
    seq = getattr(sc, "_ent_seq", 0)
    sc._ent_seq = seq + 1
    idx = (stable_hash(o.id) + seq) % len(pool)
    choice = pool[idx]
    if choice == getattr(sc, "_last_entrance", None):
        choice = pool[(idx + 1) % len(pool)]
    sc._last_entrance = choice
    return choice


def apply_entrance(sc, o, t, variant, dur=0.48):
    """Apply smooth ByteByteGo entrance tweens to `o` starting at `t`."""
    if o.kind == "code":
        o.init["scale"] = 1.0
        o.tween("opacity", t, 0.35, 1.0, "bezier_smooth", frm=0.0)
        if variant in ("draw", "construct", "draw_on"):
            o.tween("progress", t, 0.0, 0.0, "linear", frm=0.0)
            o.tween("progress", t, max(dur, 0.72), 1.0, "bezier_smooth")
        if o.shown_at is None:
            o.shown_at = t
        return

    # Normalize cartoonish 'pop' on flat cards to subtle slide-up settle
    if o.kind == "card" and variant == "pop":
        variant = "slide_up_settle"
        dur = 0.44

    if variant == "slide_up_settle":
        dist = 12.0 if o.kind in ("card", "pill", "stack") else 18.0
        o.tween("opacity", t, dur * 0.72, 1.0, "expo_out", frm=0.0)
        o.tween("dy", t, 0.0, dist, "linear", frm=dist)
        o.tween("dy", t, dur, 0.0, "bezier_smooth")
    elif variant == "slide_left_soft":
        o.tween("opacity", t, dur * 0.72, 1.0, "expo_out", frm=0.0)
        o.tween("dx", t, 0.0, 28.0, "linear", frm=28.0)
        o.tween("dx", t, dur, 0.0, "bezier_smooth")
    elif variant == "scale_anchor":
        o.tween("opacity", t, dur * 0.68, 1.0, "expo_out", frm=0.0)
        o.tween("scale", t, 0.0, 0.94, "linear", frm=0.94)
        o.tween("scale", t, max(dur, 0.46), 1.0, "spring")
    elif variant == "mask_wipe":
        o.tween("opacity", t, 0.14, 1.0, "out", frm=0.0)
        o.tween("scan", t, 0.0, 0.0, "linear", frm=0.0)
        o.tween("scan", t, max(dur, 0.46), 1.0, "expo_out")
    elif variant in ("draw_on", "draw", "construct"):
        o.tween("opacity", t, 0.18, 1.0, "out", frm=0.0)
        o.tween("progress", t, 0.0, 0.0, "linear", frm=0.0)
        o.tween("progress", t, max(dur, 0.85), 1.0, "bezier_smooth")
    elif variant == "fade_settle":
        o.tween("opacity", t, max(dur, 0.48), 1.0, "bezier_smooth", frm=0.0)
    elif variant == "scan":
        o.tween("opacity", t, 0.05, 1.0, "out", frm=0.0)
        o.tween("scan", t, 0.0, 0.0, "linear", frm=0.0)
        o.tween("scan", t, 0.85, 1.0, "expo_out")
    elif variant == "drop":
        o.tween("opacity", t, 0.15, 1.0, "out", frm=0.0)
        o.tween("dy", t, 0.0, -150.0, "linear", frm=-150.0)
        o.tween("dy", t, 0.72, 0.0, "spring")
    elif variant == "fade":
        o.tween("opacity", t, 0.50, 1.0, "bezier_smooth", frm=0.0)
    elif variant == "pop":
        o.tween("opacity", t, dur * 0.7, 1.0, "expo_out", frm=0.0)
        o.tween("scale", t, 0.0, 0.91, "linear", frm=0.91)
        o.tween("scale", t, max(dur, 0.48), 1.0, "spring")
    elif variant == "zoom_in":
        o.tween("opacity", t, dur * 0.7, 1.0, "expo_out", frm=0.0)
        o.tween("scale", t, 0.0, 0.88, "linear", frm=0.88)
        o.tween("scale", t, max(dur, 0.50), 1.0, "bezier_smooth")
    elif variant in ("up", "down"):
        dist_y = 12.0 if o.kind in ("card", "pill", "stack") else 22.0
        o.tween("opacity", t, dur * 0.7, 1.0, "expo_out", frm=0.0)
        o.tween("dy", t, 0.0, dist_y if variant == "up" else -dist_y, "linear", frm=dist_y if variant == "up" else -dist_y)
        o.tween("dy", t, dur, 0.0, "bezier_smooth")
    elif variant in ("left", "right"):
        dist_x = 30.0 if o.kind in ("card", "pill", "stack") else 52.0
        o.tween("opacity", t, dur * 0.7, 1.0, "expo_out", frm=0.0)
        o.tween("dx", t, 0.0, -dist_x if variant == "right" else dist_x, "linear", frm=-dist_x if variant == "right" else dist_x)
        o.tween("dx", t, dur, 0.0, "bezier_smooth")
    else:
        o.tween("opacity", t, 0.46, 1.0, "bezier_smooth", frm=0.0)

    if o.shown_at is None:
        o.shown_at = t


def resolve_emphasis_mode(intent, beat):
    """Map semantic intent (`highlight`, `focus`, `pulse`) to distinct visual emphasis behaviors."""
    explicit = beat.get("emphasis")
    if explicit in EMPHASIS_MODES:
        return explicit
    if intent == "highlight":
        return "underline"
    if intent == "focus":
        return "bracket"
    if intent == "pulse":
        return "ripple" if beat.get("rings") else "lift"
    return "tint"


def resolve_scene_transitions(scenes):
    """Return list of (in_trans, out_trans) per scene; clean 'cut' in-chapter, 'push'/'iris' at chapter cuts."""
    n = len(scenes)
    chaps = [s.get("chapter_num") or s.get("chapter") or "_default_chapter" for s in scenes]
    res = []
    chap_switch_idx = 0
    for i, sc in enumerate(scenes):
        exp = sc.get("transition")
        has_now = any(el.get("show") == "now" for el in (sc.get("elements") or []))
        if exp in ("cut", "push", "iris", "wipe", "dip"):
            in_tr = "cut" if has_now and exp in ("dip", "push", "iris") else exp
        elif i == 0:
            in_tr = "cut"
        elif chaps[i] != chaps[i - 1] and not has_now:
            chap_switch_idx += 1
            in_tr = "push" if (chap_switch_idx % 2 == 1) else "iris"
        else:
            in_tr = "cut"

        if i == n - 1:
            out_tr = "cut"
        else:
            nxt = scenes[i + 1]
            nxt_exp = nxt.get("transition")
            nxt_now = any(el.get("show") == "now" for el in (nxt.get("elements") or []))
            if nxt_exp in ("push", "iris", "wipe", "cut"):
                out_tr = "cut"
            else:
                out_tr = "cut"
        res.append((in_tr, out_tr))
    return res
