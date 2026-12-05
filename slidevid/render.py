import hashlib, json, math, os, subprocess, sys, time, shutil
from multiprocessing import Pool
import cairo
from . import __version__
from .theme import load_theme
from .templates import build_scene, W as BASE_W, H as BASE_H
from .beats import apply_beats
from .timeline import timed_beats
from .motion import resolve_scene_transitions
from .draw import DRAW, V, draw_flow, make_background, setc, put_lines, fit, rrect
from . import draw_extra  # noqa: F401  (registers earth/orbit/ring/pin/... drawers)
from . import draw_v2     # noqa: F401  (registers universal primitives & icons)
from . import props       # noqa: F401  (registers built-in 2D physical props)
from .draw_extra import draw_emitters
from .draw_v2 import draw_streams, draw_progress_bar, draw_topic_pill
from .sfx import synthesize_sfx_track


def build_scene_timed(spec_scene, tl_scene, theme, captions=False, in_trans=None, out_trans=None):
    dur = tl_scene["end"] - tl_scene["start"]
    sc = build_scene(spec_scene, theme, dur)
    if in_trans is not None:
        sc._in_trans = in_trans
    if out_trans is not None:
        sc._out_trans = out_trans
    sc.finalize_start()
    tb = timed_beats(spec_scene, tl_scene)
    apply_beats(sc, tb)
    # Burned-in narration subtitles/captions are permanently disabled for a clean 16:9 canvas.
    _ = captions
    sc.tags = []
    default_tag = spec_scene.get("chapter") or " ".join((spec_scene.get("title") or "").split()[:3])
    for b in tb:
        sc.tags.append((b["start"], b["end"], b.get("tag") or default_tag))
    return sc


def _extent(o):
    return (o.x + o.val("dx", 0) - o.w / 2 - 40, o.y + o.val("dy", 0) - o.h / 2 - 40, o.w + 80, o.h + o.extra_h + 80)


def _draw_obj(ctx, th, sc, o, vals, t):
    fn = DRAW.get(o.kind)
    if not fn:
        return
    if len(vals) >= 11:
        v = V(*vals[:9], emph_mode=vals[9], emph_prog=vals[10], strength=th.dim)
    else:
        v = V(*vals, strength=th.dim)
    v.t, v.sc = t, sc
    # Lightweight analytic motion trail on fast non-terminal moves (zero multi-pass CPU overhead)
    if o.kind not in ("code", "connector", "chapter_hdr") and not o.screen and vals[0] > 0.25 and t > 0.04:
        vx = (o.val("dx", t) - o.val("dx", max(0.0, t - 0.033)))
        vy = (o.val("dy", t) - o.val("dy", max(0.0, t - 0.033)))
        if math.hypot(vx, vy) > 9.0:
            v_g = V(vals[0] * 0.20, vals[1] - vx * 0.45, vals[2] - vy * 0.45, *vals[3:9],
                    emph_mode="", emph_prog=0.0, strength=th.dim)
            v_g.t, v_g.sc = t, sc
            fn(ctx, th, o, v_g)
    sv = vals[8]
    if sv < 0.999:   # clean mask-wipe clip (with laser line only on HUD theme)
        x0, y0, w, h = o.x + vals[1] - o.w / 2 - 40, o.y + vals[2] - o.h / 2 - 40, o.w + 80, o.h + o.extra_h + 80
        ctx.save()
        ctx.rectangle(x0, y0, w, h * sv)
        ctx.clip()
        fn(ctx, th, o, v)
        ctx.restore()
        if th.look == "hud":
            ctx.new_path()
            ctx.move_to(x0, y0 + h * sv)
            ctx.line_to(x0 + w, y0 + h * sv)
            setc(ctx, th.accent, 0.9 * min(1.0, vals[0]))
            ctx.set_line_width(3)
            ctx.stroke()
        return
    fn(ctx, th, o, v)


