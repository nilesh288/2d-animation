"""Beats -> animations. One beat = one sentence of narration = one semantic intent.

Each timed beat dict has: intent, target(s), anchor (scene-local seconds when the key word is spoken),
start/end (scene-local seconds of the sentence), text, plus intent-specific fields."""
from .scene import Obj

INTENTS = ("reveal", "grow", "highlight", "focus", "connect", "flow", "stream",
           "step", "count", "compare", "summarize", "orbit", "pulse", "move", "camera", "hide", "rotate", "xray", "swap")
LEAD = 0.12  # animations start slightly before the spoken word so they land on it
U = 120.0

DEFAULT_STYLE = {
    "box": "up", "text": "up", "node": "pop", "icon": "pop", "stat": "pop", "bar": "up",
    "item": "right", "panel": "up", "badge": "pop", "banner": "up",
    "earth": "fade", "orbit": "draw", "ring": "draw", "wave": "draw", "pin": "drop", "dot": "pop",
    "body": "fade",
    # universal motion primitives
    "group": "fade", "stack": "draw", "grid": "draw", "plot": "draw", "gauge": "pop",
    "callout": "draw", "code": "draw", "rotor": "pop", "vector": "draw", "image": "pop", "prop": "pop", "pill": "pop", "card": "up", "beam": "fade",
}
HUD_STYLE = {"box": "scan", "stat": "scan", "panel": "scan", "earth": "scan", "item": "scan", "image": "scan"}
DRAW_KINDS = ("ring", "orbit", "wave", "stack", "grid", "plot", "callout", "code", "vector")


def _targets(beat):
    t = beat.get("targets")
    if t is None:
        t = beat.get("target")
    if t is None:
        return []
    return [str(x) for x in (t if isinstance(t, (list, tuple)) else [t])]


def _reveal_obj(sc, o, t, style=None, dur=0.5):
    if style is None:
        style = o.data.get("enter") or (HUD_STYLE.get(o.kind) if sc.theme.look == "hud" else None) or DEFAULT_STYLE.get(o.kind, "up")
    style_map = {"slide_left": "left", "slide_right": "right", "slide_up": "up", "slide_down": "down"}
    style = style_map.get(style, style)
    if o.kind == "code":
        # Lock terminals strictly at scale 1.0 (only fade or progress reveal)
        o.tween("opacity", t, 0.35, 1.0, "out")
        if style in ("draw", "construct"):
            o.tween("progress", t, 0, 0.0, "linear", frm=0.0)
            o.tween("progress", t, max(dur, 0.75), 1.0, "inout")
        if o.shown_at is None:
            o.shown_at = t
        return
    if o.kind == "card" and style == "pop":
        style = "up"
        dur = 0.42
    if style == "scan":
        o.tween("opacity", t, 0.05, 1.0, "out")
        o.tween("scan", t, 0, 0.0, "linear", frm=0.0)
        o.tween("scan", t, 0.9, 1.0, "linear")
    elif style in ("draw", "construct"):
        o.tween("opacity", t, 0.2, 1.0, "out")
        o.tween("progress", t, 0, 0.0, "linear", frm=0.0)
        o.tween("progress", t, max(dur, 0.95), 1.0, "inout")
    elif style == "drop":
        o.tween("opacity", t, 0.15, 1.0, "out")
        o.tween("dy", t, 0, 0, "linear", frm=-170.0)
        o.tween("dy", t, 0.8, 0.0, "bounce")
    elif style == "fade":
        o.tween("opacity", t, 0.55, 1.0, "out")
    else:
        o.tween("opacity", t, dur * 0.7, 1.0, "out")
        if style == "pop":
            o.tween("scale", t, 0, 0.88, "linear", frm=0.88)
            o.tween("scale", t, max(dur, 0.48), 1.0, "back")
        elif style == "zoom_in":
            o.tween("scale", t, 0, 0.80, "linear", frm=0.80)
            o.tween("scale", t, max(dur, 0.55), 1.0, "out")
        elif style in ("up", "down"):
            dist_y = 16.0 if o.kind in ("card", "pill", "stack") else 28.0
            o.tween("dy", t, 0, 0, "linear", frm=dist_y if style == "up" else -dist_y)
            o.tween("dy", t, dur, 0.0, "out")
        elif style in ("left", "right"):
            dist_x = 32.0 if o.kind in ("card", "pill", "stack") else 60.0
            o.tween("dx", t, 0, 0, "linear", frm=-dist_x if style == "right" else dist_x)
            o.tween("dx", t, dur, 0.0, "out")
    if o.shown_at is None:
        o.shown_at = t


