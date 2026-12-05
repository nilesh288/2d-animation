"""Scene graph. Every frame is a pure function of time t (seconds, scene-local)."""
import math
from collections import namedtuple
from .anim import ease, ss, clamp
from .geom import P, route
from .motion import stable_hash

Frame = namedtuple("Frame", "vis flows emit streams cap fade cam sig")


class Obj:
    def __init__(self, oid, kind, x=0.0, y=0.0, w=0.0, h=0.0, show="beat", z=1, sticky=False, screen=False, **data):
        self.id, self.kind = oid, kind
        self.x, self.y, self.w, self.h = x, y, w, h
        self.show, self.z, self.sticky, self.screen = show, z, sticky, screen
        self.data = data
        self.init = {"opacity": 0.0, "dx": 0.0, "dy": 0.0, "scale": 1.0, "progress": 1.0, "scan": 1.0, "rot": 0.0, "xray": 0.0}
        self.tw = []
        self.shown_at = None
        self.extra_h = 0.0   # label hanging below the rect (for overlap checks)
        self.motions = []    # (t0, t1, deg_per_sec) windows while riding an orbit
        self.orbit = None    # id of the orbit object this sprite rides
        self.phase = 0.0

    def val(self, prop, t):
        best = None
        for tw in self.tw:
            if tw[0] == prop and tw[1] <= t and (best is None or tw[1] >= best[1]):
                best = tw
        if best is None:
            return self.init[prop]
        _, t0, t1, v0, v1, e = best
        if t >= t1 or t1 <= t0:
            return v1
        return v0 + (v1 - v0) * ease(e, (t - t0) / (t1 - t0))

    def tween(self, prop, t0, dur, to, e="out", frm=None):
        v0 = self.val(prop, t0) if frm is None else frm
        self.tw.append((prop, t0, t0 + max(dur, 0.0), v0, to, e))

    def rect(self):
        return (self.x - self.w / 2, self.y - self.h / 2, self.w, self.h + self.extra_h)

    def bbox(self, dx=0.0, dy=0.0):
        """Accurate visual bounding box (x0, y0, w, h) in 1920x1080 stage coordinates."""
        x, y = self.x + dx, self.y + dy
        if self.kind == "wave":
            lh = 56.0 if self.data.get("label") else 0.0
            return (x, y - self.h / 2.0, self.w, self.h + lh)
        if self.kind == "pin":
            lh = 48.0 if self.data.get("label") else 0.0
            return (x - self.w / 2.0, y - self.h, self.w, self.h + lh)
        if self.kind == "text":
            al = self.data.get("align", "center")
            if al == "left":
                return (x, y - self.h / 2.0, self.w, self.h)
            if al == "right":
                return (x - self.w, y - self.h / 2.0, self.w, self.h)
        if self.kind == "callout":
            ox, oy = self.data.get("ox", 140.0), self.data.get("oy", -90.0)
            bx, by = x + ox, y + oy
            tw, bh = 260.0, (72.0 if self.data.get("sub") else 46.0)
            sx = bx if ox >= 0 else bx - tw
            return (sx, by - bh / 2.0, tw, bh)
        return (x - self.w / 2.0, y - self.h / 2.0, self.w, self.h + self.extra_h)


