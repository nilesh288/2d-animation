"""Automated Google Flow Asset Manifest Generator, Resolver & Checker (`slidevid assets`).

Scans a project's script.txt or scenes.json, identifies every physical object, cutaway,
analogy prop, and scene backdrop, writes `projects/<name>/assets_manifest.json` with
deterministic target `.png` filenames and style-locked Google Flow prompts, and resolves
`"asset": "<id>"` references directly from the manifest so filenames always match 100%.
"""
import json
import os
import re
from pathlib import Path

STYLE_PREFIX = (
    "Clean 2D flat technical editorial vector illustration, crisp uniform dark-slate (#1E293B) "
    "ink outlines, subtle clean cel-shading, cohesive studio engineering palette "
    "(cobalt blue, teal, warm amber, slate grey, crisp white)"
)
OBJECT_SUFFIX = (
    "isolated centered on a pure solid flat #FFFFFF white background with generous white margin "
    "around all edges, zero text, zero labels, zero numbers, zero letters, zero arrows, "
    "zero watermark, no drop shadow, no floor shadow, no background scenery."
)
BACKDROP_SUFFIX = (
    "edge-to-edge 16:9 framing with clean open breathing room for foreground vector overlays, "
    "zero text, zero labels, zero numbers, zero letters, zero arrows, zero watermark."
)

