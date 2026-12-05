"""DeepX Bridge client for explainer2d_flow (plugs directly into unmodified Deepx_extension).

Reads `projects/<name>/assets_manifest.json`, generates every missing .png via Google Flow
(`http://127.0.0.1:8792/api/command`), strips the Gemini sparkle watermark in-place (0% crop)
using `slidevid/alpha_48.b64`, converts/saves to the exact target `.png` path declared in the
manifest, and runs MD5 duplicate-hash collision detection.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

API_BASE = os.environ.get("DEEPX_API_URL", "http://127.0.0.1:8792")
DEFAULT_IMAGE_MODEL = "🍌 Nano Banana 2.1"

DEFAULT_ALPHA_PATHS = (
    Path(__file__).resolve().parent / "alpha_48.b64",
    Path("slidevid/alpha_48.b64"),
    Path("alpha_48.b64"),
)
_ALPHA_48_CACHE = None


def _build_default_alpha_48():
    """Built-in 48x48 Gemini 4-pointed sparkle alpha template fallback."""
    import numpy as np
    yy, xx = np.mgrid[0:48, 0:48].astype("float32")
    cx = cy = 23.5
    r = 18.5
    dx = np.abs(xx - cx) / r
    dy = np.abs(yy - cy) / r
    dist = np.power(dx + 1e-6, 0.55) + np.power(dy + 1e-6, 0.55)
    alpha = np.clip((1.05 - dist) / 0.14, 0.0, 1.0) * 0.65
    return alpha.astype("<f4")


def get_alpha_48(alpha_path: Path | None = None):
    global _ALPHA_48_CACHE
    if _ALPHA_48_CACHE is not None and alpha_path is None:
        return _ALPHA_48_CACHE
    import numpy as np
    candidates = (alpha_path,) + DEFAULT_ALPHA_PATHS if alpha_path else DEFAULT_ALPHA_PATHS
    found = next((p for p in candidates if p and p.exists()), None)
    if found:
        arr = np.frombuffer(
            base64.b64decode(found.read_text(encoding="utf-8").strip()), dtype="<f4"
        ).reshape((48, 48))
    else:
        arr = _build_default_alpha_48()
    if alpha_path is None:
        _ALPHA_48_CACHE = arr
    return arr


def remove_watermark(raw_path: Path, clean_path: Path | None = None, alpha_path: Path | None = None) -> bool:
    """Strip Google Flow Gemini sparkle watermark via reverse alpha blending (48x48 & 96x96, 0% crop)."""
    import numpy as np
    from PIL import Image

    alpha_48 = get_alpha_48(alpha_path)
    im = Image.open(raw_path).convert("RGB")
    arr = np.array(im, dtype=float)
    gray = np.array(im.convert("L"), dtype=float)
    h, w = gray.shape

    templates = [alpha_48]
    if w > 1024 and h > 1024:
        a96_img = Image.fromarray(alpha_48, mode="F").resize((96, 96), Image.Resampling.BICUBIC)
        templates.insert(0, np.clip(np.array(a96_img, dtype=float), 0.0, 1.0))

    best_c, best_x, best_y, best_tpl = -1.0, 0, 0, alpha_48
    for tpl in templates:
        ah, aw = tpl.shape
        t_zero = tpl - tpl.mean()
        t_norm = float(np.linalg.norm(t_zero))
        if t_norm <= 0 or h < ah or w < aw:
            continue
        search_pad = 240 if ah == 96 else 180
        y_min, y_max = max(0, h - search_pad), max(1, h - ah + 1)
        x_min, x_max = max(0, w - search_pad), max(1, w - aw + 1)
        for y in range(y_min, y_max):
            for x in range(x_min, x_max):
                p = gray[y:y + ah, x:x + aw]
                pz = p - p.mean()
                pn = float(np.linalg.norm(pz))
                if pn > 0:
                    c = float(np.sum(pz * t_zero)) / (pn * t_norm)
                    if c > best_c:
                        best_c, best_x, best_y, best_tpl = c, x, y, tpl

    if best_c < 0.12:
        return False

    ah, aw = best_tpl.shape
    patch = arr[best_y:best_y + ah, best_x:best_x + aw]

    clear_mask = best_tpl < 0.01
    core_mask = best_tpl > (0.70 * float(best_tpl.max()))
    k_est = 1.0
    if np.any(clear_mask) and np.any(core_mask):
        bg = np.median(patch[clear_mask], axis=0)
        denom = best_tpl[core_mask][..., None] * (255.0 - bg)[None, :]
        valid = denom > 5.0
        if np.any(valid):
            ratios = (patch[core_mask] - bg[None, :])[valid] / denom[valid]
            k_est = float(np.clip(np.median(ratios), 0.15, 2.0))

    eff_alpha = np.clip(k_est * best_tpl, 0.0, 0.95)
    mask = eff_alpha > 0.003
    p_alpha = eff_alpha[..., None]
    inv = (patch - p_alpha * 255.0) / (1.0 - p_alpha)
    cleaned = np.where(mask[..., None], np.clip(np.rint(inv), 0.0, 255.0), patch)
    arr[best_y:best_y + ah, best_x:best_x + aw] = cleaned

    out_path = clean_path or raw_path
    out_im = Image.fromarray(arr.astype("uint8"))
    if out_path.suffix.lower() in {".jpg", ".jpeg"}:
        out_im.save(out_path, quality=95)
    else:
        out_im.save(out_path)
    return True


def clean_watermarks_dir(images_dir: Path, alpha_path: Path | None = None) -> int:
    files = [p for p in sorted(images_dir.glob("*.*")) if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
    cleaned = 0
    for idx, p in enumerate(files, 1):
        if remove_watermark(p, p, alpha_path):
            cleaned += 1
        if idx % 10 == 0 or idx == len(files):
            print(f"  [{idx}/{len(files)}] watermark check ({cleaned} cleaned)")
    return cleaned


def check_duplicate_hashes(images_dir: Path) -> list[tuple[str, str]]:
    """Detect Google Flow grid cache collisions by MD5 hash before rendering."""
    seen: dict[str, str] = {}
    dups: list[tuple[str, str]] = []
    for p in sorted(images_dir.glob("*.*")):
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            digest = hashlib.md5(p.read_bytes()).hexdigest()
            if digest in seen:
                dups.append((p.name, seen[digest]))
            else:
                seen[digest] = p.name
    return dups


def _api_command(command: str, payload: dict | None = None, timeout_ms: int = 180000, api_base: str = API_BASE) -> dict:
    body = json.dumps({"command": command, "payload": payload or {}, "timeout": timeout_ms}).encode("utf-8")
    req = urllib.request.Request(
        f"{api_base.rstrip('/')}/api/command",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_ms / 1000.0 + 10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_text = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} error from DeepX bridge: {err_text}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError(f"Could not reach DeepX bridge at {api_base}: {e}") from None
    if not data.get("success"):
        raise RuntimeError(data.get("error", f"DeepX command '{command}' failed"))
    return data.get("result", {})


def check_bridge_status(api_base: str = API_BASE) -> dict:
    with urllib.request.urlopen(f"{api_base.rstrip('/')}/status", timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _save_as_exact_png(src_path: Path, dest_path: Path) -> None:
    """Ensure the downloaded image is saved at the exact .png filename declared in assets_manifest.json."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if src_path.suffix.lower() == dest_path.suffix.lower():
        if src_path.resolve() != dest_path.resolve():
            shutil.move(str(src_path), str(dest_path))
        return
    from PIL import Image
    im = Image.open(src_path).convert("RGBA" if dest_path.suffix.lower() == ".png" else "RGB")
    im.save(dest_path)
    try:
        src_path.unlink()
    except Exception:
        pass