def _connect(sc, c, t, beat):
    dur = max(0.45, min(1.0, (beat["end"] - t) * 0.5))
    c.tween("opacity", t, 0.12, 1.0, "out")
    c.tween("progress", t, 0, 0.0, "linear", frm=0.0)
    c.tween("progress", t, dur, 1.0, "inout")
    for end in ("from", "to"):
        e = sc.by_id.get(c.data.get(end))
        if e is not None and e.show != "hidden" and (e.shown_at is None or e.shown_at > t + 0.05):
            sc.warn(f"connector '{c.id}' is drawn at {t:.1f}s but its endpoint '{e.id}' is not on screen yet - reveal '{e.id}' in an earlier beat")
    if c.shown_at is None:
        c.shown_at = t
    return dur


def _unit_point(sc, spec, t):
    """[x, y] in units, or an element id -> pixel point."""
    if isinstance(spec, (list, tuple)) and len(spec) == 2:
        return spec[0] * U, spec[1] * U
    o = sc.by_id.get(str(spec))
    if o is None:
        return None
    return sc.pos(o, t)


def apply_beats(sc, beats):
    last_t = -1.0
    for bi, b in enumerate(beats):
        intent = b.get("intent")
        where = f"beat {bi} ('{(b.get('text') or '')[:40]}...')"
        if intent not in INTENTS:
            sc.err(f"{where}: unknown intent '{intent}'. Valid: {', '.join(INTENTS)}")
            continue
        t = max(0.0, b["anchor"] - LEAD)
        end = b["end"]
        names = _targets(b)

        if intent == "summarize":
            txt = b.get("takeaway")
            if not txt:
                sc.err(f"{where}: summarize needs a 'takeaway' string (the one-line message shown in the banner)")
                continue
            sc.banners += 1
            if sc.banners > 1:
                sc.warn("more than one summarize beat in a scene - only use it once, at the end")
            ban = Obj(f"_banner{sc.banners}", "banner", 960, 930, 1560, 120, z=5, sticky=True, screen=True, text=txt)
            sc.add(ban)
            _reveal_obj(sc, ban, t, "up", 0.55)
            sc.spots.append({"t0": t, "t1": max(t + 0.6, sc.dur - 0.3), "ids": {ban.id}, "focus": False, "dim_others": True})
            last_t = t
            continue

        if intent == "camera":
            if sc.cam is None:
                sc.err(f"{where}: 'camera' only works in the 'scene' template")
                continue
            if any(x.kind == "code" for x in sc.objs):
                # Never zoom scenes containing a terminal
                last_t = t
                continue
            zoom = float(b.get("zoom", 1.0))
            focus = b.get("focus")
            fx, fy = (960.0, 540.0)
            if focus is not None:
                p = _unit_point(sc, focus, t)
                if p is None:
                    sc.err(f"{where}: camera focus '{focus}' must be an element id or [x, y] in units")
                    continue
                fx, fy = p
            dur = float(b.get("duration", 1.4))
            sc.cam.tween("scale", t, dur, zoom, "inout")
            sc.cam.tween("dx", t, dur, fx, "inout")
            sc.cam.tween("dy", t, dur, fy, "inout")
            # auto-reset zoom back to full 16:9 frame after this beat so the next stage is never cropped
            nxt_is_cam = (bi + 1 < len(beats) and beats[bi + 1].get("intent") == "camera")
            if zoom > 1.02 and not b.get("hold", False) and not nxt_is_cam:
                reset_dur = 0.85
                t_reset = max(t + dur + 0.35, min(end - reset_dur, sc.dur - reset_dur - 0.15))
                if t_reset < sc.dur - 0.2:
                    sc.cam.tween("scale", t_reset, reset_dur, 1.0, "inout")
                    sc.cam.tween("dx", t_reset, reset_dur, 960.0, "inout")
                    sc.cam.tween("dy", t_reset, reset_dur, 540.0, "inout")
            last_t = t
            continue

        # ---- resolve targets
        objs = []
        if intent == "step" and not names:
            nxt = None
            for i in sc.step_order:
                cand = sc.resolve(i) or []
                if any(o.shown_at is None for o in cand):
                    nxt = cand
                    break
            if not nxt:
                sc.err(f"{where}: no more items left to step through")
                continue
            objs = nxt
        elif intent == "connect" and not names and b.get("from") and b.get("to"):
            cid = next((o.id for o in sc.objs if o.kind == "connector" and o.data.get("from") == b["from"] and o.data.get("to") == b["to"]), None)
            if cid is None:
                sc.err(f"{where}: no connector from '{b['from']}' to '{b['to']}' is declared in the scene's 'connectors'")
                continue
            objs = [sc.by_id[cid]]
        else:
            if not names:
                sc.err(f"{where}: intent '{intent}' needs a 'target' (known targets: {sc.known_targets()})")
                continue
            for n in names:
                r = sc.resolve(n)
                if r is None:
                    sc.err(f"{where}: target '{n}' not found. Known targets: {sc.known_targets()}")
                else:
                    objs.extend(r)
            if not objs:
                continue

        style = b.get("style")
        if intent in ("reveal", "grow", "step", "compare"):
            for k, o in enumerate(objs):
                tk = t + float(b.get("stagger", 0.14)) * k
                if o.kind == "connector":
                    _connect(sc, o, tk, b)
                    continue
                if intent == "step" and o.kind == "code":
                    # Progressive command reveal & sliding active-line highlight bar inside terminal
                    if o.shown_at is None:
                        _reveal_obj(sc, o, tk, "fade", 0.35)
                    if b.get("visible_lines") is not None:
                        o.data.setdefault("_line_windows", []).append((tk, int(b["visible_lines"])))
                    hl_val = b.get("highlight_lines") if b.get("highlight_lines") is not None else b.get("lines")
                    if hl_val is not None:
                        o.data.setdefault("_hl_windows", []).append((tk, list(hl_val)))
                    continue
                if intent == "step" and o.kind == "stack":
                    if o.shown_at is None:
                        _reveal_obj(sc, o, tk, style, 0.5)
                    wins = o.data.setdefault("_active_windows", [])
                    if b.get("active") is not None:
                        wins.append((tk, b["active"]))
                    else:
                        prev = wins[-1][1] if wins else o.data.get("active", 0)
                        n_ly = max(1, len(o.data.get("layers") or []))
                        nxt = (int(prev) + 1) % n_ly if isinstance(prev, int) else 0
                        wins.append((tk, nxt))
                    continue
                if intent == "step" and o.kind in ("card", "pill") and (b.get("to_style") or b.get("to_label") or b.get("to_sub") or b.get("to_text")):
                    if o.shown_at is None:
                        _reveal_obj(sc, o, tk, style, 0.42)
                    o.data.setdefault("_morphs", []).append({
                        "t": tk, "style": b.get("to_style", o.data.get("style", "good")),
                        "label": b.get("to_label"), "sub": b.get("to_sub"), "text": b.get("to_text"),
                    })
                    continue
                st = style
                if intent == "compare" and st is None:
                    st = "right" if o.id.startswith("l") else "left"
                if o.shown_at is not None and intent != "step":
                    sc.warn(f"{where}: '{o.id}' is already on screen (revealed at {o.shown_at:.1f}s) - use highlight/focus instead of reveal")
                _reveal_obj(sc, o, tk, st, 0.5 if o.kind not in DRAW_KINDS else float(b.get("duration", 1.1)))
            if intent == "step" and getattr(sc, "spotlight_steps", False):
                sc.spots.append({"t0": t + 0.2, "t1": max(t + 0.8, end), "ids": {o.id for o in objs}, "focus": False})

        elif intent == "connect":
            for k, o in enumerate(objs):
                if o.kind != "connector":
                    sc.err(f"{where}: 'connect' target '{o.id}' is not a connector (declare it in 'connectors' and target its id, or use from/to)")
                    continue
                _connect(sc, o, t + 0.2 * k, b)

        elif intent == "flow":
            for o in objs:
                if o.kind != "connector":
                    sc.err(f"{where}: 'flow' target '{o.id}' must be a connector id")
                    continue
                ts = t
                if o.shown_at is None:
                    _connect(sc, o, t, b)
                    ts = t + 0.65
                if b.get("packet"):
                    t1 = min(end - 0.05, ts + 4.0)
                    if t1 - ts < 0.6:
                        t1 = ts + 0.6
                    sc.flows.append({"id": o.id, "t0": ts, "t1": t1, "passes": max(1, round((t1 - ts) / 1.8)),
                                     "packet": b["packet"]})

        elif intent == "stream":
            for o in objs:
                if o.kind != "connector":
                    sc.err(f"{where}: 'stream' target '{o.id}' must be a connector id")
                    continue
                if o.shown_at is None:
                    _connect(sc, o, t, b)
                if b.get("packet"):
                    ts = t + (0.55 if o.shown_at == t else 0.0)
                    t1 = t + float(b["for"]) if b.get("for") else sc.dur - 0.2
                    sc.streams.append({
                        "id": o.id, "t0": ts, "t1": max(ts + 0.8, t1),
                        "speed": float(b.get("speed", 0.55)),
                        "style": b.get("style", o.data.get("style", "accent")),
                        "packet": b["packet"],
                    })

        elif intent in ("highlight", "focus"):
            non_code_ids = set()
            for o in objs:
                if o.shown_at is None and o.show != "hidden":
                    sc.warn(f"{where}: '{o.id}' is highlighted before it was revealed")
                if o.kind == "code":
                    if b.get("visible_lines") is not None:
                        o.data.setdefault("_line_windows", []).append((t, int(b["visible_lines"])))
                    hl_val = b.get("highlight_lines") if b.get("highlight_lines") is not None else b.get("lines")
                    if hl_val is not None:
                        o.data.setdefault("_hl_windows", []).append((t, list(hl_val)))
                    continue
                non_code_ids.add(o.id)
                if o.kind in ("card", "pill") and (b.get("to_style") or b.get("to_label") or b.get("to_sub") or b.get("to_text")):
                    o.data.setdefault("_morphs", []).append({
                        "t": t, "style": b.get("to_style", o.data.get("style", "good")),
                        "label": b.get("to_label"), "sub": b.get("to_sub"), "text": b.get("to_text"),
                    })
            if non_code_ids:
                sc.spots.append({"t0": t, "t1": max(t + 0.7, min(end, sc.dur - 0.3)), "ids": non_code_ids,
                                 "focus": intent == "focus", "dim_others": False})

        elif intent == "count":
            dur = max(0.6, min(1.8, (end - t) * 0.6))
            for k, o in enumerate(objs):
                if o.kind not in ("stat", "bar", "gauge"):
                    sc.err(f"{where}: 'count' target '{o.id}' must be a stat, gauge, or chart bar")
                    continue
                tk = t + 0.12 * k
                if o.shown_at is not None:
                    sc.warn(f"{where}: '{o.id}' was already visible before 'count' - count it on its first appearance")
                _reveal_obj(sc, o, tk, b.get("style") or ("pop" if o.kind in ("stat", "gauge") else "up"), 0.4)
                o.tween("progress", tk, 0, 0.0, "linear", frm=0.0)
                o.tween("progress", tk + 0.05, dur, 1.0, "out")

        elif intent == "orbit":
            for o in objs:
                if not o.orbit:
                    sc.err(f"{where}: '{o.id}' is not on an orbit - give the element \"orbit\": <orbit id> and a \"phase\" (degrees)")
                    continue
                spd = float(b.get("speed", o.data.get("speed", 18.0)))
                t1 = t + float(b["for"]) if b.get("for") else sc.dur
                o.motions.append((t, t1, spd))

        elif intent == "pulse":
            to = b.get("to")
            if to is not None and str(to) not in sc.by_id:
                sc.err(f"{where}: pulse 'to' target '{to}' not found. Known targets: {sc.known_targets()}")
                continue
            for o in objs:
                if o.shown_at is None and o.show != "hidden":
                    sc.warn(f"{where}: '{o.id}' emits a pulse before it was revealed")
                t1 = t + float(b["for"]) if b.get("for") else max(t + 0.8, end - 0.05)
                if b.get("rings", False):
                    sc.emitters.append({"src": o.id, "t0": t, "t1": t1, "gap": float(b.get("gap", 0.6)),
                                        "speed": float(b.get("speed", 3.0)) * U, "to": str(to) if to is not None else None,
                                        "reach_px": float(b.get("reach", 3.2)) * U, "style": b.get("style", "accent")})
                else:
                    if o.kind == "code":
                        continue  # Never pulse/scale a terminal
                    if o.kind in ("card", "pill") and (b.get("to_style") or b.get("to_label") or b.get("to_sub") or b.get("to_text")):
                        o.data.setdefault("_morphs", []).append({
                            "t": t, "style": b.get("to_style", o.data.get("style", "good")),
                            "label": b.get("to_label"), "sub": b.get("to_sub"), "text": b.get("to_text"),
                        })
                    else:
                        sc.spots.append({"t0": t, "t1": min(t1, sc.dur - 0.25), "ids": {o.id}, "focus": False})

        elif intent == "move":
            dest = b.get("to")
            p = _unit_point(sc, dest, t) if dest is not None else None
            if p is None:
                sc.err(f"{where}: 'move' needs \"to\": [x, y] in units or an element id")
                continue
            dur = float(b.get("duration", 1.0))
            for o in objs:
                if o.orbit:
                    sc.err(f"{where}: '{o.id}' rides an orbit; use 'orbit' to move it")
                    continue
                o.tween("dx", t, dur, p[0] - o.x, "inout")
                o.tween("dy", t, dur, p[1] - o.y, "inout")

        elif intent == "swap":
            h_names = b.get("hide", [])
            h_list = [str(x) for x in (h_names if isinstance(h_names, (list, tuple)) else [h_names])] if h_names else []
            hdur = float(b.get("hide_duration", 0.35))
            hidden_ids = set()
            for hn in h_list:
                for ho in (sc.resolve(hn) or []):
                    ho.tween("opacity", t, hdur, 0.0, "out")
                    ho.tween("scale", t, hdur, 0.88, "out")
                    hidden_ids.add(ho.id)
            for co in sc.objs:
                if co.kind == "connector" and (co.data.get("from") in hidden_ids or co.data.get("to") in hidden_ids):
                    co.tween("opacity", t, hdur, 0.0, "out")
            t_in = t + (0.28 if h_list else 0.0)
            stag = float(b.get("stagger", 0.18))
            for k, o in enumerate(objs):
                _reveal_obj(sc, o, t_in + stag * k, style, 0.5 if o.kind not in DRAW_KINDS else float(b.get("duration", 1.0)))

        elif intent == "hide":
            dur = float(b.get("duration", 0.45))
            for o in objs:
                o.tween("opacity", t, dur, 0.0, "out")
                o.tween("scale", t, dur, 0.88, "out")

        elif intent == "rotate":
            ang = float(b.get("angle", 15.0))
            dur = float(b.get("duration", 0.9))
            for o in objs:
                o.tween("rot", t, dur, ang, "inout")

        elif intent == "xray":
            amt = float(b.get("amount", 1.0))
            dur = float(b.get("duration", 0.9))
            for o in objs:
                o.tween("xray", t, dur, amt, "inout")

        if t < last_t - 1e-6:
            sc.warn(f"{where}: starts before the previous beat")
        last_t = t

    # sync every connector so an arrow NEVER draws before both its 'from' and 'to' objects appear
    for c in sc.objs:
        if c.kind != "connector":
            continue
        a = sc.by_id.get(c.data.get("from"))
        b = sc.by_id.get(c.data.get("to"))
        if a is None or b is None:
            continue
        ready_t = max(
            0.0 if a.shown_at is None else float(a.shown_at),
            0.0 if b.shown_at is None else float(b.shown_at),
        )
        c_show = 0.0 if c.shown_at is None else float(c.shown_at)
        if ready_t > c_show + 0.15:
            # Delay arrow reveal to land smoothly 0.25s after both objects are on screen (0.65s draw)
            t_draw = min(ready_t + 0.25, max(0.0, sc.dur - 0.8))
            c.init["opacity"] = 0.0
            c.init["progress"] = 0.0
            c.tw = [tw for tw in c.tw if tw[0] not in ("opacity", "progress", "dy")]
            c.tween("opacity", t_draw, 0.15, 1.0, "out", frm=0.0)
            c.tween("progress", t_draw, 0.0, 0.0, "linear", frm=0.0)
            c.tween("progress", t_draw, 0.65, 1.0, "inout", frm=0.0)
            c.shown_at = t_draw
            # Also delay any flow/stream on this connector so particles don't fly before the arrow exists
            for fl in sc.flows:
                if fl["id"] == c.id and fl["t0"] < t_draw + 0.3:
                    fl["t0"] = t_draw + 0.3
                    fl["t1"] = max(fl["t0"] + 0.8, fl["t1"])
            for st in sc.streams:
                if st["id"] == c.id and st["t0"] < t_draw + 0.3:
                    st["t0"] = t_draw + 0.3
                    st["t1"] = max(st["t0"] + 0.8, st["t1"])

    # every element must become visible somehow
    for o in sc.objs:
        if o.shown_at is None and not o.id.startswith("_") and o.show != "hidden":
            sc.err(f"'{o.id}' is never revealed. Add a beat that reveals/steps/counts/connects it, or set \"show\": \"start\"")
