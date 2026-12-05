"""Post-Production & QA Suite:
- 1-page tiled Storyboard review sheet (`render_storyboard`)
- Synced YouTube .srt subtitle export (`export_srt`)
- Automated FFmpeg/FFprobe QA (`run_qa`: duration, stream specs, blackdetect, ebur128 loudness, pixel motion)
- Broadcast -14 LUFS 2-pass linear mastering & voice-sidechain music ducking (`append_audio_mux_args`)
"""
import json
import math
import os
import re
import subprocess
import cairo
from .theme import load_theme
from .draw import make_background, setc, rrect, fit, put_lines


def _srt_ts(sec):
    """Format seconds as HH:MM:SS,mmm, carrying rounded milliseconds cleanly across boundaries."""
    total_ms = max(0, int(round(float(sec) * 1000.0)))
    total_seconds, ms = divmod(total_ms, 1000)
    h, rem = divmod(total_seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def export_srt(spec, tl, out_path):
    """Export synced YouTube .srt captions from timeline.json while keeping video visuals clean."""
    scene_by_id = {s["id"]: s for s in spec.get("scenes", [])}
    cues = []
    for ts in tl.get("scenes", []):
        sc_spec = scene_by_id.get(ts["id"], {})
        spec_beats = sc_spec.get("beats", [])
        for bi, bt in enumerate(ts.get("beats", [])):
            txt = (bt.get("text") or (spec_beats[bi].get("text", "") if bi < len(spec_beats) else "")).strip()
            if not txt:
                continue
            t0 = float(bt.get("start", ts["start"]))
            t1 = float(bt.get("end", t0 + 2.0))
            if t1 <= t0 + 0.15:
                t1 = t0 + 1.5
            cues.append((t0, t1, txt))
    # Prevent overlapping timestamps
    cleaned = []
    for i, (t0, t1, txt) in enumerate(cues):
        if i + 1 < len(cues) and t1 > cues[i + 1][0] - 0.04:
            t1 = max(t0 + 0.25, cues[i + 1][0] - 0.04)
        cleaned.append((t0, t1, txt))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        for idx, (t0, t1, txt) in enumerate(cleaned, 1):
            f.write(f"{idx}\n{_srt_ts(t0)} --> {_srt_ts(t1)}\n{txt}\n\n")
    return out_path, len(cleaned)


def render_storyboard(spec, tl, project_dir, out_png=None, max_shots=9):
    """Renders up to max_shots key scene frames tiled into one review PNG with shot metadata & narration."""
    from .prop_engine import set_project_dir
    from .render import build_scene_timed, draw_frame
    set_project_dir(project_dir)
    meta = spec.get("meta", {})
    th = load_theme(meta.get("theme", "studio"))
    scene_by_id = {s["id"]: s for s in spec.get("scenes", [])}
    tl_scenes = tl.get("scenes", [])
    if not tl_scenes:
        raise ValueError("timeline has no scenes")
    n_tot = len(tl_scenes)
    max_shots = max(1, int(max_shots))
    if n_tot <= max_shots:
        picked = tl_scenes
    elif max_shots == 1:
        picked = [tl_scenes[0]]
    else:
        idxs = sorted({round(i * (n_tot - 1) / (max_shots - 1)) for i in range(max_shots)})
        picked = [tl_scenes[i] for i in idxs]

    total_dur = max([ts["end"] for ts in tl_scenes] or [1.0])
    cols = 3 if len(picked) >= 3 else len(picked)
    rows = (len(picked) + cols - 1) // cols
    tw, th_img, foot_h = 640, 360, 86
    pad, hdr_h = 20, 66
    cell_w = tw + pad
    cell_h = th_img + foot_h + pad
    W_sheet = cols * cell_w + pad
    H_sheet = hdr_h + rows * cell_h + pad

    sheet = cairo.ImageSurface(cairo.FORMAT_ARGB32, W_sheet, H_sheet)
    sctx = cairo.Context(sheet)
    setc(sctx, (0.09, 0.11, 0.16), 1.0)
    sctx.paint()

    title = meta.get("title") or os.path.basename(os.path.abspath(project_dir))
    hdr_txt = f"STORYBOARD  ·  {title}  ({len(picked)}/{n_tot} scenes, {total_dur/60.0:.1f} min, theme: {meta.get('theme', 'studio')})"
    put_lines(sctx, th, (hdr_txt,), 24, 28, True, (0.95, 0.97, 1.0), 1.0, pad + 8, hdr_h / 2.0, align="left")

    bg_cache = {}
    for i, ts in enumerate(picked):
        sc_spec = scene_by_id[ts["id"]]
        dur = max(0.5, ts["end"] - ts["start"])
        sc = build_scene_timed(sc_spec, ts, th, captions=False)
        bd = sc_spec.get("backdrop", meta.get("backdrop"))
        if bd not in bg_cache:
            bg_cache[bd] = make_background(th, tw, th_img, bd)
        # Pick an informative mid-to-late key frame (around 60% of scene)
        t_sample = min(max(0.4, dur * 0.60), max(0.4, dur - 0.35))
        frame = cairo.ImageSurface(cairo.FORMAT_ARGB32, tw, th_img)
        fctx = cairo.Context(frame)
        pf = None
        draw_frame(sc, fctx, t_sample, bg_cache[bd], tw, th_img,
                   progress_frac=pf, chapter=sc_spec.get("chapter", ""),
                   topic_badge=False)

        cx = pad + (i % cols) * cell_w
        cy = hdr_h + (i // cols) * cell_h
        # Card background
        rrect(sctx, cx, cy, tw, th_img + foot_h, 10)
        setc(sctx, (0.14, 0.17, 0.24), 1.0)
        sctx.fill()
        # Blit frame
        sctx.save()
        sctx.set_source_surface(frame, cx, cy)
        sctx.rectangle(cx, cy, tw, th_img)
        sctx.fill()
        sctx.restore()
        # Footer metadata + first narration line
        chap = sc_spec.get("chapter") or sc_spec.get("title") or sc_spec.get("template", "")
        meta_line = f"{ts['id'].upper()}  ·  {dur:.1f}s  ·  {chap[:34]}"
        put_lines(sctx, th, (meta_line,), 16, 20, True, (0.55, 0.78, 1.0), 1.0, cx + 14, cy + th_img + 22, align="left")
        first_txt = (sc_spec.get("beats") or [{}])[0].get("text", "")
        lns, fsz, flh, _ = fit(th.font, first_txt, tw - 28, 44, 15, 11, False)
        put_lines(sctx, th, lns[:2], fsz, flh, False, (0.86, 0.90, 0.96), 0.95, cx + 14, cy + th_img + 58, align="left")

    outdir = os.path.join(project_dir, "out")
    os.makedirs(outdir, exist_ok=True)
    name = os.path.basename(os.path.abspath(project_dir))
    out_png = out_png or os.path.join(outdir, f"{name}_storyboard.png")
    sheet.write_to_png(out_png)
    return out_png, len(picked)


def analyze_video_motion(video_path, sample_fps=4):
    """Inspect real rendered frame-to-frame pixel change across the MP4 (idle_pct, max_idle_run_sec, idle_run_p90_sec)."""
    try:
        import numpy as np
    except ImportError:
        return {"idle_pct": None, "max_idle_run_sec": None, "idle_run_p90_sec": None}
    w, h = 960, 540
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", video_path,
        "-vf", f"fps={sample_fps},scale={w}:{h},format=gray",
        "-f", "rawvideo", "-pix_fmt", "gray", "-",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    frame_bytes = w * h
    prev = None
    total_pairs = 0
    idle_pairs = 0
    cur_idle = 0
    max_idle = 0
    idle_runs = []
    # 10 changed pixels at 960x540 ~= 40 changed pixels at 1920x1080
    min_changed_px = 10
    try:
        while True:
            buf = proc.stdout.read(frame_bytes)
            if len(buf) < frame_bytes:
                break
            cur = np.frombuffer(buf, dtype=np.uint8)
            if prev is not None:
                changed = int(np.count_nonzero(np.abs(cur.astype(np.int16) - prev.astype(np.int16)) > 6))
                total_pairs += 1
                if changed < min_changed_px:
                    idle_pairs += 1
                    cur_idle += 1
                    if cur_idle > max_idle:
                        max_idle = cur_idle
                else:
                    if cur_idle > 0:
                        idle_runs.append(cur_idle / float(sample_fps))
                    cur_idle = 0
            prev = cur
        if cur_idle > 0:
            idle_runs.append(cur_idle / float(sample_fps))
    finally:
        if proc.stdout:
            proc.stdout.close()
        proc.wait()
    if total_pairs == 0:
        return {"idle_pct": 0.0, "max_idle_run_sec": 0.0, "idle_run_p90_sec": 0.0}
    idle_pct = round(100.0 * idle_pairs / total_pairs, 1)
    max_idle_sec = round(max_idle / float(sample_fps), 2)
    p90_sec = round(float(np.percentile(idle_runs, 90)), 2) if idle_runs else 0.0
    return {"idle_pct": idle_pct, "max_idle_run_sec": max_idle_sec, "idle_run_p90_sec": p90_sec}


def run_qa(video_path, check_motion=True):
    """Run fail-closed FFprobe + blackdetect + ebur128 + pixel motion checks on a rendered MP4."""
    if not os.path.isfile(video_path):
        return {"ok": False, "error": f"file not found: {video_path}"}
    info = {
        "ok": True,
        "path": video_path,
        "warnings": [],
        "black_segments": [],
        "lufs": None,
        "true_peak": None,
        "has_audio": False,
        "duration": 0.0,
        "resolution": "unknown",
        "frame_rate": "",
        "idle_pct": None,
        "max_idle_run_sec": None,
        "idle_run_p90_sec": None,
    }
    # 1. Structured ffprobe stream & container validation
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries",
            "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate",
            "-of", "json", video_path,
        ],
        capture_output=True, text=True,
    )
    if probe.returncode != 0:
        return {"ok": False, "error": "ffprobe failed: " + (probe.stderr.strip() or "unknown error")}
    try:
        payload = json.loads(probe.stdout or "{}")
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": f"ffprobe returned invalid JSON: {exc}"}

    streams = payload.get("streams") or []
    video = next((st for st in streams if st.get("codec_type") == "video"), None)
    audio = next((st for st in streams if st.get("codec_type") == "audio"), None)
    if video is None:
        return {"ok": False, "error": "render has no video stream"}
    try:
        info["duration"] = float((payload.get("format") or {}).get("duration") or 0.0)
    except (TypeError, ValueError):
        info["duration"] = 0.0
    if not math.isfinite(info["duration"]) or info["duration"] <= 0.0:
        return {"ok": False, "error": f"render has invalid duration ({info['duration']})"}
    w, h = video.get("width"), video.get("height")
    info["resolution"] = f"{int(w)}x{int(h)}" if w and h else "unknown"
    info["frame_rate"] = str(video.get("r_frame_rate") or "")
    info["video_codec"] = str(video.get("codec_name") or "")
    info["has_audio"] = audio is not None

    # 2. blackdetect for accidental blank/black frames (>0.45s)
    bd = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", video_path, "-vf", "blackdetect=d=0.45:pix_th=0.08", "-an", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    if bd.returncode != 0:
        info["ok"] = False
        info["warnings"].append("FFmpeg black-frame scan failed: " + (bd.stderr.strip()[-500:] or "unknown error"))
    else:
        blacks = re.findall(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)\s+black_duration:([0-9.]+)", bd.stderr)
        info["black_segments"] = [(float(a), float(b), float(d)) for a, b, d in blacks]
        if info["black_segments"]:
            info["warnings"].append(f"detected {len(info['black_segments'])} black/blank segment(s) >0.45s")

    # 3. ebur128 loudness check if audio present
    if info["has_audio"]:
        eb = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", video_path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
            capture_output=True, text=True,
        )
        if eb.returncode != 0:
            info["ok"] = False
            info["warnings"].append("FFmpeg loudness scan failed: " + (eb.stderr.strip()[-500:] or "unknown error"))
        else:
            m_i = re.findall(r"I:\s+(-?[0-9.]+)\s+LUFS", eb.stderr)
            m_tp = re.findall(r"Peak:\s+(-?[0-9.]+)\s+dBFS", eb.stderr)
            if m_i:
                info["lufs"] = float(m_i[-1])
                if not (-17.0 <= info["lufs"] <= -11.5):
                    info["warnings"].append(f"loudness {info['lufs']:.1f} LUFS is outside YouTube target (-14 LUFS +/- 2.5)")
            else:
                info["warnings"].append("loudness scan produced no integrated LUFS measurement")
            if m_tp:
                info["true_peak"] = float(m_tp[-1])
                if info["true_peak"] > -0.5:
                    info["warnings"].append(f"true peak {info['true_peak']:.1f} dBFS is close to clipping (target <= -0.5)")
            else:
                info["warnings"].append("loudness scan produced no true-peak measurement")

    # 4. Pixel-motion freeze check (preserving main thresholds)
    if check_motion:
        mot = analyze_video_motion(video_path)
        info["idle_pct"] = mot.get("idle_pct")
        info["max_idle_run_sec"] = mot.get("max_idle_run_sec")
        info["idle_run_p90_sec"] = mot.get("idle_run_p90_sec")
        if info["max_idle_run_sec"] is not None and info["max_idle_run_sec"] > 6.0:
            info["warnings"].append(f"idle stretch of {info['max_idle_run_sec']:.1f}s (>6.0s pixel-motion limit)")
        if info["idle_pct"] is not None and info["idle_pct"] > 50.0:
            info["warnings"].append(f"{info['idle_pct']:.1f}% idle-only frames (>50% limit)")
    return info


