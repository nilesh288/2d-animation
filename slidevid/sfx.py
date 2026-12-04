"""Procedural Beat-Synced Sound Effects (SFX) Engine.

Generates crisp, subtle, broadcast-clean UI/motion SFX directly from timeline.json
in pure Python (math + struct + wave, zero external audio assets required):
  - reveal / grow / connect : soft rising sine pop/whoosh
  - step / compare / count  : crisp muted marimba/woodblock tick
  - camera / move / hide    : smooth filtered air whoosh
  - pulse / stream / flow   : gentle harmonic ping
  - summarize               : warm major-triad documentary chime
"""
import math
import os
import random
import struct
import wave

SR = 44100


def _env(i, n, atk=0.08, rel=0.6):
    u = i / float(max(1, n - 1))
    a = min(1.0, u / max(1e-4, atk))
    r = min(1.0, (1.0 - u) / max(1e-4, rel))
    return a * r * r


def _gen_pop(dur=0.14, f0=260.0, f1=540.0, gain=0.22):
    n = int(SR * dur)
    out = []
    ph = 0.0
    for i in range(n):
        u = i / float(max(1, n - 1))
        f = f0 + (f1 - f0) * (1.0 - (1.0 - u) ** 2)
        ph += 2.0 * math.pi * f / SR
        out.append(math.sin(ph) * _env(i, n, 0.05, 0.75) * gain)
    return out


def _gen_tick(dur=0.09, freq=620.0, gain=0.18):
    n = int(SR * dur)
    return [math.sin(2.0 * math.pi * freq * i / SR) * _env(i, n, 0.04, 0.85) * gain for i in range(n)]


def _gen_whoosh(dur=0.32, gain=0.14, seed=11):
    n = int(SR * dur)
    rnd = random.Random(seed)
    lp = 0.0
    out = []
    for i in range(n):
        u = i / float(max(1, n - 1))
        # low-pass filtered noise sweeping gently
        alpha = 0.04 + 0.14 * math.sin(math.pi * u)
        lp = lp + alpha * (rnd.uniform(-1.0, 1.0) - lp)
        out.append(lp * math.sin(math.pi * u) ** 1.5 * gain)
    return out


def _gen_ping(dur=0.24, freq=528.0, gain=0.16):
    n = int(SR * dur)
    out = []
    for i in range(n):
        t = i / float(SR)
        s = 0.7 * math.sin(2.0 * math.pi * freq * t) + 0.3 * math.sin(2.0 * math.pi * freq * 1.5 * t)
        out.append(s * _env(i, n, 0.04, 0.9) * gain)
    return out


def _gen_chime(dur=0.65, gain=0.18):
    n = int(SR * dur)
    freqs = (523.25, 659.25, 783.99)  # C5-E5-G5
    out = []
    for i in range(n):
        t = i / float(SR)
        s = sum(math.sin(2.0 * math.pi * f * t) for f in freqs) / len(freqs)
        out.append(s * _env(i, n, 0.05, 0.88) * gain)
    return out


def synthesize_sfx_track(spec, tl, out_wav):
    """Creates a mono 44.1kHz 16-bit WAV with subtle beat-synced SFX."""
    total_dur = max([ts["end"] for ts in tl["scenes"]] or [1.0]) + 0.5
    total_n = int(SR * total_dur)
    buf = [0.0] * total_n

    # Pre-synthesize reusable clips
    clips = {
        "pop": _gen_pop(),
        "tick": _gen_tick(),
        "whoosh": _gen_whoosh(),
        "ping": _gen_ping(),
        "chime": _gen_chime(),
    }

    def mix_at(t_sec, clip):
        idx0 = max(0, int(t_sec * SR))
        for k, val in enumerate(clip):
            idx = idx0 + k
            if idx >= total_n:
                break
            buf[idx] += val

    scene_by_id = {s["id"]: s for s in spec["scenes"]}
    for ts in tl["scenes"]:
        # Gentle transition whoosh on scene start (after scene 1)
        if ts["start"] > 0.2:
            mix_at(ts["start"], clips["whoosh"])
        sc = scene_by_id.get(ts["id"], {})
        spec_beats = sc.get("beats", [])
        for bi, bt in enumerate(ts.get("beats", [])):
            intent = spec_beats[bi].get("intent", "") if bi < len(spec_beats) else ""
            t_hit = max(0.0, float(bt.get("anchor", bt.get("start", 0.0))) - 0.08)
            if intent in ("reveal", "grow", "connect"):
                mix_at(t_hit, clips["pop"])
            elif intent in ("step", "compare", "count"):
                mix_at(t_hit, clips["tick"])
            elif intent in ("camera", "move", "hide", "rotate"):
                mix_at(t_hit, clips["whoosh"])
            elif intent in ("pulse", "stream", "flow"):
                mix_at(t_hit, clips["ping"])
            elif intent == "summarize":
                mix_at(t_hit, clips["chime"])

    # Soft-clip & write 16-bit PCM WAV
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
