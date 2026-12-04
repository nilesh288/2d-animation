"""Flash-friendly project scaffolder: turns a raw TTS script into a pre-timed scenes.json skeleton
and lists every physical noun that needs a built-in or custom JSON prop.

Groups short paragraphs into cohesive chapters (~6-9 sentences per scene) and stamps
meta._scaffold_unedited = true so Antigravity cannot accidentally render an unedited skeleton.
"""
import json
import os
import re
from .props import PROP_NAMES
from .prop_engine import list_json_props

# Common physical nouns -> built-in prop or custom prop hint
BUILTIN_ALIASES = {
    "computer": "computer", "pc": "computer", "laptop": "computer", "desktop": "computer", "monitor": "computer",
    "cpu": "cpu", "processor": "cpu", "chip": "cpu", "microchip": "cpu",
    "ram": "ram_stick", "memory": "ram_stick",
    "ssd": "ssd", "drive": "ssd", "storage": "ssd", "disk": "ssd",
    "motherboard": "motherboard", "board": "motherboard", "pcb": "motherboard",
    "studio": "broadcast_studio", "broadcaster": "broadcast_studio", "host": "broadcast_studio",
    "tower": "radio_tower", "transmitter": "radio_tower", "mast": "radio_tower",
    "radio": "radio_set", "receiver": "radio_set", "tuner": "radio_set",
    "car": "car", "vehicle": "car", "automobile": "car",
    "phone": "smartphone_map", "smartphone": "smartphone_map", "mobile": "smartphone_map", "gps": "smartphone_map",
    "speaker": "speaker", "loudspeaker": "speaker",
    "dish": "satellite_dish", "radar": "satellite_dish",
    "person": "person_talking", "presenter": "person_talking", "human": "person_talking",
    "listener": "person_listening", "ear": "person_listening", "headphones": "person_listening",
}

CUSTOM_NOUNS = {
    "truck", "lorry", "delivery", "van", "train", "airplane", "plane", "aircraft", "wing", "jet",
    "rocket", "satellite", "earth", "globe", "ionosphere", "atmosphere", "cloud",
    "microphone", "mic", "diaphragm", "antenna", "oscillator", "capacitor", "inductor",
    "battery", "cell", "motor", "engine", "gear", "turbine", "rotor", "valve", "piston",
    "server", "router", "switch", "cable", "fiber", "camera", "sensor", "drone", "ship",
}


def _split_sentences(text):
    text = re.sub(r"\s+", " ", text.strip())
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+", text)
    out = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        # Split overly long sentences (>28 words) at commas/semicolons so beats stay 4-6s
        words = p.split()
        if len(words) > 28 and ("," in p or ";" in p):
            sub = re.split(r"(?<=[,;])\s+", p)
            buf = ""
            for s in sub:
                if len((buf + " " + s).split()) > 24 and buf:
                    out.append(buf.strip())
                    buf = s
                else:
                    buf = (buf + " " + s).strip()
            if buf:
                out.append(buf.strip())
        else:
            out.append(p)
    return out


def _detect_nouns(text):
    words = set(re.findall(r"[a-z]+", text.lower()))
    builtins = sorted({BUILTIN_ALIASES[w] for w in words if w in BUILTIN_ALIASES})
    customs = sorted({w for w in words if w in CUSTOM_NOUNS and w not in BUILTIN_ALIASES})
    return builtins, customs


def _group_chapters(paras, target_sents=7, max_sents=9):
    """Merge short 1-3 sentence paragraphs into cohesive chapters (~6-9 beats each)
    so long scripts become ~10-14 rich chapters instead of 38 thin 2-sentence slides."""
    groups = []
    cur = []
    for para in paras:
        sents = _split_sentences(para)
        if not sents:
            continue
        # If adding this paragraph stays within max_sents, merge into current chapter
        if cur and len(cur) + len(sents) <= max_sents:
            cur.extend(sents)
        elif cur and len(cur) < 4 and len(sents) <= max_sents:
            # Avoid leaving a tiny orphan chapter; spill excess into next
            combined = cur + sents
            groups.append(combined[:target_sents])
            cur = combined[target_sents:]
        else:
            if cur:
                groups.append(cur)
            # Split very long single paragraphs into target_sents chunks
            while len(sents) > max_sents:
                groups.append(sents[:target_sents])
                sents = sents[target_sents:]
            cur = sents
    if cur:
        if groups and len(cur) <= 2 and len(groups[-1]) + len(cur) <= max_sents + 1:
            groups[-1].extend(cur)
        else:
            groups.append(cur)
    return groups


