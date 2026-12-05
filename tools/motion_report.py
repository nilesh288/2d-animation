#!/usr/bin/env python3
"""Measure how alive a rendered video is. Usage: python3 tools/motion_report.py video.mp4 [--max-idle 6] [--json]
Reports blank flashes, idle runs, big cuts, loudness, true peak. Exit code 1 if --max-idle is exceeded."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import numpy as np

FPS, H, W = 30, 216, 384


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--max-idle", type=float, default=6.0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    raw = tempfile.NamedTemporaryFile(suffix=".raw", delete=False).name
    try:
        r = run([
            "ffmpeg", "-v", "error", "-y", "-i", a.video,
            "-vf", f"fps={FPS},scale={W}:{H}:flags=area,format=gray",
            "-f", "rawvideo", "-pix_fmt", "gray", raw,
        ])
        if r.returncode:
            sys.exit(r.stderr)
        fr = np.memmap(raw, dtype=np.uint8, mode="r").reshape(-1, H, W)
        n = len(fr)
        chg = np.zeros(max(0, n - 1), dtype=np.int32)
        frac = np.zeros(max(0, n - 1))
        for i in range(0, max(0, n - 1), 500):
            x = fr[i:i + 501].astype(np.int16)
            d = np.abs(np.diff(x, axis=0)) > 10
            c = d.sum(axis=(1, 2))
            chg[i:i + len(c)] = c
            frac[i:i + len(c)] = c / float(H * W)
        std = np.concatenate([
            fr[i:i + 1000].reshape(len(fr[i:i + 1000]), -1).astype(np.float32).std(axis=1)
            for i in range(0, n, 1000)
        ]) if n else np.zeros(0, dtype=np.float32)

        def runs(mask, minf):
            out, st = [], None
            for i, f in enumerate(mask):
                if f and st is None:
                    st = i
                if not f and st is not None:
                    if i - st >= minf:
                        out.append((st / FPS, (i - st) / FPS))
                    st = None
            if st is not None and len(mask) - st >= minf:
                out.append((st / FPS, (len(mask) - st) / FPS))
            return out

        idle = chg < 40
        all_idle = [l for _, l in runs(idle, 1)]
        long_idle = runs(idle, int(5 * FPS))
        flat = runs(std < 4, 3)
        cuts = [i / FPS for i in range(len(frac)) if frac[i] > 0.12 and (i == 0 or frac[i - 1] <= 0.12)]
        ld = run(["ffmpeg", "-hide_banner", "-i", a.video, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr

        def grab(tag):
            m = re.findall(tag + r":\s+(-?[\d.]+)", ld)
            return float(m[-1]) if m else None

        rep = {
            "duration_s": round(n / FPS, 1),
            "blank_flashes": len(flat),
            "blank_flash_times": [round(t, 1) for t, _ in flat][:60],
            "big_change_events": len(cuts),
            "zero_change_pct": round(float((chg == 0).mean() * 100), 1) if len(chg) else 0.0,
            "idle_frame_pct": round(float(idle.mean() * 100), 1) if len(idle) else 0.0,
            "idle_run_median_s": round(float(np.median(all_idle)), 2) if all_idle else 0.0,
            "idle_run_p90_s": round(float(np.percentile(all_idle, 90)), 2) if all_idle else 0.0,
            "idle_run_max_s": round(max(all_idle), 2) if all_idle else 0.0,
            "idle_runs_5s_plus": [(round(t, 1), round(l, 1)) for t, l in long_idle],
            "lufs_integrated": grab("I"),
            "true_peak_dbfs": grab("Peak"),
        }
        print(json.dumps(rep, indent=2) if a.json else "\n".join(f"{k}: {v}" for k, v in rep.items()))
        if rep["idle_run_max_s"] > a.max_idle:
            sys.exit(1)
    finally:
        if os.path.exists(raw):
            os.unlink(raw)


if __name__ == "__main__":
    main()