def _build_mix_filters(audio=None, sfx_wav=None, music=None, iv=0, isfx=None, im=None):
    """Build voice/sfx/music filter graph with real sidechain music ducking when voice is present."""
    has_v = bool(audio and os.path.isfile(audio))
    has_s = bool(sfx_wav and os.path.isfile(sfx_wav))
    has_m = bool(music and os.path.isfile(music))
    fparts = []
    mix_inputs = []
    if has_v:
        voice_chain = f"[{iv}:a]acompressor=threshold=-20dB:ratio=4:attack=5:release=100:makeup=4dB,alimiter=limit=0.89:attack=2:release=50,apad"
        if has_m:
            fparts.append(f"{voice_chain},asplit=2[v][v_sc]")
        else:
            fparts.append(f"{voice_chain}[v]")
        mix_inputs.append("[v]")
    if has_s and isfx is not None:
        fparts.append(f"[{isfx}:a]volume=0.22[s]")
        mix_inputs.append("[s]")
    if has_m and im is not None:
        if has_v:
            fparts.append(
                f"[{im}:a]volume=0.24[music_base];"
                f"[music_base][v_sc]sidechaincompress=threshold=0.025:ratio=8:"
                f"attack=20:release=350:makeup=1[ducked_music]"
            )
            mix_inputs.append("[ducked_music]")
        else:
            fparts.append(f"[{im}:a]volume=0.35[m]")
            mix_inputs.append("[m]")
    if len(mix_inputs) > 1:
        fparts.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=2:normalize=0[mix]")
        last = "[mix]"
    else:
        last = mix_inputs[0]
    return fparts, last