def draw_frame(sc, ctx, t, bg, W, H, fr=None, progress_frac=None, chapter="", topic_badge=False, milestones=None, prev_surf=None):
    th = sc.theme
    fr = fr or sc.compute(t)
    in_tr = getattr(sc, "_in_trans", sc.spec.get("transition") or "cut")
    from .anim import ease as _ease

    if in_tr == "iris" and t < 0.56:
        u = _ease("inout", t / 0.56)
        if prev_surf is not None:
            ctx.save()
            ctx.set_source_surface(prev_surf, 0, 0)
            ctx.paint()
            ctx.restore()
        ctx.save()
        r_iris = max(8.0, math.hypot(W / 2.0, H / 2.0) * u)
        ctx.new_path()
        ctx.arc(W / 2.0, H / 2.0, r_iris, 0, 2.0 * math.pi)
        ctx.clip()
        _draw_frame_core(sc, ctx, t, bg, W, H, fr, progress_frac, chapter, topic_badge, milestones, in_tr, skip_wipe=True)
        ctx.restore()
        if 0.02 < u < 0.98:
            ctx.save()
            ctx.new_path()
            ctx.arc(W / 2.0, H / 2.0, r_iris, 0, 2.0 * math.pi)
            setc(ctx, th.accent, 0.55 * (1.0 - u))
            ctx.set_line_width(3.0)
            ctx.stroke()
            ctx.restore()
        return

    if in_tr == "push" and t < 0.52:
        u = _ease("inout", t / 0.52)
        if prev_surf is not None:
            ctx.save()
            ctx.translate(-W * u, 0.0)
            ctx.set_source_surface(prev_surf, 0, 0)
            ctx.paint()
            ctx.restore()
        ctx.save()
        ctx.translate(W * (1.0 - u), 0.0)
        _draw_frame_core(sc, ctx, t, bg, W, H, fr, progress_frac, chapter, topic_badge, milestones, in_tr, skip_wipe=True)
        ctx.restore()
        return

    _draw_frame_core(sc, ctx, t, bg, W, H, fr, progress_frac, chapter, topic_badge, milestones, in_tr, skip_wipe=False)


