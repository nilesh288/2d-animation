"""World-space bounding boxes, camera framing helpers and collision checks."""
import math
from pathlib import Path

from PIL import Image

from . import images, props as P
from .gfx import SS, font, wrap

W, H = 1920, 1080


def _aspect_ratio(spec, project=None, aid=None):
    if project and aid:
        path = Path(project) / "assets" / f"{aid}.png"
        if path.is_file():
            try:
                im = images.matte(Image.open(path))
                if im.height > 0:
                    return im.width / im.height
            except Exception:
                pass
    raw = str((spec or {}).get("aspect", "1:1"))
    if ":" in raw:
        parts = raw.split(":", 1)
        try:
            a, b = float(parts[0]), float(parts[1])
            if a > 0 and b > 0:
                return a / b
        except ValueError:
            pass
    return 1.0


def node_box(n, assets=None, font_path=None, project=None):
    """World-space (x0, y0, x1, y1) box of a placed node (None for links and headlines)."""
    if "at" not in n or n.get("type") in ("link", "headline"):
        return None
    x, y = float(n["at"][0]), float(n["at"][1])
    t = n["type"]
    if t == "prop":
        w0, h0 = P.design_size(n["kind"], n.get("state") or {})
        size = float(n.get("size", 360))
        w, h = size * w0 / max(1.0, h0), size
    elif t == "image":
        aid = n.get("asset")
        h = float(n.get("size", 360))
        w = h * _aspect_ratio((assets or {}).get(aid), project=project, aid=aid)
    elif t == "card":
        w = float(n.get("width", 520))
        f = font(int(40 * SS), "bold", font_path)
        g = font(int(29 * SS), "regular", font_path)
        title = wrap(n["title"], f, (w - 76) * SS)
        body = [wrap(line, g, (w - 112) * SS) for line in n.get("lines", [])]
        h = 56.0 + 52.0 * len(title) + sum(18.0 + 40.0 * len(r) for r in body) + (16.0 if body else 0.0)
    elif t == "code":
        f = font(int(28 * SS), "mono")
        lines = n["text"].split("\n")
        auto_w = max((f.getlength(line) for line in lines), default=0.0) / SS + 84.0
        w = max(float(n.get("width") or 0.0), auto_w)
        h = 92.0 + 44.0 * len(lines)
    elif t == "terminal":
        w = float(n.get("width", 1040))
        rows = int(n.get("rows", 11))
        h = 96.0 + 42.0 * rows
    elif t == "stat":
        f = font(int(96 * SS), "bold", font_path)
        g = font(int(30 * SS), "regular", font_path)
        full = f"{n.get('prefix', '')}{n['value']}{n.get('suffix', '')}"
        cap = n.get("caption", "")
        w = max(f.getlength(full), g.getlength(cap)) / SS + 90.0
        h = 210.0
    else:
        w, h = 420.0, 230.0
    extra = (130.0 if n.get("sublabel") else 95.0) if (n.get("label") and t in ("image", "prop")) else 0.0
    return x - w / 2, y - h / 2, x + w / 2, y + h / 2 + extra


def camera_view(nodes, cam, captions=False, boxes=None):
    """Return (cx, cy, zoom) the camera settles on for `cam`."""
    if not cam:
        return W / 2, H / 2, 1.0
    box_map = boxes if boxes is not None else {i: node_box(n) for i, n in nodes.items() if node_box(n)}
    ids = cam.get("focus", "all")
    ids = list(box_map) if ids == "all" else [i for i in ids if i in box_map]
    bxs = [box_map[i] for i in ids if box_map.get(i)]
    if not bxs:
        return W / 2, H / 2, 1.0
    x0, y0 = min(b[0] for b in bxs), min(b[1] for b in bxs)
    x1, y1 = max(b[2] for b in bxs), max(b[3] for b in bxs)
    h_frac = 0.68 if captions else 0.78
    z = min(W * 0.86 / max(1.0, x1 - x0), H * h_frac / max(1.0, y1 - y0), cam.get("max_zoom", 1.35))
    z *= cam.get("zoom", 1.0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + ((30.0 / z) if captions else 0.0)
    return cx, cy, z


def frame_for(nodes, cam, captions=False, boxes=None):
    """(world-space frame box, zoom) the camera settles on for this camera dict."""
    box_map = boxes if boxes is not None else {i: node_box(n) for i, n in nodes.items() if node_box(n)}
    ids = cam.get("focus", "all") if cam else "all"
    ids = list(box_map) if ids == "all" else [i for i in ids if i in box_map]
    if not any(box_map.get(i) for i in ids):
        return None, 1.0
    cx, cy, z = camera_view(nodes, cam, captions=captions, boxes=box_map)
    return (cx - W / 2 / z, cy - H / 2 / z, cx + W / 2 / z, cy + H / 2 / z), z


def project_box(box, cam_state):
    """Project a world-space box into 1920x1080 screen-space (sx0, sy0, sx1, sy1)."""
    cx, cy, z = cam_state
    x0, y0, x1, y1 = box
    return (
        (x0 - cx) * z + W / 2,
        (y0 - cy) * z + H / 2,
        (x1 - cx) * z + W / 2,
        (y1 - cy) * z + H / 2,
    )


def box_gap(a, b):
    """Clear Euclidean edge-to-edge gap in world pixels between two axis-aligned boxes."""
    dx = max(0.0, max(a[0], b[0]) - min(a[2], b[2]))
    dy = max(0.0, max(a[1], b[1]) - min(a[3], b[3]))
    return math.hypot(dx, dy)


def headline_overlaps(headline_node, node_world_box, cam_state=None):
    """True if a visible node's top edge enters the headline's vertical zone [y-60, y+70]."""
    hy = float(headline_node.get("y", 118))
    z_top, z_bot = hy - 60.0, hy + 70.0
    if cam_state is not None:
        sx0, sy0, sx1, sy1 = project_box(node_world_box, cam_state)
        if sx1 <= 0 or sx0 >= W:
            return False
    else:
        _, sy0, _, sy1 = node_world_box
    return (z_top <= sy0 <= z_bot) or (sy0 < z_top and sy1 > z_top)


def box_overlap(a, b):
    """(ox, oy) intersection size in world pixels between two axis-aligned boxes."""
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])), max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def cropped(nodes, shown, cam, captions=False, tol=6, boxes=None):
    """Ids of shown nodes that the camera frame cuts through (partly visible, partly not)."""
    if not cam or cam.get("focus", "all") == "all":
        return []
    box_map = boxes if boxes is not None else {i: node_box(n) for i, n in nodes.items() if node_box(n)}
    frame, _ = frame_for(nodes, cam, captions, boxes=box_map)
    if frame is None:
        return []
    focus = set(cam["focus"])
    out = []
    for nid in shown:
        b = box_map.get(nid)
        if not b or nid in focus:
            continue
        overlaps = b[0] < frame[2] and b[2] > frame[0] and b[1] < frame[3] and b[3] > frame[1]
        inside = b[0] >= frame[0] - tol and b[2] <= frame[2] + tol and b[1] >= frame[1] - tol and b[3] <= frame[3] + tol
        if overlaps and not inside:
            out.append(nid)
    return out
