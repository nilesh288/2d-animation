#!/usr/bin/env bash
# Verifies the whole pipeline on your machine using the bundled demo project (silent, estimated timing).
set -e
cd "$(dirname "$0")/.."
python3 -m slidevid doctor
python3 -m slidevid validate projects/demo_kernel
python3 -m slidevid align projects/demo_kernel
python3 -m slidevid preview projects/demo_kernel --scene s02
s=$(date +%s)
python3 -m slidevid render projects/demo_kernel --draft --jobs 2
e=$(date +%s)
echo "Draft render of the 2.5-minute demo took $((e-s)) seconds on this machine."
echo "Open projects/demo_kernel/out/demo_kernel_draft.mp4 and projects/demo_kernel/preview/s02.png"