def _draw_frame_core(sc, ctx, t, bg, W, H, fr, progress_frac, chapter, topic_badge, milestones, in_tr, skip_wipe=False):
    th = sc.theme
    ctx.save()
    ctx.set_source_surface(bg, 0, 0)
    ctx.paint()
    ctx.scale(W / float(BASE_W), H / float(BASE_H))
    if sc.spec.get("bg_image") or sc.spec.get("bg_asset"):
        from .assets_plan import resolve_asset_path, resolve_manifest_asset
        from .draw_v2 import _load_image_surface
        raw_bg = sc.spec.get("bg_image")
        if not raw_bg and sc.spec.get("bg_asset"):
            raw_bg, _, _ = resolve_manifest_asset(sc.spec.get("bg_asset"))
        bp = resolve_asset_path(raw_bg)
        if bp:
            bs = _load_image_surface(os.path.abspath(bp), False)
            bw_i, bh_i = max(1, bs.get_width()), max(1, bs.get_height())
            pan_sc = 1.0 + 0.055 * (t / max(1.0, sc.dur)) if sc.spec.get("bg_pan") else 1.0
            sc_bg = max(BASE_W / float(bw_i), BASE_H / float(bh_i)) * pan_sc
            ctx.save()
            ctx.translate((BASE_W - bw_i * sc_bg) / 2.0, (BASE_H - bh_i * sc_bg) / 2.0)
            ctx.scale(sc_bg, sc_bg)
            ctx.set_source_surface(bs, 0, 0)
            ctx.paint_with_alpha(float(sc.spec.get("bg_alpha", 0.92)))
            ctx.restore()
    ctx.save()
    cam_tf = None
    if fr.cam:
        z, cx, cy = fr.cam
        z = max(0.5, min(1.05, float(z))) if not any(x.kind == "code" for x in sc.objs) else 1.0
        if z >= 1.0:
            hw = BASE_W / (2.0 * z)
            hh = BASE_H / (2.0 * z)
            cx = max(hw, min(BASE_W - hw, cx))
            cy = max(hh, min(BASE_H - hh, cy))
        else:
            cx, cy = BASE_W / 2.0, BASE_H / 2.0
        cam_tf = (z, cx, cy)
        ctx.translate(BASE_W / 2.0, BASE_H / 2.0)
        ctx.scale(z, z)
        ctx.translate(-cx, -cy)
    for o, vals in fr.vis:
        if not o.screen:
            _draw_obj(ctx, th, sc, o, vals, t)
    if fr.emit:
        draw_emitters(ctx, th, sc, t, fr.emit)
    if fr.streams:
        draw_streams(ctx, th, sc, t, fr.streams)
    for f, s in fr.flows:
        c = sc.by_id.get(f["id"])
        if c is not None:
            draw_flow(ctx, th, sc.conn_pts(c, t), s, f["packet"])
    ctx.restore()
    for o, vals in fr.vis:
        if o.screen:
            _draw_obj(ctx, th, sc, o, vals, t)
    if progress_frac is not None:
        draw_progress_bar(ctx, th, progress_frac, chapter, milestones=milestones)
    if fr.cap:
        lines, size, lh, _ = fit(th.font, fr.cap, 1500, 110, 34, 20, False)
        hh = len(lines) * lh + 22
        rrect(ctx, 960 - 780, 1000 - hh / 2, 1560, hh, 14)
        setc(ctx, th.bg, 0.82)
        ctx.fill()
        put_lines(ctx, th, lines, size, lh, False, th.fg, 1.0, 960, 1000)
    if (not skip_wipe) and in_tr == "wipe" and t < 0.40:
        from .anim import ease as _ease
        u = _ease("expo_out", t / 0.40)
        wx = BASE_W * u
        setc(ctx, th.bg, 0.98)
        ctx.rectangle(wx, 0, BASE_W - wx, BASE_H)
        ctx.fill()
    elif (not skip_wipe) and fr.fade > 0.001:
        setc(ctx, th.bg, fr.fade)
        ctx.paint()
    ctx.restore()


def _scene_hash(spec_scene, tl_scene, settings):
    h = hashlib.sha1()
    h.update(json.dumps([spec_scene, tl_scene, settings, __version__], sort_keys=True, default=str).encode())
    return h.hexdigest()


