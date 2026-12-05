#!/usr/bin/env python3
"""Offline Kokoro-82M TTS voiceover generator for Explainer2D."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG_PATH = REPO_ROOT / ".agents" / "voice_config.json"
MAX_CHUNK_CHARS = 380

# Reusable Kokoro-only pronunciation normalizer (never mutates scripts, on-screen labels, or terminal code).
TTS_PRONUNCIATION_MAP: list[tuple[re.Pattern[str], str]] = [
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
        (r"\bSPI\b", "S-P-I", 0),
        (r"\bVRMs\b", "V-R-Ms", 0),
        (r"\bVRM\b", "V-R-M", 0),
        (r"\bACPI\b", "A-C-P-I", 0),
        (r"\bjournald\b", "journal D", re.IGNORECASE),
        (r"\blaunchd\b", "launch D", re.IGNORECASE),
        (r"\bsysret\b", "siss ret", re.IGNORECASE),
        (r"\bRAX\b", "R-A-X", 0),
        (r"\bRDI\b", "R-D-I", 0),
        (r"\bRSI\b", "R-S-I", 0),
        (r"\bRDX\b", "R-D-X", 0),
        (r"\bRCX\b", "R-C-X", 0),
        (r"\bglibc\b", "G-lib-C", re.IGNORECASE),
        (r"\berrno\b", "err-no", re.IGNORECASE),
        (r"\bexecve\b", "ex-ec V-E", re.IGNORECASE),
        (r"\bsendto\b", "send-to", re.IGNORECASE),
        (r"\bKPTI\b", "K-P-T-I", 0),
        (r"\bio uring\b", "I-O you-ring", re.IGNORECASE),
        (r"\bstrace\b", "S-trace", re.IGNORECASE),
        (r"\bENOENT\b", "E-no-ent", 0),
        (r"\bSIGSEGV\b", "sig-seg-V", 0),
    )
]


def normalize_tts_pronunciation(text: str) -> str:
    """Apply word-boundary phonetic mappings purely to text sent into Kokoro TTS."""
    out = text
    for pattern, replacement in TTS_PRONUNCIATION_MAP:
        out = pattern.sub(replacement, out)
    return out


def _resolve_repo_path(path_value: str) -> Path:
    """Resolve config paths relative to the repository root when not absolute."""
    path = Path(path_value)
    return path if path.is_absolute() else REPO_ROOT / path


def _split_long_sentence(sentence: str, max_chars: int) -> list[str]:
    """Split an oversized sentence along clause boundaries or spaces."""
    parts = re.split(r"(?<=[,;:])\s+", sentence)
    chunks: list[str] = []
    current = ""
    for part in parts:
        candidate = f"{current} {part}".strip() if current else part
        if len(candidate) <= max_chars:
            current = candidate
            continue
        if current:
            chunks.append(current)
            current = ""
        if len(part) <= max_chars:
            current = part
            continue
        words = part.split()
        word_buf = ""
        for word in words:
            next_buf = f"{word_buf} {word}".strip() if word_buf else word
            if len(next_buf) <= max_chars:
                word_buf = next_buf
            else:
                if word_buf:
                    chunks.append(word_buf)
                word_buf = word
        if word_buf:
            current = word_buf
    if current:
        chunks.append(current)
    return chunks


_PAUSE_TAG_RE = re.compile(r"\[pause(?:\s+([0-9]+(?:\.[0-9]+)?)s?)?\]", re.IGNORECASE)


def _sentence_pause_seconds(chunk: str, is_para_end: bool, sent_pause: float, para_pause: float) -> float:
    """Compute natural breathing pause: ~0.35-0.45s between sentences, ~0.85-1.1s at chapter/paragraph breaks."""
    if is_para_end:
        return para_pause
    stripped = chunk.strip()
    if stripped.endswith(("?", "!")):
        return max(sent_pause, 0.42)
    if stripped.endswith((".", "…")):
        return sent_pause
    return min(sent_pause, 0.25)


def split_into_chunks_with_breaks(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[tuple[str, bool, float]]:
    """Split narration 1 sentence per chunk, tracking paragraph endings and optional [pause Xs] markers."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", text) if p.strip()]
    chunks: list[tuple[str, bool, float]] = []

    for paragraph in paragraphs:
        normalized = re.sub(r"\s+", " ", paragraph).strip()
        sentences = [
            s.strip()
            for s in re.split(r"(?:(?<=[.!?])|(?<=[.!?][\"'”’\)]))\s+", normalized)
            if s.strip()
        ]
        para_parts: list[tuple[str, float]] = []
        for sentence in sentences:
            extra_pause = 0.0
            for m in _PAUSE_TAG_RE.finditer(sentence):
                extra_pause += float(m.group(1)) if m.group(1) else 0.90
            clean_sent = re.sub(r"\s+", " ", _PAUSE_TAG_RE.sub(" ", sentence)).strip()
            if not clean_sent:
                if extra_pause > 0.0 and para_parts:
                    prev_text, prev_pause = para_parts[-1]
                    para_parts[-1] = (prev_text, prev_pause + extra_pause)
                continue
            parts = _split_long_sentence(clean_sent, max_chars) if len(clean_sent) > max_chars else [clean_sent]
            for j, part in enumerate(parts):
                para_parts.append((part, extra_pause if j == len(parts) - 1 else 0.0))
        for idx, (part, extra_pause) in enumerate(para_parts):
            chunks.append((part, idx == len(para_parts) - 1, extra_pause))

    return chunks


