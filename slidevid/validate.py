"""Validation: checks scenes.json without needing audio. Fast; run it after every edit."""
import json, os, re
from .theme import load_theme
from .templates import build_scene, TEMPLATES, LAYOUT_BUILDERS, infer_scene_layout
from .beats import apply_beats, INTENTS
from .timeline import build_timeline, timed_beats, tokenize
from .assets_plan import check_asset_reuse

BLOCKING_WARNING_CODES = frozenset({
    "W-OVERLAP", "W-CLIP", "W-TITLE-BAR", "W-BARE-CARD", "W-PROP-REQ",
    "W-LABEL-LEN", "W-PILL-LEN", "W-FREEZE-5S", "W-FREEZE-8S",
    "W-HOOK-PACING", "W-HYBRID-DIAG", "W-EMPTY-OPEN", "W-EMPTY-BEAT",
    "W-HEADER-BADGE", "W-OUTRO-CTA", "W-TERM-LOCK", "W-TERM-COMMENT",
    "W-CONN-OVERLAP",
})

_WARN_CODE_RE = re.compile(r"^\[([A-Z0-9-]+)\]\s*")


def extract_warning_code(msg: str) -> str:
    """Return structured warning code like 'W-OVERLAP', or '' if untagged."""
    m = _WARN_CODE_RE.match(str(msg).strip())
    return m.group(1) if m else ""


def split_warnings(warnings):
    """Split warnings into (blocking_warnings, advisory_warnings) using canonical codes."""
    blocking, advisory = [], []
    for w in warnings:
        if extract_warning_code(w) in BLOCKING_WARNING_CODES:
            blocking.append(w)
        else:
            advisory.append(w)
    return blocking, advisory


def load_spec(path):
    if os.path.isdir(path):
        path = os.path.join(path, "scenes.json")
    with open(path) as f:
        return json.load(f), path


