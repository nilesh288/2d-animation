"""Load story.json, work out timing, validate and lint it."""
import json
from pathlib import Path

from . import motion, voice
from .gfx import SS, THEMES, font
from . import framing as FR
from . import props as P

NODES = ("image", "prop", "link", "card", "code", "stat", "headline", "terminal")
ACTIONS = ("show", "hide", "send", "spotlight", "highlight", "run", "camera", "set", "play")
PLAYS = ("pop", "shake", "bounce")
FOCUS_STYLES = ("dim", "none", "blur")
HL_STYLES = ("glow", "brackets", "pop", "ring")


def load(project):
    path = Path(project) / "story.json"
    if not path.is_file():
        raise SystemExit(f"No story.json in {project}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"{path}: line {e.lineno}, column {e.colno}: {e.msg}")


def timeline(project, story):
    """Per chapter: ([(start, end, audio_or_None) per beat], length)."""
    meta = story.get("meta", {})
    wpm, gap = meta.get("wpm", 150), meta.get("beat_gap", 0.22)
    out = []
    for n, ch in enumerate(story["chapters"]):
        t, spans = (motion.TRANSITION_TIME if n else 0.5), []
        beats = ch["beats"]
        for i, beat in enumerate(beats):
            audio = voice.find(project, ch["id"], i)
            dur = voice.duration(audio) if audio else max(2.2, len(beat["say"].split()) * 60.0 / wpm)
            spans.append((t, t + dur, audio))
            t += dur + (gap if i < len(beats) - 1 else 0.0)
        out.append((spans, t + ch.get("hold", 0.40)))
    return out


def validate(story):
    errors, assets = [], story.get("assets", {})
    if story.get("meta", {}).get("theme", "porcelain") not in THEMES:
        errors.append(f"meta.theme must be one of {list(THEMES)}")
    meta = story.get("meta", {})
    if meta.get("focus_style", "dim") not in FOCUS_STYLES:
        errors.append(f"meta.focus_style must be one of {FOCUS_STYLES}")
    if meta.get("highlight_style", "glow") not in HL_STYLES:
        errors.append(f"meta.highlight_style must be one of {HL_STYLES}")
    for aid, a in assets.items():
        if a.get("kind") not in ("object", "plate"):
            errors.append(f"asset {aid}: kind must be object or plate")
        if not a.get("prompt"):
            errors.append(f"asset {aid}: missing prompt")
        if a.get("key", "green") not in ("green", "magenta", "white"):
            errors.append(f"asset {aid}: key must be green, magenta or white")
    if not story.get("chapters"):
        return errors + ["story has no chapters"]
    chapter_ids = [c.get("id") for c in story["chapters"]]
    if len(set(chapter_ids)) != len(chapter_ids) or not all(chapter_ids):
        errors.append("chapter ids must be present and unique")
    for ch in story["chapters"]:
        cid = ch.get("id", "?")
        nodes = {}
        if ch.get("plate") and ch["plate"] not in assets:
            errors.append(f"{cid}: unknown plate '{ch['plate']}'")
        if ch.get("transition", "auto") not in ["auto"] + motion.TRANSITIONS:
            errors.append(f"{cid}: transition must be auto or one of {motion.TRANSITIONS}")
        for node in ch.get("nodes", []):
            nid, kind = node.get("id"), node.get("type")
            where = f"{cid}.{nid}"
            if not nid or nid in nodes:
                errors.append(f"{cid}: node ids must be present and unique ({nid})")
            nodes[nid] = node
            if kind not in NODES:
                errors.append(f"{where}: unknown type '{kind}'")
                continue
            if kind == "prop":
                if node.get("kind") not in P.KINDS:
                    errors.append(f"{where}: prop kind must be one of {P.KINDS}")
                if not isinstance(node.get("state", {}), dict):
                    errors.append(f"{where}: state must be an object")
            if kind == "image" and node.get("asset") not in assets:
                errors.append(f"{where}: unknown asset '{node.get('asset')}'")
            if kind not in ("link", "headline") and "at" not in node:
                errors.append(f"{where}: needs 'at': [x, y]")
            required = {"link": ("from", "to"), "card": ("title",), "code": ("text",),
                        "stat": ("value",), "headline": ("text",)}.get(kind, ())
            errors += [f"{where}: needs '{k}'" for k in required if k not in node]
            if node.get("enter", "auto") not in ["auto"] + list(motion.ENTRANCES):
                errors.append(f"{where}: enter must be auto or one of {list(motion.ENTRANCES)}")
        for node in nodes.values():
            if node.get("type") == "link":
                for end in ("from", "to"):
                    target = nodes.get(node.get(end))
                    if not target or "at" not in target:
                        errors.append(f"{cid}.{node['id']}: '{end}' must name a placed node")
        if not ch.get("beats"):
            errors.append(f"{cid}: needs at least one beat")
        for i, beat in enumerate(ch.get("beats", [])):
            if not beat.get("say"):
                errors.append(f"{cid} beat {i}: missing 'say'")
            focus = beat.get("camera", {}).get("focus", "all")
            if focus != "all":
                errors += [f"{cid} beat {i}: camera focus on unknown node '{f}'" for f in focus
                           if f not in nodes or "at" not in nodes[f]]
            for act in beat.get("do", []):
                names = [k for k in ACTIONS if k in act]
                if len(names) != 1:
                    errors.append(f"{cid} beat {i}: each action needs exactly one of {ACTIONS}")
                    continue
                verb = names[0]
                if verb == "camera":
                    focus = act[verb].get("focus", "all")
                    if focus != "all":
                        errors += [f"{cid} beat {i}: camera focus on unknown node '{f}'" for f in focus
                                   if f not in nodes or "at" not in nodes[f]]
                    continue
                targets = act[verb] if isinstance(act[verb], list) else [act[verb]]
                for t in targets:
                    if t not in nodes:
                        errors.append(f"{cid} beat {i}: {verb} unknown node '{t}'")
                    elif verb == "run" and (nodes[t].get("type") != "terminal" or "text" not in act):
                        errors.append(f"{cid} beat {i}: run needs a terminal node and 'text'")
                    elif verb == "send" and nodes[t].get("type") != "link":
                        errors.append(f"{cid} beat {i}: send needs a link, got '{t}'")
                    elif verb == "set" and (nodes[t].get("type") != "prop" or not isinstance(act.get("state"), dict)):
                        errors.append(f"{cid} beat {i}: set needs a prop node and a 'state' object")
                    elif verb == "highlight" and act.get("style", "glow") not in HL_STYLES:
                        errors.append(f"{cid} beat {i}: highlight style must be one of {HL_STYLES}")
                    elif verb == "play" and (nodes[t].get("type") != "prop" or act.get("anim") not in PLAYS):
                        errors.append(f"{cid} beat {i}: play needs a prop node and anim in {PLAYS}")
    return errors


def lint(story, project=None):
    """Warnings about things that make a video feel static, cluttered or glitchy."""
    notes = []
    meta = story.get("meta") or {}
    wpm = float(meta.get("wpm", 150))
    captions = bool(meta.get("captions", False))
    assets = story.get("assets", {})
    REAL = ("show", "hide", "send", "run", "set", "play")
    for ch in story["chapters"]:
        last_cam, shown = None, set()
        nodes = {n["id"]: n for n in ch["nodes"]}
        links = [n for n in ch["nodes"] if n["type"] == "link"]
        labeled_sends = {
            a["send"] for b in ch["beats"] for a in b.get("do", [])
            if a.get("send") and a.get("label")
        }
        # Semantic object-presentation checks (encourage dedicated 2D props over generic placeholders)
        prop_hints = (
            ("parent", "parent"), ("child", "child"), ("worker", "child"),
            ("zombie", "zombie"), ("defunct", "zombie"),
            ("pipe", "pipe"), ("fifo", "pipe"),
            ("exponential", "fork_tree"), ("fork tree", "fork_tree"),
        )
        for n in ch["nodes"]:
            if n["type"] == "prop" and n["kind"] in ("server", "rack", "desktop"):
                txt = f"{n.get('label', '')} {n.get('sublabel', '')}".lower()
                for kw, suggested in prop_hints:
                    if kw in txt:
                        notes.append(
                            f"{ch['id']}.{n['id']}: prop '{n['kind']}' represents '{kw}' "
                            f"({n.get('label', '')}); use dedicated prop kind '{suggested}' instead"
                        )
                        break
        boxes = {}
        for n in ch["nodes"]:
            b = FR.node_box(n, assets=assets, font_path=meta.get("font"), project=project)
            if b is not None:
                boxes[n["id"]] = b
        for l in links:
            bend = l.get("bend", 0)
            if bend and 0 < abs(bend) < 5:
                notes.append(
                    f"{ch['id']}.{l['id']}: fractional bend={bend} (0 < |bend| < 5); "
                    "curve() expects world pixels such as -65"
                )
            ba, bb = boxes.get(l["from"]), boxes.get(l["to"])
            if ba and bb:
                gap = FR.box_gap(ba, bb)
                pa, pb = nodes[l["from"]]["at"], nodes[l["to"]]["at"]
                steep = abs(pb[0] - pa[0]) < abs(pb[1] - pa[1]) * 0.9
                has_lbl = bool(l.get("label") or l["id"] in labeled_sends)
                min_gap = 80.0 if (steep and has_lbl) else 60.0
                if gap < min_gap:
                    notes.append(
                        f"{ch['id']}.{l['id']}: link shaft clearance between '{l['from']}' and '{l['to']}' "
                        f"is {gap:.0f}px (< {min_gap:.0f}px); space connected nodes further apart"
                    )
        prev_view = None
        cur_cam = None
        for i, beat in enumerate(ch["beats"]):
            tag = f"{ch['id']} beat {i}"
            cam = beat.get("camera")
            acts = beat.get("do", [])
            if not acts and (cam is None or cam == last_cam):
                notes.append(f"{tag}: nothing changes on screen")
            real = sum(1 for a in acts if any(k in a for k in REAL))
            cam_moves = cam is not None and cam != last_cam
            if acts and not real and not cam_moves:
                notes.append(f"{tag}: only highlight/spotlight, no real change (show, hide, send, run or camera move)")
            last_cam = cam or last_cam
            spot_ids = None
            for act in acts:
                if "show" in act:
                    shown.add(act["show"])
                if "hide" in act:
                    shown.discard(act["hide"])
                if act.get("send") and act.get("reverse"):
                    notes.append(
                        f"{tag}: send on '{act['send']}' uses reverse=true; "
                        "define two separate opposite-direction links (bend: -65) instead"
                    )
                if "spotlight" in act:
                    val = act["spotlight"]
                    spot_ids = set(val if isinstance(val, list) else [val])
                if "run" in act:
                    tnode = nodes.get(act["run"], {})
                    tw = float(tnode.get("width", 1040))
                    usable = tw - 68.0
                    mf = font(int(27 * SS), "mono")
                    for line in str(act.get("text", "")).split("\n"):
                        if line == "clear":
                            continue
                        lw = mf.getlength(line) / SS
                        if lw > usable:
                            notes.append(
                                f"{tag}: terminal '{act['run']}' line overflows width={tw:.0f} "
                                f"({lw:.0f}px > {usable:.0f}px): {line[:48]}"
                            )
            if spot_ids is not None:
                for act in acts:
                    for verb in ("show", "highlight"):
                        if verb in act:
                            targets = act[verb] if isinstance(act[verb], list) else [act[verb]]
                            for t in targets:
                                ntype = nodes.get(t, {}).get("type")
                                if ntype in ("card", "code", "stat") and t not in spot_ids:
                                    verb_label = "shown" if verb == "show" else "highlighted"
                                    notes.append(
                                        f"{tag}: '{t}' ({ntype}) is {verb_label} during spotlight but omitted from "
                                        "spotlight list (readable text will be dimmed)"
                                    )
            remaining_solid = [n["id"] for n in ch["nodes"] if n["id"] in shown and n["type"] != "link"]
            if remaining_solid:
                for act in acts:
                    if "hide" in act and "pos" in act and 0.2 <= float(act["pos"]) <= 0.9:
                        notes.append(
                            f"{tag}: mid-beat hide on '{act['hide']}' (pos={act['pos']}) while sibling nodes "
                            "remain visible; clear superseded nodes together at beat start without pos"
                        )
            cur_cam = cam or cur_cam
            for nid in FR.cropped(nodes, [x for x in shown if nodes.get(x, {}).get("type") != "link"], cur_cam, captions, boxes=boxes):
                notes.append(f"{tag}: '{nid}' is cut by the frame edge (approx.), hide it, move it, or add it to the camera focus")
            solid = [n for n in ch["nodes"] if n["id"] in shown and n["type"] != "link"]
            if len(solid) > 6:
                notes.append(f"{tag}: {len(solid)} objects on screen, consider hiding some")
            placed_solid = [n for n in solid if n["id"] in boxes]
            for idx_a in range(len(placed_solid)):
                na = placed_solid[idx_a]
                ba = boxes[na["id"]]
                for idx_b in range(idx_a + 1, len(placed_solid)):
                    nb = placed_solid[idx_b]
                    ox, oy = FR.box_overlap(ba, boxes[nb["id"]])
                    if ox > 14.0 and oy > 14.0:
                        notes.append(
                            f"{tag}: '{na['id']}' and '{nb['id']}' overlap ({ox:.0f}x{oy:.0f}px); increase spacing"
                        )
            vis_hls = [n for n in solid if n["type"] == "headline"]
            if vis_hls:
                cam_state = FR.camera_view(nodes, cur_cam, captions=captions, boxes=boxes)
                for hl in vis_hls:
                    for n in solid:
                        if n["type"] == "headline" or n["id"] not in boxes:
                            continue
                        if FR.headline_overlaps(hl, boxes[n["id"]], cam_state):
                            notes.append(
                                f"{tag}: node '{n['id']}' collides with headline '{hl['id']}' "
                                f"vertical zone (y={hl.get('y', 118)})"
                            )
            words = len(beat["say"].split())
            if words > 24:
                notes.append(f"{tag}: long narration, split it")
            est = max(2.2, words * 60.0 / wpm)
            if est > 6.0:
                notes.append(f"{tag}: about {est:.1f}s of narration on one beat (keep it under 6s)")
            elif est >= 4.5 and real + (1 if cam_moves else 0) < 2:
                notes.append(f"{tag}: about {est:.1f}s with only one change, add a second at pos 0.4 to 0.7")
            for l in links:
                if l["id"] in shown:
                    gone = [e for e in (l["from"], l["to"]) if e in nodes and e not in shown]
                    if gone:
                        notes.append(f"{tag}: link '{l['id']}' is still visible but node '{gone[0]}' is hidden (hide the link too)")
            view = (frozenset(shown), json.dumps(cam, sort_keys=True) if cam else None)
            if prev_view is not None and view == prev_view and not any("send" in a or "run" in a for a in acts):
                notes.append(f"{tag}: same picture and camera as the previous beat")
            prev_view = view
    return notes
