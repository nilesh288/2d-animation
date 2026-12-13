"""Narration voiceover synthesis (Gemini Charon primary, Kokoro offline & edge-tts fallbacks)."""
import asyncio
import json
import os
import re
import subprocess
import time
import wave
from pathlib import Path

RATE = 48000
EXTS = (".wav", ".mp3", ".m4a", ".ogg")

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash-preview-tts"
GEMINI_TTS_MODELS = (
    "gemini-2.5-flash-preview-tts",
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
)
DEFAULT_GEMINI_VOICE = "Charon"
DEFAULT_GEMINI_STYLE = "Calm, clear, engaging tech documentary narration, steady moderate pace"

TTS_PRONUNCIATION_MAP = [
    (re.compile(pat, flags), repl)
    for pat, repl, flags in (
        (r"\bRAM\b", "ram", 0),
        (r"\bARM\b", "Arm", 0),
        (r"\blibncurses[- ]?dev\b", "lib en-curses dev", re.IGNORECASE),
        (r"\blibssl[- ]?dev\b", "lib S-S-L dev", re.IGNORECASE),
        (r"\blibelf[- ]?dev\b", "lib elf dev", re.IGNORECASE),
        (r"\bcpio\b", "C-P-I-O", re.IGNORECASE),
        (r"\blocalmodconfig\b", "local mod config", re.IGNORECASE),
        (r"\bolddefconfig\b", "old def config", re.IGNORECASE),
        (r"\btinyconfig\b", "tiny config", re.IGNORECASE),
        (r"\bkernelrelease\b", "kernel release", re.IGNORECASE),
        (r"\binitramfs\b", "in-it ram F-S", re.IGNORECASE),
        (r"\bdmesg\b", "d-message", re.IGNORECASE),
        (r"\bnographic\b", "no graphic", re.IGNORECASE),
        (r"\bnokaslr\b", "no K-A-S-L-R", re.IGNORECASE),
        (r"\b(?:Ctrl[- ]A|Control A)\b", "Control, A,", re.IGNORECASE),
        (r"\bqemu(?=-system|\b)", "Q-E-M-U", re.IGNORECASE),
        (r"\bKbuild\b", "K-build", re.IGNORECASE),
        (r"\bEFI\b", "E-F-I", 0),
        (r"\bBIOS\b", "bye-oss", 0),
        (r"\bmokutil\b", "mok-util", re.IGNORECASE),
        (r"\buname\b", "you-name", re.IGNORECASE),
        (r"\bnproc\b", "en-proc", re.IGNORECASE),
        (r"\bGRUB\b", "grub", 0),
        (r"\bNVMe\b", "N-V-M-E", re.IGNORECASE),
        (r"\bCLI\b", "C-L-I", 0),
        (r"\bCPU\b", "C-P-U", 0),
    )
]


def normalize_tts_pronunciation(text: str) -> str:
    out = text
    for pattern, repl in TTS_PRONUNCIATION_MAP:
        out = pattern.sub(repl, out)
    return out


def stem(scene_id, index):
    return f"{scene_id}_{index:02d}"


def find(project, scene_id, index):
    for ext in EXTS:
        p = Path(project) / "voice" / (stem(scene_id, index) + ext)
        if p.is_file():
            return p
    return None


def duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def _load_gemini_api_key() -> str | None:
    """Return GEMINI_API_KEY / GOOGLE_API_KEY from env or nearby .env files."""
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if key:
        return key.strip()
    here = Path(__file__).resolve().parents[2]
    for env_path in (Path.cwd() / ".env", here / ".env", here.parent / ".env"):
        if not env_path.is_file():
            continue
        for raw in env_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip().removeprefix("export ").strip()
            if k in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
                val = v.strip().strip("\"'")
                if val:
                    return val
    return None


