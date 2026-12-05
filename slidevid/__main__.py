import argparse, json, os, shutil, subprocess, sys
from . import __version__
from .validate import load_spec, validate_spec, split_warnings
from . import draw_v2  # noqa: F401
from .prop_engine import set_project_dir, list_json_props, render_prop_preview
from .timeline import build_timeline, load_words, whisper_words, rms_words, tokenize


def _proj(path):
    return path if os.path.isdir(path) else os.path.dirname(os.path.abspath(path))


def _find_audio(pdir, given=None):
    if given:
        return given
    for n in ("narration.wav", "narration.mp3", "narration.m4a", "narration.flac", "narration.ogg"):
        p = os.path.join(pdir, n)
        if os.path.isfile(p):
            return p
    return None


def _print_issues(errors, warnings):
    for e in errors:
        print("ERROR  ", e)
    for w in warnings:
        print("WARNING", w)


def cmd_doctor(a):
    ok = True
    try:
        import cairo
        print("[ok] pycairo", cairo.version)
    except ImportError:
        print("[!!] pycairo missing -> sudo apt install python3-cairo   (or: pip install pycairo)")
        ok = False
    for label, module, hint in (
        ("Pillow", "PIL", "sudo apt install python3-pil"),
        ("NumPy", "numpy", "sudo apt install python3-numpy"),
    ):
        try:
            __import__(module)
            print(f"[ok] {label}")
        except ImportError:
            print(f"[!!] {label} missing -> {hint}")
            ok = False
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool):
            print(f"[ok] {tool}")
        else:
            print(f"[!!] {tool} missing -> sudo apt install ffmpeg")
            ok = False
    if shutil.which("fc-match"):
        for family in ("Inter", "JetBrains Mono"):
            r = subprocess.run(["fc-match", family], capture_output=True, text=True)
            resolved = r.stdout.strip()
            if resolved:
                print(f"[ok] font for '{family}' resolves to: {resolved}")
                if family.lower() not in resolved.lower():
                    print(f"     (expected {family}; install the matching font package for consistent typography)")
                    ok = False
            else:
                print(f"[!!] unable to resolve font '{family}'")
                ok = False
    else:
        print("[!!] fontconfig missing -> sudo apt install fontconfig")
        ok = False
    print("[ok] /dev/shm available (scene temp files stay off the SD card)" if os.path.isdir("/dev/shm") else "[..] no /dev/shm - temp files go to /tmp")
    try:
        import faster_whisper  # noqa
        print("[ok] faster-whisper installed (word-level alignment available)")
    except ImportError:
        print("[..] faster-whisper not installed - optional; use --words, --rms or --estimate otherwise")
    print("python", sys.version.split()[0], "| slidevid", __version__, "| cpu cores:", os.cpu_count())
    return 0 if ok else 1


def cmd_scaffold(a):
    from .scaffold import scaffold_project
    pdir = os.path.join(a.projects_dir, a.name)
    set_project_dir(pdir)
    out_json, n_sc, n_bt, builtins, missing = scaffold_project(pdir, a.script, title=a.title)
    print(f"Scaffolded {out_json}: {n_sc} scenes, {n_bt} beats")
    print("Detected built-in props:", ", ".join(builtins) if builtins else "(none)")
    if missing:
        print("MISSING CUSTOM PROPS (create these in projects/<name>/props/<name>.json BEFORE editing scenes.json):")
        for m in missing:
            print(f"  - projects/{a.name}/props/{m}.json")
    else:
        print("All detected physical nouns already have props!")
    return 0


def cmd_init(a):
    d = os.path.join(a.projects_dir, a.name)
    os.makedirs(d, exist_ok=True)
    os.makedirs(os.path.join(d, 'props'), exist_ok=True)
    p = os.path.join(d, "scenes.json")
    if os.path.exists(p):
        print("already exists:", p)
        return 1
    starter = {
        "meta": {"title": a.name, "theme": "studio", "fps": 30, "resolution": [1920, 1080], "wpm": 150, "captions": False},
        "scenes": [
            {"id": "s01", "template": "title", "title": "Your Title Here", "subtitle": "One line promise", "icon": "chip",
             "beats": [{"text": "Welcome. In this video you will learn exactly how this works.", "intent": "highlight", "target": "title", "anchor_word": "learn"}]}
        ]}
    json.dump(starter, open(p, "w"), indent=2)
    print("created", p)
    return 0