def fetch_manifest_assets(
    project_dir: str | Path,
    *,
    api_base: str = API_BASE,
    model: str = DEFAULT_IMAGE_MODEL,
    batch_size: int = 6,
    delay_sec: float = 5.0,
    new_project: bool = False,
    clean_watermark: bool = True,
    force: bool = False,
    limit: int | None = None,
) -> dict:
    """Execute `assets_manifest.json` against the unmodified Deepx_extension bridge."""
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    if delay_sec < 0:
        raise ValueError("delay_sec cannot be negative")
    pdir = Path(project_dir)
    mp = pdir / "assets_manifest.json"
    if not mp.is_file():
        raise FileNotFoundError(f"assets_manifest.json not found in {pdir}. Run `slidevid assets` first.")

    manifest = json.loads(mp.read_text(encoding="utf-8"))
    proj_name = manifest.get("project") or pdir.resolve().name
    assets = manifest.get("assets", [])
    if limit is not None and limit > 0:
        assets = assets[:limit]

    assets_dir = pdir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    download_folder = f"explainer2d_flow/{proj_name}"
    dl_dir = Path.home() / "Downloads" / download_folder
    dl_dir.mkdir(parents=True, exist_ok=True)

    try:
        status = check_bridge_status(api_base)
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(
            f"Could not reach DeepX bridge at {api_base}; open Google Flow in Chrome "
            f"and confirm the extension bridge is running: {exc}"
        ) from None
    if not status.get("extensionConnected"):
        raise RuntimeError(f"DeepX Chrome Extension is not connected to {api_base} (open Google Flow tab in Chrome)")

    if new_project:
        _api_command("open_new_project", {}, 25000, api_base)
        time.sleep(2.0)

    downloaded, skipped = [], []
    for idx, item in enumerate(assets):
        aid = item["id"]
        fn_name = os.path.basename(item.get("filename") or f"{aid}.png")
        dest_file = assets_dir / fn_name

        if not force and dest_file.exists() and dest_file.stat().st_size > 4000:
            print(f"  [{idx+1}/{len(assets)}] Skip existing: {dest_file.name}")
            skipped.append(aid)
            continue

        prompt = item.get("flow_prompt") or item.get("prompt")
        if not prompt:
            raise ValueError(f"Asset '{aid}' is missing 'flow_prompt' in assets_manifest.json")

        ar = item.get("aspect_ratio", "16:9")
        use_model = item.get("model") or model
        print(f"[{idx+1}/{len(assets)}] Generating via DeepX ({ar}): {dest_file.name} ...")

        res = _api_command(
            "generate_image",
            {
                "prompt": prompt,
                "aspectRatio": ar,
                "model": use_model,
                "count": 1,
                "wait_for_render": True,
            },
            150000,
            api_base,
        )
        img_url = res.get("imageUrl") or (res.get("images") or [{}])[0].get("url")
        if not img_url:
            raise RuntimeError(f"No imageUrl returned by DeepX for '{aid}'")

        dl = _api_command(
            "download_media",
            {"url": img_url, "filename": fn_name, "folder": download_folder},
            30000,
            api_base,
        )

        # Wait for Chrome download to land in ~/Downloads/explainer2d_flow/<project>/
        dl_path = Path(dl.get("filename") or (dl_dir / fn_name))
        found_dl = None
        for _ in range(30):
            for cand in (dl_path, dl_path.with_suffix(".png"), dl_path.with_suffix(".webp"), dl_path.with_suffix(".jpg"), dl_path.with_suffix(".jpeg")):
                if cand.exists() and cand.stat().st_size > 4000:
                    found_dl = cand
                    break
            if found_dl:
                break
            time.sleep(0.4)

        if not found_dl:
            raise RuntimeError(f"Timed out waiting for downloaded file '{fn_name}' in {dl_dir}")

        if clean_watermark:
            try:
                if remove_watermark(found_dl, found_dl):
                    print(f"  ✓ Gemini watermark stripped: {found_dl.name}")
            except Exception as exc:
                print(f"  [Warning] Watermark strip skipped for {found_dl.name}: {exc}")

        _save_as_exact_png(found_dl, dest_file)
        print(f"  ✓ Saved exact asset: {dest_file}")
        downloaded.append(aid)

        if idx < len(assets) - 1:
            pause = delay_sec * 1.5 if (idx + 1) % batch_size == 0 else delay_sec
            time.sleep(pause)

    dups = check_duplicate_hashes(assets_dir)
    if dups:
        print("WARNING: Possible Google Flow grid cache duplicate images detected:")
        for a, b in dups:
            print(f"   - {a} == {b} (regenerate one with --force or delete and re-run)")

    return {
        "total": len(assets),
        "downloaded": downloaded,
        "skipped": skipped,
        "duplicates": dups,
    }
