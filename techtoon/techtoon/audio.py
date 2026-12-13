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
    """Mix narration, music and effects in bounded-memory blocks; never allocate a full-film PCM array."""
    meta = story.get("meta", {})
    total_dur = max(0.5, sum(frame_counts) / float(fps))
    n_total = int(total_dur * SR) + 1
    block_seconds = max(1, min(30, int(os.environ.get("TECHTOON_AUDIO_BLOCK_SECONDS", "10"))))
    block_samples = block_seconds * SR

    voice_entries = []
    offset = 0.0
    has_voice = False
    for (spans, _), frames in zip(tl, frame_counts):
        for start, end, audio_path in spans:
            if audio_path and Path(audio_path).is_file():
                a = int((offset + start) * SR)
                b = min(n_total, a + max(1, int((end - start) * SR)))
                voice_entries.append((a, b, Path(audio_path)))
                has_voice = True
        offset += frames / float(fps)

    music = meta.get("music", "ambient" if has_voice else None)
    if music in (None, False, "", "none", "off"):
        music = None
    base_gain = np.float32(meta.get("music_gain", 0.05))
    music_clip = None
    if music and music != "ambient":
        music_path = Path(music)
        if not music_path.is_file() and project is not None:
            music_path = Path(project) / str(music)
        if not music_path.is_file():
            raise FileNotFoundError(f"Music file not found: {music_path}")
        music_clip = decode(music_path)

    sfx_enabled = meta.get("sfx", True) is not False and os.environ.get("TECHTOON_MUTE_SFX") != "1"
    sfx_events = []
    if sfx_enabled:
        offset = 0.0
        for chapter_index, (chapter, (spans, _), frames) in enumerate(zip(story["chapters"], tl, frame_counts)):
            if chapter_index > 0:
                if chapter.get("transition", "auto") != "cut":
                    sfx_events.append((int(offset * SR), whoosh(chapter_index).astype(np.float32), 0.10))
                sfx_events.append((int(offset * SR), boom().astype(np.float32), 0.14))
            for beat, (beat_start, beat_end, _audio_path) in zip(chapter.get("beats", []), spans):
                if beat.get("sound", True) is False:
                    continue
                actions = beat.get("do", [])
                step_dt = min(0.55, (beat_end - beat_start) * 0.55 / max(1, len(actions)))
                did_blip = False
                did_tick = False
                for action_index, action in enumerate(actions):
                    at = offset + beat_start + (
                        action["pos"] * (beat_end - beat_start)
                        if "pos" in action else action.get("delay", action_index * step_dt)
                    )
                    if not did_blip and ("show" in action or "send" in action):
                        sfx_events.append((int(at * SR), blip().astype(np.float32), 0.032))
                        did_blip = True
                    elif not did_tick and ("highlight" in action or "spotlight" in action):
                        sfx_events.append((int(at * SR), tick_sfx().astype(np.float32), 0.022))
                        did_tick = True
            offset += frames / float(fps)

    out_path = Path(out_wav)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    voice_cache = {}
    env_hop = SR // 100
    chords = (
        (110.0, 164.81, 220.0, 277.18),
        (87.31, 130.81, 220.0, 261.63),
        (98.0, 146.83, 196.0, 246.94),
    )
    fade_samples = int(SR * 1.5)

    with wave.open(str(out_path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(SR)
        for block_start in range(0, n_total, block_samples):
            block_end = min(n_total, block_start + block_samples)
            count = block_end - block_start
            mix = np.zeros((count, 2), dtype=np.float32)

            # Add only voice clips overlapping this block. Keep just active decoded clips in memory.
            for clip_start, clip_end, path in voice_entries:
                if clip_end <= block_start or clip_start >= block_end:
                    continue
                key = str(path)
                clip = voice_cache.get(key)
                if clip is None:
                    clip = decode(path)
                    voice_cache[key] = clip
                src_start = max(0, block_start - clip_start)
                dst_start = max(0, clip_start - block_start)
                length = min(len(clip) - src_start, count - dst_start, clip_end - max(block_start, clip_start))
                if length > 0:
                    mix[dst_start:dst_start + length] += clip[src_start:src_start + length]
            for clip_start, clip_end, path in voice_entries:
                if clip_end <= block_end:
                    voice_cache.pop(str(path), None)

            # Compact 100 Hz speech envelope drives music ducking within this block.
            trim = (count // env_hop) * env_hop
            if has_voice and trim:
                samples = np.abs(mix[:trim]).reshape(-1, env_hop, 2).mean(axis=(1, 2))
                kernel = np.ones(33, dtype=np.float32) / 33.0
                speech_env = np.convolve(samples.astype(np.float32), kernel, mode="same")
                sample_bins = np.minimum(np.arange(count) // env_hop, len(speech_env) - 1)
                duck = np.float32(1.0) - np.float32(0.65) * np.clip(
                    speech_env[sample_bins] / np.float32(0.04), 0.0, 1.0
                )
            else:
                duck = np.ones(count, dtype=np.float32)

            if music:
                if music == "ambient":
                    music_chunk = np.zeros((count, 2), dtype=np.float32)
                    first_chord = max(0, int((block_start / SR) // 8) - 1)
                    last_chord = int((block_end / SR) // 8) + 1
                    for chord_index in range(first_chord, last_chord + 1):
                        seg_a = max(block_start, int(max(0.0, chord_index * 8.0 - 1.0) * SR))
                        seg_b = min(block_end, int(min(total_dur, (chord_index + 1) * 8.0 + 1.0) * SR))
                        if seg_b <= seg_a:
                            continue
                        local_a, local_b = seg_a - block_start, seg_b - block_start
                        tt = np.arange(seg_a, seg_b, dtype=np.float32) / SR
                        env = np.maximum(
                            np.float32(0.0),
                            np.sin(np.linspace(0.0, np.pi, seg_b - seg_a, dtype=np.float32)),
                        ) ** np.float32(0.8)
                        for note_index, frequency in enumerate(chords[chord_index % len(chords)]):
                            scale = np.float32(1.0 / (3 + note_index) / 1.35)
                            for channel, detune in enumerate((0.997, 1.003)):
                                music_chunk[local_a:local_b, channel] += (
                                    np.sin(np.float32(2.0 * np.pi * frequency * detune) * tt + note_index)
                                    * env * scale
                                )
                else:
                    indices = np.arange(block_start, block_end) % max(1, len(music_clip))
                    music_chunk = music_clip[indices]
                indices = np.arange(block_start, block_end, dtype=np.float32)
                fade = np.minimum(1.0, np.minimum(indices, float(n_total - 1) - indices) / max(1.0, fade_samples))
                gain = np.float32(base_gain) * fade * duck
                mix += music_chunk * gain[:, None]

            # Effects are short and are added only to the block they overlap.
            for effect_start, effect, gain in sfx_events:
                effect_end = effect_start + len(effect)
                if effect_end <= block_start or effect_start >= block_end:
                    continue
                src_start = max(0, block_start - effect_start)
                dst_start = max(0, effect_start - block_start)
                length = min(len(effect) - src_start, count - dst_start)
                if length > 0:
                    mix[dst_start:dst_start + length] += effect[src_start:src_start + length] * np.float32(gain)

            mix = np.tanh(mix * np.float32(1.04)) / np.float32(1.04)
            mix = np.clip(np.nan_to_num(mix, nan=0.0), -1.0, 1.0)
            wav.writeframes((mix * 32767.0).astype(np.int16).tobytes())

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
