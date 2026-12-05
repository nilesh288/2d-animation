#!/usr/bin/env bash
# One-time setup for offline Kokoro-82M TTS voiceover synthesis (Audio_setup/.venv_tts).
# Safe to re-run; skips downloads when model files already exist.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${ROOT_DIR}/Audio_setup/.venv_tts"
MODEL_DIR="${ROOT_DIR}/Audio_setup/models/kokoro"
MODEL_URL="https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx"
VOICES_URL="https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"

echo "[1/3] Creating TTS Python virtual environment at ${VENV_DIR}..."
if [ ! -x "${VENV_DIR}/bin/python" ]; then
    python3 -m venv "${VENV_DIR}"
fi

echo "[2/3] Installing kokoro-onnx, soundfile, numpy, and onnxruntime..."
"${VENV_DIR}/bin/pip" install --upgrade pip >/dev/null
"${VENV_DIR}/bin/pip" install --upgrade kokoro-onnx soundfile numpy onnxruntime

echo "[3/3] Checking Kokoro-82M model files in ${MODEL_DIR}..."
mkdir -p "${MODEL_DIR}"
if [ ! -f "${MODEL_DIR}/kokoro-v1.0.int8.onnx" ]; then
    curl -fL "${MODEL_URL}" -o "${MODEL_DIR}/kokoro-v1.0.int8.onnx"
else
    echo "  [ok] kokoro-v1.0.int8.onnx already present"
fi
if [ ! -f "${MODEL_DIR}/voices-v1.0.bin" ]; then
    curl -fL "${VOICES_URL}" -o "${MODEL_DIR}/voices-v1.0.bin"
else
    echo "  [ok] voices-v1.0.bin already present"
fi

"${VENV_DIR}/bin/python" -c "import kokoro_onnx, soundfile, numpy, onnxruntime; print('[ok] TTS environment ready!')"
