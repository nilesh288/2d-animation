# explainer2d_flow — Hybrid Google Flow + PyCairo 2D Explainer Engine

Standalone pure-Python 2D tech explainer studio combining **Google Flow `.png` hero assets** (fetched automatically via your unmodified `Deepx_extension` Chrome bridge) with **PyCairo + Pillow + FFmpeg** live vector motion graphics. Runs on Raspberry Pi 5 (8 GB) or any Linux/macOS machine with Python 3.10+.

For the full end-to-end Antigravity agent workflow, see [`ANTIGRAVITY.md`](ANTIGRAVITY.md).

## Prerequisites

1. **System packages (Raspberry Pi OS / Debian / Ubuntu):**
   Run `./setup_pi.sh` once (installs `pycairo`, `pillow`, `numpy`, `ffmpeg`, and fonts). Verify with:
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
- **Live 2D Vector Motion Graphics (`slidevid`):** Auto-cutout hero images (`remove_bg: true`), smooth entrances (`pop`, `slide_left`, `slide_right`, `slide_up`, `zoom_in`), idle motion (`float`, `breathe`, `sway`, `bg_pan`), directional `beam`s, scrolling `am`/`fm`/`sine` `wave`s, `stream` particle connectors, `card`s, `pill` badges, auto-fitting `code` blocks, rim-indicator `gauge` dials, `plot`, `stack`, `grid`, `rotor`, `vector`, `callout`, and `camera` pan/zoom.
- **Clean 16:9 Studio Canvas:** Default `studio` palette (`#EAEFF5` soft-grey canvas, `#0F172A` slate ink), clean edge-to-edge frame (`progress_bar: false`, `topic_badge: false`), and **burned-in narration subtitles permanently disabled** (`captions: false`).
- **4-Stage Deterministic Quality Gates (`check --stage 1..4`):** Blocks unedited scaffolds, missing PNGs, invalid `card` props/icons, burned-in captions, overlaps, 16:9 overflows, and static freezes (`> 5s`).
- **Broadcast Audio & Video Mastering:** Procedural beat-synced SFX (`sfx.py`), pure-Python RMS pause alignment (`align --rms`), `-14 LUFS` loudness normalization, and YouTube thumbnail export (`thumbnail`).

## Quick Start

```bash
unzip explainer2d_flow_v1.5.zip && cd explainer2d_flow
./setup_pi.sh
python3 -m slidevid doctor

# Try a bundled hybrid demo
python3 -m slidevid check projects/demo_hybrid_jet --stage 1
python3 -m slidevid check projects/demo_hybrid_jet --stage 2
python3 -m slidevid storyboard projects/demo_hybrid_jet
python3 -m slidevid render projects/demo_hybrid_jet --draft
```

Open the folder as your Antigravity workspace. Skills in `.agents/skills/` (`explainer-planner` and `slide-video-builder`) load automatically.

## Common Commands

```bash
python3 -m slidevid doctor                                          # check Python/Cairo/FFmpeg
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
python3 -m slidevid align projects/<name> --audio voice.mp3 --rms   # pause-sync voiceover
python3 -m slidevid render projects/<name> --draft                  # 720p24 fast preview
python3 -m slidevid render projects/<name>                          # 1080p30 final MP4
python3 -m slidevid check projects/<name> --stage 4                 # final render & QA gate
python3 -m slidevid thumbnail projects/<name>                       # 1280x720 YouTube thumbnail
python3 -m slidevid srt projects/<name>                             # optional YouTube .srt export
```