def _render_scene(job):
    spec_scene, tl_scene, settings, out_path = job
    from .prop_engine import set_project_dir
    set_project_dir(settings.get("project_dir"))
    W, H, fps = settings["W"], settings["H"], settings["fps"]
    theme = load_theme(settings["theme"])
    h = _scene_hash(spec_scene, tl_scene, settings)
    hp = out_path + ".hash"
    if os.path.isfile(out_path) and os.path.isfile(hp) and open(hp).read().strip() == h and not settings.get("force"):
        return spec_scene["id"], "cached", 0, 0.0
    t_start = time.time()
    in_tr = settings.get("_in_trans", "cut")
    prev_surf = None
    if in_tr in ("push", "iris") and settings.get("_prev_scene") and settings.get("_prev_tl"):
        p_spec, p_tl = settings["_prev_scene"], settings["_prev_tl"]
        p_dur = max(0.2, p_tl["end"] - p_tl["start"])
        p_sc = build_scene_timed(p_spec, p_tl, theme, False, in_trans="cut", out_trans="cut")
        p_bg = make_background(theme, W, H, p_spec.get("backdrop", settings.get("backdrop")))
        prev_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        p_ctx = cairo.Context(prev_surf)
        draw_frame(p_sc, p_ctx, max(0.0, p_dur - 1.0 / fps), p_bg, W, H, progress_frac=None,
                   chapter=p_spec.get("chapter", ""), topic_badge=False)
    sc = build_scene_timed(spec_scene, tl_scene, theme, settings.get("captions", False),
                           in_trans=in_tr, out_trans=settings.get("_out_trans"))
    if sc.errors:
        return spec_scene["id"], "error: " + "; ".join(sc.errors), 0, 0.0
    f0 = round(tl_scene["start"] * fps)
    f1 = round(tl_scene["end"] * fps)
    n = max(1, f1 - f0)
    bg = make_background(theme, W, H, spec_scene.get("backdrop", settings.get("backdrop")))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
           "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-preset", settings["preset"], "-crf", str(settings["crf"]),
           "-pix_fmt", "yuv420p", "-g", str(fps * 2), "-threads", str(settings.get("enc_threads", 2)), out_path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last_sig, last_bytes = None, None
    show_pb = settings.get("progress_bar", False)
    total_dur = max(0.1, float(settings.get("total_dur", 1.0)))
    chapter = spec_scene.get("chapter", "")
    try:
        for k in range(n):
            t = (f0 + k) / float(fps) - tl_scene["start"]
            fr = sc.compute(t)
            pf = (tl_scene["start"] + t) / total_dur if show_pb else None
            tr_sig = round(t, 3) if (in_tr in ("push", "iris", "wipe") and t < 0.55) else None
            sig = (fr.sig, round(pf, 3) if pf is not None else None, tr_sig)
            if sig != last_sig:
                draw_frame(sc, ctx, t, bg, W, H, fr, progress_frac=pf, chapter=chapter, topic_badge=False,
                           milestones=settings.get("milestones"), prev_surf=prev_surf)
                surf.flush()
                last_bytes = bytes(surf.get_data())
                last_sig = sig
            p.stdin.write(last_bytes)
        p.stdin.close()
        rc = p.wait()
    except BrokenPipeError:
        rc = p.wait()
    if rc != 0:
        return spec_scene["id"], f"error: ffmpeg exited with code {rc}", n, time.time() - t_start
    open(hp, "w").write(h)
    return spec_scene["id"], "rendered", n, time.time() - t_start


def default_tmp(project_name):
    base = "/dev/shm" if os.path.isdir("/dev/shm") and os.access("/dev/shm", os.W_OK) else "/tmp"
    return os.path.join(base, "slidevid_" + project_name)


