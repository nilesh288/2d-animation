#!/usr/bin/env bash
# One-time setup on Raspberry Pi OS (Bookworm) / Debian / Ubuntu. Safe to re-run.
set -e
sudo apt update
sudo apt install -y python3-cairo ffmpeg fonts-inter fontconfig
echo
echo "Optional (exact word-level sync from your voiceover; needs ~1 GB download of a small model on first use):"
echo "  python3 -m venv --system-site-packages .venv && . .venv/bin/activate && pip install faster-whisper"
echo
python3 -m slidevid doctor
