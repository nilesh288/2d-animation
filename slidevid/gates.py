"""Stage-by-Stage Review & Validation Gates for Antigravity / AI Coding Agents.

Enforces a deterministic 4-stage checklist so no stage proceeds with silent defects:
  Stage 1: Script, Settings & Custom Props Readiness
  Stage 2: Scene Layout, Object-First Rules, Text Fit & Overlaps
  Stage 3: Visual Storyboard Freshness Gate
  Stage 4: Final Render, SRT & Broadcast QA Gate
"""
import json
import os
from pathlib import Path
from .validate import load_spec, validate_spec
from .prop_engine import set_project_dir, validate_prop_spec
from .post import run_qa


def _print_stage(num, title, passed, issues):
    status = "PASS" if passed else "FAIL"
    print(f"[STAGE {num}: {status}] {title}")
    for it in issues:
        print(f"   - {it}")
    return passed


def check_stage_1(project_dir):
    issues = []
    pdir = Path(project_dir)
    scenes_p = pdir / "scenes.json"
    if not scenes_p.is_file():
        return _print_stage(1, "Script, Settings & Custom Props", False, ["scenes.json not found (run `scaffold` first)"])
    spec = json.loads(scenes_p.read_text())
    meta = spec.get("meta", {})
    if meta.get("captions"):
        issues.append("meta.captions is true - narration subtitles/captions are disabled (set captions: false)")
    for sc in spec.get("scenes", []):
        if sc.get("captions"):
            issues.append(f"scene {sc.get('id')}: captions is true - set captions: false")
    if meta.get("topic_badge"):
        issues.append("meta.topic_badge is true - set topic_badge: false for a clean corner-free canvas")
    props_dir = pdir / "props"
    if props_dir.is_dir():
        for jf in sorted(props_dir.glob("*.json")):
            try:
                ps = json.loads(jf.read_text())
                for e in validate_prop_spec(ps, jf.stem):
                    issues.append(e)
            except Exception as ex:
                issues.append(f"invalid JSON in {jf.name}: {ex}")
    if (pdir / "assets_manifest.json").is_file():
        from .assets_plan import check_assets_manifest
        ok_a, _, miss_a = check_assets_manifest(project_dir)
        if not ok_a:
            for aid, fn in miss_a:
                issues.append(f"missing Google Flow asset '{aid}' -> expected at {fn}")
    return _print_stage(1, "Script, Settings & Custom Props", len(issues) == 0, issues)


def check_stage_2(project_dir):
    set_project_dir(project_dir)
    spec, _ = load_spec(project_dir)
    errs, warns, _ = validate_spec(spec)
    # Blocking layout/object/text issues (excluding soft pacing length hints)
    block_keys = (
        "overlap", "outside 16:9", "title bar", "bare text", "without a prop",
        "too long", "words - keep labels punchy", "pill", "overflow",
        "without any visual change", "without a real visual change",
        "empty/box-only opening", "empty container",
        "hook pacing gate", "hybrid diagram gate",
        "top-right header badge", "baked-in branding/subscribe",
        "subscribe for more", "1.0x scale", "highlights comment line",
    )
    issues = [f"ERROR: {e}" for e in errs]
    for w in warns:
        lw = w.lower()
        if any(k in lw for k in block_keys):
            issues.append(f"LAYOUT/OBJECT: {w}")
    return _print_stage(2, "Layout, Object-First Rules & Text Fit", len(issues) == 0, issues)


def check_stage_3(project_dir):
    pdir = Path(project_dir)
    name = pdir.resolve().name
    sb = pdir / "out" / f"{name}_storyboard.png"
    sc = pdir / "scenes.json"
    issues = []
    if not sb.is_file():
        issues.append(f"Storyboard missing ({sb}). Run: python3 -m slidevid storyboard {project_dir}")
    elif sc.is_file() and sb.stat().st_mtime < sc.stat().st_mtime - 1.0:
        issues.append("Storyboard PNG is older than scenes.json - re-run `storyboard` and inspect after your latest edit")
    return _print_stage(3, "Visual Storyboard Review Gate", len(issues) == 0, issues)


def check_stage_4(project_dir):
    pdir = Path(project_dir)
    name = pdir.resolve().name
    mp4 = pdir / "out" / f"{name}.mp4"
    mp4_d = pdir / "out" / f"{name}_draft.mp4"
    target = mp4 if mp4.is_file() else (mp4_d if mp4_d.is_file() else None)
    issues = []
    if target is None:
        issues.append(f"Rendered video not found in {pdir / 'out'} - run `render` first")
    else:
        qa = run_qa(str(target))
        if not qa.get("ok"):
            issues.append(qa.get("error", "QA failed"))
        else:
            if qa["black_segments"]:
                issues.append(f"Detected {len(qa['black_segments'])} black/blank frame gap(s)")
            for w in qa.get("warnings", []):
                issues.append(f"QA WARNING: {w}")
    return _print_stage(4, "Final Render & Broadcast QA", len(issues) == 0, issues)


def run_stage_checks(project_dir, stage="all"):
    fns = {"1": [check_stage_1], "2": [check_stage_2], "3": [check_stage_3], "4": [check_stage_4],
           "all": [check_stage_1, check_stage_2, check_stage_3, check_stage_4]}
    ok_all = True
    for fn in fns.get(str(stage), fns["all"]):
        if not fn(project_dir):
            ok_all = False
    return 0 if ok_all else 1