def render_project(spec, tl, project_dir, audio=None, draft=False, jobs=2, only=None, out=None,
                   force=False, tmp=None, preset=None, crf=None, captions=None, music=None, loudnorm=True):
    meta = spec.get("meta", {})
    W, H = meta.get("resolution", [1920, 1080])
    fps = int(meta.get("fps", 30))
    if draft:
        W, H, fps = 1280, 720, 24
    name = os.path.basename(os.path.abspath(project_dir))
    tmp = tmp or default_tmp(name)
    os.makedirs(tmp, exist_ok=True)
    total_dur = max([ts["end"] for ts in tl["scenes"]] or [1.0])
    settings = {"W": W, "H": H, "fps": fps, "theme": meta.get("theme", "studio"), "force": force, "backdrop": meta.get("backdrop"),
                "preset": preset or ("ultrafast" if draft else "veryfast"), "crf": crf or (26 if draft else 20),
                "captions": False,
                "progress_bar": False,
                "topic_badge": False,
                "total_dur": total_dur,
                "milestones": [round(ts["start"] / total_dur, 4) for ts in tl["scenes"]] + [1.0],
                "enc_threads": 2, "project_dir": os.path.abspath(project_dir)}
    scene_by_id = {s["id"]: s for s in spec["scenes"]}
    trans_map = {s["id"]: tr for s, tr in zip(spec["scenes"], resolve_scene_transitions(spec["scenes"]))}
    tl_by_id = {ts["id"]: ts for ts in tl["scenes"]}
    prev_map = {}
    for idx in range(1, len(spec["scenes"])):
        p_sc = spec["scenes"][idx - 1]
        p_tl = tl_by_id.get(p_sc["id"])
        if p_tl is not None:
            prev_map[spec["scenes"][idx]["id"]] = (p_sc, p_tl)
    todo = []
    for ts in tl["scenes"]:
        if only and ts["id"] not in only:
            continue
        in_tr, out_tr = trans_map.get(ts["id"], ("cut", "cut"))
        sc_set = dict(settings, _in_trans=in_tr, _out_trans=out_tr)
        if in_tr in ("push", "iris") and ts["id"] in prev_map:
            sc_set["_prev_scene"], sc_set["_prev_tl"] = prev_map[ts["id"]]
        todo.append((scene_by_id[ts["id"]], ts, sc_set, os.path.join(tmp, f"{ts['id']}.mp4")))
    status_path = os.path.join(project_dir, "status.json")
    status = {}
    if os.path.isfile(status_path):
        try:
            status = json.load(open(status_path))
        except Exception:
            status = {}
    t0 = time.time()
    print(f"rendering {len(todo)} scene(s) at {W}x{H} {fps}fps with {jobs} job(s) -> {tmp}")
    failed = []
    with Pool(max(1, jobs)) as pool:
        for sid, state, frames, secs in pool.imap_unordered(_render_scene, todo):
            status[sid] = {"state": "rendered" if state in ("rendered", "cached") else "failed", "detail": state,
                           "frames": frames, "seconds": round(secs, 1), "draft": draft}
            print(f"  {sid}: {state}" + (f"  ({frames} frames, {secs:.1f}s)" if state == "rendered" else ""))
            if state.startswith("error"):
                failed.append(sid)
    json.dump(status, open(status_path, "w"), indent=1)
    if failed:
        print(f"\nFAILED scenes: {failed}. Fix them and re-run render (finished scenes are cached).")
        return None
    if only:
        print("partial render done (only=%s); skipping stitch" % ",".join(only))
        return None
    # stitch
    lst = os.path.join(tmp, "concat.txt")
    with open(lst, "w") as f:
        for ts in tl["scenes"]:
            f.write(f"file '{os.path.join(tmp, ts['id'] + '.mp4')}'\n")
    outdir = os.path.join(project_dir, "out")
    os.makedirs(outdir, exist_ok=True)
    out = out or os.path.join(outdir, f"{name}{'_draft' if draft else ''}.mp4")
    sfx_on = bool(meta.get("sfx", True)) and not bool(meta.get("sfx_mute", False))
    sfx_wav = os.path.join(tmp, f"{name}_sfx.wav") if sfx_on else None
    if sfx_wav:
        sfx_wav = synthesize_sfx_track(spec, tl, sfx_wav)
    from .post import append_audio_mux_args
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst]
    append_audio_mux_args(cmd, audio=audio, sfx_wav=sfx_wav, music=music, loudnorm=loudnorm)
    cmd += ["-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print(f"\nDONE in {time.time() - t0:.0f}s -> {out}")
    return out


def preview_scene(sc_spec, tl_scene, theme_name, out_png, W=1280, H=720, max_frames=6, meta_backdrop=None):
    """Contact sheet: one frame at the end of each beat (+ the final state)."""
    theme = load_theme(theme_name)
    sc = build_scene_timed(sc_spec, tl_scene, theme)
    if sc.errors:
        return sc.errors
    bg = make_background(theme, W, H, sc_spec.get("backdrop", meta_backdrop))
    dur = tl_scene["end"] - tl_scene["start"]
    ts = []
    for bt in tl_scene["beats"]:
        a0, e0 = bt["anchor"] - tl_scene["start"], bt["end"] - tl_scene["start"]
        ts.append(min(dur - 0.4, e0 - 0.35, a0 + 1.6))
    ts = [max(0.1, x) for x in ts][:max_frames]
    cols = 2 if len(ts) > 1 else 1
    rows = (len(ts) + cols - 1) // cols
    tw, th_ = (W // 2, H // 2) if cols == 2 else (W, H)
    sheet = cairo.ImageSurface(cairo.FORMAT_ARGB32, tw * cols, th_ * rows)
    sctx = cairo.Context(sheet)
    setc(sctx, (0.1, 0.1, 0.1)); sctx.paint()
    for i, t in enumerate(ts):
        frame = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(frame)
        draw_frame(sc, c, t, bg, W, H)
        sctx.save()
        sctx.translate((i % cols) * tw, (i // cols) * th_)
        sctx.scale(tw / float(W), th_ / float(H))
        sctx.set_source_surface(frame, 0, 0)
        sctx.paint()
        sctx.restore()
    sheet.write_to_png(out_png)
    return []


def render_thumbnail(spec, project_dir, out_png=None, W=1280, H=720):
    """Generates a high-contrast 1280x720 YouTube thumbnail using the project's hero prop & title."""
    from .prop_engine import set_project_dir
    set_project_dir(project_dir)
    meta = spec.get("meta", {})
    th = load_theme(meta.get("theme", "studio"))
    bg = make_background(th, W, H, meta.get("backdrop", "grid"))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_source_surface(bg, 0, 0); ctx.paint()
    ctx.scale(W / float(BASE_W), H / float(BASE_H))
    # Prefer hero PNG image asset first, then fall back to prop or earth
    hero_el = None
    for sc_s in spec.get("scenes", []):
        for el in sc_s.get("elements", []):
            if el.get("type") == "image":
                hero_el = el
                break
        if hero_el:
            break
    if hero_el is None:
        for sc_s in spec.get("scenes", []):
            for el in sc_s.get("elements", []):
                if el.get("type") in ("prop", "earth"):
                    hero_el = el
                    break
            if hero_el:
                break
    # Left title block
    title = meta.get("title") or (spec["scenes"][0].get("title") if spec.get("scenes") else "Tech Explainer")
    short_title = title.split(":")[0].strip()
    badge = (spec["scenes"][0].get("chapter") or "EXPLAINED").upper()
    # Accent badge pill
    l_b, s_b, lh_b, _ = fit(th.font, badge, 420, 44, 26, 16, True)
    from .draw import text_width
    bw = max(text_width(th.font, s_b, True, l) for l in l_b) + 46
    rrect(ctx, 110, 220, bw, 56, 28); setc(ctx, th.accent, 1.0); ctx.fill()
    put_lines(ctx, th, l_b, s_b, lh_b, True, (1, 1, 1), 1.0, 110 + bw / 2.0, 248)
    # Giant bold headline
    l_t, s_t, lh_t, _ = fit(th.font, short_title, 920, 420, 118, 56, True)
    put_lines(ctx, th, l_t, s_t, lh_t, True, th.fg, 1.0, 110, 520, align="left")
    # Accent bar
    rrect(ctx, 110, 770, 180, 12, 6); setc(ctx, th.accent, 1.0); ctx.fill()
    # Right hero prop
    if hero_el:
        th_el = dict(hero_el, at=[12.4, 4.7], label="", show="now")
        th_el["size"] = [6.4, 4.8] if hero_el.get("type") == "image" else 5.2
        th_el.pop("enter", None)
        dummy_spec = {"id": "thumb", "template": "scene", "elements": [th_el], "beats": []}
        sc = build_scene(dummy_spec, th, 2.0)
        sc.finalize_start()
        fr = sc.compute(0.8)
        for o, vals in fr.vis:
            _draw_obj(ctx, th, sc, o, vals, 0.8)
    outdir = os.path.join(project_dir, "out")
    os.makedirs(outdir, exist_ok=True)
    name = os.path.basename(os.path.abspath(project_dir))
    out_png = out_png or os.path.join(outdir, f"{name}_thumbnail.png")
    surf.write_to_png(out_png)
    return out_png
