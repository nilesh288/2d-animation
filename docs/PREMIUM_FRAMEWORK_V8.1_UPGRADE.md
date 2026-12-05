# Premium Framework v8.1 Upgrade Notes

Branch: `premium-framework-v1`  
Base: `main` at `309e0b4fcc127c08a94c2f68922850a9dee81887`  
Engine version: `8.1.0`

## Scope

The upgrade reviews the tracked renderer, scene/timeline pipeline, asset planner and DeepX bridge, audio/TTS tooling, validation gates, Antigravity instructions, examples, themes, custom props, setup scripts and smoke-test workflow.

The existing 1080p30 PyCairo/FFmpeg renderer and Raspberry Pi rendering approach are intentionally retained. No resolution reduction, renderer replacement or Pi-specific performance workaround was introduced.

## Changes

### Deterministic rendering
- Replaced Python's process-randomized `hash(id)` variation with stable CRC32-based IDs in scene float motion, entrance selection and image motion.
- Bumped `slidevid` to `8.1.0`. The renderer includes its version in per-scene cache fingerprints, so existing v8.0 cache entries are invalidated after this engine update.

### Non-destructive asset planning
- Asset-manifest regeneration now merges newly discovered assets with existing entries.
- Hand-authored Flow prompts, custom metadata, manually added assets, existing bridge settings and scene-use history are preserved.
- Invalid prior manifest metadata is handled defensively instead of crashing the merge.
- Invalid batch sizes and unavailable DeepX bridge connections now produce clear errors.

### Narration and timeline reliability
- Kokoro-generated word positions are explicitly labeled as weighted estimates within synthesized chunks, not exact word alignment.
- `words.json` loading now rejects empty, malformed, non-finite, negative, zero-length and out-of-order timestamp entries.
- Invalid supplied audio is reported instead of silently falling back to estimated timing.
- Anchor occurrence indices are clamped to a valid one-based range.
- Documentation now distinguishes Kokoro estimates, Whisper-derived timestamps, externally forced-aligned timestamps and coarse RMS pause timing.

### Render and delivery QA
- FFprobe QA now parses structured JSON, verifies a video stream and positive duration, and reports codec, dimensions, frame rate and audio presence.
- Black-frame and EBU R128 scans now report scanner failures instead of silently returning a green result.
- Integrated loudness and true-peak measurements are checked, with a recommended ceiling of -1 dBTP.
- SRT timestamps now carry rounded milliseconds correctly across second, minute and hour boundaries.
- Optional background music now uses voice-sidechain compression for actual ducking rather than only a fixed low music volume.
- Storyboard sampling safely handles a one-shot contact sheet.
- Stage 3 detects stale storyboards after scene, timeline, manifest, prop or image-asset changes.
- Stage 4 requires the final MP4 (a draft cannot pass), verifies configured resolution/FPS, and rejects final renders older than project inputs.

### Validation and authoring consistency
- Structural richness checks now count supported reveal/hide/flow/stream/compare beats and beam primitives.
- Antigravity instructions were reconciled around the first-45-second hook, real visual changes and audio timestamp confidence.
- The sample GPS and OS-kernel scenes now use the current `studio` theme.
- The missing bundled-demo references were removed from the quickstart and smoke test.
- Raspberry Pi setup and `doctor` now include Pillow, NumPy, soundfile, Inter and JetBrains Mono checks/installations.
- Added optional Kokoro environment setup documentation.

### Regression coverage
- Stable IDs across different `PYTHONHASHSEED` values.
- Preservation of curated and manually added asset-manifest entries.
- Rejection of malformed narration timestamps.
- SRT millisecond rollover.
- Voice-sidechain music ducking.
- GitHub Actions runs the regression suite and a small end-to-end draft-render smoke test.

## Verification boundaries

The GitHub Actions smoke test verifies a short draft render and the tracked example projects. It is not a substitute for rendering one of the user's full-length projects on the Raspberry Pi.

Visual composition, illustration quality, pacing, narration/animation synchronization and final 1080p output still require human review in Antigravity. The engine does not claim to automate aesthetic judgement.

## Antigravity verification checklist

1. Check out this branch and run `python3 -m slidevid doctor`.
2. Run `python3 -m unittest discover -s tests -v`.
3. Run `bash tools/smoke_test.sh`.
4. Open a previously rendered project and confirm its custom asset prompts survive `slidevid assets` regeneration.
5. Rebuild its storyboard and confirm Stage 3 passes; then modify an image or timeline and confirm Stage 3 reports the storyboard as stale.
6. Preview and render one representative scene that uses image float, vector motion, connectors/flows and a code terminal.
7. If background music is used, listen to the voice/music balance and verify the final EBU R128/true-peak report.
8. Run the full project through Stage 1–4 and inspect the final 1080p30 MP4.

## Deliberately unchanged

- PyCairo drawing architecture.
- FFmpeg final encoding and 1080p30 output.
- RAM-backed scene temporary files.
- DeepX Chrome extension protocol and local bridge endpoint.
- Existing project JSON schema wherever compatibility could be preserved.