# Curated high-detail subject catalog (keyword -> (id, aspect_ratio, kind, detailed_subject_desc))
SUBJECT_CATALOG = {
    "turbofan": ("jet_engine_cutaway", "16:9", "object", "side-view cutaway of a modern commercial jet turbofan engine showing front intake fan blades, compressor stages, warm amber combustion chamber, and exhaust nozzle"),
    "jet engine": ("jet_engine_cutaway", "16:9", "object", "side-view cutaway of a modern commercial jet turbofan engine showing front intake fan blades, compressor stages, warm amber combustion chamber, and exhaust nozzle"),
    "airplane": ("airliner_side", "16:9", "object", "side profile of a sleek modern commercial passenger airliner facing right with cobalt blue tail fin, underwing turbofan engine, and cockpit windows"),
    "aircraft": ("airliner_side", "16:9", "object", "side profile of a sleek modern commercial passenger airliner facing right with cobalt blue tail fin, underwing turbofan engine, and cockpit windows"),
    "airliner": ("airliner_side", "16:9", "object", "side profile of a sleek modern commercial passenger airliner facing right with cobalt blue tail fin, underwing turbofan engine, and cockpit windows"),
    "cockpit": ("cockpit_panel", "16:9", "backdrop", "front view inside a modern commercial airliner cockpit instrument panel with dual flight displays, throttle quadrant, and central terrain display frame"),
    "cargo ship": ("cargo_ship", "16:9", "object", "side profile of a large modern container cargo ship with bridge superstructure, navigation radar mast, and stacked colorful shipping containers"),
    "ship": ("cargo_ship", "16:9", "object", "side profile of a large modern container cargo ship with bridge superstructure, navigation radar mast, and stacked colorful shipping containers"),
    "satellite": ("gps_satellite", "1:1", "object", "3/4 view of a GPS navigation satellite in space with cobalt blue solar wing panels, gold thermal bus body, and directional antenna dish"),
    "truck": ("delivery_truck", "16:9", "object", "side profile of a clean modern box delivery truck facing right with cobalt blue cargo box, warm amber cab, and crisp wheels"),
    "car": ("modern_car", "16:9", "object", "side profile of a sleek modern sedan car facing right with cobalt blue body, glass windows, dashboard silhouette, and crisp alloy wheels"),
    "smartphone": ("smartphone_front", "1:1", "object", "front view of a sleek modern bezel-less smartphone with dark slate frame and subtle clean blank blue screen"),
    "phone": ("smartphone_front", "1:1", "object", "front view of a sleek modern bezel-less smartphone with dark slate frame and subtle clean blank blue screen"),
    "microphone": ("studio_microphone", "1:1", "object", "close-up of a professional broadcast condenser studio microphone on a desk boom arm with metallic mesh grille and shock mount"),
    "studio": ("broadcast_studio", "16:9", "object", "clean 2D side cutaway of a radio broadcasting studio desk with mixing console, presenter headphones, and boom microphone"),
    "tower": ("radio_tower", "1:1", "object", "tall steel lattice radio transmission tower with dish relays and red aviation beacon at the apex"),
    "antenna": ("radio_tower", "1:1", "object", "tall steel lattice radio transmission tower with dish relays and red aviation beacon at the apex"),
    "receiving antenna": ("receiving_antenna", "1:1", "object", "sleek metallic dipole receiving antenna mast with cobalt-blue feed insulator block, telescopic V-elements, and coaxial cable plug"),
    "yagi": ("yagi_directional_antenna", "16:9", "object", "angled side view of a high-gain directional Yagi-Uda aluminum antenna showing mounting boom, reflector rod, folded dipole, and director elements"),
    "radio": ("radio_receiver", "16:9", "object", "classic modern tabletop radio receiver with telescoping metallic antenna, analog frequency dial window, speaker grille, and tuning knobs"),
    "pocket radio": ("portable_pocket_radio", "1:1", "object", "compact modern battery-powered handheld pocket transistor radio with teal casing, warm-amber dial strip, speaker grille, and whip antenna"),
    "transmitter": ("rf_transmitter_unit", "16:9", "object", "clean 2D front-isometric cutaway of a rack-mounted RF radio broadcast transmitter chassis showing teal oscillator PCB, copper modulator coil, heatsink fins, and power amplifier module"),
    "oscillator": ("crystal_oscillator", "1:1", "object", "close-up cutaway of an electronic quartz crystal oscillator module on a teal PCB showing silver crystal resonator housing, amber quartz wafer, clock IC, and gold pins"),
    "mixer": ("rf_mixer_module", "1:1", "object", "top-angled illustration of an RF frequency mixer circuit module on a teal PCB featuring two miniature toroidal copper transformers, ring diodes, and coaxial connectors"),
    "filter": ("bandpass_filter_can", "1:1", "object", "close-up cutaway of shielded metallic intermediate-frequency bandpass filter cans and warm-amber ceramic resonators mounted on a radio circuit board"),
    "amplifier": ("amplifier_ic_stage", "1:1", "object", "angled illustration of an electronic RF and audio amplifier PCB module with dark-slate power transistor bolted to ribbed aluminum heatsink fins and coupling capacitors"),
    "diode": ("diode_component", "1:1", "object", "close-up horizontal illustration of a glass axial signal diode component with transparent amber glass body, internal silicon junction, cobalt-blue cathode stripe, and silver leads"),
    "capacitor": ("capacitor_component", "1:1", "object", "close-up upright illustration of a cobalt-blue cylindrical electrolytic capacitor component with metallic scored top dome, teal negative stripe, and silver wire leads"),
    "variable capacitor": ("variable_capacitor", "1:1", "object", "angled technical view of a classic rotary air-variable tuning capacitor showing semicircular interleaved aluminum rotor and stator plates and brass tuning shaft"),
    "resistor": ("resistor_component", "1:1", "object", "close-up horizontal illustration of a classic axial electronic resistor with warm-beige ceramic body, cobalt, amber, and teal color bands, and silver wire leads"),
    "inductor": ("inductor_coil", "1:1", "object", "close-up technical illustration of an RF inductor coil showing neat helical warm-amber copper wire windings wrapped around a dark-slate cylindrical ferrite rod core"),
    "lightning": ("lightning_storm", "1:1", "object", "compact stylized slate-blue thundercloud emitting a sharp bright warm-amber jagged lightning bolt downward"),
    "electric motor": ("electric_motor_spark", "1:1", "object", "side-view cutaway of an industrial cobalt-blue electric motor showing cooling fins, copper stator windings, rotor shaft, and small warm-amber commutator sparks"),
    "speaker": ("loudspeaker_cutaway", "1:1", "object", "side-view cutaway of a dynamic loudspeaker showing magnet assembly, copper voice coil, and conical diaphragm"),
    "motherboard": ("motherboard_top", "1:1", "object", "top-down technical illustration of a modern PC motherboard with CPU socket, RAM slots, M.2 NVMe slot, PCIe lanes, and SPI firmware chip"),
    "cpu": ("cpu_processor", "1:1", "object", "3/4 isometric illustration of a modern silicon CPU processor package with metallic heat spreader and gold contact pads"),
    "processor": ("cpu_processor", "1:1", "object", "3/4 isometric illustration of a modern silicon CPU processor package with metallic heat spreader and gold contact pads"),
    "ram": ("ram_module", "16:9", "object", "clean angled illustration of a DDR5 RAM memory stick with dark slate PCB, black DRAM chips, and gold edge connector pins"),
    "ssd": ("nvme_ssd", "16:9", "object", "clean angled illustration of an M.2 NVMe solid-state drive showing controller chip, NAND flash packages, and gold M-key connector"),
    "battery": ("ev_battery_cutaway", "16:9", "object", "side cutaway of a lithium-ion EV battery cell showing copper anode, porous separator membrane, aluminum cathode, and positive/negative terminals"),
    "bank": ("bank_building", "1:1", "object", "clean front elevation of a modern classical bank building with stone columns, pediment roof, and vault emblem"),
    "qr code": ("upi_qr_standee", "1:1", "object", "upright countertop acrylic payment QR code standee with cobalt blue header and crisp dark-slate modular pattern"),
    "server": ("data_center_rack", "1:1", "object", "front 3/4 view of a modern network server rack cabinet with stacked blade servers, status LEDs, and patch bays"),
    "switch": ("payment_switch_rack", "1:1", "object", "high-availability core routing switch rack with fiber ports and glowing teal and amber status indicators"),
    "shield": ("security_shield", "1:1", "object", "clean geometric metallic security shield emblem with integrated padlock silhouette in emerald and slate"),
    "atomic clock": ("atomic_clock_unit", "1:1", "object", "precision cesium atomic clock scientific instrument housing with glowing cyan atom ring chamber and analog precision dial"),
    "ionosphere": ("earth_ionosphere_arc", "16:9", "backdrop", "wide view of curved Earth horizon from upper atmosphere showing deep slate space above and a translucent glowing amber-teal ionosphere band curving over the globe"),
    "rocket": ("orbital_rocket", "1:1", "object", "side profile of a sleek modern two-stage orbital launch rocket with aerodynamic fairing, grid fins, and bell nozzles"),
    "database": ("database_cluster", "1:1", "object", "clean 2D isometric cluster of three stacked database storage discs in cobalt blue and slate"),
    "router": ("network_router", "1:1", "object", "sleek enterprise fiber network router chassis with dual antennas and cobalt status LEDs"),
    "cloud": ("cloud_datacenter", "16:9", "object", "clean modular cloud infrastructure node connecting edge racks and object storage"),
}