def split_into_chunks(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Return one sentence per chunk (splitting > max_chars sentences cleanly on clauses)."""
    return [c for c, _, _ in split_into_chunks_with_breaks(text, max_chars=max_chars)]


def load_voice_config(config_path: Path) -> dict:
    """Load and validate the voice configuration JSON."""
    if not config_path.is_file():
        raise FileNotFoundError(f"Voice config not found: {config_path}")
    with config_path.open("r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    if not cfg.get("voice_blend"):
        raise ValueError("voice_config.json must define a non-empty 'voice_blend' mapping.")
    return cfg


def _chunk_word_spans(chunk_text: str, t0: float, t1: float) -> list[dict]:
    """Distribute exact Kokoro sentence chunk [t0, t1] across raw tokens weighted by normalized spoken length."""
    raw_words = chunk_text.split()
    if not raw_words or t1 <= t0:
        return []
    weights = []
    for rw in raw_words:
        spoken_rw = normalize_tts_pronunciation(rw)
        clean = re.sub(r"[^a-zA-Z0-9']", "", spoken_rw)
        w = max(2.0, float(len(clean)) + 1.5)
        if rw.endswith((".", "!", "?")):
            w += 3.5
        elif rw.endswith((",", ";", ":")):
            w += 1.6
        weights.append(w)
    tot = sum(weights) or 1.0
    dur = t1 - t0
    out: list[dict] = []
    cur = t0
    for rw, w in zip(raw_words, weights):
        wdur = dur * (w / tot)
        out.append({"word": rw, "start": round(cur, 4), "end": round(cur + wdur, 4)})
        cur += wdur
    return out


def synthesize_to_mp3(
    script_path: Path,
    output_mp3: Path,
    config_path: Path,
    words_out: Path | None = None,
) -> None:
    """Synthesize plain-text narration into a 192 kbps MP3 file + exact sentence/word timing JSON."""
    if not script_path.is_file():
        raise FileNotFoundError(f"Script file not found: {script_path}")

    text = script_path.read_text(encoding="utf-8").strip()
    chunk_items = split_into_chunks_with_breaks(text)
    if not chunk_items:
        raise ValueError(f"Script file is empty: {script_path}")

    cfg = load_voice_config(config_path)
    model_path = _resolve_repo_path(cfg["model_path"])
    voices_path = _resolve_repo_path(cfg["voices_path"])
    lang = cfg.get("lang", "en-us")
    speed = float(cfg.get("speed", 0.98))
    sent_pause = float(cfg.get("sentence_pause_seconds", 0.36))
    para_pause = float(cfg.get("chapter_pause_seconds", max(0.85, float(cfg.get("pause_seconds", 0.25)) * 3.5)))

    start_time = time.perf_counter()
    kokoro = Kokoro(str(model_path), str(voices_path))
    blended_voice = sum(
        kokoro.get_voice_style(name) * float(weight)
        for name, weight in cfg["voice_blend"].items()
    )

    audio_segments: list[np.ndarray] = []
    chunk_records: list[dict] = []
    word_records: list[dict] = []
    sample_rate: int | None = None
    cur_sample = 0

    for idx, (chunk, is_para_end, extra_pause) in enumerate(chunk_items):
        spoken_chunk = normalize_tts_pronunciation(chunk)
        samples, sr = kokoro.create(spoken_chunk, voice=blended_voice, speed=speed, lang=lang)
        if sample_rate is None:
            sample_rate = int(sr)
        elif int(sr) != sample_rate:
            raise RuntimeError(f"Sample rate mismatch: expected {sample_rate}, got {sr}")

        seg = np.asarray(samples, dtype=np.float32)
        c_start = cur_sample / float(sample_rate)
        c_end = (cur_sample + len(seg)) / float(sample_rate)
        chunk_records.append({"i": idx, "text": chunk, "start": round(c_start, 4), "end": round(c_end, 4)})
        word_records.extend(_chunk_word_spans(chunk, c_start, c_end))
        audio_segments.append(seg)
        cur_sample += len(seg)

        if idx < len(chunk_items) - 1:
            gap = _sentence_pause_seconds(chunk, is_para_end, sent_pause, para_pause) + extra_pause
            pause_samples = int(round(sample_rate * gap))
            if pause_samples > 0:
                audio_segments.append(np.zeros(pause_samples, dtype=np.float32))
                cur_sample += pause_samples

    assert sample_rate is not None
    combined_audio = np.concatenate(audio_segments)
    output_mp3.parent.mkdir(parents=True, exist_ok=True)

    tmp_wav_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_wav:
            tmp_wav_path = tmp_wav.name
        sf.write(tmp_wav_path, combined_audio, sample_rate)

        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                tmp_wav_path,
                "-codec:a",
                "libmp3lame",
                "-b:a",
                "192k",
                str(output_mp3),
            ],
            check=True,
        )
    finally:
        if tmp_wav_path and os.path.exists(tmp_wav_path):
            os.remove(tmp_wav_path)

    elapsed = time.perf_counter() - start_time
    audio_duration = len(combined_audio) / sample_rate
    if words_out is not None:
        words_out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "source": "kokoro-chunk-estimate",
            "timing_method": "weighted_estimate_within_synthesized_chunk",
            "word_timestamps_exact": False,
            "sample_rate": sample_rate,
            "duration": round(audio_duration, 4),
            "chunks": chunk_records,
            "words": word_records,
        }
        words_out.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print(
        f"Synthesized {len(chunk_items)} chunk(s) -> {output_mp3} "
        f"(audio={audio_duration:.2f}s, synth_time={elapsed:.2f}s)"
        + (f", words -> {words_out}" if words_out is not None else "")
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate MP3 voiceover using Kokoro-82M.")
    parser.add_argument(
        "script_path",
        nargs="?",
        default="script.txt",
        help="Input plain-text narration script (default: script.txt)",
    )
    parser.add_argument(
        "output_mp3",
        nargs="?",
        default="voiceover.mp3",
        help="Output MP3 path (default: voiceover.mp3)",
    )
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CONFIG_PATH),
        help=f"Path to voice_config.json (default: {DEFAULT_CONFIG_PATH})",
    )
    parser.add_argument(
        "--words-out",
        default="",
        help="Optional output path for exact chunk/word timing JSON (default: <output_dir>/words.json)",
    )
    parser.add_argument(
        "--no-words",
        action="store_true",
        help="Disable writing words.json timing sidecar",
    )
    args = parser.parse_args()

    out_mp3 = Path(args.output_mp3)
    w_out = None if args.no_words else (Path(args.words_out) if args.words_out else out_mp3.parent / "words.json")
    try:
        synthesize_to_mp3(Path(args.script_path), out_mp3, Path(args.config), words_out=w_out)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
