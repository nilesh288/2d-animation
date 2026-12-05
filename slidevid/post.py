"""Post-Production & QA Suite:
- 1-page tiled Storyboard review sheet (`render_storyboard`)
- Synced YouTube .srt subtitle export (`export_srt`)
- Automated FFmpeg QA (`run_qa`: duration, blackdetect, ebur128 loudness)
- Broadcast -14 LUFS audio mastering & music ducking filter builder (`build_audio_cmd`)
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
    """Format seconds as SRT time, correctly carrying rounded milliseconds."""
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


def run_qa(video_path):
    """Run fail-closed FFprobe/FFmpeg checks and return machine-readable render QA."""
    if not os.path.isfile(video_path):
        return {"ok": False, "error": f"file not found: {video_path}"}

    info = {
        "ok": True, "path": video_path, "warnings": [],
        "black_segments": [], "lufs": None, "true_peak": None,
        "has_audio": False, "duration": 0.0, "resolution": "unknown",
    }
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
    if info["duration"] <= 0.0:
        info["ok"] = False
        info["warnings"].append("video duration is missing or zero")
    if video.get("width") and video.get("height"):
        info["resolution"] = f"{video['width']}x{video['height']}"
    info["video_codec"] = video.get("codec_name")
    info["frame_rate"] = video.get("r_frame_rate")
    info["has_audio"] = audio is not None
    if not info["has_audio"]:
        info["warnings"].append("no audio stream found (expected for narrated YouTube explainers)")

    black = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-i", video_path,
            "-vf", "blackdetect=d=0.45:pix_th=0.08",
            "-an", "-f", "null", "-",
        ],
        capture_output=True, text=True,
    )
    if black.returncode != 0:
        info["ok"] = False
        info["warnings"].append("FFmpeg black-frame scan failed: " + (black.stderr.strip()[-500:] or "unknown error"))
    else:
        matches = re.findall(
            r"black_start:([0-9.]+)\s+black_end:([0-9.]+)\s+black_duration:([0-9.]+)",
            black.stderr,
        )
        info["black_segments"] = [(float(a), float(b), float(d)) for a, b, d in matches]
        if info["black_segments"]:
            info["warnings"].append(
                f"detected {len(info['black_segments'])} black/blank segment(s) >0.45s"
            )

    if info["has_audio"]:
        loudness = subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-i", video_path,
                "-vn", "-af", "ebur128=peak=true", "-f", "null", "-",
            ],
            capture_output=True, text=True,
        )
        if loudness.returncode != 0:
            info["ok"] = False
            info["warnings"].append("FFmpeg loudness scan failed: " + (loudness.stderr.strip()[-500:] or "unknown error"))
        else:
            m_i = re.findall(r"I:\s+(-?[0-9.]+)\s+LUFS", loudness.stderr)
            m_tp = re.findall(r"Peak:\s+(-?[0-9.]+)\s+dBFS", loudness.stderr)
            if m_i:
                info["lufs"] = float(m_i[-1])
                if not (-17.0 <= info["lufs"] <= -11.5):
                    info["warnings"].append(
                        f"loudness {info['lufs']:.1f} LUFS is outside YouTube target (-14 LUFS +/- 2.5)"
                    )
            else:
                info["warnings"].append("loudness scan produced no integrated LUFS measurement")
            if m_tp:
                info["true_peak"] = float(m_tp[-1])
                if info["true_peak"] > -1.0:
                    info["warnings"].append(
                        f"true peak {info['true_peak']:.1f} dBFS exceeds the recommended <= -1.0 dBTP ceiling"
                    )
            else:
                info["warnings"].append("loudness scan produced no true-peak measurement")
    return info


def append_audio_mux_args(cmd, audio=None, sfx_wav=None, music=None, loudnorm=True):
    """Appends YouTube-ready audio mixing (-14 LUFS loudnorm, voice compression, music ducking) to an FFmpeg mux cmd."""
    has_v = bool(audio and os.path.isfile(audio))
    has_s = bool(sfx_wav and os.path.isfile(sfx_wav))
    has_m = bool(music and os.path.isfile(music))
    if not (has_v or has_s or has_m):
        cmd += ["-c:v", "copy"]
        return cmd

    idx = 1
    iv = isfx = im = None
    if has_v:
        cmd += ["-i", audio]; iv = idx; idx += 1
    if has_s:
        cmd += ["-i", sfx_wav]; isfx = idx; idx += 1
    if has_m:
        cmd += ["-stream_loop", "-1", "-i", music]; im = idx; idx += 1

    fparts = []
    mix_inputs = []
    if has_v:
        # Broadcast voice polish: gentle compression + pad to video length
        fparts.append(f"[{iv}:a]acompressor=threshold=-18dB:ratio=3:attack=10:release=120:makeup=2dB,apad[v]")
        mix_inputs.append("[v]")
    if has_s:
        fparts.append(f"[{isfx}:a]volume=0.22[s]")
        mix_inputs.append("[s]")
    if has_m:
        if has_v:
            # Real sidechain ducking: music drops further while narration is active.
            fparts.append(
                f"[{im}:a]volume=0.24[music_base];"
                f"[music_base][v]sidechaincompress=threshold=0.025:ratio=8:"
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

    if loudnorm:
        fparts.append(f"{last}loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
        out_lbl = "[aout]"
    else:
        out_lbl = last

    cmd += [
        "-filter_complex", ";".join(fparts),
        "-map", "0:v", "-map", out_lbl,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
    ]
    return cmd
