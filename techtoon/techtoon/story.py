"""Load story.json, work out timing, validate and lint it."""
import json
from pathlib import Path

from . import motion, voice
from .gfx import THEMES

NODES = ("image", "link", "card", "code", "stat", "headline", "terminal", "diagram")
ACTIONS = ("show", "hide", "send", "spotlight", "highlight", "run", "camera")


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
    wpm, gap = meta.get("wpm", 150), meta.get("beat_gap", 0.4)
    out = []
    for n, ch in enumerate(story["chapters"]):
        t, spans = (motion.TRANSITION_TIME if n else 0.5), []
        for i, beat in enumerate(ch["beats"]):
            audio = voice.find(project, ch["id"], i)
            dur = voice.duration(audio) if audio else max(2.2, len(beat["say"].split()) * 60.0 / wpm)
            spans.append((t, t + dur, audio))
            t += dur + gap
        out.append((spans, t + ch.get("hold", 0.6)))
    return out


def validate(story):
    errors, assets = [], story.get("assets", {})
    if story.get("meta", {}).get("theme", "porcelain") not in THEMES:
        errors.append(f"meta.theme must be one of {list(THEMES)}")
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
            if kind == "image" and node.get("asset") not in assets:
                errors.append(f"{where}: unknown asset '{node.get('asset')}'")
            if kind == "diagram":
                if not isinstance(node.get("elements"), list) or not node.get("elements"):
                    errors.append(f"{where}: diagram needs a non-empty elements array")
                allowed = ("rect", "rounded_rect", "ellipse", "circle", "line", "arrow", "polyline", "text")
                for j, element in enumerate(node.get("elements", [])):
                    if not isinstance(element, dict) or element.get("type", "rect") not in allowed:
                        errors.append(f"{where}: invalid diagram element at index {j}")
                    elif element.get("type") == "text" and "text" not in element:
                        errors.append(f"{where}: diagram text element {j} needs text")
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
    return errors


def lint(story):
    """Warnings about things that make a video feel static or cluttered."""
    notes = []
    for ch in story["chapters"]:
        last_cam, shown = None, set()
        for i, beat in enumerate(ch["beats"]):
            cam = beat.get("camera")
            if not beat.get("do") and (cam is None or cam == last_cam):
                notes.append(f"{ch['id']} beat {i}: nothing changes on screen")
            last_cam = cam or last_cam
            for act in beat.get("do", []):
                if "show" in act:
                    shown.add(act["show"])
                if "hide" in act:
                    shown.discard(act["hide"])
            solid = [n for n in ch["nodes"] if n["id"] in shown and n["type"] != "link"]
            if len(solid) > 6:
                notes.append(f"{ch['id']} beat {i}: {len(solid)} objects on screen, consider hiding some")
            if len(beat["say"].split()) > 24:
                notes.append(f"{ch['id']} beat {i}: long narration, split it")
    return notes
