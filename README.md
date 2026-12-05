# explainer2d_flow — Hybrid Google Flow + PyCairo 2D Explainer Engine

Standalone pure-Python 2D tech explainer studio combining **Google Flow `.png` hero assets** (fetched automatically via your unmodified `Deepx_extension` Chrome bridge) with **PyCairo + Pillow + FFmpeg** live vector motion graphics. Runs on Raspberry Pi 5 (8 GB) or any Linux/macOS machine with Python 3.10+.

For the full end-to-end Antigravity agent workflow, see [`ANTIGRAVITY.md`](ANTIGRAVITY.md).
For the v8.1 engineering changes and Antigravity verification checklist, see [`docs/PREMIUM_FRAMEWORK_V8.1_UPGRADE.md`](docs/PREMIUM_FRAMEWORK_V8.1_UPGRADE.md).

## Prerequisites

1. **System packages (Raspberry Pi OS / Debian / Ubuntu):**
   Run `./setup_pi.sh` once (installs `pycairo`, `Pillow`, `NumPy`, `soundfile`, `ffmpeg`, Inter, and JetBrains Mono). Verify with:
   ```bash
   python3 -m slidevid doctor
   ```
2. **DeepX Chrome Extension Bridge (`fetch-assets` only):**
   - `explainer2d_flow` does **not** bundle or modify `Deepx_extension`.
   - Before running `fetch-assets`, open Google Chrome to Google Flow with `Deepx_extension` active and its local HTTP bridge listening on `http://127.0.0.1:8792`.
   - Override the bridge URL anytime with the `DEEPX_API_URL` environment variable or `--api-url http://<host>:<port>`.
   - Verify the connection before fetching:
     ```bash
     python3 -m slidevid fetch-assets projects/<name> --status
     ```
   - **If the bridge is down:** `fetch-assets` will report a connection error on `127.0.0.1:8792`. Start/reload `Deepx_extension` in Chrome, or drop your `.png` files manually into `projects/<name>/assets/<id>.png` matching `assets_manifest.json` and run `python3 -m slidevid check projects/<name> --stage 1`.

## Core Capabilities

- **Automated Hybrid Google Flow Assets (`fetch-assets`):** Generates topic-specific `.png` hero illustrations and cutaways (`🍌 Nano Banana 2.1`), strips Gemini sparkle watermarks (`slidevid/alpha_48.b64`, 0% crop), checks MD5 hashes for duplicates, and binds them via exact manifest IDs (`"asset"` / `"bg_asset"`).
- **Live 2D Vector Motion Graphics (`slidevid` v8.1):** Role-aware ByteByteGo motion director (`hero`, `support`, `data`, `label`, `connector`, `background` with non-repeating calm entrances), `expo_out`/`spring`/`bezier_smooth` easings, `sub_beats` inside 14–20 word sentences, distinct `highlight`/`focus`/`pulse` emphasis (`underline`, `bracket`, `tint`, `lift`, `dim_others`, `ripple`), seamless intra-chapter `cut` transitions, directional `beam`s, `wave`s, labeled `flow` packet pills, flat pastel `card`s, `pill` badges, rock-steady `1.0x` `code` blocks, `gauge`, `plot`, `stack`, `grid`, `rotor`, `vector`, and `callout`.
- **Clean 16:9 Studio Canvas:** Default `studio` editorial paper palette (`#FAF9F6` warm white canvas, `#0F172A` slate ink, soft pastel semantic blocks), clean edge-to-edge frame (`progress_bar: false`, `topic_badge: false`), and **burned-in narration subtitles permanently disabled** (`captions: false`).
- **4-Stage Deterministic Quality Gates (`check --stage 1..4`):** Blocks unedited scaffolds, missing PNGs, invalid `card` props/icons, burned-in captions, overlaps, 16:9 overflows, and static freezes (`> 5s`).
- **Clean Audio & Narration Timing:** Clean narration with zero repetitive beat chimes (`sfx.py` allows only `-28 dB` soft air whooshes on major chapter cuts or full mute), automatic `+1.5s` end-tail safety margin, Kokoro chunk timing with estimated word-level interpolation (`tts_generate.py` -> `words.json` + `align --words`), `-14 LUFS` loudness normalization, and YouTube thumbnail export (`thumbnail`).

## Quick Start

```bash
git clone https://github.com/nilesh288/2d-animation.git && cd 2d-animation
./setup_pi.sh
python3 -m slidevid doctor

# Create and validate a starter project
python3 -m slidevid init my_first_video
python3 -m slidevid validate projects/my_first_video
python3 -m slidevid storyboard projects/my_first_video
python3 -m slidevid render projects/my_first_video --draft
```

Open the folder as your Antigravity workspace. Skills in `.agents/skills/` (`explainer-planner` and `slide-video-builder`) load automatically.

## Common Commands

```bash
python3 -m slidevid doctor                                          # check Python/Cairo/Pillow/NumPy/FFmpeg/fonts
python3 -m slidevid icons                                           # list all 44 vector icons
python3 -m slidevid props                                           # list built-in + custom 2D props
python3 -m slidevid scaffold <name> --script path/to/script.txt     # create chapter skeleton
python3 -m slidevid assets projects/<name> --script path/to/script.txt
python3 -m slidevid fetch-assets projects/<name> --status           # check DeepX Bridge
python3 -m slidevid fetch-assets projects/<name> --new-project      # generate & download PNGs
python3 -m slidevid check projects/<name> --stage 1                 # settings, props & PNG gate
python3 -m slidevid check projects/<name> --stage 2                 # layout, overlap & freeze gate
python3 -m slidevid storyboard projects/<name>                      # tiled visual review PNG
python3 -m slidevid check projects/<name> --stage 3                 # storyboard freshness gate
python3 -m slidevid align projects/<name> --audio voice.mp3 --words projects/<name>/words.json  # Kokoro word-level estimates; use Whisper-derived or forced-aligned timestamps
python3 -m slidevid render projects/<name> --draft                  # 720p24 fast preview
python3 -m slidevid render projects/<name>                          # 1080p30 final MP4
python3 -m slidevid check projects/<name> --stage 4                 # final render & QA gate
python3 -m slidevid thumbnail projects/<name>                       # 1280x720 YouTube thumbnail
python3 -m slidevid srt projects/<name>                             # optional YouTube .srt export
```

## Developer Checks

Run the regression suite from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

GitHub Actions runs the same regression tests on pushes and pull requests. The tests cover deterministic animation IDs, preservation of curated asset manifests, narration timestamp validation, SRT timestamp rollover, and voice-driven music ducking.

## Optional Offline Voiceover

Kokoro TTS is separate from the renderer and its model weights are not stored in Git. Follow [Audio_setup/README.md](Audio_setup/README.md) to create the dedicated environment and install the model files.