def cmd_validate(a):
    set_project_dir(_proj(a.project))
    spec, path = load_spec(a.project)
    tl = None
    tpath = os.path.join(_proj(path), "timeline.json")
    if a.use_timeline and os.path.isfile(tpath):
        tl = json.load(open(tpath))
    errors, warnings, tl = validate_spec(spec, tl)
    blocking, advisory = split_warnings(warnings)
    _print_issues(errors, blocking + advisory)
    if errors or blocking:
        print(f"\nFAILED: {len(errors)} error(s), {len(blocking)} blocking warning(s), {len(advisory)} advisory warning(s)")
        return 1
    nb = sum(len(s["beats"]) for s in spec["scenes"])
    print(f"OK: {len(spec['scenes'])} scenes, {nb} beats, estimated length {tl['duration'] / 60:.1f} min ({len(advisory)} advisory warning(s))")
    return 0


def cmd_script(a):
    spec, path = load_spec(a.project)
    lines = []
    for sc in spec["scenes"]:
        lines.append(" ".join(b["text"].strip() for b in sc["beats"]))
    text = "\n\n".join(lines) + "\n"
    out = os.path.join(_proj(path), "narration_script.txt")
    open(out, "w").write(text)
    words = len(tokenize(text))
    print(f"wrote {out}  ({words} words, about {words / float(spec.get('meta', {}).get('wpm', 150)):.1f} min at normal speaking pace)")
    return 0


def cmd_align(a):
    spec, path = load_spec(a.project)
    pdir = _proj(path)
    audio = _find_audio(pdir, a.audio)
    meta = spec.get("meta", {})
    script_text = " ".join(b["text"] for s in spec["scenes"] for b in s["beats"])
    words, source = None, "estimate"
    if a.words:
        words = load_words(a.words)
        source = "words"
        try:
            with open(a.words, encoding="utf-8") as wf:
                word_payload = json.load(wf)
            if isinstance(word_payload, dict):
                if word_payload.get("source") in ("kokoro-chunk-estimate", "kokoro-chunks"):
                    source = "kokoro-estimate"
                elif word_payload.get("chunks") and not word_payload.get("words"):
                    source = "chunk-estimate"
                elif word_payload.get("segments"):
                    source = "whisper-words"
        except (OSError, json.JSONDecodeError):
            pass
    elif getattr(a, "rms", False):
        if not audio:
            print("ERROR --rms needs an audio file (--audio or narration.wav/mp3)"); return 2
        words, source = rms_words(audio, spec), "rms-pause"
    elif a.whisper:
        if not audio:
            print("ERROR  --whisper needs narration audio (put narration.wav in the project or pass --audio)")
            return 1
        print("transcribing with faster-whisper (this can take a few minutes on a Pi)...")
        words, source = whisper_words(audio, script_text, a.model), "whisper"
        json.dump(words, open(os.path.join(pdir, "words.json"), "w"), indent=1)
    tl, problems = build_timeline(spec, words, audio, float(meta.get("wpm", 150)), source)
    for p in problems:
        print("ERROR  ", p)
    if problems:
        return 1
    tl["audio"] = audio
    json.dump(tl, open(os.path.join(pdir, "timeline.json"), "w"), indent=1)
    print(f"timeline.json written - source: {tl['source']}, duration {tl['duration']:.1f}s ({tl['duration'] / 60:.1f} min)")
    if tl["source"] == "estimate" and audio:
        print("note: no word timestamps given, so timing is estimated across the audio length. Use --whisper for audio-derived word timestamps or supply externally forced-aligned words.json.")
    return 0


