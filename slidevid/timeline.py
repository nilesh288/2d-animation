"""Narration timing. Script words (from beat texts) are aligned to word timestamps so every animation
is anchored to the moment its key word is spoken. Three timing sources:
  words    - a words.json from any aligner/TTS (list of {word,start,end})
  whisper  - faster-whisper word timestamps on the narration audio
  estimate - no alignment: spread words over the audio length (or wpm) - good enough for previews
"""
import difflib
import json
import math
import os
import re
import subprocess

STOP = {"the", "a", "an", "of", "to", "and", "in", "is", "it", "that", "this", "for", "on", "with", "as", "at", "by", "or", "its"}


def tokenize(s):
    return re.findall(r"[a-z0-9']+", str(s).lower().replace("\u2019", "'"))


def audio_duration(path):
    """Return a positive finite media duration, or None when ffprobe cannot read it."""
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        return None
    try:
        duration = float(r.stdout.strip())
    except (TypeError, ValueError):
        return None
    return duration if math.isfinite(duration) and duration > 0 else None


# ------------------------------------------------------------ sources ----
def load_words(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if isinstance(d, dict):
        if "words" in d:
            d = d["words"]
        elif "chunks" in d:
            # Expand Kokoro chunk timestamps cleanly if only chunk spans are present
            exp = []
            for ch in d["chunks"]:
                rws = str(ch.get("text", "")).split()
                t0, t1 = float(ch["start"]), float(ch["end"])
                if not rws or t1 <= t0:
                    continue
                wts = [max(2.0, len(re.sub(r"[^a-zA-Z0-9']", "", w)) + 1.5) for w in rws]
                tot = sum(wts) or 1.0
                cur = t0
                for w, wt in zip(rws, wts):
                    wd = (t1 - t0) * (wt / tot)
                    exp.append({"word": w, "start": cur, "end": cur + wd})
                    cur += wd
            d = exp
        elif "segments" in d:
            d = [w for s in d["segments"] for w in s.get("words", [])]
        else:
            raise ValueError("words.json: expected a list, or an object with 'words', 'chunks', or 'segments'")
    if not isinstance(d, list) or not d:
        raise ValueError("words.json contains no word timestamps")
    out = []
    previous_start = -1.0
    for idx, w in enumerate(d):
        if not isinstance(w, dict):
            raise ValueError(f"words.json item {idx} must be an object")
        txt = w.get("word", w.get("text", ""))
        try:
            start, end = float(w["start"]), float(w["end"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"words.json item {idx} needs numeric start/end values") from None
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            raise ValueError(f"words.json item {idx} has invalid time range [{start}, {end}]")
        if start < previous_start:
            raise ValueError(f"words.json timestamps are out of order at item {idx}")
        if not str(txt).strip():
            raise ValueError(f"words.json item {idx} has an empty word")
        out.append({"word": str(txt), "start": start, "end": end})
        previous_start = start
    return out


def whisper_words(audio, script_text="", model="base.en", language="en"):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise SystemExit("faster-whisper is not installed. Run: pip install faster-whisper  (or use --words / --estimate)")
    m = WhisperModel(model, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(audio, word_timestamps=True, language=language,
                           initial_prompt=" ".join(script_text.split()[:120]) or None)
    return [{"word": w.word, "start": float(w.start), "end": float(w.end)} for s in segs for w in s.words]


def estimate_words(units, total=None, wpm=150.0, lead=0.3, tail=0.8):
    """units: list of (token, pause_after_seconds). Returns word list with proportional timing."""
    weights = [len(t) + 1.5 for t, _ in units]
    pauses = [p for _, p in units]
    if total is None:
        speech = len(units) * 60.0 / wpm
        total = lead + speech + sum(pauses) + tail
    avail = max(1.0, total - lead - tail - sum(pauses))
    k = avail / max(1e-6, sum(weights))
    t = lead
    out = []
    for (tok, _), wt, pz in zip(units, weights, pauses):
        out.append({"word": tok, "start": t, "end": t + wt * k})
        t += wt * k + pz
    return out, total


# ----------------------------------------------------------- mapping ----
def _expand(words):
    toks, spans = [], []
    for w in words:
        ts = tokenize(w["word"])
        if not ts:
            continue
        d = (w["end"] - w["start"]) / len(ts)
        for i, t in enumerate(ts):
            toks.append(t)
            spans.append((w["start"] + i * d, w["start"] + (i + 1) * d))
    return toks, spans


def map_script_to_times(script_toks, words):
    b, spans = _expand(words)
    n = len(script_toks)
    times = [None] * n
    sm = difflib.SequenceMatcher(None, script_toks, b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                times[i1 + k] = spans[j1 + k]
        elif tag == "replace":
            s, e = spans[j1][0], spans[j2 - 1][1]
            wts = [len(script_toks[i]) + 1 for i in range(i1, i2)]
            tot = float(sum(wts))
            c = s
            for i, wt in zip(range(i1, i2), wts):
                d = (e - s) * wt / tot
                times[i] = (c, c + d)
                c += d
    # fill gaps by interpolation between known neighbours
    i = 0
    while i < n:
        if times[i] is None:
            j = i
            while j < n and times[j] is None:
                j += 1
            left = times[i - 1][1] if i > 0 else (spans[0][0] if spans else 0.0)
            right = times[j][0] if j < n else (spans[-1][1] if spans else left + 0.3 * (j - i))
            step = (right - left) / (j - i)
            for k in range(i, j):
                times[k] = (left + (k - i) * step, left + (k - i + 1) * step)
            i = j
        else:
            i += 1
    return times


# ------------------------------------------------------------ anchors ----
def _label_words(scene, target):
    t = str(target)
    texts = []
    for e in scene.get("elements", []):
        if e.get("id") == t:
            texts += [str(e.get(k, "")) for k in ("label", "text", "sub", "unit")]
    for c in scene.get("connectors", []):
        if (c.get("id") or f"c_{c.get('from')}_{c.get('to')}") == t:
            texts.append(str(c.get("label", "")))
            texts += [str(c.get("to", ""))]
    if t.isdigit():
        i = int(t)
        items = scene.get("items") or scene.get("points") or []
        if i < len(items):
            texts.append(items[i] if isinstance(items[i], str) else str(items[i].get("text", "")))
        for side in ("left", "right"):
            its = (scene.get(side) or {}).get("items", [])
            if i < len(its):
                texts.append(its[i] if isinstance(its[i], str) else str(its[i].get("text", "")))
        bars = scene.get("bars", [])
        if i < len(bars):
            texts.append(str(bars[i].get("label", "")))
    if t in ("title", "subtitle"):
        texts.append(str(scene.get(t, "")))
    return [w for w in tokenize(" ".join(texts)) if w not in STOP]


def resolve_anchor(scene, beat, toks, step_idx=None):
    """Index (within the beat's tokens) of the word the animation is anchored to; plus a problem string or None."""
    aw = beat.get("anchor_word")
    if aw:
        want = tokenize(aw)
        if want:
            nth = max(1, int(beat.get("anchor_nth", 1)))
            hits = [i for i, t in enumerate(toks) if t == want[0]]
            if not hits:
                hits = [i for i, t in enumerate(toks) if t.startswith(want[0][:4]) and len(want[0]) >= 4]
            if hits:
                return hits[min(nth, len(hits)) - 1], None
            return 0, f"anchor_word '{aw}' does not appear in the beat text"
    tg = beat.get("targets") or beat.get("target")
    if tg is None and beat.get("intent") == "step" and step_idx is not None:
        tg = str(step_idx)
    for tgt in (tg if isinstance(tg, list) else [tg]):
        if tgt is None:
            continue
        lw = _label_words(scene, tgt)
        for i, t in enumerate(toks):
            if t in lw:
                return i, None
    return 0, None


# ----------------------------------------------------------- timeline ----
def pause_after(text):
    s = str(text).rstrip()
    if s.endswith((".", "!", "?")):
        return 0.45
    if s.endswith((":", ";", "\u2014", "-")):
        return 0.3
    if s.endswith(","):
        return 0.18
    return 0.1


def build_timeline(spec, words=None, audio=None, wpm=150.0, source="estimate", tail=1.2):
    """Returns (timeline dict, problems list)."""
    problems = []
    scenes = spec["scenes"]
    flat = []   # (scene_idx, beat_idx, first_token_idx, ntok)
    script = []
    units = []
    for si, sc in enumerate(scenes):
        for bi, b in enumerate(sc.get("beats", [])):
            toks = tokenize(b.get("text", ""))
            if not toks:
                problems.append(f"scene {sc.get('id')} beat {bi}: empty narration text")
            flat.append((si, bi, len(script), len(toks)))
            for k, t in enumerate(toks):
                units.append((t, pause_after(b.get("text", "")) if k == len(toks) - 1 else 0.0))
            script += toks
    adur = audio_duration(audio) if audio else None
    if audio and adur is None:
        problems.append(f"could not read a valid audio duration from '{audio}'")
    if words is None:
        words, total = estimate_words(units, adur, wpm)
        source = "estimate"
    else:
        total = adur or (words[-1]["end"] + 1.0 if words else 1.0)
    times = map_script_to_times(script, words) if script else []
    speech_end = times[-1][1] if times else 0.0
    total = max(total, speech_end) + max(1.5, float(tail))
    tl_scenes = []
    beats_flat = []
    for (si, bi, first, n) in flat:
        sc = scenes[si]
        b = sc["beats"][bi]
        toks = script[first:first + n]
        if n == 0:
            continue
        step_n = sum(1 for k in range(bi) if sc["beats"][k].get("intent") == "step" and not (sc["beats"][k].get("target") or sc["beats"][k].get("targets")))
        ai, prob = resolve_anchor(sc, b, toks, step_n)
        if prob:
            problems.append(f"scene {sc.get('id')} beat {bi}: {prob}")
        sb_times = []
        b_start, b_end = times[first][0], times[first + n - 1][1]
        for sb in (b.get("sub_beats") or []):
            aw_sb = sb.get("anchor_word")
            t_sb = None
            if aw_sb:
                want_sb = tokenize(aw_sb)
                if want_sb:
                    nth_sb = max(1, int(sb.get("anchor_nth", 1)))
                    hits_sb = [k for k, tk_s in enumerate(toks) if tk_s == want_sb[0]]
                    if not hits_sb:
                        hits_sb = [k for k, tk_s in enumerate(toks) if tk_s.startswith(want_sb[0][:4]) and len(want_sb[0]) >= 4]
                    if hits_sb:
                        k_hit = hits_sb[min(nth_sb, len(hits_sb)) - 1]
                        t_sb = times[first + k_hit][0]
            if t_sb is None:
                frac_sb = max(0.05, min(0.95, float(sb.get("at", 0.5))))
                t_sb = b_start + (b_end - b_start) * frac_sb
            sb_times.append(round(t_sb, 3))
        beats_flat.append({"si": si, "bi": bi, "start": b_start, "anchor": times[first + ai][0],
                           "tokens": n, "last_end": b_end, "sub_anchors": sb_times})
    # beat end = next beat start
    for i, bt in enumerate(beats_flat):
        bt["end"] = beats_flat[i + 1]["start"] if i + 1 < len(beats_flat) else total
    # scene boundaries
    by_scene = {}
    for bt in beats_flat:
        by_scene.setdefault(bt["si"], []).append(bt)
    starts = []
    for si in range(len(scenes)):
        bl = by_scene.get(si)
        if si == 0:
            starts.append(0.0)
            continue
        if not bl:
            starts.append(starts[-1] + 0.01)
            continue
        first_start = bl[0]["start"]
        prev_end = 0.0
        for k in range(si - 1, -1, -1):
            if by_scene.get(k):
                prev_end = by_scene[k][-1]["last_end"]
                break
        gap = max(0.0, first_start - prev_end)
        starts.append(max(starts[-1] + 0.05, first_start - min(0.45, max(0.05, gap * 0.6))))
    for si, sc in enumerate(scenes):
        s0 = starts[si]
        s1 = starts[si + 1] if si + 1 < len(scenes) else total
        tl_scenes.append({"id": sc.get("id"), "start": round(s0, 3), "end": round(s1, 3), "beats": [
            {"i": bt["bi"], "start": round(bt["start"], 3), "anchor": round(bt["anchor"], 3), "end": round(bt["end"], 3),
             **({"sub_anchors": bt["sub_anchors"]} if bt.get("sub_anchors") else {})}
            for bt in by_scene.get(si, [])]})
    tl = {"source": source, "audio": audio, "duration": round(total, 3), "scenes": tl_scenes}
    return tl, problems


def timed_beats(spec_scene, tl_scene):
    """Scene-local timed beats for apply_beats()."""
    s0 = tl_scene["start"]
    out = []
    for bt in tl_scene["beats"]:
        b = dict(spec_scene["beats"][bt["i"]])
        b["start"] = bt["start"] - s0
        b["anchor"] = max(bt["anchor"] - s0, 0.0)
        b["end"] = min(bt["end"] - s0, tl_scene["end"] - s0)
        if b.get("sub_beats"):
            sb_ancs = bt.get("sub_anchors") or []
            sbs = []
            for k, sb in enumerate(b["sub_beats"]):
                sc_sb = dict(sb)
                if k < len(sb_ancs):
                    sc_sb["anchor"] = max(sb_ancs[k] - s0, b["anchor"] + 0.1)
                else:
                    sc_sb["anchor"] = b["start"] + max(0.05, min(0.95, float(sb.get("at", 0.5)))) * max(0.2, b["end"] - b["start"])
                sc_sb["start"] = sc_sb["anchor"]
                sc_sb["end"] = b["end"]
                sbs.append(sc_sb)
            b["sub_beats"] = sbs
        out.append(b)
    return out


def rms_words(audio_path, spec):
    """Pure-Python RMS energy pause detector (no Whisper/ML model needed).
    Converts audio via ffmpeg to 16kHz mono 16-bit PCM, finds pauses >= 0.18s,
    snaps beat/sentence boundaries to detected pauses, and spreads words by char length."""
    import math, struct, subprocess, tempfile, wave
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp_wav = tf.name
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", audio_path,
                        "-ac", "1", "-ar", "16000", "-f", "wav", tmp_wav], check=True)
        with wave.open(tmp_wav, "rb") as wf:
            sr = wf.getframerate()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
    finally:
        if os.path.isfile(tmp_wav):
            os.remove(tmp_wav)
    dur = n_frames / float(sr or 16000)
    win = max(1, int(sr * 0.02))  # 20ms RMS windows
    energies = []
    for i in range(0, len(raw) - win * 2, win * 2):
        samples = struct.unpack(f"<{win}h", raw[i:i + win * 2])
        rms = math.sqrt(sum(s * s for s in samples) / float(win)) / 32768.0
        energies.append(rms)
    if not energies:
        return []
    sorted_e = sorted(energies)
    med = sorted_e[len(sorted_e) // 2]
    thresh = max(0.008, med * 0.28)
    # Find pause midpoints >= 9 windows (0.18s)
    pauses = []
    run = 0
    for idx, e in enumerate(energies):
        if e < thresh:
            run += 1
        else:
            if run >= 9:
                pauses.append((idx - run / 2.0) * 0.02)
            run = 0
    # Flatten script beats
    beats_txt = [b.get("text", "") for sc in spec.get("scenes", []) for b in sc.get("beats", [])]
    if not beats_txt:
        return []
    weights = [max(4, len(t.strip())) for t in beats_txt]
    tot_w = float(sum(weights))
    # Assign ideal cumulative boundaries, snapping to nearest pause within +/- 1.4s
    bounds = [0.0]
    acc = 0.0
    used_p = set()
    for w in weights[:-1]:
        acc += w
        ideal = dur * (acc / tot_w)
        best = None
        for pi, pt in enumerate(pauses):
            if pi not in used_p and abs(pt - ideal) < 1.4 and pt > bounds[-1] + 0.4:
                if best is None or abs(pt - ideal) < abs(pauses[best] - ideal):
                    best = pi
        if best is not None:
            used_p.add(best)
            bounds.append(pauses[best])
        else:
            bounds.append(ideal)
    bounds.append(dur)
    out = []
    for txt, t0, t1 in zip(beats_txt, bounds[:-1], bounds[1:]):
        toks = tokenize(txt)
        if not toks:
            continue
        cw = [max(2, len(w)) for w in toks]
        ctot = float(sum(cw))
        cur = t0
        span = max(0.2, t1 - t0)
        for w, wl in zip(toks, cw):
            dt = span * (wl / ctot)
            out.append({"word": w, "start": round(cur, 3), "end": round(cur + dt, 3)})
            cur += dt
    return out