def _split_subscenes(chunk, target_sub=5, min_sub=4, max_sub=6):
    """Split a ~30-45s chapter chunk into 5-6 short 6-8s sub-scene beat lists (1-2 sentences each)."""
    if len(chunk) <= 2:
        return [chunk]
    # Aim for 5-6 sub-scenes on multi-sentence chapters (1-2 beats of ~6-8s each)
    sub_lists = []
    # First split long beats further at natural pauses if needed so we have enough beats for 5-6 sub-scenes
    flat = []
    for s in chunk:
        ws = s.split()
        if len(chunk) < target_sub and len(ws) >= 14 and ("," in s or ";" in s or "—" in s):
            parts = re.split(r"(?<=[,;—])\s+", s)
            buf = ""
            for pt in parts:
                if buf and len((buf + " " + pt).split()) >= 8:
                    flat.append(buf.strip())
                    buf = pt
                else:
                    buf = (buf + " " + pt).strip()
            if buf:
                flat.append(buf.strip())
        else:
            flat.append(s)

    n = len(flat)
    k = min(max_sub, max(min_sub if n >= 4 else 2, (n + 1) // 2))
    # Distribute n beats evenly across k sub-scenes
    base, rem = divmod(n, k)
    idx = 0
    for i in range(k):
        sz = base + (1 if i < rem else 0)
        if sz > 0:
            sub_lists.append(flat[idx:idx + sz])
            idx += sz
    return sub_lists or [chunk]


def scaffold_project(project_dir, script_path, title=None):
    os.makedirs(project_dir, exist_ok=True)
    os.makedirs(os.path.join(project_dir, "props"), exist_ok=True)
    os.makedirs(os.path.join(project_dir, "assets"), exist_ok=True)
    raw = open(script_path, encoding="utf-8").read().strip()
    paras = [p.strip() for p in re.split(r"\n\s*\n", raw) if p.strip()]
    if len(paras) == 1:
        sents = _split_sentences(paras[0])
        chapters = [sents[i:i + 7] for i in range(0, len(sents), 7)]
    else:
        chapters = _group_chapters(paras)

    scenes = []
    all_builtins, all_customs = set(), set()
    for chap_idx, chunk in enumerate(chapters, 1):
        if not chunk:
            continue
        # Split 35-45s chapters (especially Hook Chapters 1-2) into 5-6 short 6-8s sub-scenes sharing chapter title
        subchunks = _split_subscenes(chunk)
        b_props, c_props = _detect_nouns(" ".join(chunk))
        all_builtins.update(b_props)
        all_customs.update(c_props)
        chosen = (b_props + c_props)[:2] or ["computer"]

        for sub_idx, sub in enumerate(subchunks):
            sid = f"s{chap_idx:02d}{chr(97 + sub_idx)}" if len(subchunks) > 1 else f"s{chap_idx:02d}"
            ch_num = f"{chap_idx:02d}"
            elements = []
            connectors = []
            beats = []
            # Dual-View starter placeholder: Left real-world anchor + Right technical diagram placeholder
            elements.append({
                "id": "obj_1",
                "type": "prop",
                "prop": chosen[0],
                "at": [3.5, 4.8],
                "size": 2.8,
                "label": chosen[0].replace("_", " ").title(),
                "show": "start",
            })
            right_name = chosen[1] if len(chosen) > 1 else "cpu"
            elements.append({
                "id": "obj_2",
                "type": "card",
                "prop": right_name,
                "at": [11.5, 4.8],
                "size": [3.6, 2.4],
                "label": right_name.replace("_", " ").title(),
                "sub": "replace with flow/stack",
                "show": "beat",
            })
            connectors.append({
                "id": "c_flow",
                "from": "obj_1",
                "to": "obj_2",
                "label": "Flow",
                "route": "straight",
                "style": "accent",
                "show": "beat",
            })
            for bi, sent in enumerate(sub):
                if bi == 0:
                    beats.append({"text": sent, "intent": "reveal", "targets": ["obj_2"], "stagger": 0.3, "style": "slide_left"})
                elif bi == 1:
                    beats.append({"text": sent, "intent": "connect", "target": "c_flow"})
                else:
                    beats.append({"text": sent, "intent": "highlight", "target": "obj_2"})
            scenes.append({
                "id": sid,
                "chapter": f"PART {chap_idx}",
                "chapter_num": ch_num,
                "template": "scene",
                "title": f"Section {chap_idx}",
                "elements": elements,
                "connectors": connectors,
                "beats": beats,
            })

    spec = {
        "meta": {
            "title": title or os.path.basename(os.path.abspath(project_dir)).replace("_", " ").title(),
            "theme": "studio",
            "fps": 30,
            "resolution": [1920, 1080],
            "wpm": 150,
            "captions": False,
            "topic_badge": False,
            "progress_bar": False,
            "sfx": True,
            "_scaffold_unedited": True,
        },
        "scenes": scenes,
    }
    out_json = os.path.join(project_dir, "scenes.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=2)

    existing_custom = set(list_json_props())
    missing_custom = sorted(c for c in all_customs if c not in existing_custom and c not in PROP_NAMES)
    return out_json, len(scenes), sum(len(s["beats"]) for s in scenes), sorted(all_builtins), missing_custom
