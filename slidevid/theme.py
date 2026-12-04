import json, os
HERE = os.path.dirname(os.path.abspath(__file__))

def hexrgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4))

class Theme:
    def __init__(self, d):
        self.raw = d
        self.name = d.get("name", "custom")
        for k in ("bg", "panel", "border", "fg", "muted", "accent", "accent2", "good", "warn"):
            setattr(self, k, hexrgb(d[k]))
        self.font = d.get("font", "Inter")
        self.dots = bool(d.get("dots", True))
        self.look = d.get("look", "flat")           # "flat" (clean cards) or "hud" (glow lines, clipped panels, brackets)
        self.dim = float(d.get("dim", 0.62))        # how strongly non-focused objects dim during highlight/focus
        self.mono = d.get("mono", "DejaVu Sans Mono")

def load_theme(name_or_path="studio"):
    p = name_or_path
    if not os.path.isfile(p):
        p = os.path.join(HERE, "themes", f"{name_or_path}.json")
    if not os.path.isfile(p):
        raise FileNotFoundError(f"theme '{name_or_path}' not found (try dark, light, blueprint or a .json path)")
    with open(p) as f:
        return Theme(json.load(f))
