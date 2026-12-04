"""Geometry helpers shared by templates and the scene graph."""
import math


class P:
    """Lightweight positioned proxy used to route connectors between moving objects."""
    def __init__(self, x, y, w, h, kind, data):
        self.x, self.y, self.w, self.h, self.kind, self.data = x, y, w, h, kind, data


def is_round(o):
    return o.kind == "node" or bool(o.data.get("round"))


def edge_point(o, dx, dy, pad=10.0):
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    if is_round(o):
        r = max(o.w, o.h) / 2 + pad if o.kind != "node" else min(o.w, o.h) / 2 + pad
        return o.x + ux * r, o.y + uy * r
    hw, hh = o.w / 2 + pad, o.h / 2 + pad
    tx = hw / abs(ux) if abs(ux) > 1e-6 else 1e9
    ty = hh / abs(uy) if abs(uy) > 1e-6 else 1e9
    t = min(tx, ty)
    return o.x + ux * t, o.y + uy * t


def _round_elbow(pts, r=14.0):
    """Turn sharp 90-degree elbow bends into smooth rounded-corner polyline points."""
    if len(pts) < 3:
        return pts
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        p_prev, p_cur, p_next = pts[i - 1], pts[i], pts[i + 1]
        d1 = math.hypot(p_cur[0] - p_prev[0], p_cur[1] - p_prev[1])
        d2 = math.hypot(p_next[0] - p_cur[0], p_next[1] - p_cur[1])
        ru = min(r, d1 * 0.45, d2 * 0.45)
        if ru < 2.0:
            out.append(p_cur)
            continue
        a = (p_cur[0] - (p_cur[0] - p_prev[0]) / d1 * ru, p_cur[1] - (p_cur[1] - p_prev[1]) / d1 * ru)
        b = (p_cur[0] + (p_next[0] - p_cur[0]) / d2 * ru, p_cur[1] + (p_next[1] - p_cur[1]) / d2 * ru)
        for k in range(5):
            u = k / 4.0
            inv = 1.0 - u
            out.append((
                inv * inv * a[0] + 2.0 * inv * u * p_cur[0] + u * u * b[0],
                inv * inv * a[1] + 2.0 * inv * u * p_cur[1] + u * u * b[1],
            ))
    out.append(pts[-1])
    return out


def route(a, b, mode):
    dx, dy = b.x - a.x, b.y - a.y
    if mode == "elbow":
        if abs(dx) >= abs(dy):
            sx = 1 if dx >= 0 else -1
            p1 = (a.x + sx * (a.w / 2 + 10), a.y)
            p2 = (b.x - sx * (b.w / 2 + 10), b.y)
            mx = (p1[0] + p2[0]) / 2
            return _round_elbow([p1, (mx, p1[1]), (mx, p2[1]), p2], 14.0)
        sy = 1 if dy >= 0 else -1
        p1 = (a.x, a.y + sy * (a.h / 2 + 10))
        p2 = (b.x, b.y - sy * (b.h / 2 + 10))
        my = (p1[1] + p2[1]) / 2
        return _round_elbow([p1, (p1[0], my), (p2[0], my), p2], 14.0)
    if mode == "bezier":
        p0 = edge_point(a, dx, dy)
        p3 = edge_point(b, -dx, -dy)
        if abs(dx) >= abs(dy):
            cx1, cy1 = (p0[0] + p3[0]) * 0.5, p0[1]
            cx2, cy2 = (p0[0] + p3[0]) * 0.5, p3[1]
        else:
            cx1, cy1 = p0[0], (p0[1] + p3[1]) * 0.5
            cx2, cy2 = p3[0], (p0[1] + p3[1]) * 0.5
        pts = []
        steps = 28
        for i in range(steps + 1):
            u = i / float(steps)
            inv = 1.0 - u
            px = inv**3 * p0[0] + 3 * inv**2 * u * cx1 + 3 * inv * u**2 * cx2 + u**3 * p3[0]
            py = inv**3 * p0[1] + 3 * inv**2 * u * cy1 + 3 * inv * u**2 * cy2 + u**3 * p3[1]
            pts.append((px, py))
        return pts
    if mode in ("curve", "curve_down", "arc"):
        p0 = edge_point(a, dx, dy)
        p2 = edge_point(b, -dx, -dy)
        vx, vy = p2[0] - p0[0], p2[1] - p0[1]
        dist = math.hypot(vx, vy) or 1.0
        # perpendicular normal arching upward by default (or downward for curve_down)
        nx, ny = -vy / dist, vx / dist
        if (mode != "curve_down" and ny > 0) or (mode == "curve_down" and ny < 0):
            nx, ny = -nx, -ny
        arch = min(140.0, dist * 0.22)
        cx = (p0[0] + p2[0]) / 2.0 + nx * arch
        cy = (p0[1] + p2[1]) / 2.0 + ny * arch
        pts = []
        steps = 28
        for i in range(steps + 1):
            u = i / float(steps)
            inv = 1.0 - u
            px = inv * inv * p0[0] + 2.0 * inv * u * cx + u * u * p2[0]
            py = inv * inv * p0[1] + 2.0 * inv * u * cy + u * u * p2[1]
            pts.append((px, py))
        return pts
    return [edge_point(a, dx, dy), edge_point(b, -dx, -dy)]


def circle_intersections(c1, r1, c2, r2):
    x1, y1 = c1
    x2, y2 = c2
    d = math.hypot(x2 - x1, y2 - y1)
    if d < 1e-6 or d > r1 + r2 or d < abs(r1 - r2):
        return []
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(max(r1 * r1 - a * a, 0.0))
    xm, ym = x1 + a * (x2 - x1) / d, y1 + a * (y2 - y1) / d
    return [(xm + h * (y2 - y1) / d, ym - h * (x2 - x1) / d),
            (xm - h * (y2 - y1) / d, ym + h * (x2 - x1) / d)]
