import argparse
import json
import shutil
from pathlib import Path

from . import flow, images, render, story as S, voice

STARTER = {
    "meta": {
        "title": "My Topic",
        "theme": "porcelain",
        "style": "iso3d",
        "fps": 30,
        "wpm": 150,
        "captions": False,
        "progress_bar": False,
        "music": "ambient",
        "music_gain": 0.05,
        "sfx": True,
    },
    "assets": {},
    "chapters": [{
        "id": "c1", "kicker": "Introduction",
        "nodes": [{"id": "title", "type": "headline", "text": "My Topic"},
                  {"id": "core", "type": "diagram", "at": [960, 570], "width": 900, "height": 500,
                   "elements": [
                       {"type": "symbol", "name": "cpu", "x": 315, "y": 90, "w": 270, "h": 270,
                        "stroke": "accent", "fill": "panel", "sync_word": "processor", "start": 0.0, "duration": 0.8},
                       {"type": "text", "x": 450, "y": 400, "text": "Processor executes instructions", "anchor": "mm",
                        "font_size": 32, "sync": True, "start": 0.1, "word_delay": 0.16},
                       {"type": "arrow", "points": [[450, 265], [450, 330]], "stroke": "accent2",
                        "sync_word": "coordinates", "start": 0.8, "duration": 0.5}
                   ]}],
        "beats": [{"say": "This processor executes instructions and coordinates the entire system.",
                   "camera": {"focus": ["core"], "max_zoom": 1.1},
                   "do": [{"show": "title", "delay": 0.0}, {"show": "core", "delay": 0.0}]}],
    }],
}


def main():
    ap = argparse.ArgumentParser(prog="techtoon", description="Cinematic 2D tech explainers")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, helptext in [("new", "create a project"), ("check", "validate story and images"), ("align", "create narration word timestamps"),
                           ("prompts", "write prompts.md"), ("fetch", "generate images via DeepX"),
                           ("voice", "create narration (Gemini Charon primary, or Kokoro/edge fallback)"),
                           ("storyboard", "preview sheet"), ("render", "make the MP4")]:
        p = sub.add_parser(name, help=helptext)
        p.add_argument("project")
        if name == "fetch":
            p.add_argument("--api-url", default=flow.API)
            p.add_argument("--model", default=flow.MODEL)
            p.add_argument("--downloads", help="Chrome download folder if not ~/Downloads")
            p.add_argument("--delay", type=float, default=5.0)
            p.add_argument("--takes", type=int, default=2, help="versions per image; the best is kept")
            p.add_argument("--only", help="regenerate just this asset id")
        if name in ("fetch", "voice", "render", "align"):
            p.add_argument("--force", action="store_true")
        if name == "voice":
            p.add_argument("--provider", choices=["gemini", "kokoro", "edge"], default="gemini")
            p.add_argument("--voice", default=voice.DEFAULT_GEMINI_VOICE)
            p.add_argument("--style", default=voice.DEFAULT_GEMINI_STYLE)
            p.add_argument("--rate", default="+0%")
            p.add_argument("--kokoro", help="optional path to a Kokoro voice_config.json")
        if name == "render":
            p.add_argument("--draft", action="store_true", help="fast 540p 15fps preview")
            p.add_argument("--res", default=None, help="override resolution WxH (e.g. 854x480 or 1280x720)")
            p.add_argument("--fps", type=int, default=None, help="override FPS (e.g. 24 or 30)")
            p.add_argument("--chapter", help="re-render only this chapter id")
            p.add_argument("--jobs", type=int, default=1, help="chapters rendered in parallel (default: 1; benchmark before increasing)")
            p.add_argument("--crf", type=int, default=20, help="quality, lower is better and larger")
            p.add_argument("--outro", default=None, help="optional outro MP4 path (overrides meta.outro_video)")
            p.add_argument("--work-dir", default=None, help="temporary render/audio workspace (e.g. /dev/shm/techtoon on Raspberry Pi)")
    a = ap.parse_args()
    project = Path(a.project)

    if a.cmd == "new":
        if (project / "story.json").exists():
            raise SystemExit("story.json already exists")
        (project / "assets").mkdir(parents=True, exist_ok=True)
        (project / "story.json").write_text(json.dumps(STARTER, indent=2), encoding="utf-8")
        print("Created", project / "story.json")
        return

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("ffmpeg and ffprobe must be installed and on PATH")
    story = S.load(project)
    errors = S.validate(story)
    if errors:
        raise SystemExit("story.json problems:\n  " + "\n  ".join(errors))

    if a.cmd == "check":
        tl = S.timeline(project, story)
        print(f"OK: {len(story['chapters'])} chapters, about {sum(t for _, t in tl):.0f}s")
        for note in S.lint(story):
            print("  note:", note)
        for job in flow.jobs(story):
            path = project / "assets" / job["file"]
            if not path.is_file():
                print(f"  image missing: {job['file']}")
            else:
                points, problems = images.score(path, job["kind"])
                print(f"  image {job['file']}: score {points:.0f} {'; '.join(problems)}")
        for name, r0, r1 in voice.audit_edges(project, story):
            print(f"  voice edge warning {name}: start_rms={r0:.4f}, end_rms={r1:.4f}")
    elif a.cmd == "align":
        voice.ensure_word_alignments(project, story, force=a.force)
    elif a.cmd == "prompts":
        print("Wrote", flow.export_prompts(project, story))
    elif a.cmd == "fetch":
        flow.fetch(project, story, a.api_url, a.model, a.force, a.delay, a.downloads, max(1, a.takes), a.only)
    elif a.cmd == "voice":
        if a.provider == "kokoro" or a.kokoro:
            voice.synthesize_kokoro(project, story, a.kokoro, a.force)
        elif a.provider == "edge":
            voice.synthesize(project, story, a.voice, a.force, a.rate)
        else:
            voice.synthesize_gemini(project, story, a.voice, a.force, style=a.style)
    else:
        if a.cmd == "storyboard":
            path, factory = render.storyboard(project, story)
        else:
            size = tuple(int(x) for x in a.res.lower().split("x")) if a.res else None
            path, factory = render.render(
                project, story, a.draft, a.chapter, a.jobs, a.crf, size=size, fps=a.fps, force=a.force,
                outro_video=a.outro, work_dir=a.work_dir
            )
        print("Wrote", path)
        if factory.missing:
            print("Placeholder art used for:", ", ".join(sorted(factory.missing)))


if __name__ == "__main__":
    main()