def check_asset_reuse(spec):
    """Report external image/asset IDs reused across multiple unrelated chapters (Task 11)."""
    usage = {}
    for sc in spec.get("scenes", []):
        chap = sc.get("chapter_num") or sc.get("chapter") or sc.get("id")
        sid = sc.get("id", "?")
        for el in sc.get("elements", []):
            if el.get("type") == "image":
                key = el.get("asset") or os.path.basename(el.get("src", ""))
                if key:
                    usage.setdefault(key, []).append((sid, chap))
    reused = []
    for key, hits in usage.items():
        chaps = {c for _, c in hits}
        if len(chaps) >= 3:
            reused.append((key, sorted(chaps), [s for s, _ in hits]))
    return reused

_ACTIVE_PROJECT_DIR = None


def set_assets_project_dir(project_dir):
    global _ACTIVE_PROJECT_DIR
    _ACTIVE_PROJECT_DIR = str(project_dir) if project_dir else None


def load_assets_manifest(project_dir=None):
    pdir = Path(project_dir or _ACTIVE_PROJECT_DIR or ".")
    mp = pdir / "assets_manifest.json"
    if not mp.is_file():
        return {}
    try:
        data = json.loads(mp.read_text(encoding="utf-8"))
        return {a["id"]: a for a in data.get("assets", []) if isinstance(a, dict) and a.get("id")}
    except Exception:
        return {}


def resolve_manifest_asset(asset_id, project_dir=None):
    """Look up an asset by ID in assets_manifest.json -> returns (resolved_path, remove_bg, entry) or (None, False, None)."""
    pdir = Path(project_dir or _ACTIVE_PROJECT_DIR or ".")
    idx = load_assets_manifest(pdir)
    entry = idx.get(asset_id)
    if entry is None:
        # Fallback: check projects/<name>/assets/<asset_id>.png directly
        cand = resolve_asset_path(str(pdir / "assets" / f"{asset_id}.png"))
        return cand, True, None
    fn = entry.get("filename", "")
    resolved = (
        resolve_asset_path(fn)
        or resolve_asset_path(str(pdir / "assets" / os.path.basename(fn)))
        or fn
    )
    return resolved, bool(entry.get("remove_bg", entry.get("kind") == "object")), entry


def make_flow_prompt(subject_desc, kind="object"):
    suffix = OBJECT_SUFFIX if kind == "object" else BACKDROP_SUFFIX
    return f"{STYLE_PREFIX}, {subject_desc}, {suffix}"


