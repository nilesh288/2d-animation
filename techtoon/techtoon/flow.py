"""Art-directed prompts, and image generation in Google Flow through the local DeepX bridge."""
import hashlib
import json
import os
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image
import base64
import numpy as np

from . import images

ALPHA_48_PATH = Path(__file__).resolve().parent / "alpha_48.b64"
_ALPHA_CACHE = None


def _load_alpha_48() -> np.ndarray:
    global _ALPHA_CACHE
    if _ALPHA_CACHE is None:
        raw = base64.b64decode(ALPHA_48_PATH.read_text(encoding="ascii").strip())
        _ALPHA_CACHE = np.frombuffer(raw, dtype=np.float32).reshape(48, 48)
    return _ALPHA_CACHE


def clean_gemini_watermark(image_path: Path) -> bool:
    """Remove bottom-right 48x48 Gemini sparkle watermark in-place (0% crop)."""
    if not ALPHA_48_PATH.is_file():
        return False
    alpha = _load_alpha_48()
    with Image.open(image_path) as im:
        orig_mode = im.mode
        rgb = np.array(im.convert("RGB"), dtype=np.float32)
        has_a = "A" in im.getbands()
        a_band = im.getchannel("A") if has_a else None
    h, w, _ = rgb.shape
    if w < 120 or h < 120:
        return False
    m = 32 if (w <= 1024 and h <= 1024) else 64
    sz = 48 if (w <= 1024 and h <= 1024) else 96
    if sz == 96:
        a_img = Image.fromarray(np.clip(alpha * 255.0, 0, 255).astype(np.uint8), mode="L").resize(
            (96, 96), Image.Resampling.BICUBIC
        )
        alpha_use = np.asarray(a_img, dtype=np.float32) / 255.0
    else:
        alpha_use = alpha
    x0, y0 = w - m - sz, h - m - sz
    if x0 < 0 or y0 < 0:
        return False
    roi = rgb[y0:y0 + sz, x0:x0 + sz]
    mask = alpha_use >= 0.03
    if not np.any(mask):
        return False
    a_clip = np.clip(alpha_use, 0.0, 0.88)[..., None]
    restored = np.clip((roi - a_clip * 255.0) / np.maximum(1.0 - a_clip, 0.12), 0.0, 255.0)
    rgb[y0:y0 + sz, x0:x0 + sz] = np.where(mask[..., None], restored, roi)
    out = Image.fromarray(rgb.astype(np.uint8), mode="RGB")
    if a_band is not None:
        rgba = out.convert("RGBA")
        rgba.putalpha(a_band)
        out = rgba
    elif orig_mode != "RGB":
        out = out.convert(orig_mode)
    out.save(image_path)
    return True

API = os.environ.get("DEEPX_API_URL", "http://127.0.0.1:8792")
MODEL = "🍌 Nano Banana 2.1"

STYLES = {
    "iso3d": "premium isometric 3D render, true isometric camera at 30 degrees, smooth matte and glass "
             "materials, soft studio key light from the upper left, subtle cyan rim light, "
             "palette of indigo, cobalt, cyan and warm amber, crisp edges, high detail",
    "clay": "premium soft clay 3D render, rounded forms, three-quarter view, gentle studio lighting from "
            "the upper left, refined pastel palette, high detail",
    "glass": "premium frosted glass and brushed metal 3D render, three-quarter view, studio lighting from "
             "the upper left, indigo and cyan inner glow, high detail",
    "flat": "premium flat vector illustration, precise geometry, subtle gradients, three-quarter view, "
            "limited palette of indigo, cobalt, cyan and amber",
}
NEGATIVE = "no people, no characters, no faces, no hands, no text, no letters, no numbers, no logos, no watermark"


def jobs(story):
    meta = story.get("meta", {})
    style = STYLES.get(meta.get("style", "iso3d"), meta.get("style"))
    for aid, a in story.get("assets", {}).items():
        # Native 2D is the default. Google Flow is opt-in for exceptional artwork.
        if a.get("source", "native") != "flow":
            continue
        if a["kind"] == "plate":
            prompt = (f"{a['prompt']}, {style}, wide cinematic 16:9 environment, deep perspective, dark and "
                      f"low-contrast with a calm uncluttered centre for foreground elements, {NEGATIVE}")
            yield {"id": aid, "kind": "plate", "file": f"{aid}.png", "aspect": "16:9", "prompt": prompt}
        else:
            key = a.get("key", "green")
            name = {"green": "pure chroma green #00FF00", "magenta": "pure magenta #FF00FF",
                    "white": "pure white #FFFFFF"}[key]
            prompt = (f"{a['prompt']}, {style}, one single object, entirely visible and centred with a wide "
                      f"margin, on a perfectly flat uniform {name} backdrop, no floor, no cast shadow, "
                      f"no reflection, no {key} colour on the object itself, {NEGATIVE}")
            yield {"id": aid, "kind": "object", "file": f"{aid}.png", "aspect": a.get("aspect", "1:1"),
                   "prompt": prompt}


