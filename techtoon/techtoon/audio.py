"""PulseFrame-style soundtrack engine for techtoon: voice track + O(N) ducked ambient pad + SFX + 2-pass -14 LUFS."""
from __future__ import annotations

import json
import os
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48000


def whoosh(seed: int = 1, length: float = 0.8) -> np.ndarray:
    n = int(SR * length)
    noise = np.random.default_rng(seed).standard_normal(n)
    smooth = lambda x, k: np.convolve(x, np.ones(k) / k, "same")
    u = np.linspace(0, 1, n)
    body = smooth(noise, 40) * (1 - u) + (smooth(noise, 6) - smooth(noise, 30)) * u
    env = np.sin(np.pi * u) ** 2.2
    mono = body * env
    mono /= np.abs(mono).max() + 1e-9
    return np.stack([mono * np.sqrt(1 - u), mono * np.sqrt(u)], 1)


def blip(freq: float = 880.0, length: float = 0.16) -> np.ndarray:
    t = np.arange(int(SR * length)) / SR
    x = np.sin(2 * np.pi * freq * t) * np.exp(-t * 32) * np.minimum(1, t * 300)
    return np.stack([x, x], 1)


def boom(length: float = 0.55) -> np.ndarray:
    """Warm low-end sub-drop for chapter transitions."""
    t = np.arange(int(SR * length)) / SR
    freq = 68.0 * np.exp(-t * 1.1)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    env = np.minimum(1.0, t / 0.015) * np.exp(-t * 6.5)
    x = np.sin(phase) * env
    return np.stack([x, x], 1)


def tick_sfx(length: float = 0.045) -> np.ndarray:
    """Subtle micro-click when a highlight or spotlight locks in."""
    t = np.arange(int(SR * length)) / SR
    x = np.sin(2 * np.pi * 1320 * t) * np.exp(-t * 95) * np.minimum(1.0, t * 800)
    return np.stack([x, x], 1)


