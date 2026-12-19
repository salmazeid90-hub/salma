"""Photo prep for The Weekly Style Diary.

Natural proportions only: no head zoom, no warping. Each photo is
1) gently exposure-matched to the rest of the week (skin tones),
2) upscaled with the same faithful Real-ESRGAN blend as before (../enhance.py),
3) cut out with the cleaned background-removal mask,
and detail crops are taken straight from the enhanced photo.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import enhance  # noqa: E402

CACHE = HERE.parent / "cache"
BUILD = HERE / "build"
K = 2.5  # enhanced working resolution, x source
# One white-balance correction for the whole week (same studio, same lights):
# measured on clearly white pieces (Look 05 shirt, Look 01 script cards),
# applied at half strength, luminance preserved. Removes the magenta-violet cast.
WB = (0.975, 1.023, 0.849)


def load(n):
    cfg = json.loads((HERE / "looks" / f"look-{n}.json").read_text())
    src = Image.open(HERE / cfg["source"]).convert("RGB")
    # Clone patches [x0, y0, x1, y1, dx, dy]: cover a stray prop edge (e.g. a glass
    # table rim crossing the garment) with the same fabric from just beside it.
    # A patch may also be a dict: {"box", "dx", "dy", "feather", "mirror"}; "mirror" fills
    # the box with the fabric just to its left, flipped, so vertical pleats stay unbroken.
    for p in cfg.get("patches", []):
        if isinstance(p, list):
            p = dict(box=p[:4], dx=p[4], dy=p[5])
        x0, y0, x1, y1 = p["box"]
        m = Image.new("L", src.size, 0)
        ImageDraw.Draw(m).rectangle((x0, y0, x1, y1), fill=255)
        m = m.filter(ImageFilter.GaussianBlur(p.get("feather", 3)))
        if p.get("mirror"):
            w = x1 - x0
            piece = src.crop((x0 - w, y0, x0, y1)).transpose(Image.FLIP_LEFT_RIGHT)
            shifted = src.copy()
            shifted.paste(piece, (x0, y0))
        else:
            shifted = src.transform(src.size, Image.AFFINE, (1, 0, p.get("dx", 0), 0, 1, p.get("dy", 0)))
        src = Image.composite(shifted, src, m)
    cfg["_src"] = src
    return cfg


def alpha(cfg):
    a = np.asarray(Image.open(CACHE / (Path(cfg["source"]).stem + "-alpha.png")), np.float32) / 255
    h, w = a.shape
    if cfg.get("mask_cuts"):
        ss = 4
        m = Image.new("L", (w * ss, h * ss), 0)
        d = ImageDraw.Draw(m)
        for poly in cfg["mask_cuts"]:
            d.polygon([(x * ss, y * ss) for x, y in poly], fill=255)
        a *= 1 - np.asarray(m.resize((w, h), Image.LANCZOS), np.float32) / 255
    lab, n = nd.label(a > 0.15)
    if n > 1:
        sizes = nd.sum(np.ones_like(a), lab, range(1, n + 1))
        a *= nd.binary_dilation(lab == np.argmax(sizes) + 1, iterations=2)
    return a


def skin_median(cfg):
    rgb = np.asarray(cfg["_src"], np.float32)
    cx, cy, rx, ry = cfg["face"]
    px = rgb[int(cy - ry * .3):int(cy + ry * .4), int(cx - rx * .4):int(cx + rx * .4)].reshape(-1, 3)
    r, g, b = px.T
    skin = px[(r > g) & (g > b) & (r > 90) & (r - b > 25)]
    return np.median(enhance.srgb_to_lin(skin if len(skin) > 50 else px), 0)


def skin_target(cfgs):
    p = CACHE / "diary-skin-target.npy"
    if not p.exists():
        np.save(p, np.mean([skin_median(c) for c in cfgs], 0))
    return np.load(p)


def enhanced(cfg, target):
    """Graded + upscaled full photo at K x (cached)."""
    key = CACHE / f"diary-{cfg['number']}-enh.png"
    if key.exists():
        return Image.open(key).convert("RGB")
    lin = enhance.srgb_to_lin(np.asarray(cfg["_src"], np.float32)) * np.array(WB)
    ratio = target / skin_median(cfg)
    lum = float(np.dot(ratio, [0.2126, 0.7152, 0.0722]))
    gain = np.clip(lum ** 0.5 * (ratio / lum) ** 0.2, 0.9, 1.12)
    graded = Image.fromarray(enhance.lin_to_srgb(lin * gain).astype(np.uint8))
    size = (round(graded.width * K), round(graded.height * K))
    sr = enhance.upscale4(graded).resize(size, Image.LANCZOS)
    out = Image.blend(graded.resize(size, Image.LANCZOS), sr, 0.7)
    out = enhance.local_contrast(out, amount=0.10, radius=40)
    out.save(key)
    return out


def cutout(cfg, target, out_path):
    """RGBA cut-out of the full figure at K x, tightly cropped. Returns geometry."""
    a = alpha(cfg)
    E = enhanced(cfg, target)
    A = Image.fromarray((a * 255).astype(np.uint8)).resize(E.size, Image.LANCZOS)
    rgba = E.convert("RGBA")
    rgba.putalpha(A)
    box = Image.fromarray((np.asarray(A) > 8).astype(np.uint8) * 255).getbbox()
    fig = rgba.crop(box)
    fig.save(out_path, compress_level=3)
    ys, xs = np.nonzero(a > 0.5)
    return dict(w=fig.width, h=fig.height, box=[v / K for v in box],
                feet_x=float(np.median(xs[ys > ys.max() - 40])) - box[0] / K)


def crop(cfg, target, box, out_path):
    """Detail crop (box in source px) from the enhanced photo."""
    E = enhanced(cfg, target)
    E.crop(tuple(round(v * K) for v in box)).save(out_path, quality=95)


def region_colour(cfg, box, tone=None):
    """Median colour of the outfit inside a box (source px), white-balanced.
    tone="light"/"dark" takes the brightest/darkest third (e.g. the two
    colours of a plaid)."""
    rgb = np.asarray(cfg["_src"], np.float32)
    a = alpha(cfg)
    x0, y0, x1, y1 = box
    px = rgb[y0:y1, x0:x1][a[y0:y1, x0:x1] > 0.9]
    if tone:
        lum = px.mean(1)
        if tone == "light":
            px = px[lum >= np.percentile(lum, 85)]
        elif tone == "dark":
            px = px[lum <= np.percentile(lum, 25)]
        else:  # "r"/"g"/"b": pixels where that channel clearly leads (one colour of a print)
            i = "rgb".index(tone)
            lead = px[:, i] - np.delete(px, i, 1).max(1)
            px = px[lead >= max(np.percentile(lead, 80), 4)]
    c = enhance.lin_to_srgb(np.median(enhance.srgb_to_lin(px), 0) * np.array(WB))
    return "#%02X%02X%02X" % tuple(int(round(v)) for v in c)


def named_palette(cfg):
    return [(p[0], region_colour(cfg, p[1], p[2] if len(p) > 2 else None)) for p in cfg.get("palette", [])]


def palette(cfg, k=5, seed=3):
    """Dominant outfit colours (k-means on the cut-out, skin and tiny clusters dropped)."""
    rgb = np.asarray(cfg["_src"], np.float32)
    a = alpha(cfg)
    px = rgb[a > 0.95]
    r, g, b = px.T
    skin = (r > g + 15) & (g > b) & (r > 150) & (r - b > 40) & (r - b < 120)
    px = px[~skin]
    rng = np.random.default_rng(seed)
    px = px[rng.choice(len(px), min(len(px), 40000), replace=False)]
    cen = px[rng.choice(len(px), 8, replace=False)]
    for _ in range(25):
        lab = np.argmin(((px[:, None] - cen[None]) ** 2).sum(-1), 1)
        cen = np.array([px[lab == i].mean(0) if np.any(lab == i) else cen[i] for i in range(len(cen))])
    counts = np.bincount(lab, minlength=len(cen))
    order = np.argsort(-counts)
    picked = []
    for i in order:  # keep distinct colours
        c = cen[i]
        if all(np.linalg.norm(c - p) > 38 for p in picked):
            picked.append(c)
        if len(picked) == k:
            break
    picked.sort(key=lambda c: -float(np.dot(c, [0.299, 0.587, 0.114])))
    return ["#%02X%02X%02X" % tuple(int(v) for v in c) for c in picked]
