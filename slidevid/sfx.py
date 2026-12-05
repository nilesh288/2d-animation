"""Clean Minimal Sound Effects (SFX) Engine.

Keeps voiceover crystal clean with ZERO repetitive in-scene beat chimes, ticks, or pings.
Allows only an ultra-subtle (-28 dB) soft air/paper whoosh strictly on major scene/chapter cuts,
or complete mute via `meta.sfx: false`, `meta.sfx_mute: true`, or `SLIDEVID_MUTE_SFX=1`.
"""
import math
import os
import random
import struct
import wave

SR = 44100


def _gen_soft_whoosh(dur=0.24, gain=0.13, seed=11):
    """Gentle low-pass filtered air/paper whoosh (~-28 dB relative to narration after mix)."""
    n = int(SR * dur)
    rnd = random.Random(seed)
    lp = 0.0
    out = []
    for i in range(n):
        u = i / float(max(1, n - 1))
        alpha = 0.035 + 0.09 * math.sin(math.pi * u)
        lp = lp + alpha * (rnd.uniform(-1.0, 1.0) - lp)
        out.append(lp * (math.sin(math.pi * u) ** 1.7) * gain)
    return out


def synthesize_sfx_track(spec, tl, out_wav):
    """Creates a mono 44.1kHz 16-bit WAV with at most subtle major-cut air whooshes (zero beat chimes)."""
    meta = (spec or {}).get("meta", {})
    if meta.get("sfx") is False or meta.get("sfx_mute", False) or os.environ.get("SLIDEVID_MUTE_SFX") == "1":
        return None

    total_dur = max([ts["end"] for ts in tl["scenes"]] or [1.0]) + 0.5
    total_n = int(SR * total_dur)
    buf = [0.0] * total_n

    whoosh = _gen_soft_whoosh()

    def mix_at(t_sec, clip):
        idx0 = max(0, int(t_sec * SR))
        for k, val in enumerate(clip):
            idx = idx0 + k
            if idx >= total_n:
                break
            buf[idx] += val

    scene_by_id = {s["id"]: s for s in spec.get("scenes", [])}
    prev_major = None
    for idx, ts in enumerate(tl.get("scenes", [])):
        sc = scene_by_id.get(ts["id"], {})
        major_key = sc.get("chapter_num") or sc.get("chapter") or "_default_chapter"
        if idx > 0 and ts["start"] > 0.25 and major_key != prev_major:
            mix_at(ts["start"], whoosh)
        prev_major = major_key

    os.makedirs(os.path.dirname(os.path.abspath(out_wav)), exist_ok=True)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        pcm = bytearray(total_n * 2)
        for i, v in enumerate(buf):
            s = max(-0.95, min(0.95, v))
            struct.pack_into("<h", pcm, i * 2, int(s * 32767))
        wf.writeframes(pcm)
    return out_wav