def resolve_asset_path(path):
    """Resolves an asset path even if saved as .png/.jpg/.jpeg/.webp or relative to active project."""
    if not path:
        return None
    cands = [path]
    if _ACTIVE_PROJECT_DIR and not os.path.isabs(path):
        cands.append(os.path.join(_ACTIVE_PROJECT_DIR, path))
        cands.append(os.path.join(_ACTIVE_PROJECT_DIR, "assets", os.path.basename(path)))
    for p in cands:
        if os.path.isfile(p):
            return p
        base, _ = os.path.splitext(p)
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            cand = base + ext
            if os.path.isfile(cand):
                return cand
    return None


def build_assets_manifest(project_dir, script_path=None):
    pdir = Path(project_dir)
    pdir.mkdir(parents=True, exist_ok=True)
    (pdir / "assets").mkdir(parents=True, exist_ok=True)
    proj_name = pdir.resolve().name

    scene_texts = []
    scenes_json = pdir / "scenes.json"
    if scenes_json.is_file():
        spec = json.loads(scenes_json.read_text(encoding="utf-8"))
        for sc in spec.get("scenes", []):
            txt = " ".join(
                [sc.get("title", ""), sc.get("subtitle", "")]
                + [b.get("text", "") for b in sc.get("beats", [])]
            )
            scene_texts.append((sc.get("id", "s01"), txt))
    elif script_path and os.path.isfile(script_path):
        raw = open(script_path, encoding="utf-8").read()
        paras = [p.strip() for p in re.split(r"\n\s*\n", raw) if p.strip()]
        for i, pr in enumerate(paras, 1):
            scene_texts.append((f"s{i:02d}", pr))
    else:
        raise FileNotFoundError(f"Provide --script or create {scenes_json} first")

    found = {}
    for sid, txt in scene_texts:
        low = txt.lower()
        for kw, (aid, ar, kind, desc) in SUBJECT_CATALOG.items():
            if re.search(rf"\b{re.escape(kw)}s?\b", low):
                if aid not in found:
                    found[aid] = {
                        "id": aid,
                        "filename": f"projects/{proj_name}/assets/{aid}.png",
                        "kind": kind,
                        "remove_bg": kind == "object",
                        "aspect_ratio": ar,
                        "model": "🍌 Nano Banana 2.1",
                        "used_in_scenes": [],
                        "flow_prompt": make_flow_prompt(desc, kind),
                    }
                if sid not in found[aid]["used_in_scenes"]:
                    found[aid]["used_in_scenes"].append(sid)

    # Preserve hand-authored prompts and manual assets across regeneration instead of overwriting.
    previous = {}
    previous_path = pdir / "assets_manifest.json"
    if previous_path.is_file():
        try:
            previous = json.loads(previous_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous = {}
    if not isinstance(previous, dict):
        previous = {}
    old_asset_list = previous.get("assets", [])
    if not isinstance(old_asset_list, list):
        old_asset_list = []
    previous_assets = {
        item.get("id"): item
        for item in old_asset_list
        if isinstance(item, dict) and item.get("id")
    }
    merged_assets = []
    for aid, generated in found.items():
        prior = previous_assets.pop(aid, {})
        merged = dict(generated)
        merged.update(prior)  # explicit user-authored values always win
        prior_scenes = prior.get("used_in_scenes", [])
        if not isinstance(prior_scenes, list):
            prior_scenes = []
        merged["used_in_scenes"] = list(dict.fromkeys(
            prior_scenes + list(generated.get("used_in_scenes", []))
        ))
        merged_assets.append(merged)
    # Keep manually added assets even when the keyword scanner cannot discover them.
    merged_assets.extend(previous_assets.values())

    manifest = dict(previous)
    manifest.update({
        "project": proj_name,
        "style_profile": previous.get("style_profile", "studio_editorial_2d"),
        "bridge_url": previous.get("bridge_url", "http://127.0.0.1:8792"),
        "assets_dir": previous.get("assets_dir", f"projects/{proj_name}/assets"),
        "assets": merged_assets,
    })
    out_path = pdir / "assets_manifest.json"
    out_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return out_path, manifest


def check_assets_manifest(project_dir):
    pdir = Path(project_dir)
    mp = pdir / "assets_manifest.json"
    if not mp.is_file():
        return False, [], [f"assets_manifest.json not found in {project_dir}"]
    m = json.loads(mp.read_text(encoding="utf-8"))
    present, missing = [], []
    for a in m.get("assets", []):
        fn = a.get("filename", "")
        resolved = resolve_asset_path(fn) or resolve_asset_path(str(pdir / "assets" / os.path.basename(fn)))
        if resolved:
            present.append((a["id"], resolved))
        else:
            missing.append((a["id"], fn))
    return len(missing) == 0, present, missing