def _load_tl(pdir, spec):
    tp = os.path.join(pdir, "timeline.json")
    if os.path.isfile(tp):
        return json.load(open(tp))
    tl, probs = build_timeline(spec, wpm=float(spec.get("meta", {}).get("wpm", 150)))
    return tl


def cmd_preview(a):
    set_project_dir(_proj(a.project))
    from .render import preview_scene
    spec, path = load_spec(a.project)
    pdir = _proj(path)
    errors, warnings, _ = validate_spec(spec, json.load(open(os.path.join(pdir, "timeline.json"))) if os.path.isfile(os.path.join(pdir, "timeline.json")) else None)
    if errors:
        _print_issues(errors, warnings)
        return 1
    tl = _load_tl(pdir, spec)
    outdir = os.path.join(pdir, "preview")
    os.makedirs(outdir, exist_ok=True)
    by = {s["id"]: s for s in spec["scenes"]}
    ids = a.scene.split(",") if a.scene else [s["id"] for s in spec["scenes"]]
    for ts in tl["scenes"]:
        if ts["id"] in ids:
            out = os.path.join(outdir, f"{ts['id']}.png")
            errs = preview_scene(by[ts["id"]], ts, spec.get("meta", {}).get("theme", "studio"), out, meta_backdrop=spec.get("meta", {}).get("backdrop"))
            print(out if not errs else f"{ts['id']}: " + "; ".join(errs))
    return 0


def cmd_render(a):
    set_project_dir(_proj(a.project))
    from .render import render_project
    from .gates import check_stage_1, check_stage_2
    spec, path = load_spec(a.project)
    pdir = _proj(path)
    only = a.only.split(",") if a.only else None
    if not getattr(a, "skip_gates", False):
        if not check_stage_1(pdir):
            print("\nBlocked by Stage 1 gate (pass --skip-gates to override).")
            return 1
        if not only and not check_stage_2(pdir):
            print("\nBlocked by Stage 2 gate (pass --skip-gates to override).")
            return 1
    tp = os.path.join(pdir, "timeline.json")
    tl = json.load(open(tp)) if os.path.isfile(tp) else None
    errors, warnings, tl2 = validate_spec(spec, tl)
    if errors:
        _print_issues(errors, warnings)
        print("\nFix the errors above, then render again.")
        return 1
    if tl is None:
        tl = tl2
        print("note: no timeline.json - using estimated timing (run `align` after you have the voiceover)")
    audio = _find_audio(pdir, a.audio) or (tl.get("audio") if tl.get("audio") and os.path.isfile(tl.get("audio")) else None)
    out = render_project(spec, tl, pdir, audio, a.draft, a.jobs, only, a.out, a.force, a.tmp, a.preset, a.crf,
                         False, music=getattr(a, "music", None), loudnorm=not getattr(a, "no_loudnorm", False))
    return 0 if (out or only) else 1


def cmd_status(a):
    spec, path = load_spec(a.project)
    pdir = _proj(path)
    sp = os.path.join(pdir, "status.json")
    st = json.load(open(sp)) if os.path.isfile(sp) else {}
    done = 0
    for s in spec["scenes"]:
        e = st.get(s["id"])
        mark = e["state"] if e else "pending"
        done += mark == "rendered"
        print(f"{s['id']:>8}  {mark:9} {('(' + e['detail'][:70] + ')') if e and e['state'] == 'failed' else ''}")
    print(f"{done}/{len(spec['scenes'])} scenes rendered")
    return 0




def cmd_thumbnail(a):
    from .render import render_thumbnail
    pdir = _proj(a.project)
    set_project_dir(pdir)
    spec, _ = load_spec(pdir)
    out = render_thumbnail(spec, pdir, a.out)
    print(out)
    return 0

def cmd_props(a):
    from .props import PROP_NAMES
    pdir = _proj(a.project) if getattr(a, "project", None) else None
    custom = sorted(list_json_props(pdir))
    print("Built-in:", ", ".join(PROP_NAMES))
    if custom:
        print("Custom JSON:", ", ".join(custom))
    return 0


