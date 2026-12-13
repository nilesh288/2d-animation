---
name: slide-video-builder
description: Legacy slidevid workflow only. Do not use for new TechToon projects; use the native-first TechToon workflow in .agents/workflows/make-video.md and techtoon/README.md instead.
---

# Legacy Slide Video Builder

This skill documents the older `slidevid` / `scenes.json` pipeline and is retained only to maintain existing projects. It is not the production path for new videos.

For all new videos:
- Create `story.json` with `python -m techtoon new projects/<topic>`.
- Follow `techtoon/TOPIC_PROMPT.md`.
- Build native diagrams first. Google Flow assets are optional and must explicitly use `"source":"flow"`.
- Validate and preview with `python -m techtoon check` and `python -m techtoon storyboard`.
- Render with `python -m techtoon render projects/<topic> --jobs 1`.

Do not convert a TechToon project into `scenes.json` or run `slidevid` commands against it. Existing `slidevid` projects may continue using their original legacy documentation and commands.
