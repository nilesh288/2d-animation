"""Load, validate and time a TechToon story.json project."""
import json
import math
from pathlib import Path

from . import motion, voice
from .gfx import THEMES

NODES = ("image", "link", "card", "code", "stat", "headline", "terminal", "diagram")
ACTIONS = ("show", "hide", "send", "spotlight", "highlight", "run", "camera")
DIAGRAM_ELEMENTS = ("rect", "rounded_rect", "ellipse", "circle", "line", "arrow", "polyline", "text", "symbol")
NATIVE_SYMBOLS = (
    "chip", "cpu", "gpu", "microchip", "memory", "server", "server_rack", "router",
    "monitor", "display", "laptop", "phone", "smartphone", "satellite", "satellite_dish",
    "database", "db", "cloud", "internet_cloud", "globe", "earth", "battery", "speaker",
    "audio_speaker", "headphones", "microphone", "mic", "camera", "webcam", "gear", "cog",
    "motor", "engine", "car", "vehicle", "antenna", "dish", "wifi", "fan", "cooling_fan",
    "packet", "data_packet", "waveform", "signal", "circuit",
)


def _finite_number(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, TypeError, ValueError):
        return False


def load(project):
    path = Path(project) / "story.json"
    if not path.is_file():
        raise SystemExit(f"No story.json in {project}")
    try:
        story = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{path}: line {exc.lineno}, column {exc.colno}: {exc.msg}")
    if not isinstance(story, dict):
        raise SystemExit(f"{path}: top-level JSON value must be an object")
    return story


def timeline(project, story):
    """Per chapter: ([(start, end, audio_or_None) per beat], length)."""
    meta = story.get("meta", {})
    wpm, gap = meta.get("wpm", 150), meta.get("beat_gap", 0.4)
    out = []
    for index, chapter in enumerate(story["chapters"]):
        t, spans = (motion.TRANSITION_TIME if index else 0.5), []
        for beat_index, beat in enumerate(chapter["beats"]):
            audio_path = voice.find(project, chapter["id"], beat_index)
            duration = voice.duration(audio_path) if audio_path else max(
                2.2, len(beat["say"].split()) * 60.0 / wpm
            )
            spans.append((t, t + duration, audio_path))
            t += duration + gap
        out.append((spans, t + chapter.get("hold", 0.6)))
    return out