def pad(seconds: float) -> np.ndarray:
    """Soft generated ambient chord bed (float32, low-memory chunked synthesis)."""
    n_total = int(SR * seconds)
    out = np.zeros((n_total, 2), dtype=np.float32)
    chords = [
        (110.0, 164.81, 220.0, 277.18),
        (87.31, 130.81, 220.0, 261.63),
        (98.0, 146.83, 196.0, 246.94),
    ]
    step = 8.0
    for i in range(int(seconds // step) + 1):
        a = int(max(0.0, i * step - 1.0) * SR)
        b = min(n_total, int(min(seconds, (i + 1) * step + 1.0) * SR))
        if b <= a:
            continue
        tt = np.arange(a, b, dtype=np.float32) / SR
        env = np.maximum(np.float32(0.0), np.sin(np.linspace(0.0, np.pi, b - a, dtype=np.float32))) ** np.float32(0.8)
        for k, f in enumerate(chords[i % 3]):
            scale = np.float32(1.0 / (3 + k))
            for ch, det in enumerate((0.997, 1.003)):
                out[a:b, ch] += np.sin(np.float32(2.0 * np.pi * f * det) * tt + k) * env * scale
    peak = float(np.abs(out).max()) + 1e-9
    out /= np.float32(peak)
    return out


def decode(path) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def add(mix: np.ndarray, clip: np.ndarray, at: float, gain: float) -> None:
    i = int(at * SR)
    if i < 0:
        clip, i = clip[-i:], 0
    n = min(len(clip), len(mix) - i)
    if n > 0:
        mix[i:i + n] += clip[:n] * np.float32(gain)


def build(story: dict, tl: list, frame_counts: list[int], fps: float, out_wav, project=None) -> dict:
    """Mix per-beat voice clips, O(N) speech-ducked ambient music bed, and chapter/beat SFX (low-RAM streaming)."""
    meta = story.get("meta", {})
    total_dur = max(0.5, sum(frame_counts) / float(fps))
    n_mix = int(total_dur * SR) + 1
    mix = np.zeros((n_mix, 2), np.float32)

    has_voice = False
    offset = 0.0
    for (spans, _), frames in zip(tl, frame_counts):
        for start, _end, audio_p in spans:
            if audio_p and Path(audio_p).is_file():
                clip = decode(audio_p)
                add(mix, clip, offset + start, 1.0)
                has_voice = True
        offset += frames / float(fps)

    # Compute compact 100 Hz speech envelope (~300 KB) before adding music/SFX so ducking uses negligible RAM
    env_hop = SR // 100  # 480 samples = 10 ms
    if has_voice:
        n_bins = n_mix // env_hop
        if n_bins > 0:
            amp_bin = np.abs(mix[:n_bins * env_hop]).mean(axis=1).reshape(n_bins, env_hop).mean(axis=1)
            win_bins = max(1, (SR // 3) // env_hop)
            kernel = np.ones(win_bins, dtype=np.float32) / float(win_bins)
            speech_env = np.convolve(amp_bin.astype(np.float32), kernel, mode="same")
        else:
            speech_env = np.zeros(1, dtype=np.float32)
    else:
        speech_env = None

    music = meta.get("music", "ambient" if has_voice else None)
    if music in (None, False, "", "none", "off"):
        music = None
    if music:
        base_gain = np.float32(meta.get("music_gain", 0.05))
        fade_n = float(SR * 1.5)
        if music == "ambient":
            # Synthesize ambient pad in 8-second chunks (~3 MB temp RAM instead of multi-GB float64 buffers)
            chords = [
                (110.0, 164.81, 220.0, 277.18),
                (87.31, 130.81, 220.0, 261.63),
                (98.0, 146.83, 196.0, 246.94),
            ]
            step = 8.0
            norm_est = np.float32(1.0 / 1.35)
            for i in range(int(total_dur // step) + 1):
                a = int(max(0.0, i * step - 1.0) * SR)
                b = min(n_mix, int(min(total_dur, (i + 1) * step + 1.0) * SR))
                if b <= a:
                    continue
                tt = np.arange(a, b, dtype=np.float32) / SR
                env = np.maximum(np.float32(0.0), np.sin(np.linspace(0.0, np.pi, b - a, dtype=np.float32))) ** np.float32(0.8)
                chunk = np.zeros((b - a, 2), dtype=np.float32)
                for k, f in enumerate(chords[i % 3]):
                    sc = np.float32(1.0 / (3 + k)) * norm_est
                    for ch_i, det in enumerate((0.997, 1.003)):
                        chunk[:, ch_i] += np.sin(np.float32(2.0 * np.pi * f * det) * tt + k) * env * sc
                idx = np.arange(a, b, dtype=np.float32)
                fade = np.minimum(1.0, np.minimum(idx, float(n_mix - 1) - idx) / fade_n).astype(np.float32)
                gain = np.full(b - a, base_gain, dtype=np.float32) * fade
                if speech_env is not None:
                    bins = np.clip(np.arange(a, b) // env_hop, 0, len(speech_env) - 1)
                    gain *= np.float32(1.0) - np.float32(0.65) * np.clip(speech_env[bins] / np.float32(0.04), 0.0, 1.0)
                mix[a:b] += chunk * gain[:, None]
        else:
            mpath = Path(music)
            if not mpath.is_file() and project is not None:
                mpath = Path(project) / str(music)
            m = decode(mpath)
            m_len = max(1, len(m))
            blk = SR * 10
            for a in range(0, n_mix, blk):
                b = min(n_mix, a + blk)
                pos = np.arange(a, b) % m_len
                chunk = m[pos]
                idx = np.arange(a, b, dtype=np.float32)
                fade = np.minimum(1.0, np.minimum(idx, float(n_mix - 1) - idx) / fade_n).astype(np.float32)
                gain = np.full(b - a, base_gain, dtype=np.float32) * fade
                if speech_env is not None:
                    bins = np.clip(np.arange(a, b) // env_hop, 0, len(speech_env) - 1)
                    gain *= np.float32(1.0) - np.float32(0.65) * np.clip(speech_env[bins] / np.float32(0.04), 0.0, 1.0)
                mix[a:b] += chunk * gain[:, None]

    sfx_enabled = meta.get("sfx", True) is not False and os.environ.get("TECHTOON_MUTE_SFX") != "1"
    if sfx_enabled:
        offset = 0.0
        for idx, (ch, (spans, _), frames) in enumerate(zip(story["chapters"], tl, frame_counts)):
            if idx > 0:
                if ch.get("transition", "auto") != "cut":
                    add(mix, whoosh(idx), offset, 0.10)
                add(mix, boom(), offset, 0.14)
            for beat, (b_start, b_end, _) in zip(ch.get("beats", []), spans):
                if beat.get("sound", True) is False:
                    continue
                acts = beat.get("do", [])
                step_dt = min(0.55, (b_end - b_start) * 0.55 / max(1, len(acts)))
                did_blip = False
                did_tick = False
                for k, act in enumerate(acts):
                    at = offset + b_start + (act["pos"] * (b_end - b_start) if "pos" in act else act.get("delay", k * step_dt))
                    if not did_blip and ("show" in act or "send" in act):
                        add(mix, blip(), at, 0.032)
                        did_blip = True
                    elif not did_tick and ("highlight" in act or "spotlight" in act):
                        add(mix, tick_sfx(), at, 0.022)
                        did_tick = True
            offset += frames / float(fps)

    out_p = Path(out_wav)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    blk = SR * 10
    with wave.open(str(out_p), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        for a in range(0, n_mix, blk):
            b = min(n_mix, a + blk)
            seg = np.tanh(mix[a:b] * np.float32(1.04)) / np.float32(1.04)
            seg = np.clip(np.nan_to_num(seg, nan=0.0), -1.0, 1.0)
            wf.writeframes((seg * 32767.0).astype(np.int16).tobytes())

    return {"has_voice": has_voice, "has_music": bool(music), "has_audio": has_voice or bool(music) or sfx_enabled}


def measure_loudnorm(mix_wav) -> dict | None:
    """Measure pass-1 loudnorm stats on finite mix WAV for 2-pass linear -14 LUFS mastering."""
    cmd = [
        "ffmpeg", "-hide_banner", "-y", "-i", str(mix_wav),
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
        "-f", "null", "-",
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        m = re.search(r"\{\s*\"input_i\"\s*:[\s\S]*?\}", res.stderr)
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None


def loudnorm_expr(stats: dict | None) -> str:
    if stats and all(k in stats for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")):
        return (
            f"loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}"
        )
    return "loudnorm=I=-14:TP=-1.5:LRA=11"