def cmd_preview_prop(a):
    out = a.out or (os.path.splitext(a.prop_file)[0] + ".png")
    errs = render_prop_preview(a.prop_file, out, a.theme)
    if errs:
        for e in errs:
            print("ERROR", e)
        return 1
    print(out)
    return 0


def _load_or_build_tl(spec, pdir):
    tl_path = os.path.join(pdir, "timeline.json")
    if os.path.isfile(tl_path):
        return json.load(open(tl_path))
    tl, _ = build_timeline(spec, wpm=float(spec.get("meta", {}).get("wpm", 150)))
    return tl


def cmd_storyboard(a):
    set_project_dir(_proj(a.project))
    from .post import render_storyboard
    pdir = _proj(a.project)
    set_project_dir(pdir)
    spec, _ = load_spec(a.project)
    tl = _load_or_build_tl(spec, pdir)
    out_png, count = render_storyboard(spec, tl, pdir, out_png=a.out, max_shots=a.max)
    print(f"Storyboard ({count} scenes) -> {out_png}")
    return 0


def cmd_srt(a):
    from .post import export_srt
    pdir = _proj(a.project)
    spec, _ = load_spec(a.project)
    tl = _load_or_build_tl(spec, pdir)
    name = os.path.basename(os.path.abspath(pdir))
    out_srt = a.out or os.path.join(pdir, "out", f"{name}.srt")
    path, n = export_srt(spec, tl, out_srt)
    print(f"Exported {n} subtitle cues -> {path}")
    return 0


def cmd_assets(a):
    from .assets_plan import build_assets_manifest, check_assets_manifest
    pdir = _proj(a.project)
    if a.check:
        ok, present, missing = check_assets_manifest(pdir)
        print(f"Assets present: {len(present)}, missing: {len(missing)}")
        for aid, fn in missing:
            print(f"  MISSING [{aid}] -> {fn}")
        return 0 if ok else 1
    out_p, manifest = build_assets_manifest(pdir, script_path=a.script)
    print(f"Generated {out_p} with {len(manifest['assets'])} Google Flow image prompt(s):")
    for it in manifest["assets"]:
        print(f"  - {it['id']:22s} ({it['kind']}, {it['aspect_ratio']}) -> {it['filename']}")
    return 0


def cmd_check(a):
    from .gates import run_stage_checks
    return run_stage_checks(_proj(a.project), stage=a.stage)


def cmd_qa(a):
    from .post import run_qa
    target = a.target
    if os.path.isdir(target):
        name = os.path.basename(os.path.abspath(target))
        cand = os.path.join(target, "out", f"{name}.mp4")
        cand_d = os.path.join(target, "out", f"{name}_draft.mp4")
        target = cand if os.path.isfile(cand) else cand_d
    res = run_qa(target)
    if not res.get("ok"):
        print("ERROR:", res.get("error"))
        return 1
    print(f"QA: {res['path']}")
    print(f"  Resolution : {res['resolution']}")
    print(f"  Duration   : {res['duration']:.2f}s ({res['duration']/60.0:.2f} min)")
    print(f"  Audio      : {'yes' if res['has_audio'] else 'no'}")
    if res["lufs"] is not None:
        tp = f"{res['true_peak']:.1f} dBFS" if res.get("true_peak") is not None else "n/a"
        print(f"  Loudness   : {res['lufs']:.1f} LUFS (true peak {tp})")
    print(f"  Black gaps : {len(res['black_segments'])}")
    if res.get("idle_pct") is not None:
        print(f"  Motion QA  : {100.0 - res['idle_pct']:.1f}% active ({res['idle_pct']:.1f}% idle, max idle run {res['max_idle_run_sec']:.2f}s)")
    for w in res["warnings"]:
        print("  WARNING:", w)
    if not res["warnings"]:
        print("  STATUS     : PASS (YouTube-ready)")
    return 0


