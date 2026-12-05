# Offline Kokoro voiceover setup

The voiceover generator is optional. The animation renderer does not require Kokoro.

From the repository root, create the dedicated environment used by the Antigravity workflow:

```bash
python3 -m venv Audio_setup/.venv_tts
Audio_setup/.venv_tts/bin/python -m pip install --upgrade pip
Audio_setup/.venv_tts/bin/python -m pip install kokoro-onnx soundfile numpy
```

Download the Kokoro ONNX model and matching voice file from the model publisher's official distribution. Place them at the paths configured in `.agents/voice_config.json`:

- `Audio_setup/models/kokoro/kokoro-v1.0.int8.onnx`
- `Audio_setup/models/kokoro/voices-v1.0.bin`

Keep model weights and virtual environments out of Git; they are intentionally ignored by `.gitignore`.

Verify the environment and model paths before generating narration:

```bash
Audio_setup/.venv_tts/bin/python -c "import kokoro_onnx, soundfile, numpy; print('Kokoro TTS dependencies OK')"
Audio_setup/.venv_tts/bin/python .agents/skills/generate-voiceover/tts_generate.py --help
```

The generated `words.json` contains estimated word positions distributed across each synthesized chunk. It is useful for beat placement, but it is not a phoneme/forced-alignment transcript. For audio-derived word timestamps, use the Whisper alignment option and inspect the result in `slidevid align`.