def validate_spec(spec, tl=None):
    errors, warnings = [], []
    if not isinstance(spec, dict) or not isinstance(spec.get("scenes"), list) or not spec["scenes"]:
        return ["scenes.json must be an object with a non-empty 'scenes' list"], [], None
    meta = spec.get("meta", {})
    if meta.get("captions"):
        errors.append("Narration subtitles/captions are disabled - set meta.captions to false")
    # Anti-Raw-Scaffold Hard Gate: block rendering an unedited scaffold skeleton
    if meta.get("_scaffold_unedited"):
        errors.append(
            "Anti-Scaffold Gate: meta._scaffold_unedited is still true - design each scene with real visuals "
            "(props/images, connectors/beams, waves/cards/pills/plots/camera) and remove '_scaffold_unedited'"
        )
    try:
        theme = load_theme(meta.get("theme", "studio"))
    except FileNotFoundError as e:
        return [str(e)], [], None
    seen = set()
    scene_tpl_count = 0
    n_connectors = 0
    n_rich_prims = 0
    n_dynamic_beats = 0
    rich_types = {
        "wave", "card", "pill", "code", "stack", "grid", "gauge", "plot",
        "image", "rotor", "vector", "beam", "earth", "orbit", "callout", "bar", "stat",
    }
    dyn_intents = {
        "reveal", "hide", "flow", "stream", "compare",
        "step", "camera", "swap", "move", "rotate", "xray",
        "count", "orbit", "pulse", "connect", "grow",
    }
    for i, sc in enumerate(spec["scenes"]):
        sid = sc.get("id")
        if not sid:
            errors.append(f"scenes[{i}] has no 'id'")
        elif sid in seen:
            errors.append(f"duplicate scene id '{sid}'")
        seen.add(sid)
        if sc.get("captions"):
            errors.append(f"scene {sid}: narration subtitles/captions are disabled - remove 'captions': true")
        if sc.get("template") not in TEMPLATES:
            errors.append(f"scene {sid}: template must be one of {', '.join(TEMPLATES)}")
        if re.match(r"^Section\s+\d+$", str(sc.get("title", "")).strip(), re.I):
            errors.append(f"scene {sid}: placeholder title '{sc.get('title')}' - replace with a real chapter/scene title")
        if len(spec["scenes"]) > 1 and not (sc.get("chapter") or sc.get("chapter_num")):
            warnings.append(f"[W-MISSING-CHAPTER] scene {sid}: missing 'chapter' or 'chapter_num' - group scenes into chapters cleanly")
        n_connectors += len(sc.get("connectors", []) or [])
        if sc.get("template") in ("pipeline", "flow_ltr", "before_after", "big_stat", "full_diagram", "annotated_hero"):
            n_connectors += 1
        if sc.get("template") in LAYOUT_BUILDERS:
            n_rich_prims += 1
        if sc.get("template") == "scene":
            scene_tpl_count += 1
            if sc.get("bg_image") or sc.get("bg_asset"):
                from .assets_plan import resolve_asset_path, resolve_manifest_asset
                raw_bg = sc.get("bg_image")
                if not raw_bg and sc.get("bg_asset"):
                    raw_bg, _, _ = resolve_manifest_asset(sc.get("bg_asset"))
                if not resolve_asset_path(raw_bg):
                    errors.append(f"scene {sid}: backdrop asset '{sc.get('bg_asset') or sc.get('bg_image')}' not found on disk (run `slidevid fetch-assets`)")
            for el in sc.get("elements", []):
                eid = str(el.get("id", "")).strip()
                if el.get("type") == "image":
                    from .assets_plan import resolve_asset_path, resolve_manifest_asset
                    raw_src = el.get("src", "")
                    if not raw_src and el.get("asset"):
                        raw_src, _, _ = resolve_manifest_asset(el.get("asset"))
                    if not resolve_asset_path(raw_src):
                        errors.append(f"scene {sid}: image '{eid}' file '{el.get('asset') or raw_src}' not found on disk (ensure filename matches assets_manifest.json and run `slidevid fetch-assets`)")
                if re.match(r"^obj_\d+$", eid):
                    errors.append(f"scene {sid}: placeholder element id '{eid}' - replace scaffold skeleton elements with real visual design")
                et = el.get("type")
                if et in ("connector", "beam"):
                    n_connectors += 1
                if et in rich_types:
                    n_rich_prims += 1
        if not sc.get("beats"):
            errors.append(f"scene {sid}: needs at least one beat")
        for bi, b in enumerate(sc.get("beats", [])):
            if not str(b.get("text", "")).strip():
                errors.append(f"scene {sid} beat {bi}: missing narration 'text'")
            if b.get("intent") not in INTENTS:
                errors.append(f"scene {sid} beat {bi}: intent must be one of {', '.join(INTENTS)}")
            if b.get("intent") in dyn_intents:
                n_dynamic_beats += 1
            if b.get("intent") == "stream":
                warnings.append(f"[W-DEPRECATED-STREAM] scene {sid} beat {bi}: intent 'stream' is deprecated - use 'flow' instead")
            if b.get("intent") == "connect":
                n_connectors += 1
            if len(tokenize(b.get("text", ""))) > 42:
                warnings.append(f"[W-WORDY-BEAT] scene {sid} beat {bi}: narration is {len(tokenize(b.get('text','')))} words - split it (aim for 8-25 words per beat)")
    # Structural Richness Gate for multi-scene explainers (>= 4 scene templates)
    if scene_tpl_count >= 4:
        if n_connectors == 0:
            errors.append("Anti-Scaffold Gate: multi-scene explainer has 0 connectors or beams - add signal/data flows connecting your objects")
        if n_rich_prims == 0:
            errors.append("Anti-Scaffold Gate: multi-scene explainer has 0 rich visual primitives (wave, card, pill, plot, code, stack, grid, gauge, image, callout) - do not render flat 2-prop slides")
        if n_dynamic_beats == 0:
            errors.append("Anti-Scaffold Gate: multi-scene explainer has 0 dynamic motion beats (stream, flow, camera, swap, move, rotate, xray, count, pulse) - add real motion synced to narration")
    if tl is None:
        tl, problems = build_timeline(spec, wpm=float(meta.get("wpm", 150)))
        errors += problems
    for sc_spec, ts in zip(spec["scenes"], tl["scenes"]):
        dur = ts["end"] - ts["start"]
        sc = build_scene(sc_spec, theme, dur)
        sc.finalize_start()
        apply_beats(sc, timed_beats(sc_spec, ts))
        errors += sc.errors
        warnings += [w if extract_warning_code(w) else f"[W-ENGINE-WARN] {w}" for w in sc.warnings]
        if dur > 38:
            warnings.append(f"[W-SCENE-LONG] scene {sc_spec['id']}: lasts {dur:.0f}s - consider splitting into two scenes")
        if dur < 3.0:
            warnings.append(f"[W-SCENE-SHORT] scene {sc_spec['id']}: only {dur:.1f}s long - merge with a neighbour")
        if sc_spec.get("template") == "title" and dur < 3.8:
            warnings.append(f"[W-TITLE-SHORT] scene {sc_spec['id']}: title card is only {dur:.1f}s - hold title cards at least 4s so viewers can read them")
        for bi, bt in enumerate(timed_beats(sc_spec, ts)):
            if bt.get("intent") == "summarize" and bt.get("takeaway"):
                need = len(str(bt["takeaway"])) / 15.0 + 1.2
                avail = max(0.0, dur - bt["anchor"])
                if avail < need:
                    warnings.append(f"[W-READ-TIME] scene {sc_spec['id']} beat {bi}: takeaway banner only stays {avail:.1f}s (needs ~{need:.1f}s to read)")
        # dead-air check: longest stretch with no animation trigger + strict real-change anti-freeze check
        tbeats = timed_beats(sc_spec, ts)
        all_events = []
        for b in tbeats:
            all_events.append((b["anchor"], b.get("intent")))
            for sb in (b.get("sub_beats") or []):
                all_events.append((sb["anchor"], sb.get("intent")))
        trig = sorted([0.0] + [ta for ta, _ in all_events] + [dur])
        gap = max(b - a for a, b in zip(trig, trig[1:]))
        if gap > 5.0:
            warnings.append(f"[W-FREEZE-5S] scene {sc_spec['id']}: {gap:.1f}s without any visual change (>5s freeze) - add a reveal/connect/step/highlight beat or sub_beats")

        # Close Stage 2 loophole: passive pulse/highlight/focus alone must NOT satisfy anti-freeze
        passive_intents = {"pulse", "highlight", "focus"}
        real_trig = sorted([0.0] + [ta for ta, it in all_events if it not in passive_intents] + [dur])
        real_gap = max(b - a for a, b in zip(real_trig, real_trig[1:]))
        if real_gap > 8.0:
            warnings.append(
                f"[W-FREEZE-8S] scene {sc_spec['id']}: {real_gap:.1f}s without a real visual change (>8s limit) - "
                f"add reveal/hide/swap/move/connect/step/camera (or sub_beats) or split into shorter sub-scenes"
            )

        # Hook Pacing Gate: any scene > 18s must have progressive compositional changes (not one static layout)
        if dur > 18.0:
            comp_intents = {"reveal", "hide", "swap", "move", "camera", "connect", "step", "compare", "count", "grow", "rotate", "xray"}
            n_comp = sum(1 for _, it in all_events if it in comp_intents)
            if real_gap > 8.0 or n_comp < 2:
                warnings.append(
                    f"[W-HOOK-PACING] Hook Pacing Gate: scene {sc_spec['id']} lasts {dur:.1f}s (>18s) on a single static composition - "
                    f"split into 6-8s sub-scenes or add progressive reveal/hide/swap/move/connect/step/camera transitions"
                )

        scene_like = (sc_spec.get("template") == "scene" or sc_spec.get("template") in LAYOUT_BUILDERS)
        # Hybrid Diagram Gate: never image/prop-only slides in scene template
        if scene_like and not sc_spec.get("template") in LAYOUT_BUILDERS:
            diag_types = {"stack", "card", "pill", "connector", "beam", "code", "plot", "gauge", "callout", "grid", "wave"}
            el_types = {el.get("type") for el in sc_spec.get("elements", [])}
            has_diag = bool(el_types & diag_types) or bool(sc_spec.get("connectors")) or any(
                b.get("intent") == "connect" for b in sc_spec.get("beats", [])
            )
            if not has_diag:
                warnings.append(
                    f"[W-HYBRID-DIAG] Hybrid Diagram Gate: scene {sc_spec['id']} uses only standalone images/props with zero "
                    f"diagram/flow/card primitives (add stack, card, pill, connector, beam, code, plot, gauge, or callout)"
                )
        if scene_like:
            container_kinds = {"group", "orbit", "ring", "connector", "camera"}
            non_hero_kinds = container_kinds | {"pill", "dot"}
            hero_times = [
                0.0 if o.shown_at is None else float(o.shown_at)
                for o in sc.objs
                if not o.id.startswith("_") and not o.screen and o.show != "hidden" and o.kind not in non_hero_kinds
            ]
            first_hero = min(hero_times) if hero_times else dur
            if first_hero > 2.5:
                warnings.append(
                    f"[W-EMPTY-OPEN] scene {sc_spec['id']}: opens with no foreground visual object for {first_hero:.1f}s "
                    f"(>2.5s empty/box-only opening) - set 'show': 'start' on a hero object or reveal one in beat 0"
                )
            for bi, bt in enumerate(timed_beats(sc_spec, ts)):
                if bt["anchor"] < first_hero - 0.15 and bt.get("intent") in ("highlight", "focus", "pulse"):
                    tlist = bt.get("targets") or bt.get("target")
                    tnames = [str(x) for x in (tlist if isinstance(tlist, (list, tuple)) else ([tlist] if tlist is not None else []))]
                    resolved = [o for n in tnames for o in (sc.resolve(n) or [])]
                    if resolved and all(o.kind in container_kinds for o in resolved):
                        warnings.append(
                            f"[W-EMPTY-BEAT] scene {sc_spec['id']} beat {bi}: animates an empty container before any foreground "
                            f"object appears - reveal a hero object first"
                        )
        # Antigravity strict guardrails (physical objects must use images/props, no bare text-only cards, punchy labels)
        if sc_spec.get("template") == "scene":
            phys_words = {
                "truck", "car", "radio", "microphone", "mic", "antenna", "computer", "cpu", "ram", "ssd",
                "motherboard", "battery", "satellite", "speaker", "phone", "smartphone", "airplane", "airliner",
                "rocket", "motor", "engine", "bank", "tower", "studio", "qr", "drone", "server", "router",
                "transmitter", "receiver", "oscillator", "mixer", "filter", "amplifier", "diode", "capacitor",
                "resistor", "inductor", "coil", "modulator", "demodulator", "discriminator", "transformer",
                "transistor", "turbine", "valve", "piston", "sensor", "yagi", "lightning", "globe",
            }
            for el in sc_spec.get("elements", []):
                et = el.get("type")
                lbl = str(el.get("label", "")).strip()
                sub_txt = str(el.get("sub", "")).strip()
                ptxt = str(el.get("text", lbl)).strip()
                lbl_words = lbl.split()
                if et == "pill" and re.match(r"^(STEP|EXTRA)\s+\d+\s*/\s*\d+$", ptxt, re.I):
                    warnings.append(f"[W-HEADER-BADGE] scene {sc_spec['id']}: remove top-right header badge '{ptxt}' - keep top-right headers completely clean")
                if et in ("card", "pill", "box") and ("pulse2pixel studio" in lbl.lower() or "subscribe for more" in sub_txt.lower() or "subscribe for more" in ptxt.lower()):
                    warnings.append(f"[W-OUTRO-CTA] scene {sc_spec['id']}: remove baked-in branding/subscribe card ('{lbl or ptxt}') - dedicated Pulse2Pixel outro handles Subscribe")
                if et == "code":
                    if el.get("float"):
                        warnings.append(f"[W-TERM-LOCK] scene {sc_spec['id']}: terminal '{el.get('id')}' has float=true - lock terminals strictly at 1.0x scale")
                    clines = el.get("lines") or []
                    for hidx in (el.get("highlight_lines") or []):
                        if isinstance(hidx, int) and 0 <= hidx < len(clines) and str(clines[hidx]).strip().startswith("#"):
                            warnings.append(f"[W-TERM-COMMENT] scene {sc_spec['id']}: terminal '{el.get('id')}' highlights comment line {hidx} - highlight active command only")
                    from .draw_v2 import compute_code_layout
                    sz_c = el.get("size", [5.6, 3.2])
                    _, cfs = compute_code_layout(clines, float(sz_c[0]) * 120.0, float(sz_c[1]) * 120.0, theme.mono, el.get("highlight_lines") or ())
                    if cfs < 16:
                        warnings.append(f"[W-LEGIBILITY] scene {sc_spec['id']}: terminal '{el.get('id')}' font shrinks to {cfs}px - split long lines or widen box")
                if et == "pill" and len(str(el.get("text", lbl))) > 58:
                    warnings.append(f"[W-PILL-LEN] scene {sc_spec['id']}: pill '{el.get('id')}' text is {len(str(el.get('text', lbl)))} chars - keep pills under 55 chars")
                if et in ("box", "card") and len(lbl_words) > 6:
                    warnings.append(f"[W-LABEL-LEN] scene {sc_spec['id']}: {et} '{el.get('id')}' label has {len(lbl_words)} words - keep labels punchy (1-4 words)")
                if et == "card" and not el.get("prop") and not el.get("icon"):
                    warnings.append(f"[W-BARE-CARD] scene {sc_spec['id']}: card '{el.get('id')}' has no 'prop' or 'icon' - attach a visual prop or icon (never a bare text card)")
                if et == "box" or (et == "card" and not el.get("prop")):
                    hit = {w.strip(".,:;()!?").lower() for w in lbl_words} & phys_words
                    if hit:
                        warnings.append(
                            f"[W-PROP-REQ] scene {sc_spec['id']}: {et} '{el.get('id')}' is labeled '{lbl}' without an illustrated object - "
                            f"prefer 'type': 'image' with a Google Flow PNG 'asset' (or attach 'prop' / use 'type': 'prop')"
                        )
            code_ids = {el.get("id") for el in sc_spec.get("elements", []) if el.get("type") == "code"}
            for bi, bt in enumerate(sc_spec.get("beats", [])):
                if "subscribe for more" in str(bt.get("to_sub", "")).lower():
                    warnings.append(f"[W-OUTRO-CTA] scene {sc_spec['id']} beat {bi}: remove 'Subscribe for more' from final technical diagram")
                if code_ids:
                    if bt.get("intent") == "camera":
                        warnings.append(f"[W-TERM-LOCK] scene {sc_spec['id']} beat {bi}: camera zoom is forbidden on terminal scenes - keep terminals locked at 1.0x scale")
                    bt_tgts = bt.get("targets") or ([bt["target"]] if bt.get("target") else [])
                    for tid in bt_tgts:
                        if tid in code_ids and bt.get("intent") in ("pulse", "highlight", "focus"):
                            warnings.append(f"[W-TERM-LOCK] scene {sc_spec['id']} beat {bi}: '{bt.get('intent')}' on terminal '{tid}' is forbidden - lock terminals at 1.0x scale and slide highlight_lines instead")
        # top title/chapter safe-zone & foreground overlap / clipping checks
        if scene_like:
            fg_objs = []
            for o in sc.objs:
                if o.id.startswith("_") or o.screen or o.show == "hidden":
                    continue
                if o.kind in ("group", "orbit", "ring", "connector", "camera", "earth", "body", "callout", "vector", "dot", "pin", "beam"):
                    continue
                bx, by, bw, bh = o.bbox()
                if sc_spec.get("title") and by < 190.0:
                    warnings.append(f"[W-TITLE-BAR] scene {sc_spec['id']}: '{o.id}' overlaps the slide title bar (y<1.6) - move y >= 2.0")
                if not o.data.get("allow_clip") and (bx < 12.0 or by < 12.0 or bx + bw > 1908.0 or by + bh > 1068.0):
                    warnings.append(f"[W-CLIP] scene {sc_spec['id']}: '{o.id}' extends outside safe 16:9 canvas ({bx:.0f},{by:.0f}..{bx+bw:.0f},{by+bh:.0f})")
                # track active window [shown_at, hidden_at] for overlap check
                t_on = 0.0 if o.shown_at is None else o.shown_at
                t_off = dur
                for tw in o.tw:
                    if tw[0] == "opacity" and tw[4] <= 0.01 and tw[1] > t_on:
                        t_off = min(t_off, tw[1])
                fg_objs.append((o, (bx, by, bw, bh), t_on, t_off))
            for idx_a in range(len(fg_objs)):
                oa, ra, a0, a1 = fg_objs[idx_a]
                for idx_b in range(idx_a + 1, len(fg_objs)):
                    ob, rb, b0, b1 = fg_objs[idx_b]
                    if min(a1, b1) - max(a0, b0) < 0.25:
                        continue  # never visible together
                    pad = 2.0 if ({"image", "pill"} & {oa.kind, ob.kind}) else 8.0
                    ix0 = max(ra[0] + pad, rb[0] + pad)
                    iy0 = max(ra[1] + pad, rb[1] + pad)
                    ix1 = min(ra[0] + ra[2] - pad, rb[0] + rb[2] - pad)
                    iy1 = min(ra[1] + ra[3] - pad, rb[1] + rb[3] - pad)
                    if oa.data.get("allow_overlap") or ob.data.get("allow_overlap"):
                        continue  # explicit intentional overlay allowed
                    if ix1 > ix0 and iy1 > iy0:
                        inter = (ix1 - ix0) * (iy1 - iy0)
                        small = max(1.0, min(ra[2] * ra[3], rb[2] * rb[3]))
                        thresh = 0.04 if ({"image", "pill"} & {oa.kind, ob.kind}) else 0.22
                        if inter / small > thresh:
                            warnings.append(f"[W-OVERLAP] scene {sc_spec['id']}: '{oa.id}' and '{ob.id}' overlap significantly on screen - adjust 'at'/'size', hide one first, or set 'allow_overlap': true if intentional")
            # v7.2: warn when a labeled connector has a tight gap or passes through another element
            from .draw import poly_len, poly_at, fit as _fit, text_width as _tw
            import math as _math
            for o in sc.objs:
                if o.kind != "connector" or not o.data.get("label"):
                    continue
                pts = o.data.get("pts") or []
                if len(pts) < 2:
                    continue
                tot = poly_len(pts)
                mx, my, ang = poly_at(pts, 0.5)
                is_h = abs(_math.cos(ang)) > 0.5
                l1, s1, lh1, _ = _fit(theme.font, o.data["label"], max(110.0, min(360.0, tot * 0.92)) if (is_h and tot > 40.0) else 360.0, 64, 24, 13, True)
                wtxt = max(_tw(theme.font, s1, True, ln) for ln in l1) + 24
                if is_h and tot < wtxt * 0.85:
                    warnings.append(f"[W-CONN-GAP] scene {sc_spec['id']}: connector '{o.id}' label '{o.data['label']}' is tight for its {tot:.0f}px gap - widen spacing or shorten label")
                off_y = -(len(l1) * lh1 + 12) / 2.0 - 16.0 if is_h else 0.0
                off_x = 0.0 if is_h else (wtxt / 2.0 + 14.0)
                lx, ly = mx + off_x, my + off_y
                ends = {o.data.get("from"), o.data.get("to")}
                for ob, rb, _, _ in fg_objs:
                    if ob.id in ends:
                        continue
                    if rb[0] <= lx <= rb[0] + rb[2] and rb[1] <= ly <= rb[1] + rb[3]:
                        warnings.append(f"[W-CONN-OVERLAP] scene {sc_spec['id']}: connector '{o.id}' label '{o.data['label']}' overlaps element '{ob.id}' - reroute or shorten label")
                        break
    # Hook Pacing Gate: first 45s must have >= 5 distinct sub-scenes (or 5 distinct visual stage changes)
    total_dur = max([ts["end"] for ts in tl.get("scenes", [])] or [0.0])
    if total_dur >= 45.0:
        spec_by_id = {s["id"]: s for s in spec["scenes"]}
        hook_scenes = [ts for ts in tl["scenes"] if ts["start"] < 45.0]
        n_hook_scenes = len(hook_scenes)
        stage_change_intents = {"swap", "hide", "camera", "move", "reveal", "step", "compare"}
        n_stage_changes = max(0, n_hook_scenes - 1)
        for ts in hook_scenes:
            sc_s = spec_by_id.get(ts["id"], {})
            for bt in timed_beats(sc_s, ts):
                abs_t = ts["start"] + bt["anchor"]
                if abs_t < 45.0 and bt.get("intent") in stage_change_intents:
                    n_stage_changes += 1
        if n_hook_scenes < 5 and n_stage_changes < 5:
            warnings.append(
                f"[W-HOOK-PACING] Hook Pacing Gate: first 45s has only {n_hook_scenes} sub-scene(s) and {n_stage_changes} visual stage change(s) "
                f"- split Scene 1-2 into 5-6 short 6-8s sub-scenes (s01a..s01e)"
            )
        elif n_hook_scenes > 5:
            warnings.append(
                f"[W-HOOK-CUTS] Hook has {n_hook_scenes} scene cuts in the first 45s (>5) - prefer 3-4 sub-scenes with intra-scene beats"
            )
    # Layout Diversity check for multi-scene explainers (>= 6 scenes)
    if len(spec["scenes"]) >= 6 and not meta.get("allow_monotony"):
        lay_dur = {}
        tot_lay_dur = 0.0
        for sc_s, ts in zip(spec["scenes"], tl["scenes"]):
            if sc_s.get("template") == "title":
                continue
            d_s = max(0.1, ts["end"] - ts["start"])
            ln = infer_scene_layout(sc_s)
            lay_dur[ln] = lay_dur.get(ln, 0.0) + d_s
            tot_lay_dur += d_s
        if tot_lay_dur > 0 and lay_dur:
            top_lay, top_sec = max(lay_dur.items(), key=lambda kv: kv[1])
            share = top_sec / tot_lay_dur
            if share > 0.45:
                warnings.append(
                    f"[W-LAYOUT-MONOTONY] layout '{top_lay}' occupies {share*100:.0f}% of non-title runtime "
                    f"(use 5+ varied layouts from templates.py so no single layout exceeds 30-45%)"
                )
    for aid, chaps, sids in check_asset_reuse(spec):
        warnings.append(f"[W-ASSET-REUSE] asset '{aid}' reused across {len(chaps)} chapters ({', '.join(sids)}) - keep 1 unique asset per concept")
    # Object-Image-First advisory check: flag heavy generic card usage when few object images are present
    if len(spec["scenes"]) >= 4:
        n_imgs = sum(
            1 for sc_s in spec["scenes"]
            for el in (sc_s.get("elements") or [])
            if el.get("type") == "image"
        )
        n_plain_cards = sum(
            1 for sc_s in spec["scenes"]
            for el in (sc_s.get("elements") or [])
            if el.get("type") == "card" and not el.get("prop")
        ) + sum(
            len(sc_s.get("stages") or sc_s.get("cards") or sc_s.get("nodes") or [])
            for sc_s in spec["scenes"]
            if sc_s.get("template") in ("pipeline", "flow_ltr", "recap_grid", "full_diagram")
        )
        if n_plain_cards >= 8 and n_plain_cards > n_imgs * 2:
            warnings.append(
                f"[W-CARD-OVERUSE] project uses {n_plain_cards} icon cards/stage boxes vs only {n_imgs} object image(s) - "
                f"generate Google Flow PNGs for physical objects/components and use 'type': 'image' instead of icon cards"
            )
    t_range = meta.get("target_minutes")
    if isinstance(t_range, (list, tuple)) and len(t_range) == 2 and total_dur > 0:
        mins = total_dur / 60.0
        if mins < float(t_range[0]) or mins > float(t_range[1]):
            warnings.append(f"[W-LENGTH-TARGET] runtime is {mins:.1f} min (outside target {t_range[0]}-{t_range[1]} min)")
    errors = list(dict.fromkeys(errors))
    warnings = list(dict.fromkeys(warnings))
    return errors, warnings, tl