def _gemini_tts_pcm(client, types, model: str, prompt: str, voice_name: str) -> bytes:
    """Call Gemini TTS with bounded backoff retries on transient errors (fail fast on daily quota 0/exhausted)."""
    delays = (2, 6, 15)
    for attempt in range(len(delays) + 1):
        try:
            resp = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
                        )
                    ),
                ),
            )
            cands = getattr(resp, "candidates", None) or []
            parts = getattr(cands[0].content, "parts", None) if cands else None
            pcm = parts[0].inline_data.data if parts and getattr(parts[0], "inline_data", None) else None
            if not pcm:
                raise RuntimeError("Empty audio payload from Gemini TTS")
            return pcm
        except Exception as exc:
            msg = str(exc)
            if "GenerateRequestsPerDay" in msg or '"quotaValue": "0"' in msg:
                raise
            if attempt >= len(delays):
                raise
            wait = delays[attempt]
            print(f"voice (gemini) retry {attempt + 1}/{len(delays)} in {wait}s: {msg[:180]}", flush=True)
            time.sleep(wait)
    raise RuntimeError("Unreachable")


_NUM_WORDS = {
    "0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five",
    "6": "six", "7": "seven", "8": "eight", "9": "nine", "10": "ten",
    "11": "eleven", "12": "twelve", "13": "thirteen", "14": "fourteen", "15": "fifteen",
    "16": "sixteen", "17": "seventeen", "18": "eighteen", "19": "nineteen", "20": "twenty",
    "1st": "first", "2nd": "second", "3rd": "third", "4th": "fourth", "5th": "fifth",
    "6th": "sixth", "7th": "seventh", "8th": "eighth", "9th": "ninth", "10th": "tenth",
}


def _tok(s: str) -> list[str]:
    return [_NUM_WORDS.get(t, t) for t in re.findall(r"[a-z0-9']+", str(s).lower().replace("\u2019", "'"))]

def alignment_path(project, chapter_id, beat_index):
    return Path(project) / "voice" / (stem(chapter_id, beat_index) + ".words.json")


def read_alignment(project, chapter_id, beat_index):
    path = alignment_path(project, chapter_id, beat_index)
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload.get("words", []) if isinstance(payload, dict) else []
    except (OSError, json.JSONDecodeError):
        return []


def _estimated_word_spans(text, seconds):
    """Deterministic word timing fallback when a word aligner is not installed."""
    raw_words = re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)?", text)
    if not raw_words:
        return []
    weights = [max(1, len(re.sub(r"[^A-Za-z0-9]", "", word))) for word in raw_words]
    pauses = [0.10 if re.search(r"[.!?;:,]$", word) else 0.0 for word in raw_words]
    seconds = max(0.05, float(seconds))
    pause_total = sum(pauses)
    if pause_total > seconds * 0.12 and pause_total > 0:
        scale = seconds * 0.12 / pause_total
        pauses = [value * scale for value in pauses]
    available = max(0.01, seconds - sum(pauses))
    total = float(sum(weights)) or 1.0
    cursor = 0.0
    result = []
    for word, weight, pause in zip(raw_words, weights, pauses):
        span = available * weight / total
        result.append({"word": word, "start": round(cursor, 4), "end": round(min(seconds, cursor + span), 4)})
        cursor += span + pause
    return result


