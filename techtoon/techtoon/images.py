"""Background removal (soft matte) and an automatic quality score for generated images."""
import cv2
import numpy as np
from PIL import Image

KEYS = {"green": (0, 255, 0), "magenta": (255, 0, 255), "white": (255, 255, 255)}


def _border(a, n=6):
    return np.concatenate([a[:n].reshape(-1, 3), a[-n:].reshape(-1, 3),
                           a[:, :n].reshape(-1, 3), a[:, -n:].reshape(-1, 3)])


def matte(image):
    """RGBA with the flat backdrop removed; keeps same-coloured areas inside the subject."""
    rgba = np.array(image.convert("RGBA"))
    if rgba[..., 3].min() < 250:                                   # already transparent
        return _trim(rgba)
    rgb = rgba[..., :3].astype(np.float32)
    bg = np.median(_border(rgb), axis=0)
    dist = np.linalg.norm(rgb - bg, axis=2)
    saturated = bg.max() - bg.min() > 120
    lo, hi = (50.0, 150.0) if saturated else (10.0, 42.0)
    n, labels = cv2.connectedComponents((dist < hi).astype(np.uint8), connectivity=4)
    edge_labels = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    outside = np.isin(labels, edge_labels[edge_labels > 0])
    if saturated:                                                  # chroma holes are background too
        outside |= dist < lo
    alpha = np.ones(dist.shape, np.float32)
    alpha[outside] = np.clip((dist[outside] - lo) / (hi - lo), 0, 1)
    fringe = (alpha > 0) & (alpha < 1)
    a = alpha[fringe][:, None]
    rgb[fringe] = np.clip((rgb[fringe] - (1 - a) * bg) / np.maximum(a, 0.05), 0, 255)
    if saturated:                                                  # remove colour spill on edges
        near = cv2.dilate((alpha < 1).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool) & (alpha > 0)
        px = rgb[near]
        if bg[1] > bg[0]:
            px[:, 1] = np.minimum(px[:, 1], np.maximum(px[:, 0], px[:, 2]))
        else:
            limit = px[:, 1] + 40
            px[:, 0], px[:, 2] = np.minimum(px[:, 0], limit), np.minimum(px[:, 2], limit)
        rgb[near] = px
    out = np.dstack([rgb, alpha * 255]).astype(np.uint8)
    return _trim(out)


def _trim(rgba):
    ys, xs = np.where(rgba[..., 3] > 8)
    if len(xs) == 0:
        return Image.fromarray(rgba)
    return Image.fromarray(rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1])


def score(path, kind):
    """Score image quality and validate cutout alpha regardless of original PNG mode."""
    with Image.open(path) as source:
        original_mode = source.mode
        im = source.convert("RGB")
        rgba_source = source.convert("RGBA")
    a = np.array(im, np.float32)
    problems, total = [], 100.0
    need = 1280 if kind == "plate" else 700
    if max(im.size) < need:
        problems.append(f"low resolution {im.size[0]}x{im.size[1]}")
        total -= 25
    gray = cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_RGB2GRAY)
    sharp = cv2.Laplacian(gray, cv2.CV_64F).var()
    if sharp < 25:
        problems.append("looks soft or empty")
        total -= 15
    total += min(sharp, 600) / 60

    if kind != "plate":
        source_alpha = np.asarray(rgba_source.getchannel("A"))
        # Trust alpha only when it contains real transparency; otherwise evaluate the keyed matte.
        if source_alpha.min() < 250:
            alpha = source_alpha
        else:
            alpha = np.asarray(matte(im).getchannel("A"))
        cover = float((alpha > 128).sum()) / float(im.size[0] * im.size[1])
        if cover < 0.07:
            problems.append("subject too small or removed with the backdrop")
            total -= 35
        if cover > 0.82:
            problems.append("background was not removed or subject fills almost the entire frame")
            total -= 40
        ys, xs = np.where(alpha > 128)
        if len(xs) == 0:
            problems.append("no visible subject remains after background removal")
            total -= 50
        elif xs.min() <= 1 or ys.min() <= 1 or xs.max() >= im.size[0] - 2 or ys.max() >= im.size[1] - 2:
            problems.append("subject touches the frame edge")
            total -= 20
        if original_mode not in ("RGBA", "LA", "PA"):
            edge = _border(a)
            spread = float(np.mean(np.linalg.norm(edge - np.median(edge, axis=0), axis=1)))
            if spread > 14:
                problems.append("backdrop is not flat (cutout may be dirty)")
                total -= 40
    return max(0.0, min(100.0, total)), problems