def export_prompts(project, story):
    out = Path(project) / "prompts.md"
    parts = [f"Save each image into {Path(project) / 'assets'} with exactly this file name.\n"]
    parts += [f"## {j['file']}  ({j['aspect']})\n{j['prompt']}\n" for j in jobs(story)]
    out.write_text("\n".join(parts), encoding="utf-8")
    return out


def _get(url, data=None, timeout=10):
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"DeepX bridge returned HTTP {e.code}: {e.read().decode(errors='replace')[:300]}")
    except (urllib.error.URLError, TimeoutError) as e:
        raise SystemExit(f"Cannot reach the DeepX bridge at {url}: {e}\n"
                         "Open Chrome on Google Flow with the DeepX extension running, then retry.")


def _command(api, command, payload, timeout):
    body = json.dumps({"command": command, "payload": payload, "timeout": timeout * 1000}).encode()
    res = _get(f"{api}/api/command", body, timeout + 10)
    if not res.get("success"):
        raise SystemExit(f"DeepX '{command}' failed: {res.get('error', 'unknown error')}")
    return res.get("result", {})


def _generate(api, model, job, dl_dir, folder, tag):
    res = _command(api, "generate_image",
                   {"prompt": job["prompt"], "aspectRatio": job["aspect"], "model": model,
                    "count": 1, "wait_for_render": True}, 150)
    url = res.get("imageUrl") or (res.get("images") or [{}])[0].get("url")
    if not url:
        raise SystemExit(f"No image URL returned for {job['file']}")
    name = f"{time.time_ns()}_{tag}.png"          # unique, so a stale download is never reused
    dl = _command(api, "download_media", {"url": url, "filename": name, "folder": folder}, 30)
    reported = Path(dl.get("filename") or dl_dir / name)
    for _ in range(60):
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            for base in (reported, dl_dir / name):
                cand = base.with_suffix(ext)
                if cand.is_file() and cand.stat().st_size > 1000:
                    time.sleep(0.5)
                    return cand
        time.sleep(0.5)
    raise SystemExit(f"Download did not appear in {dl_dir}")


def fetch(project, story, api=API, model=MODEL, force=False, delay=5.0, downloads=None, takes=2, only=None):
    """Generate `takes` versions of each image, score them, keep the best one."""
    api = api.rstrip("/")
    project = Path(project).resolve()
    assets, spare = project / "assets", project / "assets" / "_takes"
    spare.mkdir(parents=True, exist_ok=True)
    folder = f"techtoon/{project.name}"
    dl_dir = Path(downloads or Path.home() / "Downloads") / folder
    todo = [j for j in jobs(story)
            if (only == j["id"]) or (only is None and (force or not (assets / j["file"]).is_file()))]
    if not todo:
        print("No Google Flow fallback assets requested; native 2D project needs no bridge.")
        return
    if not _get(f"{api}/status").get("extensionConnected"):
        raise SystemExit("Flow fallback requested, but the DeepX Chrome extension is not connected.")
    print(f"{len(todo)} Flow fallback image(s), {takes} take(s) each")
    seen = set()
    for n, job in enumerate(todo, 1):
        results = []
        for k in range(1, takes + 1):
            found = _generate(api, model, job, dl_dir, folder, f"{job['id']}_{k}")
            path = spare / f"{job['id']}__take{k}.png"
            im = Image.open(found)
            im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").save(path)
            clean_gemini_watermark(path)
            digest = hashlib.md5(path.read_bytes()).hexdigest()
            points, problems = images.score(path, job["kind"])
            if digest in seen:
                points, problems = 0.0, ["identical to an earlier image (Flow returned a cached result)"]
            seen.add(digest)
            results.append((points, k, path, problems))
            print(f"[{n}/{len(todo)}] {job['id']} take {k}: score {points:.0f} {'; '.join(problems)}")
            time.sleep(delay)
        points, k, path, problems = max(results, key=lambda item: item[0])
        minimum_score = int(os.environ.get("TECHTOON_FLOW_MIN_SCORE", "55"))
        if points < minimum_score:
            print(f"    rejected all takes: best score {points:.0f} is below acceptance threshold {minimum_score}; "
                  f"existing approved asset was left untouched")
            continue
        assets.mkdir(parents=True, exist_ok=True)
        shutil.copy(path, assets / job["file"])
        print(f"    accepted take {k} (score {points:.0f})" +
              (f"  review: {'; '.join(problems)}" if problems else ""))