def cmd_fetch_assets(a):
    from pathlib import Path
    from .flow_bridge import fetch_manifest_assets, check_duplicate_hashes, clean_watermarks_dir, check_bridge_status, API_BASE
    pdir = _proj(a.project)
    if a.status:
        try:
            st = check_bridge_status(a.api_url or API_BASE)
        except Exception as exc:
            print(f"DeepX bridge unavailable: {exc}")
            return 1
        print(json.dumps(st, indent=2))
        return 0 if st.get("extensionConnected") else 1
    if a.check_dups:
        dups = check_duplicate_hashes(Path(pdir) / "assets")
        if dups:
            print(f"DUPLICATES FOUND ({len(dups)}):")
            for x, y in dups:
                print(f"  - {x} == {y}")
            return 1
        print("OK: 0 duplicate image hashes in assets/")
        return 0
    if a.clean_watermarks:
        n = clean_watermarks_dir(Path(pdir) / "assets")
        print(f"Cleaned watermarks on {n} asset(s) in {pdir}/assets")
        return 0
    res = fetch_manifest_assets(
        pdir,
        api_base=a.api_url or API_BASE,
        model=a.model,
        batch_size=a.batch_size,
        delay_sec=a.delay_sec,
        new_project=a.new_project,
        clean_watermark=not a.no_clean_watermark,
        force=a.force,
        limit=a.limit,
    )
    print(f"DeepX Fetch Complete: {len(res['downloaded'])} downloaded, {len(res['skipped'])} skipped, {len(res['duplicates'])} duplicate(s)")
    return 1 if res["duplicates"] else 0


def cmd_icons(a):
    from .draw import ICONS
    print(", ".join(sorted(ICONS)))
    return 0