def ensure_word_alignments(project, story, force=False):
    """Create per-beat word timestamps with faster-whisper, or deterministic estimates as fallback."""
    import difflib

    pending = []
    for chapter in story.get("chapters", []):
        for index, beat in enumerate(chapter.get("beats", [])):
            audio_path = find(project, chapter["id"], index)
            if not audio_path:
                continue
            target = alignment_path(project, chapter["id"], index)
            if target.is_file() and not force and target.stat().st_mtime >= audio_path.stat().st_mtime:
                continue
            pending.append((chapter, index, beat, audio_path, target))
    if not pending:
        return 0

    model = None
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel(
            os.environ.get("TECHTOON_WHISPER_MODEL", "base.en"),
            device=os.environ.get("TECHTOON_WHISPER_DEVICE", "cpu"),
            compute_type=os.environ.get("TECHTOON_WHISPER_COMPUTE", "int8"),
        )
    except Exception as exc:
        print(f"word aligner unavailable; using estimated timing: {str(exc)[:140]}", flush=True)

    created = 0
    for chapter, index, beat, audio_path, target in pending:
            try:
                seconds = duration(audio_path)
            except Exception:
                continue
            script_words = re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)?", beat.get("say", ""))
            aligned = None
            method = "estimated"
            if model is not None and script_words:
                try:
                    segments, _ = model.transcribe(str(audio_path), word_timestamps=True, language="en")
                    heard, spans = [], []
                    for segment in segments:
                        for item in segment.words or []:
                            parts = _tok(item.word)
                            if not parts:
                                continue
                            duration_per = (float(item.end) - float(item.start)) / len(parts)
                            for part_index, part in enumerate(parts):
                                heard.append(part)
                                spans.append((float(item.start) + part_index * duration_per,
                                              float(item.start) + (part_index + 1) * duration_per))
                    wanted = [_tok(word)[0] if _tok(word) else "" for word in script_words]
                    mapped = [None] * len(wanted)
                    matcher = difflib.SequenceMatcher(None, wanted, heard, autojunk=False)
                    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
                        if tag == "equal":
                            for offset in range(i2 - i1):
                                mapped[i1 + offset] = spans[j1 + offset]
                        elif tag == "replace" and i2 > i1 and j2 > j1 and (i2-i1) <= 3 and (j2-j1) <= 3:
                            left, right = spans[j1][0], spans[j2-1][1]
                            weights = [max(1, len(wanted[k])) for k in range(i1, i2)]
                            total = float(sum(weights))
                            cursor = left
                            for k, weight in zip(range(i1, i2), weights):
                                end = cursor + (right-left) * weight / total
                                mapped[k] = (cursor, end)
                                cursor = end
                    coverage = sum(span is not None for span in mapped) / max(1, len(mapped))
                    if coverage >= 0.55:
                        cursor = 0
                        while cursor < len(mapped):
                            if mapped[cursor] is not None:
                                cursor += 1
                                continue
                            run_start = cursor
                            while cursor < len(mapped) and mapped[cursor] is None:
                                cursor += 1
                            left = mapped[run_start - 1][1] if run_start > 0 and mapped[run_start - 1] else 0.0
                            right = mapped[cursor][0] if cursor < len(mapped) and mapped[cursor] else seconds
                            run_weights = [max(1, len(wanted[j])) for j in range(run_start, cursor)]
                            total_weight = float(sum(run_weights)) or 1.0
                            position = left
                            for j, weight in zip(range(run_start, cursor), run_weights):
                                next_position = position + (right - left) * weight / total_weight
                                mapped[j] = (position, next_position)
                                position = next_position
                        aligned = [
                            {"word": word, "start": round(max(0.0, span[0]), 4),
                             "end": round(min(seconds, max(span[0] + 0.01, span[1])), 4)}
                            for word, span in zip(script_words, mapped)
                        ]
                        method = "whisper_word_timestamps"
                except Exception as exc:
                    print(f"word alignment warning for {audio_path.name}: {str(exc)[:120]}", flush=True)
            if aligned is None:
                aligned = _estimated_word_spans(beat.get("say", ""), seconds)
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(".tmp.json")
            tmp.write_text(json.dumps({"method": method, "audio": audio_path.name, "words": aligned},
                                      ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(target)
            created += 1
    print(f"word alignment: {created} file(s) created ({'Whisper' if model else 'estimated timing'})", flush=True)
    return created



def _slice_batch_wav(batch_wav: Path, beats: list[tuple[str, str]], out_dir: Path, sr: int = 24000, whisper_model=None) -> None:
    """Align a multi-beat Gemini TTS WAV via faster-whisper + longest silence-gap midpoint into per-beat WAVs."""
    import difflib
    import numpy as np

    with wave.open(str(batch_wav), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
        sr = wf.getframerate()
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    total_dur = len(samples) / float(sr)

    if len(beats) == 1:
        sid, _ = beats[0]
        target = out_dir / f"{sid}.wav"
        tmp = target.with_suffix(".tmp.wav")
        with wave.open(str(tmp), "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(raw)
        tmp.replace(target)
        print("voice (gemini):", target.name, flush=True)
        return

    if whisper_model is None:
        from faster_whisper import WhisperModel
        whisper_model = WhisperModel("base.en", device="cpu", compute_type="int8")

    segs, _ = whisper_model.transcribe(
        str(batch_wav),
        word_timestamps=True,
        language="en",
    )
    w_toks, w_spans = [], []
    for s in segs:
        for w in s.words:
            ts = _tok(w.word)
            if not ts:
                continue
            d = (float(w.end) - float(w.start)) / len(ts)
            for k, tok in enumerate(ts):
                w_toks.append(tok)
                w_spans.append((float(w.start) + k * d, float(w.start) + (k + 1) * d))

    script_toks, beat_ranges = [], []
    for _, txt in beats:
        s0 = len(script_toks)
        script_toks.extend(_tok(txt) or ["word"])
        beat_ranges.append((s0, len(script_toks)))

    # Anchor strictly on SequenceMatcher matches; keep gaps unassigned so we never smear across silence pauses.
    times: list[tuple[float, float] | None] = [None] * len(script_toks)
    sm = difflib.SequenceMatcher(None, script_toks, w_toks, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                times[i1 + k] = w_spans[j1 + k]
        elif tag == "replace" and (i2 - i1) <= 2 and (j2 - j1) <= 2:
            s_t, e_t = w_spans[j1][0], w_spans[j2 - 1][1]
            wts = [len(script_toks[i]) + 1 for i in range(i1, i2)]
            tot = float(sum(wts)) or 1.0
            cur = s_t
            for i, wt in zip(range(i1, i2), wts):
                d = (e_t - s_t) * wt / tot
                times[i] = (cur, cur + d)
                cur += d

    # 10 ms RMS energy curve; find longest silence runs cleanly instead of single-bin plosive dips
    hop = max(1, sr // 100)
    trim_len = (len(samples) // hop) * hop
    rms = np.sqrt((samples[:trim_len].reshape(-1, hop) ** 2).mean(axis=1)) if trim_len else np.zeros(1)
    if len(rms) >= 3:
        rms = np.convolve(rms, np.ones(3) / 3.0, mode="same")
    noise_floor = float(np.percentile(rms, 10)) if len(rms) > 20 else 0.002
    sil_thresh = max(0.008, noise_floor * 3.0)

    def _silence_midpoint(t_a: float, t_b: float) -> float:
        lo = max(0, int(max(0.0, t_a - 0.08) / 0.01))
        hi = min(len(rms) - 1, int(min(total_dur, t_b + 0.08) / 0.01))
        if hi <= lo:
            return 0.5 * (t_a + t_b)
        seg_rms = rms[lo:hi + 1]
        is_sil = seg_rms <= sil_thresh
        best_len, best_mid = 0, None
        run_start = None
        for idx_r, quiet in enumerate(is_sil):
            if quiet and run_start is None:
                run_start = idx_r
            elif not quiet and run_start is not None:
                rlen = idx_r - run_start
                if rlen > best_len:
                    best_len = rlen
                    best_mid = lo + 0.5 * (run_start + idx_r - 1)
                run_start = None
        if run_start is not None:
            rlen = len(is_sil) - run_start
            if rlen > best_len:
                best_len = rlen
                best_mid = lo + 0.5 * (run_start + len(is_sil) - 1)
        if best_mid is not None and best_len >= 6:  # >= 60 ms real inter-sentence pause
            return float(best_mid) * 0.01 + 0.005
        # Fallback: minimum of 50 ms smoothed RMS strictly inside [t_a, t_b] if wide enough
        inner_lo = max(0, int(t_a / 0.01))
        inner_hi = min(len(rms) - 1, int(t_b / 0.01))
        if inner_hi > inner_lo:
            sub = np.convolve(rms[inner_lo:inner_hi + 1], np.ones(5) / 5.0, mode="same")
            return (inner_lo + int(np.argmin(sub))) * 0.01 + 0.005
        return 0.5 * (t_a + t_b)

    first_m0 = next(((k, times[k]) for k in range(*beat_ranges[0]) if times[k] is not None), None)
    first_speech = (first_m0[1][0] - 0.35 * (first_m0[0] - beat_ranges[0][0])) if first_m0 else (w_spans[0][0] if w_spans else 0.0)
    last_mN = next(((k, times[k]) for k in range(beat_ranges[-1][1] - 1, beat_ranges[-1][0] - 1, -1) if times[k] is not None), None)
    last_speech = (last_mN[1][1] + 0.35 * (beat_ranges[-1][1] - 1 - last_mN[0])) if last_mN else (w_spans[-1][1] if w_spans else total_dur)
    last_speech = max(last_speech, w_spans[-1][1] if w_spans else total_dur)
    cuts = [max(0.0, first_speech - 0.14)]
    for b_idx in range(len(beats) - 1):
        s0, s1 = beat_ranges[b_idx]
        n0, n1 = beat_ranges[b_idx + 1]
        last_m = next(((k, times[k]) for k in range(s1 - 1, s0 - 1, -1) if times[k] is not None), None)
        next_m = next(((k, times[k]) for k in range(n0, n1) if times[k] is not None), None)
        tail_miss = (s1 - 1 - last_m[0]) if last_m else 0
        head_miss = (next_m[0] - n0) if next_m else 0
        t_end = last_m[1][1] + 0.35 * tail_miss if last_m else cuts[-1] + 0.5
        t_next = next_m[1][0] - 0.35 * head_miss if next_m else min(total_dur, t_end + 0.6)
        search_lo = max(cuts[-1] + 0.25, (last_m[1][1] if last_m else t_end) - 0.05)
        search_hi = min(total_dur - 0.25, max(t_next, t_end + 0.45) + (0.05 if next_m and head_miss == 0 else 0.20))
        if search_hi < search_lo:
            search_lo, search_hi = min(t_end, t_next), max(t_end, t_next)
        c_t = _silence_midpoint(search_lo, search_hi)
        cut_bin = min(len(rms) - 1, max(0, int(c_t / 0.01)))
        if rms[cut_bin] > sil_thresh:
            wid_lo = max(cuts[-1] + 0.30, c_t - 0.80)
            wid_hi = min(total_dur - 0.25, c_t + 0.80)
            if wid_hi > wid_lo:
                c_alt = _silence_midpoint(wid_lo, wid_hi)
                alt_bin = min(len(rms) - 1, max(0, int(c_alt / 0.01)))
                if rms[alt_bin] < rms[cut_bin]:
                    c_t = c_alt
                    cut_bin = alt_bin
        if rms[cut_bin] > sil_thresh * 1.5:
            print(f"  [warn] tight cut between {beats[b_idx][0]} and {beats[b_idx + 1][0]} at {c_t:.2f}s (rms={rms[cut_bin]:.4f})", flush=True)
        c_t = max(cuts[-1] + 0.25, min(total_dur - 0.25, c_t))
        cuts.append(c_t)
    cuts.append(min(total_dur, last_speech + 0.30))

    fade_n = int(0.006 * sr)
    pad_n = int(0.06 * sr)
    w_edge = int(0.025 * sr)
    for b_idx, (sid, _) in enumerate(beats):
        i0 = max(0, int(cuts[b_idx] * sr))
        i1 = min(len(samples), int(cuts[b_idx + 1] * sr))
        seg = samples[i0:i1].copy()
        if len(seg) > 2 * fade_n and fade_n > 0:
            seg[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
            seg[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
        leading_pad = False
        if len(seg) >= w_edge:
            if float(np.sqrt(np.mean(seg[:w_edge] ** 2))) > 0.015:
                seg = np.concatenate([np.zeros(pad_n, dtype=np.float32), seg])
                leading_pad = True
            if float(np.sqrt(np.mean(seg[-w_edge:] ** 2))) > 0.015:
                seg = np.concatenate([seg, np.zeros(pad_n, dtype=np.float32)])
        pcm16 = (np.clip(seg, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes()
        target = out_dir / f"{sid}.wav"
        tmp = target.with_suffix(".tmp.wav")
        with wave.open(str(tmp), "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(pcm16)
        tmp.replace(target)

        # Persist the same Whisper word timestamps used to cut the batch, relative to this beat WAV.
        s0, s1 = beat_ranges[b_idx]
        local_spans = [times[k] for k in range(s0, s1)]
        cursor = 0
        while cursor < len(local_spans):
            if local_spans[cursor] is not None:
                cursor += 1
                continue
            run_start = cursor
            while cursor < len(local_spans) and local_spans[cursor] is None:
                cursor += 1
            left = local_spans[run_start - 1][1] if run_start > 0 and local_spans[run_start - 1] else cuts[b_idx]
            right = local_spans[cursor][0] if cursor < len(local_spans) and local_spans[cursor] else cuts[b_idx + 1]
            run_weights = [max(1, len(script_toks[s0 + j])) for j in range(run_start, cursor)]
            total_weight = float(sum(run_weights)) or 1.0
            position = left
            for j, weight in zip(range(run_start, cursor), run_weights):
                next_position = position + (right - left) * weight / total_weight
                local_spans[j] = (position, next_position)
                position = next_position
        word_items = []
        lead_offset = pad_n / float(sr) if leading_pad else 0.0
        for token_index, token_text in enumerate(script_toks[s0:s1]):
            span = local_spans[token_index]
            start_time = max(0.0, span[0] - cuts[b_idx]) + lead_offset
            end_time = max(start_time + 0.01, span[1] - cuts[b_idx]) + lead_offset
            word_items.append({"word": token_text, "start": round(start_time, 4),
                               "end": round(min(len(seg) / float(sr), end_time), 4)})
        align_path = out_dir / f"{sid}.words.json"
        align_tmp = align_path.with_suffix(".tmp.json")
        align_tmp.write_text(json.dumps({"method": "whisper_batch", "audio": target.name,
                                         "words": word_items}, ensure_ascii=False, indent=2), encoding="utf-8")
        align_tmp.replace(align_path)
        print(f"voice (gemini): {target.name} ({len(seg)/sr:.2f}s)", flush=True)


def audit_edges(project, story, thresh: float = 0.018) -> list[tuple[str, float, float]]:
    """Return any beat audio WAVs whose leading/trailing 25 ms RMS exceeds thresh (possible mid-word cut)."""
    import numpy as np

    flagged = []
    for ch in story["chapters"]:
        for i in range(len(ch["beats"])):
            p = find(project, ch["id"], i)
            if not p or p.suffix.lower() != ".wav":
                continue
            with wave.open(str(p), "rb") as wf:
                sr = wf.getframerate()
                x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            w = min(len(x), int(0.025 * sr))
            if w <= 0:
                continue
            r0 = float(np.sqrt(np.mean(x[:w] ** 2)))
            r1 = float(np.sqrt(np.mean(x[-w:] ** 2)))
            if r0 > thresh or r1 > thresh:
                flagged.append((p.name, r0, r1))
    return flagged


def synthesize_gemini(
    project,
    story,
    voice_name: str = DEFAULT_GEMINI_VOICE,
    force: bool = False,
    style: str = DEFAULT_GEMINI_STYLE,
    model: str | None = None,
    batch_words: int = 370,
):
    """Synthesize narration WAVs using Gemini TTS (Charon documentary voice), batching beats under quota."""
    api_key = _load_gemini_api_key()
    if not api_key:
        raise SystemExit(
            "GEMINI_API_KEY (or GOOGLE_API_KEY) is not set. Add it to .env or export it first, or pass --provider kokoro."
        )
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise SystemExit("Install google-genai first: pip install google-genai") from exc

    out = Path(project) / "voice"
    out.mkdir(exist_ok=True)
    pending = [
        (stem(ch["id"], i), beat["say"])
        for ch in story["chapters"]
        for i, beat in enumerate(ch["beats"])
        if force or not find(project, ch["id"], i)
    ]
    if not pending:
        return

    try:
        from faster_whisper import WhisperModel
        whisper_model = WhisperModel("base.en", device="cpu", compute_type="int8")
        can_batch = True
    except Exception as exc:
        print(f"voice (gemini): Whisper unavailable; generating one beat per request: {str(exc)[:140]}", flush=True)
        whisper_model = None
        can_batch = False

    batches, cur, cw = [], [], 0
    for item in pending:
        w = len(item[1].split())
        if can_batch and (not cur or cw + w <= batch_words):
            cur.append(item)
            cw += w
        elif can_batch:
            batches.append(cur)
            cur, cw = [item], w
        else:
            batches.append([item])
    if cur:
        batches.append(cur)

    client = genai.Client(api_key=api_key)
    models = (model,) if model else GEMINI_TTS_MODELS
    batch_dir = Path(project) / "out" / "voice_batches"
    batch_dir.mkdir(parents=True, exist_ok=True)

    for idx, batch in enumerate(batches):
        prompt = f"Read the following narration in this style: {style}.\n\n" + "\n\n".join(t for _, t in batch)
        pcm = None
        last_err = None
        for m in models:
            try:
                pcm = _gemini_tts_pcm(client, types, m, prompt, voice_name)
                break
            except Exception as exc:
                last_err = exc
                print(f"voice (gemini) model {m} skipped: {str(exc)[:160]}", flush=True)
        if pcm is None:
            raise last_err
        seg_wav = batch_dir / f"batch_{idx:02d}.wav"
        with wave.open(str(seg_wav), "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(24000); wf.writeframes(pcm)
        _slice_batch_wav(seg_wav, batch, out, sr=24000, whisper_model=whisper_model)
    for name, r0, r1 in audit_edges(project, story):
        print(f"  [warn] edge speech in {name}: start_rms={r0:.4f} end_rms={r1:.4f}", flush=True)
    ensure_word_alignments(project, story)


def _find_kokoro_config(config_path=None) -> tuple[Path, Path]:
    if config_path:
        cfg_p = Path(config_path).resolve()
        return cfg_p, cfg_p.parent.parent
    here = Path(__file__).resolve().parents[2]
    for cand in (
        here / ".agents" / "voice_config.json",
        here.parent / ".agents" / "voice_config.json",
    ):
        if cand.is_file():
            return cand, cand.parent.parent
    raise SystemExit("Could not locate .agents/voice_config.json; pass --kokoro <path>.")


def synthesize_kokoro(project, story, config_path=None, force=False):
    """Offline voice with kokoro-onnx, using .agents/voice_config.json + pronunciation map."""
    import numpy as np
    from kokoro_onnx import Kokoro

    cfg_p, root = _find_kokoro_config(config_path)
    cfg = json.loads(cfg_p.read_text(encoding="utf-8"))
    engine = Kokoro(str(root / cfg["model_path"]), str(root / cfg["voices_path"]))
    style = sum(engine.get_voice_style(name) * weight for name, weight in cfg["voice_blend"].items())
    out = Path(project) / "voice"
    out.mkdir(exist_ok=True)
    for ch in story["chapters"]:
        for i, beat in enumerate(ch["beats"]):
            if find(project, ch["id"], i) and not force:
                continue
            spoken = normalize_tts_pronunciation(beat["say"])
            samples, rate = engine.create(
                spoken, voice=style, speed=float(cfg.get("speed", 1.10)), lang=cfg.get("lang", "en-us")
            )
            target = out / (stem(ch["id"], i) + ".wav")
            with wave.open(str(target), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes((np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes())
            print("voice (kokoro):", target.name, flush=True)
    ensure_word_alignments(project, story)


def synthesize(project, story, voice_name, force=False, rate="+0%"):
    """Create one mp3 per line with edge-tts (pip install edge-tts; needs internet)."""
    try:
        import edge_tts
    except ImportError:
        raise SystemExit("edge-tts is not installed: pip install edge-tts\n"
                         f"Or put your own recordings in {project}/voice/ (c1_00.mp3, ...).")
    out = Path(project) / "voice"
    out.mkdir(exist_ok=True)

    async def run():
        for ch in story["chapters"]:
            for i, beat in enumerate(ch["beats"]):
                if find(project, ch["id"], i) and not force:
                    continue
                target = out / (stem(ch["id"], i) + ".mp3")
                await edge_tts.Communicate(beat["say"], voice_name, rate=rate).save(str(target))
                print("voice:", target.name)

    asyncio.run(run())
    ensure_word_alignments(project, story)


def build_track(timeline, frame_counts, fps, out_path):
    """Lay every line at its start time in one mono WAV matching the video length."""
    total = sum(frame_counts) / fps
    buf = bytearray(int(total * RATE) * 2)
    offset = 0.0
    for (spans, _), frames in zip(timeline, frame_counts):
        for start, _end, audio in spans:
            if not audio:
                continue
            pcm = subprocess.run(
                ["ffmpeg", "-v", "error", "-i", str(audio), "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                capture_output=True, check=True).stdout
            at = int((offset + start) * RATE) * 2
            pcm = pcm[:max(0, len(buf) - at)]
            buf[at:at + len(pcm)] = pcm
        offset += frames / fps
    with wave.open(str(out_path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(buf))
