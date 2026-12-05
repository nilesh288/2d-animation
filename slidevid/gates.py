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
    scenes_path = pdir / "scenes.json"
    timeline_path = pdir / "timeline.json"
    manifest_path = pdir / "assets_manifest.json"
    issues = []
    if not sb.is_file():
        issues.append(f"Storyboard missing ({sb}). Run: python3 -m slidevid storyboard {project_dir}")
        return _print_stage(3, "Visual Storyboard Review Gate", False, issues)

    # A storyboard is stale when any source that can change its rendered frames is newer.
    source_paths = [p for p in (scenes_path, timeline_path, manifest_path) if p.is_file()]
    for folder in (pdir / "assets", pdir / "props", Path(__file__).resolve().parent / "custom_props"):
        if folder.is_dir():
            source_paths.extend(p for p in folder.rglob("*") if p.is_file())
    try:
        spec = json.loads(scenes_path.read_text(encoding="utf-8"))
        set_project_dir(project_dir)
        from .assets_plan import resolve_asset_path, resolve_manifest_asset
        for scene in spec.get("scenes", []):
            bg = scene.get("bg_image")
            if not bg and scene.get("bg_asset"):
                bg, _, _ = resolve_manifest_asset(scene.get("bg_asset"))
            if bg:
                resolved = resolve_asset_path(bg)
                if resolved:
                    source_paths.append(Path(resolved))
            for element in scene.get("elements", []):
                if element.get("type") != "image":
                    continue
                src = element.get("src", "")
                if not src and element.get("asset"):
                    src, _, _ = resolve_manifest_asset(element.get("asset"))
                resolved = resolve_asset_path(src)
                if resolved:
                    source_paths.append(Path(resolved))
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        issues.append(f"Could not verify storyboard inputs: {exc}")

    newest_source = max((p.stat().st_mtime for p in source_paths if p.exists()), default=0.0)
    if newest_source and sb.stat().st_mtime < newest_source - 1.0:
        issues.append(
            "Storyboard is older than scenes.json, timeline.json, asset manifest, or a referenced image. "
            "Re-run slidevid storyboard and inspect the new PNG."
        )
    return _print_stage(3, "Visual Storyboard Review Gate", len(issues) == 0, issues)


def check_stage_4(project_dir):
    pdir = Path(project_dir)
    name = pdir.resolve().name
    mp4 = pdir / "out" / f"{name}.mp4"
    issues = []
    if not mp4.is_file():
        issues.append(
            f"Final render not found ({mp4}). Draft MP4s are previews and cannot pass Stage 4."
        )
    else:
        source_paths = [
            p for p in (
                pdir / "scenes.json",
                pdir / "timeline.json",
                pdir / "assets_manifest.json",
            ) if p.is_file()
        ]
        for folder in (pdir / "assets", pdir / "props", Path(__file__).resolve().parent / "custom_props"):
            if folder.is_dir():
                source_paths.extend(p for p in folder.rglob("*") if p.is_file())
        try:
            spec_for_freshness, _ = load_spec(str(pdir))
            theme_name = spec_for_freshness.get("meta", {}).get("theme", "studio")
            theme_path = Path(__file__).resolve().parent / "themes" / f"{theme_name}.json"
            if theme_path.is_file():
                source_paths.append(theme_path)
        except (OSError, ValueError, TypeError):
            pass
        newest_source = max((p.stat().st_mtime for p in source_paths if p.exists()), default=0.0)
        if newest_source and mp4.stat().st_mtime < newest_source - 1.0:
            issues.append("Final MP4 is older than one or more project inputs; rerun the final render before Stage 4.")
        qa = run_qa(str(mp4))
        if not qa.get("ok"):
            issues.append(qa.get("error", "QA failed"))
        else:
            if qa["black_segments"]:
                issues.append(f"Detected {len(qa['black_segments'])} black/blank frame gap(s)")
            for warning in qa.get("warnings", []):
                issues.append(f"QA WARNING: {warning}")

            try:
                spec, _ = load_spec(str(pdir))
                meta = spec.get("meta", {})
                expected = meta.get("resolution", [1920, 1080])
                if isinstance(expected, (list, tuple)) and len(expected) == 2:
                    expected_resolution = f"{int(expected[0])}x{int(expected[1])}"
                    if qa.get("resolution") != expected_resolution:
                        issues.append(
                            f"Output resolution is {qa.get('resolution')}; expected {expected_resolution} from scenes.json"
                        )
                expected_fps = float(meta.get("fps", 30))
                rate = str(qa.get("frame_rate") or "")
                try:
                    if "/" in rate:
                        numerator, denominator = rate.split("/", 1)
                        actual_fps = float(numerator) / float(denominator)
                    else:
                        actual_fps = float(rate)
                except (TypeError, ValueError, ZeroDivisionError):
                    actual_fps = None
                if actual_fps is None:
                    issues.append("Could not verify the output frame rate")
                elif abs(actual_fps - expected_fps) > 0.05:
                    issues.append(
                        f"Output frame rate is {actual_fps:g} fps; expected {expected_fps:g} fps from scenes.json"
                    )
            except (OSError, ValueError, TypeError) as exc:
                issues.append(f"Could not verify expected render settings: {exc}")
    return _print_stage(4, "Final Render & Broadcast QA", len(issues) == 0, issues)


def run_stage_checks(project_dir, stage="all"):
    fns = {"1": [check_stage_1], "2": [check_stage_2], "3": [check_stage_3], "4": [check_stage_4],
           "all": [check_stage_1, check_stage_2, check_stage_3, check_stage_4]}
    ok_all = True
    for fn in fns.get(str(stage), fns["all"]):
        if not fn(project_dir):
            ok_all = False
    return 0 if ok_all else 1