class Scene:
    def __init__(self, spec, theme, duration, W=1920, H=1080):
        self.spec, self.theme, self.dur = spec, theme, duration
        self.id = spec.get("id", "?")
        self.W, self.H = W, H
        self.objs, self.by_id, self.alias = [], {}, {}
        self.spots, self.flows, self.caps, self.emitters, self.streams = [], [], [], [], []
        self.step_order = []
        self.errors, self.warnings = [], []
        self.banners = 0
        self.cam = None
        self.sorted = None
        self._in_trans = spec.get("_in_trans", spec.get("transition") or "cut")
        self._out_trans = spec.get("_out_trans", "cut")
        self._last_entrance = None
        self._ent_seq = 0

    # ---- bookkeeping
    def err(self, msg):
        self.errors.append(f"scene {self.id}: {msg}")

    def warn(self, msg):
        self.warnings.append(f"scene {self.id}: {msg}")

    def add(self, o):
        if o.id in self.by_id:
            self.err(f"duplicate id '{o.id}'")
            return o
        self.objs.append(o)
        self.by_id[o.id] = o
        self.sorted = None
        return o

    def resolve(self, name):
        n = str(name)
        if n in self.by_id:
            return [self.by_id[n]]
        if n in self.alias:
            return [self.by_id[i] for i in self.alias[n]]
        return None

    def known_targets(self):
        vis = [k for k in self.by_id if not k.startswith("_")]
        return sorted(set(vis) | set(self.alias))

    def finalize_start(self):
        """Objects with show='start' enter smoothly; seamless 'cut' keeps shared chrome & terminals instant."""
        from .motion import pick_entrance, apply_entrance
        is_cut = (getattr(self, "_in_trans", "cut") == "cut")
        k = 0
        for o in self.objs:
            if o.show == "start":
                if is_cut and (o.sticky or o.kind == "code" or o.id in ("step_pill", "opt_pill", "opt_pill2")):
                    o.init["opacity"] = 1.0
                    o.init["progress"] = 1.0
                    o.tw = [tw for tw in o.tw if tw[0] != "progress"]
                    o.shown_at = 0.0
                    continue
                t0 = 0.0 if is_cut else (0.04 + 0.06 * k)
                if is_cut:
                    t0 = 0.05 * k
                variant = pick_entrance(self, o)
                apply_entrance(self, o, t0, variant, dur=0.44)
                o.shown_at = 0.0
                k += 1
            elif o.show == "now":   # visible from frame 0, no intro animation (for scene continuations)
                o.init["opacity"] = 1.0
                o.init["progress"] = 1.0
                o.tw = [tw for tw in o.tw if tw[0] != "progress"]
                o.shown_at = 0.0

    def ordered(self):
        if self.sorted is None:
            self.sorted = sorted(self.objs, key=lambda o: o.z)
        return self.sorted

    # ---- orbit / position helpers
    def orbit_point(self, orb, th):
        d = orb.data
        x = d["rx"] * math.cos(math.radians(th))
        y = -d["ry"] * math.sin(math.radians(th))
        tl = math.radians(d.get("tilt", 0.0))
        return (d["cx"] + x * math.cos(tl) + y * math.sin(tl), d["cy"] - x * math.sin(tl) + y * math.cos(tl))

    def orbit_disp(self, o, t):
        if not o.motions or not o.orbit or o.orbit not in self.by_id:
            return 0.0, 0.0
        orb = self.by_id[o.orbit]
        th = o.phase + sum(sp * (clamp(t, t0, t1) - t0) for (t0, t1, sp) in o.motions if t > t0)
        p1, p0 = self.orbit_point(orb, th), self.orbit_point(orb, o.phase)
        return p1[0] - p0[0], p1[1] - p0[1]

    def _ambient_offset(self, o, t):
        """Multi-frequency per-object sway for living hero/icon/vector elements (strictly 0 on terminals/cards)."""
        ambient_kinds = ("image", "prop", "icon", "body", "earth", "rotor")
        explicit_float = o.data.get("float")
        if explicit_float is False:
            return 0.0, 0.0
        if not explicit_float and o.kind not in ("image", "prop", "body"):
            return 0.0, 0.0
        if o.kind not in ambient_kinds:
            return 0.0, 0.0
        sh = stable_hash(o.id)
        fy = 1.05 + (sh % 5) * 0.24
        fx = 0.72 + ((sh // 5) % 4) * 0.19
        ph = (sh % 23) * 0.29
        dy = math.sin(t * fy + ph) * 3.0 + math.sin(t * fy * 0.43 + ph * 0.7) * 1.1
        dx = math.cos(t * fx + ph * 1.3) * 1.2
        return dx, dy

    def pos(self, o, t):
        ox, oy = self.orbit_disp(o, t)
        ax, ay = self._ambient_offset(o, t)
        return o.x + o.val("dx", t) + ox + ax, o.y + o.val("dy", t) + oy + ay

    def conn_pts(self, c, t):
        a, b = self.by_id.get(c.data.get("from")), self.by_id.get(c.data.get("to"))
        if a is None or b is None:
            return c.data.get("pts") or [(0, 0), (1, 1)]
        pa, pb = self.pos(a, t), self.pos(b, t)
        return route(P(pa[0], pa[1], a.w, a.h, a.kind, a.data), P(pb[0], pb[1], b.w, b.h, b.kind, b.data),
                     c.data.get("route", "straight"))

    # ---- per-frame state
    def compute(self, t):
        """Returns a Frame. Equal `sig` => identical pixels (the renderer reuses the previous frame)."""
        ws = []
        for sp in self.spots:
            if sp["t1"] > sp["t0"]:
                ramp = min(0.35, (sp["t1"] - sp["t0"]) * 0.35)
                w = ss((t - sp["t0"]) / max(0.05, ramp)) * ss((sp["t1"] - t) / max(0.05, ramp))
                if w > 0.001:
                    ws.append((w, sp))
        vis, sig = [], []
        cont = False
        for o in self.ordered():
            op = o.val("opacity", t)
            if op <= 0.003:
                sig.append(0)
                continue
            dim = foc = glow = emph_prog = 0.0
            emph_mode = ""
            zoom_boost = 1.0
            if ws and not o.sticky and o.kind != "code" and o.id not in ("step_pill", "opt_pill", "opt_pill2"):
                for w, sp in ws:
                    ids = sp["ids"]
                    if o.id in ids:
                        glow = max(glow, w)
                        emph_mode = sp.get("mode", emph_mode or "tint")
                        emph_prog = max(emph_prog, clamp((t - sp["t0"]) / max(0.18, min(0.42, sp["t1"] - sp["t0"]))))
                        if sp.get("mode") == "lift":
                            zb = 1.0 + 0.038 * w
                            if zb > zoom_boost:
                                zoom_boost = zb
                        elif sp.get("mode") == "ripple":
                            cont = True
                    elif o.kind == "connector" and (o.data.get("from") in ids or o.data.get("to") in ids):
                        pass
                    elif sp.get("dim_others", False):
                        dim = max(dim, w)
            dxo, dyo = self.orbit_disp(o, t) if o.motions else (0.0, 0.0)
            ax, ay = self._ambient_offset(o, t)
            if abs(ax) > 1e-6 or abs(ay) > 1e-6 or o.data.get("float"):
                dxo += ax
                dyo += ay
                cont = True
            if ((o.kind == "earth" and o.data.get("spin"))
                    or (o.kind == "wave" and o.data.get("speed"))
                    or (o.kind == "rotor" and o.data.get("spin", 45.0))
                    or (o.kind == "grid" and o.data.get("active"))
                    or (o.kind == "prop" and o.data.get("_animated", True))
                    or (o.kind == "card" and o.data.get("prop"))
                    or (o.kind == "beam")):
                cont = True
            rot_v = o.val("rot", t)
            o.data["_rot_deg"] = rot_v
            xr_v = o.val("xray", t)
            o.data["_xray"] = xr_v
            sc_val = 1.0 if o.kind == "code" else (o.val("scale", t) * zoom_boost)
            vals = (op, o.val("dx", t) + dxo, o.val("dy", t) + dyo, sc_val, o.val("progress", t), dim, foc, glow, o.val("scan", t), emph_mode, emph_prog)
            vis.append((o, vals))
            extra_sig = (emph_mode, round(emph_prog, 3)) if emph_mode else ()
            if emph_mode == "ripple":
                extra_sig += ("rip", round((t * 1.15) % 1.0, 2))
            if o.kind == "code" and (o.data.get("_hl_windows") or o.data.get("_line_windows")):
                from .draw_v2 import _code_state
                vn, _, hlt, hls, lf = _code_state(o.data, t, len(o.data.get("lines") or []))
                extra_sig += (vn, round(hlt or -1.0, 3), round(hls, 3), tuple((k, round(v_, 3)) for k, v_ in sorted(lf.items())))
            elif o.kind == "stack" and o.data.get("_active_windows"):
                act_s = o.data.get("active")
                for tw, av in o.data["_active_windows"]:
                    if t >= tw:
                        act_s = av
                extra_sig += ("act", act_s)
            elif o.data.get("_morphs"):
                extra_sig += tuple(round(clamp((t - m["t"]) / 0.45), 3) for m in o.data["_morphs"] if t >= m["t"])
            sig.append(tuple(round(x, 3) for x in vals[:9]) + (round(rot_v, 2), round(xr_v, 3)) + extra_sig)
        flows = []
        for f in self.flows:
            if f["t0"] <= t <= f["t1"]:
                u = (t - f["t0"]) / max(1e-6, f["t1"] - f["t0"])
                s = (u * f["passes"]) % 1.0
                if u >= 0.999:
                    s = 1.0
                s = ease("inout", s)
                flows.append((f, s))
                sig.append(("f", f["id"], round(s, 3)))
        emit = [e for e in self.emitters if e["t0"] <= t <= e["t1"] + 6.0]
        streams = [st for st in self.streams if st["t0"] <= t <= st["t1"]]
        if emit or streams:
            cont = True
        cam = None
        if self.cam is not None:
            has_code = any(x.kind == "code" for x in self.objs)
            cam_z = self.cam.val("scale", t)
            cam_x = self.cam.val("dx", t)
            cam_y = self.cam.val("dy", t)
            # Subtle continuous Ken-Burns drift on non-terminal scenes so frames stay alive
            if not has_code and not self.spec.get("static_camera") and self.dur >= 1.5:
                u_cam = clamp(t / max(1.0, self.dur))
                sh_sc = stable_hash(self.id)
                ddir = 1.0 if (sh_sc % 2 == 0) else -1.0
                cam_z = min(1.05, cam_z * (1.0 + 0.024 * ss(u_cam)))
                cam_x += ddir * 12.0 * (u_cam - 0.5)
                cam_y += 5.0 * math.sin(u_cam * math.pi)
                cont = True
            cam = (cam_z, cam_x, cam_y)
            sig.append(("cam",) + tuple(round(x, 3) for x in cam))
            if abs(cam[0] - 1.0) < 1e-4 and abs(cam[1] - 960) < 0.01 and abs(cam[2] - 540) < 0.01:
                cam = None
        cap = None
        for (c0, c1, txt) in self.caps:
            if c0 <= t < c1:
                cap = txt
        sig.append(("c", cap))
        has_now = any(o.show == "now" for o in self.objs)
        in_tr = getattr(self, "_in_trans", "cut")
        out_tr = getattr(self, "_out_trans", "cut")
        fade_in = (1.0 - ss(t / 0.20)) if (in_tr == "dip" and not has_now and t < 0.20) else 0.0
        fade_out = ss((t - (self.dur - 0.24)) / 0.24) if (out_tr == "dip" and t > (self.dur - 0.24)) else 0.0
        fade = max(fade_in, fade_out)
        sig.append(("o", round(fade, 3)))
        if cont or (in_tr in ("push", "wipe") and t < 0.42):
            sig.append(("t", round(t, 4)))
        return Frame(vis, flows, emit, streams, cap, fade, cam, tuple(sig))