def validate(story):
    errors = []
    if not isinstance(story, dict):
        return ["story must be a JSON object"]
    meta = story.get("meta", {})
    assets = story.get("assets", {})
    chapters = story.get("chapters")
    if not isinstance(meta, dict):
        errors.append("meta must be an object")
        meta = {}
    if not isinstance(assets, dict):
        errors.append("assets must be an object")
        assets = {}
    theme = meta.get("theme", "porcelain")
    if not isinstance(theme, str) or theme not in THEMES:
        errors.append(f"meta.theme must be one of {list(THEMES)}")
    for key, default, minimum, inclusive in (
        ("wpm", 150, 1, True), ("beat_gap", 0.4, 0, True),
    ):
        value = meta.get(key, default)
        if not _finite_number(value) or (value < minimum if inclusive else value <= minimum):
            errors.append(f"meta.{key} must be a finite number >= {minimum}")
    fps = meta.get("fps", 30)
    if not isinstance(fps, int) or isinstance(fps, bool) or not 1 <= fps <= 60:
        errors.append("meta.fps must be an integer from 1 to 60")

    for asset_id, asset in assets.items():
        if not isinstance(asset, dict):
            errors.append(f"asset {asset_id}: definition must be an object")
            continue
        if asset.get("kind") not in ("object", "plate"):
            errors.append(f"asset {asset_id}: kind must be object or plate")
        if asset.get("source", "native") not in ("native", "flow"):
            errors.append(f"asset {asset_id}: source must be native or flow")
        if asset.get("source", "native") == "flow" and not asset.get("prompt"):
            errors.append(f"asset {asset_id}: Flow fallback needs a prompt")
        if asset.get("key", "green") not in ("green", "magenta", "white"):
            errors.append(f"asset {asset_id}: key must be green, magenta or white")

    if not isinstance(chapters, list) or not chapters:
        return errors + ["story.chapters must be a non-empty array"]
    chapter_ids = [c.get("id") for c in chapters if isinstance(c, dict)]
    if len(chapter_ids) != len(chapters):
        errors.append("every chapter must be an object")
    valid_chapter_ids = [value for value in chapter_ids if isinstance(value, str) and value]
    if len(valid_chapter_ids) != len(chapter_ids) or len(set(valid_chapter_ids)) != len(valid_chapter_ids):
        errors.append("chapter ids must be present, non-empty strings and unique")

    for chapter in chapters:
        if not isinstance(chapter, dict):
            continue
        cid = chapter.get("id", "?")
        nodes_list = chapter.get("nodes", [])
        beats = chapter.get("beats", [])
        if not isinstance(nodes_list, list):
            errors.append(f"{cid}: nodes must be an array")
            nodes_list = []
        if not isinstance(beats, list) or not beats:
            errors.append(f"{cid}: needs at least one beat")
            beats = []
        if chapter.get("plate") and (not isinstance(chapter["plate"], str) or chapter["plate"] not in assets):
            errors.append(f"{cid}: unknown plate '{chapter['plate']}'")
        if chapter.get("transition", "auto") not in ["auto"] + motion.TRANSITIONS:
            errors.append(f"{cid}: transition must be auto or one of {motion.TRANSITIONS}")
        if "hold" in chapter and (not _finite_number(chapter["hold"]) or chapter["hold"] < 0):
            errors.append(f"{cid}: hold must be a finite non-negative number")

        nodes = {}
        for node in nodes_list:
            if not isinstance(node, dict):
                errors.append(f"{cid}: every node must be an object")
                continue
            nid, kind = node.get("id"), node.get("type")
            where = f"{cid}.{nid}"
            if not isinstance(nid, str) or not nid or nid in nodes:
                errors.append(f"{cid}: node ids must be present and unique ({nid})")
                continue
            nodes[nid] = node
            if kind not in NODES:
                errors.append(f"{where}: unknown type '{kind}'")
                continue
            if kind == "image" and (not isinstance(node.get("asset"), str) or node.get("asset") not in assets):
                errors.append(f"{where}: unknown asset '{node.get('asset')}'")
            if kind not in ("link", "headline"):
                point = node.get("at")
                if not isinstance(point, (list, tuple)) or len(point) != 2 or not all(_finite_number(v) for v in point):
                    errors.append(f"{where}: at must contain two finite numeric coordinates")
            if node.get("enter", "auto") not in ["auto"] + list(motion.ENTRANCES):
                errors.append(f"{where}: enter must be auto or one of {list(motion.ENTRANCES)}")
            required = {"link": ("from", "to"), "card": ("title",), "code": ("text",),
                        "stat": ("value",), "headline": ("text",)}.get(kind, ())
            for field in required:
                if field not in node:
                    errors.append(f"{where}: needs '{field}'")
            if kind == "diagram":
                for dim in ("width", "height"):
                    value = node.get(dim)
                    if not _finite_number(value) or value <= 0:
                        errors.append(f"{where}: diagram {dim} must be a finite positive number")
                elements = node.get("elements")
                if not isinstance(elements, list) or not elements:
                    errors.append(f"{where}: diagram needs a non-empty elements array")
                    elements = []
                for index, element in enumerate(elements):
                    label = f"{where}.elements[{index}]"
                    if not isinstance(element, dict):
                        errors.append(f"{label}: element must be an object")
                        continue
                    element_type = element.get("type", "rect")
                    if element_type not in DIAGRAM_ELEMENTS:
                        errors.append(f"{label}: unsupported element type '{element_type}'")
                    if element_type == "symbol" and element.get("name") not in NATIVE_SYMBOLS:
                        errors.append(f"{label}: unsupported native symbol '{element.get('name')}'")
                    if element_type == "text" and not isinstance(element.get("text"), str):
                        errors.append(f"{label}: text element needs a string text field")
                    if "sync_word" in element and (not isinstance(element["sync_word"], str) or not element["sync_word"].strip()):
                        errors.append(f"{label}: sync_word must be a non-empty string")
                    if element_type in ("line", "arrow", "polyline"):
                        points = element.get("points")
                        if not isinstance(points, list) or len(points) < 2 or any(
                            not isinstance(p, (list, tuple)) or len(p) != 2 or not all(_finite_number(v) for v in p)
                            for p in points
                        ):
                            errors.append(f"{label}: points must contain at least two finite [x, y] pairs")
                    for field in ("x", "y", "w", "h", "r", "start", "duration", "font_size", "word_delay", "stroke_width", "sync_offset"):
                        if field in element and not _finite_number(element[field]):
                            errors.append(f"{label}: {field} must be finite numeric")
                    duration_value = element.get("duration", 0.45)
                    delay_value = element.get("word_delay", 0.12)
                    if _finite_number(duration_value) and duration_value <= 0:
                        errors.append(f"{label}: duration must be positive")
                    if _finite_number(delay_value) and delay_value <= 0:
                        errors.append(f"{label}: word_delay must be positive")

        for node in nodes.values():
            if node.get("type") == "link":
                for endpoint in ("from", "to"):
                    target = nodes.get(node.get(endpoint))
                    if not target or target.get("type") == "link" or "at" not in target:
                        errors.append(f"{cid}.{node['id']}: '{endpoint}' must name a placed non-link node")

        for beat_index, beat in enumerate(beats):
            if not isinstance(beat, dict):
                errors.append(f"{cid} beat {beat_index}: beat must be an object")
                continue
            if not isinstance(beat.get("say"), str) or not beat["say"].strip():
                errors.append(f"{cid} beat {beat_index}: missing non-empty 'say'")
            camera = beat.get("camera") or {}
            if not isinstance(camera, dict):
                errors.append(f"{cid} beat {beat_index}: camera must be an object")
                camera = {}
            focus = camera.get("focus", "all")
            if focus != "all":
                if not isinstance(focus, list):
                    errors.append(f"{cid} beat {beat_index}: camera focus must be 'all' or an array")
                else:
                    errors += [f"{cid} beat {beat_index}: camera focus on unknown node '{f}'"
                               for f in focus if not isinstance(f, str) or f not in nodes or "at" not in nodes[f]]
            actions = beat.get("do", [])
            if not isinstance(actions, list):
                errors.append(f"{cid} beat {beat_index}: do must be an array")
                continue
            for action_index, action in enumerate(actions):
                where = f"{cid} beat {beat_index} action {action_index}"
                if not isinstance(action, dict):
                    errors.append(f"{where}: action must be an object")
                    continue
                names = [key for key in ACTIONS if key in action]
                if len(names) != 1:
                    errors.append(f"{where}: each action needs exactly one of {ACTIONS}")
                    continue
                verb = names[0]
                if verb == "camera":
                    cam = action[verb]
                    if not isinstance(cam, dict):
                        errors.append(f"{where}: camera action must be an object")
                        continue
                    focus = cam.get("focus", "all")
                    if focus != "all" and (not isinstance(focus, list) or any(not isinstance(f, str) or f not in nodes or "at" not in nodes[f] for f in focus)):
                        errors.append(f"{where}: camera focus must reference placed nodes")
                    continue
                target_value = action[verb]
                targets = target_value if isinstance(target_value, list) else [target_value]
                if verb != "spotlight" and (len(targets) != 1 or not isinstance(target_value, str)):
                    errors.append(f"{where}: {verb} must name exactly one node")
                for target in targets:
                    if not isinstance(target, str) or target not in nodes:
                        errors.append(f"{where}: {verb} unknown node '{target}'")
                    elif verb == "run" and (nodes[target].get("type") != "terminal" or "text" not in action):
                        errors.append(f"{where}: run needs a terminal node and 'text'")
                    elif verb == "send" and nodes[target].get("type") != "link":
                        errors.append(f"{where}: send needs a link, got '{target}'")
                for field in ("delay", "pos", "time"):
                    if field in action and (not _finite_number(action[field]) or action[field] < 0):
                        errors.append(f"{where}: {field} must be a finite non-negative number")
                if "pos" in action and action["pos"] > 1:
                    errors.append(f"{where}: pos must be between 0 and 1")
    return errors


def lint(story):
    """Warnings about things that make a video feel static or cluttered."""
    notes = []
    for chapter in story["chapters"]:
        last_cam, shown = None, set()
        for index, beat in enumerate(chapter["beats"]):
            cam = beat.get("camera")
            if not beat.get("do") and (cam is None or cam == last_cam):
                notes.append(f"{chapter['id']} beat {index}: nothing changes on screen")
            last_cam = cam or last_cam
            for action in beat.get("do", []):
                if "show" in action:
                    shown.add(action["show"])
                if "hide" in action:
                    shown.discard(action["hide"])
            solid = [n for n in chapter["nodes"] if n["id"] in shown and n["type"] != "link"]
            if len(solid) > 6:
                notes.append(f"{chapter['id']} beat {index}: {len(solid)} objects on screen, consider hiding some")
            if len(beat["say"].split()) > 24:
                notes.append(f"{chapter['id']} beat {index}: long narration, split it")
    return notes