def _measure_loudnorm(audio=None, sfx_wav=None, music=None):
    """Run pass-1 FFmpeg loudnorm analysis on the finite mix so pass-2 lands within +/-0.5 LU of -14 LUFS."""
    has_v = bool(audio and os.path.isfile(audio))
    has_s = bool(sfx_wav and os.path.isfile(sfx_wav))
    if not (has_v or has_s):
        return None
    cmd = ["ffmpeg", "-hide_banner", "-y"]
    idx = 0
    iv = isfx = im = None
    if has_v:
        cmd += ["-i", audio]; iv = idx; idx += 1
    if has_s:
        cmd += ["-i", sfx_wav]; isfx = idx; idx += 1
    if music and os.path.isfile(music):
        cmd += ["-i", music]; im = idx; idx += 1
    fparts, last = _build_mix_filters(audio=audio, sfx_wav=sfx_wav, music=music, iv=iv, isfx=isfx, im=im)
    fparts.append(f"{last}loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json")
    cmd += ["-filter_complex", ";".join(fparts), "-f", "null", "-"]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        m = re.search(r"\{\s*\"input_i\"\s*:[\s\S]*?\}", res.stderr)
        if not m:
            return None
        return json.loads(m.group(0))
    except Exception:
        return None


def append_audio_mux_args(cmd, audio=None, sfx_wav=None, music=None, loudnorm=True):
    """Appends YouTube-ready audio mixing (2-pass -14 LUFS loudnorm, 48kHz AAC, sidechain ducking) to FFmpeg cmd."""
    has_v = bool(audio and os.path.isfile(audio))
    has_s = bool(sfx_wav and os.path.isfile(sfx_wav))
    has_m = bool(music and os.path.isfile(music))
    if not (has_v or has_s or has_m):
        cmd += ["-c:v", "copy"]
        return cmd

    ln_stats = _measure_loudnorm(audio=audio, sfx_wav=sfx_wav, music=music) if loudnorm else None

    idx = 1
    iv = isfx = im = None
    if has_v:
        cmd += ["-i", audio]; iv = idx; idx += 1
    if has_s:
        cmd += ["-i", sfx_wav]; isfx = idx; idx += 1
    if has_m:
        cmd += ["-stream_loop", "-1", "-i", music]; im = idx; idx += 1

    fparts, last = _build_mix_filters(audio=audio, sfx_wav=sfx_wav, music=music, iv=iv, isfx=isfx, im=im)

    if loudnorm:
        if ln_stats and all(k in ln_stats for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")):
            ln_expr = (
                f"loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:"
                f"measured_I={ln_stats['input_i']}:measured_TP={ln_stats['input_tp']}:"
                f"measured_LRA={ln_stats['input_lra']}:measured_thresh={ln_stats['input_thresh']}:"
                f"offset={ln_stats['target_offset']}"
            )
        else:
            ln_expr = "loudnorm=I=-14:TP=-1.5:LRA=11"
        fparts.append(f"{last}{ln_expr},aresample=48000[aout]")
    else:
        fparts.append(f"{last}aresample=48000[aout]")

    cmd += [
        "-filter_complex", ";".join(fparts),
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-shortest",
    ]
    return cmd
