# Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `ModuleNotFoundError: cairo` | `sudo apt install python3-cairo` (use the system python3, or a venv created with `--system-site-packages`) |
| `ffmpeg: command not found` | `sudo apt install ffmpeg` |
| Text looks wider / different font | Install required fonts: `sudo apt install fonts-inter fonts-jetbrains-mono`; re-run `slidevid doctor` |
| validate: "overlap" / "sticks out" | Move elements on the 12x6 grid (`at` is the centre), or shrink `size` |
| validate: "never revealed" | Add a beat that reveals it, or `"show": "start"` |
| validate: "anchor_word ... does not appear" | The word must be spelled as in the beat `text` |
| Animation lands too early/late | Prefer audio-derived `--whisper` timestamps or externally forced-aligned `--words`; Kokoro chunk-distributed word times are estimates. Check the same audio file and refine `anchor_word` |
| "N s without any visual change" | Add a real change such as `reveal`, `hide`, `swap`, `move`, `connect`, `step`, or `camera`, or split the scene. `highlight`/`focus`/`pulse` alone do not reset the real-change timer |
| Render is slow | Use `--draft` while iterating; `--jobs 2`; close other apps; keep temp on /dev/shm |
| Out of memory | `--jobs 1`. Each job holds a few frames (about 8 MB each) plus an ffmpeg encoder |
| Final video shorter/longer than audio | Re-run `align` with the same audio file you pass to `render` |
| `/dev/shm` full | `--tmp /path/on/disk` or free space: `rm -rf /dev/shm/slidevid_*` |
