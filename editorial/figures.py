"""Cut-out figure layers for the carousel.

For each look: clean background-removal mask -> colour grade (skin tones
matched across the series) -> faithful upscale (enhance.py) -> gentle head
zoom -> white sticker outline + soft shadow. The photo pixels are never
redrawn; the face is only scaled.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd

import enhance

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "cache"

HEAD_SCALE = 1.28     # same head enlargement for every look
OUTLINE = 26          # white outline, device px (2x canvas)
SHADOW = dict(blur=20, dx=16, dy=22, opacity=0.20, color=(70, 52, 40))


def load_look(n):
    cfg = json.loads((ROOT / "looks" / f"look-{n}.json").read_text())
    src = Image.open(ROOT / cfg["source"]).convert("RGB")
    # clone patches: hide props that sit in front of the outfit by copying
    # the same fabric from a nearby spot (offset), with a soft edge
    for patch in cfg.get("clone_patches", []):
        m = Image.new("L", src.size, 0)
        ImageDraw.Draw(m).polygon([tuple(p) for p in patch["polygon"]], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(2))
        dx, dy = patch["offset"]
        shifted = src.transform(src.size, Image.AFFINE, (1, 0, dx, 0, 1, dy))
        src = Image.composite(shifted, src, m)
    cfg["_src"] = src
    return cfg


# ---- mask -----------------------------------------------------------------------
def cutout_alpha(cfg):
    stem = Path(cfg["source"]).stem
    cache = CACHE / f"{stem}-alpha.png"
    if not cache.exists():
        from rembg import new_session, remove
        CACHE.mkdir(exist_ok=True)
        rgba = remove(cfg["_src"], session=new_session("birefnet-portrait"))
        rgba.getchannel("A").save(cache)
    return np.asarray(Image.open(cache), np.float32) / 255.0


def clean_alpha(cfg):
    alpha = cutout_alpha(cfg)
    h, w = alpha.shape
    # 1) polygons that remove props the model kept (chairs, tables)
    if cfg["mask_cuts"]:
        ss = 4
        m = Image.new("L", (w * ss, h * ss), 0)
        d = ImageDraw.Draw(m)
        for c in cfg["mask_cuts"]:
            d.polygon([(x * ss, y * ss) for x, y in c["polygon"]], fill=255)
        m = np.asarray(m.resize((w, h), Image.LANCZOS), np.float32) / 255.0
        alpha = alpha * (1 - m)
    # 2) colour rules inside a box (keep only pixels of the garment's colour)
    rgb = np.asarray(cfg["_src"], np.float32)
    for rule in cfg.get("mask_keep", []):
        x0, y0, x1, y1 = rule["box"]
        r, g, b = (rgb[y0:y1, x0:x1, i] for i in range(3))
        lum = (r + g + b) / 3
        keep = eval(rule["keep"], {}, dict(r=r, g=g, b=b, lum=lum)).astype(np.float32)
        keep = nd.gaussian_filter(keep, 1.0)
        alpha[y0:y1, x0:x1] *= keep
    # 3) drop stray specks: keep the largest connected shape
    lab, n = nd.label(alpha > 0.15)
    if n > 1:
        sizes = nd.sum(np.ones_like(alpha), lab, range(1, n + 1))
        keep = nd.binary_dilation(lab == (np.argmax(sizes) + 1), iterations=2)
        alpha = alpha * keep
    return alpha


# ---- head zoom ------------------------------------------------------------------
class HeadZoom:
    """Uniform zoom inside an ellipse around the head, eased back to 1:1."""

    def __init__(self, center, radius, scale=HEAD_SCALE, ease=1.0):
        self.c = np.array(center, np.float64)
        self.r = np.array(radius, np.float64)
        self.s, self.T = scale, ease
        self._to = np.linspace(0, 8, 8001)
        self._ts = self._g(self._to)

    def _g(self, ro):
        s, T = self.s, self.T
        t = np.clip((ro - s) / T, 0, 1)
        w = 1 - t * t * (3 - 2 * t)
        return np.where(ro <= s, ro / s, ro - (s - 1) * w)

    def inverse(self, x, y):
        ux, uy = (x - self.c[0]) / self.r[0], (y - self.c[1]) / self.r[1]
        ro = np.hypot(ux, uy)
        k = np.where(ro > 1e-9, self._g(ro) / np.maximum(ro, 1e-9), 1 / self.s)
        return self.c[0] + ux * k * self.r[0], self.c[1] + uy * k * self.r[1]

    def forward(self, x, y):
        ux, uy = (x - self.c[0]) / self.r[0], (y - self.c[1]) / self.r[1]
        rs = float(np.hypot(ux, uy))
        # beyond the easing band the zoom is the identity
        ro = np.interp(rs, self._ts, self._to) if rs < self.s + self.T else rs
        k = ro / rs if rs > 1e-9 else self.s
        return self.c[0] + ux * k * self.r[0], self.c[1] + uy * k * self.r[1]


# ---- colour grade -----------------------------------------------------------------
def skin_median(cfg):
    """Median linear RGB of skin pixels in the centre of the face."""
    rgb = np.asarray(cfg["_src"], np.float32)
    (cx, cy), (rx, ry) = cfg["head"]["center"], cfg["head"]["radius"]
    box = rgb[int(cy - ry * .25):int(cy + ry * .35), int(cx - rx * .35):int(cx + rx * .35)]
    px = box.reshape(-1, 3)
    r, g, b = px.T
    skin = px[(r > g) & (g > b) & (r > 90) & (r - b > 25)]
    return np.median(enhance.srgb_to_lin(skin if len(skin) > 50 else px), 0)


def graded_source(cfg, target_lin):
    key = CACHE / f"look-{cfg['number']}-graded.png"
    if key.exists():
        return Image.open(key).convert("RGB")
    lin = enhance.srgb_to_lin(np.asarray(cfg["_src"], np.float32))
    # gentle: mostly evens out exposure; colour shift kept tiny so garments stay true
    ratio = target_lin / skin_median(cfg)
    lum = float(np.dot(ratio, [0.2126, 0.7152, 0.0722]))
    gain = np.clip(lum ** 0.5 * (ratio / lum) ** 0.2, 0.9, 1.12)
    out = Image.fromarray(enhance.lin_to_srgb(lin * gain).astype(np.uint8))
    out.save(key)
    return out


def sr4(cfg, graded, box):
    key = CACHE / f"look-{cfg['number']}-sr4.png"
    if key.exists():
        return Image.open(key).convert("RGB")
    out = enhance.upscale4(graded.crop(box))
    out.save(key)
    return out


# ---- layer ------------------------------------------------------------------------
def render_layer(cfg, target_lin, fig_h, out_path, outline=OUTLINE, shadow_path=None):
    """Render the look as an RGBA layer whose figure is `fig_h` device px tall.

    Returns metadata: layer size, feet position and annotation anchors (layer px).
    With `shadow_path` the shadow is saved as its own layer (for animation)
    instead of being baked in.
    """
    alpha = clean_alpha(cfg)
    zoom = HeadZoom(cfg["head"]["center"], cfg["head"]["radius"])
    ys, xs = np.nonzero(alpha > 0.5)
    top, bottom, left, right = ys.min(), ys.max(), xs.min(), xs.max()
    _, top_z = zoom.forward(zoom.c[0], float(top))
    S = fig_h / (bottom - top_z)
    cx_src = (left + right) / 2

    # enhanced, upscaled crop around the figure, resized to the layer scale
    h, w = alpha.shape
    pad = 24
    box = (max(left - pad, 0), max(int(top) - pad, 0), min(right + pad, w), min(bottom + pad, h))
    graded = graded_source(cfg, target_lin)
    sr = sr4(cfg, graded, box)
    bw, bh = box[2] - box[0], box[3] - box[1]
    size = (round(bw * S), round(bh * S))
    plain = graded.crop(box).resize(size, Image.LANCZOS)
    photo = Image.blend(plain, sr.resize(size, Image.LANCZOS), 0.7)
    photo = enhance.local_contrast(photo, amount=0.12, radius=30)
    a_img = Image.fromarray((alpha[box[1]:box[3], box[0]:box[2]] * 255).astype(np.uint8))
    a_s = np.asarray(a_img.resize(size, Image.LANCZOS), np.float32) / 255.0
    p_s = np.asarray(photo, np.float32)

    # layer geometry
    m = outline + 70
    Wl = int((right - left) * S * 1.12) + 2 * m
    Hl = int(fig_h) + 2 * m
    feet_y = Hl - m
    Y, X = np.mgrid[0:Hl, 0:Wl].astype(np.float64)
    qx = (X - Wl / 2) / S + cx_src
    qy = (Y - feet_y) / S + bottom
    px, py = zoom.inverse(qx, qy)
    coords = np.array([(py - box[1]) * S, (px - box[0]) * S])

    a = np.clip(nd.map_coordinates(a_s, coords, order=1, mode="constant"), 0, 1)
    rgb = np.zeros((Hl, Wl, 3), np.float32)
    for i in range(3):
        rgb[..., i] = nd.map_coordinates(p_s[..., i] * a_s, coords, order=3, mode="constant")
    rgb = np.clip(rgb / np.maximum(a[..., None], 1e-4), 0, 255)
    rgb[a < 1e-3] = 0
    fig = Image.fromarray(rgb.astype(np.uint8)).filter(
        ImageFilter.UnsharpMask(radius=1.4, percent=35, threshold=3))

    # sticker outline + shadow
    solid = nd.gaussian_filter((a > 0.5).astype(np.float32), 2.5) > 0.5
    solid = nd.binary_fill_holes(solid)
    dist = nd.distance_transform_edt(~solid)
    ring = np.clip(outline - dist + 0.5, 0, 1)
    sticker = np.maximum(ring, solid.astype(np.float32))
    sticker = np.maximum(sticker, a)

    sh = nd.gaussian_filter(sticker, SHADOW["blur"]) * SHADOW["opacity"]
    sh = nd.shift(sh, (SHADOW["dy"], SHADOW["dx"]), order=1)

    shadow = Image.new("RGBA", (Wl, Hl), SHADOW["color"] + (0,))
    shadow.putalpha(Image.fromarray((sh * 255).astype(np.uint8)))
    if shadow_path:
        shadow.save(shadow_path, compress_level=3)
        layer = Image.new("RGBA", (Wl, Hl), (255, 255, 255, 0))
    else:
        layer = shadow
    white = Image.new("RGBA", (Wl, Hl), (255, 255, 255, 0))
    white.putalpha(Image.fromarray((sticker * 255).astype(np.uint8)))
    layer.alpha_composite(white)
    fig_rgba = fig.convert("RGBA")
    fig_rgba.putalpha(Image.fromarray((a * 255).astype(np.uint8)))
    layer.alpha_composite(fig_rgba)
    layer.save(out_path, optimize=False, compress_level=3)

    def to_layer(x, y):
        zx, zy = zoom.forward(x, y)
        return (zx - cx_src) * S + Wl / 2, (zy - bottom) * S + feet_y

    anchors = [to_layer(*ann["anchor"]) for ann in cfg["annotations"]]
    return dict(w=Wl, h=Hl, cx=Wl / 2, feet=feet_y, anchors=anchors,
                head_top=to_layer(zoom.c[0], float(top))[1])