def cmd_build(a):
    for fn, ns in ((cmd_validate, a), (cmd_align, a), (cmd_render, a)):
        if fn is cmd_validate:
            a.use_timeline = False
        rc = fn(ns)
        if rc:
            return rc
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="slidevid", description="Beat-based 2D explainer video engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("doctor", help="check dependencies"); s.set_defaults(fn=cmd_doctor)
    s = sub.add_parser("thumbnail", help="export a 1280x720 YouTube thumbnail PNG"); s.add_argument("project"); s.add_argument("--out", default=None); s.set_defaults(fn=cmd_thumbnail)
    s = sub.add_parser("props", help="list built-in + custom 2D props"); s.add_argument("--project", default=None); s.set_defaults(fn=cmd_props)
    s = sub.add_parser("preview-prop", help="render a 512px preview PNG of a custom prop JSON"); s.add_argument("prop_file"); s.add_argument("--theme", default="studio"); s.add_argument("--out", default=None); s.set_defaults(fn=cmd_preview_prop)
    s = sub.add_parser("icons", help="list built-in icons"); s.set_defaults(fn=cmd_icons)
    s = sub.add_parser("scaffold", help="convert a raw TTS script into a pre-timed scenes.json skeleton + prop list"); s.add_argument("name"); s.add_argument("--script", required=True); s.add_argument("--title", default=None); s.add_argument("--projects-dir", default="projects"); s.set_defaults(fn=cmd_scaffold)
    s = sub.add_parser("init", help="create a new project"); s.add_argument("name"); s.add_argument("--projects-dir", default="projects"); s.set_defaults(fn=cmd_init)
    s = sub.add_parser("validate", help="check scenes.json (no audio needed)"); s.add_argument("project"); s.add_argument("--use-timeline", action="store_true"); s.set_defaults(fn=cmd_validate)
    s = sub.add_parser("script", help="export the narration text for your TTS"); s.add_argument("project"); s.set_defaults(fn=cmd_script)
    s = sub.add_parser("align", help="build timeline.json from narration timing")
    s.add_argument("project"); s.add_argument("--audio"); s.add_argument("--words", help="words.json with word timestamps")
    s.add_argument("--rms", action="store_true", help="align to speech pauses via pure-Python RMS energy (no Whisper needed)")
    s.add_argument("--whisper", action="store_true", help="get word timestamps with faster-whisper"); s.add_argument("--model", default="base.en")
    s.set_defaults(fn=cmd_align)
    s = sub.add_parser("preview", help="write PNG contact sheets per scene"); s.add_argument("project"); s.add_argument("--scene"); s.set_defaults(fn=cmd_preview)
    s = sub.add_parser("render", help="render scenes and stitch the final video")
    s.add_argument("project"); s.add_argument("--audio"); s.add_argument("--draft", action="store_true", help="720p 24fps fast preview")
    s.add_argument("--jobs", type=int, default=2); s.add_argument("--only", help="comma list of scene ids (skips stitching)")
    s.add_argument("--out"); s.add_argument("--force", action="store_true"); s.add_argument("--tmp")
    s.add_argument("--preset"); s.add_argument("--crf", type=int); s.add_argument("--captions", action="store_true")
    s.add_argument("--music", default=None, help="optional background music track (auto-ducked under voice)"); s.add_argument("--no-loudnorm", action="store_true", help="skip YouTube -14 LUFS loudness normalization")
    s.add_argument("--skip-gates", action="store_true", help="bypass Stage 1 and Stage 2 blocking gates before rendering")
    s.set_defaults(fn=cmd_render)
    s = sub.add_parser("storyboard", help="render a 1-page tiled storyboard PNG of key scenes"); s.add_argument("project"); s.add_argument("--max", type=int, default=9); s.add_argument("--out", default=None); s.set_defaults(fn=cmd_storyboard)
    s = sub.add_parser("srt", help="export synced YouTube .srt subtitles from timeline.json"); s.add_argument("project"); s.add_argument("--out", default=None); s.set_defaults(fn=cmd_srt)
    s = sub.add_parser("assets", help="generate or verify Google Flow assets_manifest.json for hybrid PNGs"); s.add_argument("project"); s.add_argument("--script", default=None); s.add_argument("--check", action="store_true"); s.set_defaults(fn=cmd_assets)
    s = sub.add_parser("fetch-assets", help="generate & download assets_manifest.json PNGs via unmodified Deepx_extension bridge")
    s.add_argument("project")
    s.add_argument("--new-project", action="store_true", help="open a fresh Google Flow project first")
    s.add_argument("--model", default="🍌 Nano Banana 2.1", help="Google Flow image model name")
    s.add_argument("--batch-size", type=int, default=6)
    s.add_argument("--delay-sec", type=float, default=5.0)
    s.add_argument("--force", action="store_true", help="regenerate existing PNGs")
    s.add_argument("--limit", type=int, default=None, help="limit number of images to generate")
    s.add_argument("--no-clean-watermark", action="store_true", help="skip automatic Gemini sparkle watermark removal")
    s.add_argument("--check-dups", action="store_true", help="only run MD5 duplicate-hash check on assets/")
    s.add_argument("--clean-watermarks", action="store_true", help="only strip watermarks in-place in assets/")
    s.add_argument("--status", action="store_true", help="check DeepX Chrome Extension bridge status")
    s.add_argument("--api-url", default=None, help="override DeepX bridge URL (default http://127.0.0.1:8792)")
    s.set_defaults(fn=cmd_fetch_assets)
    s = sub.add_parser("check", help="run deterministic 4-stage Antigravity review checklist (stage 1, 2, 3, 4, or all)"); s.add_argument("project"); s.add_argument("--stage", default="all", choices=["1", "2", "3", "4", "all"]); s.set_defaults(fn=cmd_check)
    s = sub.add_parser("qa", help="run FFmpeg blackdetect + ebur128 loudness QA on a rendered MP4"); s.add_argument("target"); s.set_defaults(fn=cmd_qa)
    s = sub.add_parser("status", help="per-scene render status"); s.add_argument("project"); s.set_defaults(fn=cmd_status)
    a = ap.parse_args(argv)
    sys.exit(a.fn(a) or 0)


if __name__ == "__main__":
    main()
