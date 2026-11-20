#!/usr/bin/env python3
"""Weekly outfit editorial generator (Eman Reyad series).

Builds a 4:5 fashion-magazine cutout from a real photo:
the person is cut out of the original picture (face and outfit are the real
pixels, never redrawn), the head is enlarged with a smooth local zoom, and the
figure gets a white sticker outline on a neutral editorial layout.

Every look uses the same canvas, outline, figure height, head scale and
typography, so the carousel stays consistent. Only the JSON file changes.

    python3 generate.py looks/look-01.json
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as nd

ROOT = Path(__file__).resolve().parent
FONTS = ROOT / "fonts"

# ---- shared visual identity (keep fixed across the series) -----------------
W, H = 2160, 2700                 # 4:5, Instagram portrait at 2x
FIGURE_HEIGHT = 1930              # figure height on canvas, head included
FIGURE_BOTTOM = 2405              # where the feet rest
FIGURE_CX = 1080
OUTLINE = 26                      # white outline thickness (px on canvas)
MARGIN = 120

PAPER = (239, 233, 225)
ARCH = (227, 217, 204)
INK = (46, 36, 40)
MUTED = (125, 110, 98)
HAIRLINE = (190, 176, 160)


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


SERIF_LIGHT_IT = "cormorant-garamond-latin-300-italic.woff"
SERIF_IT = "cormorant-garamond-latin-500-italic.woff"
SANS = "jost-latin-400-normal.woff"
SANS_MED = "jost-latin-500-normal.woff"


# ---- cutout ----------------------------------------------------------------
def cutout_alpha(src_path: Path) -> np.ndarray:
    cache = ROOT / "cache" / (src_path.stem + "-alpha.png")
    if not cache.exists():
        from rembg import new_session, remove
        cache.parent.mkdir(exist_ok=True)
        rgba = remove(Image.open(src_path).convert("RGB"),
                      session=new_session("birefnet-portrait"))
        rgba.getchannel("A").save(cache)
    return np.asarray(Image.open(cache), dtype=np.float32) / 255.0


def apply_cuts(alpha, cuts):
    h, w = alpha.shape
    ss = 4
    m = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(m)
    for c in cuts:
        d.polygon([(x * ss, y * ss) for x, y in c["polygon"]], fill=255)
    m = np.asarray(m.resize((w, h), Image.LANCZOS), dtype=np.float32) / 255.0
    return alpha * (1.0 - m)


# ---- head enlargement (smooth local zoom, face itself is only scaled) ------
class HeadZoom:
    """Uniform zoom inside an ellipse around the head, eased back to 1:1."""

    def __init__(self, center, radius, scale, ease=1.0):
        self.c = np.array(center, np.float64)
        self.r = np.array(radius, np.float64)
        self.s = scale
        self.T = ease  # width of the easing band, in ellipse radii

    def _g(self, ro):
        """output normalized radius -> source normalized radius"""
        s, T = self.s, self.T
        t = np.clip((ro - s) / T, 0, 1)
        w = 1 - t * t * (3 - 2 * t)
        return np.where(ro <= s, ro / s, ro - (s - 1) * w)

    def inverse(self, x, y):
        ux = (x - self.c[0]) / self.r[0]
        uy = (y - self.c[1]) / self.r[1]
        ro = np.hypot(ux, uy)
        k = np.where(ro > 1e-9, self._g(ro) / np.maximum(ro, 1e-9), 1 / self.s)
        return self.c[0] + ux * k * self.r[0], self.c[1] + uy * k * self.r[1]

    def forward(self, x, y):
        table_o = np.linspace(0, 6, 6001)
        table_s = self._g(table_o)
        ux = (x - self.c[0]) / self.r[0]
        uy = (y - self.c[1]) / self.r[1]
        rs = np.hypot(ux, uy)
        ro = np.interp(rs, table_s, table_o)
        k = ro / rs if rs > 1e-9 else self.s
        return self.c[0] + ux * k * self.r[0], self.c[1] + uy * k * self.r[1]


def render_figure(src_rgb, alpha, zoom):
    """Return canvas-sized RGBA figure and a mapping source->canvas."""
    ys, xs = np.nonzero(alpha > 0.5)
    top_src, bottom_src = ys.min(), ys.max()
    left_src, right_src = xs.min(), xs.max()
    # the head zoom moves the top of the figure up
    _, top_zoomed = zoom.forward(zoom.c[0], float(top_src))
    S = FIGURE_HEIGHT / (bottom_src - top_zoomed)
    cx_src = (left_src + right_src) / 2
    ox = FIGURE_CX - cx_src * S
    oy = FIGURE_BOTTOM - bottom_src * S

    Y, X = np.mgrid[0:H, 0:W].astype(np.float64)
    qx, qy = (X - ox) / S, (Y - oy) / S
    px, py = zoom.inverse(qx, qy)
    coords = np.array([py, px])

    a = nd.map_coordinates(alpha, coords, order=3, mode="constant", cval=0)
    a = np.clip(a, 0, 1)
    out = np.zeros((H, W, 4), np.float32)
    for i in range(3):
        ch = src_rgb[..., i] * alpha  # premultiplied to avoid dark fringes
        out[..., i] = nd.map_coordinates(ch, coords, order=3, mode="constant", cval=0)
    rgb = np.clip(out[..., :3] / np.maximum(a[..., None], 1e-4), 0, 255)
    rgb[a < 1e-3] = 0
    img = Image.fromarray(np.dstack([rgb, a * 255]).astype(np.uint8), "RGBA")
    # gentle sharpening to compensate for the upscale
    sharp = img.convert("RGB").filter(ImageFilter.UnsharpMask(radius=2.2, percent=40, threshold=2))
    sharp.putalpha(img.getchannel("A"))

    def to_canvas(x, y):
        zx, zy = zoom.forward(x, y)
        return zx * S + ox, zy * S + oy

    return sharp, a, to_canvas


def sticker_outline(a):
    solid = nd.gaussian_filter((a > 0.5).astype(np.float32), 3.0) > 0.5
    solid = nd.binary_fill_holes(solid)
    dist = nd.distance_transform_edt(~solid)
    ring = np.clip(OUTLINE - dist + 0.5, 0, 1)
    return np.maximum(ring, solid.astype(np.float32))


# ---- typography helpers ------------------------------------------------------
def text_w(f, s, tracking=0):
    if not s:
        return 0
    return sum(f.getlength(ch) for ch in s) + tracking * (len(s) - 1)


def draw_tracked(d, x, y, s, f, fill, tracking=0, align="left", anchor_v="s"):
    w = text_w(f, s, tracking)
    if align == "right":
        x -= w
    elif align == "center":
        x -= w / 2
    for ch in s:
        d.text((x, y), ch, font=f, fill=fill, anchor="l" + anchor_v)
        x += f.getlength(ch) + tracking
    return w


# ---- page --------------------------------------------------------------------
def paper_background():
    rng = np.random.default_rng(7)
    base = np.ones((H, W, 3), np.float32) * np.array(PAPER, np.float32)
    grain = nd.gaussian_filter(rng.normal(0, 1, (H, W)).astype(np.float32), 0.8) * 5.0
    fibres = nd.gaussian_filter(rng.normal(0, 1, (H // 4, W // 4)).astype(np.float32), 6) * 14
    fibres = np.asarray(Image.fromarray(fibres).resize((W, H), Image.BICUBIC))
    yy = np.linspace(-1, 1, H)[:, None]
    xx = np.linspace(-1, 1, W)[None, :]
    vignette = -10 * (xx ** 2 + yy ** 2)
    base += (grain + fibres + vignette)[..., None]
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")


def draw_arch(page):
    ss = 2
    layer = Image.new("L", (W * ss, H * ss), 0)
    d = ImageDraw.Draw(layer)
    aw, top, bottom = 920, 640, 2448
    x0 = FIGURE_CX - aw // 2
    r = aw // 2
    d.ellipse([x0 * ss, top * ss, (x0 + aw) * ss, (top + 2 * r) * ss], fill=255)
    d.rectangle([x0 * ss, (top + r) * ss, (x0 + aw) * ss, bottom * ss], fill=255)
    mask = layer.resize((W, H), Image.LANCZOS)
    fill = Image.new("RGBA", (W, H), ARCH + (255,))
    page.paste(fill, (0, 0), mask)
    # fine inner arch line
    line = Image.new("L", (W * ss, H * ss), 0)
    d = ImageDraw.Draw(line)
    inset = 26
    d.arc([(x0 + inset) * ss, (top + inset) * ss, (x0 + aw - inset) * ss,
           (top + 2 * r - inset) * ss], 180, 360, fill=255, width=3 * ss)
    d.line([(x0 + inset) * ss, (top + r) * ss, (x0 + inset) * ss, bottom * ss], fill=255, width=3 * ss)
    d.line([(x0 + aw - inset) * ss, (top + r) * ss, (x0 + aw - inset) * ss, bottom * ss], fill=255, width=3 * ss)
    page.paste(Image.new("RGBA", (W, H), (250, 247, 242, 255)), (0, 0),
               line.resize((W, H), Image.LANCZOS))
    return x0, top, aw, bottom


def build(cfg_path):
    cfg = json.loads(Path(cfg_path).read_text())
    src = Image.open(ROOT / cfg["source"]).convert("RGB")
    src_rgb = np.asarray(src, np.float32)
    alpha = apply_cuts(cutout_alpha(ROOT / cfg["source"]), cfg.get("mask_cuts", []))
    hz = cfg["head"]
    zoom = HeadZoom(hz["center"], hz["radius"], hz["scale"])

    figure, a, to_canvas = render_figure(src_rgb, alpha, zoom)
    outline = sticker_outline(a)

    page = paper_background()
    d = ImageDraw.Draw(page)

    # frame + header
    d.rectangle([60, 60, W - 61, H - 61], outline=HAIRLINE, width=2)
    f_head = font(SANS_MED, 27)
    draw_tracked(d, MARGIN, 150, "THE WEEKLY EDIT", f_head, INK, tracking=9)
    draw_tracked(d, W - MARGIN, 150, "OUTFIT INSPIRATION", f_head, INK, tracking=9, align="right")
    draw_tracked(d, W / 2, 150, f"LOOK  {cfg['number']}", font(SANS, 27), MUTED, tracking=9, align="center")
    d.line([MARGIN, 190, W - MARGIN, 190], fill=HAIRLINE, width=2)

    # masthead (sits behind the figure)
    f_mast = font(SERIF_LIGHT_IT, 300)
    d.text((W / 2, 470), cfg["headline"], font=f_mast, fill=INK, anchor="ms")

    arch = draw_arch(page)
    d = ImageDraw.Draw(page)
    d.line([MARGIN, arch[3], W - MARGIN, arch[3]], fill=HAIRLINE, width=2)

    # soft contact shadow + drop shadow, then outline, then the photo
    sh = Image.fromarray((outline * 255).astype(np.uint8))
    sh = sh.filter(ImageFilter.GaussianBlur(20))
    sh = Image.fromarray((np.asarray(sh, np.float32) * 0.20).astype(np.uint8))
    shadow_layer = Image.new("RGBA", (W, H), (70, 52, 40, 0))
    shadow_layer.putalpha(sh)
    page.alpha_composite(shadow_layer, (16, 22))

    white = Image.new("RGBA", (W, H), (255, 255, 255, 0))
    white.putalpha(Image.fromarray((outline * 255).astype(np.uint8)))
    page.alpha_composite(white)
    page.alpha_composite(figure)

    # annotations
    d = ImageDraw.Draw(page)
    f_t = font(SANS_MED, 23)
    f_x = font(SERIF_IT, 46)
    col_left_x = arch[0] - 60
    col_right_x = arch[0] + arch[2] + 60
    for ann in cfg["annotations"]:
        ax, ay = to_canvas(*ann["anchor"])
        ty = ann["y"]
        if ann["side"] == "left":
            tx = col_left_x
            draw_tracked(d, tx, ty - 58, ann["title"], f_t, MUTED, tracking=7, align="right")
            d.text((tx, ty), ann["text"], font=f_x, fill=INK, anchor="rs")
            lx0 = tx + 30
        else:
            tx = col_right_x
            draw_tracked(d, tx, ty - 58, ann["title"], f_t, MUTED, tracking=7)
            d.text((tx, ty), ann["text"], font=f_x, fill=INK, anchor="ls")
            lx0 = tx - 30
        ly = ty - 40
        knee_x = arch[0] + 40 if ann["side"] == "left" else arch[0] + arch[2] - 40
        d.line([(lx0, ly), (knee_x, ly), (ax, ay)], fill=MUTED, width=2, joint="curve")
        r = 7
        d.ellipse([ax - r - 4, ay - r - 4, ax + r + 4, ay + r + 4], fill=(255, 255, 255))
        d.ellipse([ax - r, ay - r, ax + r, ay + r], fill=INK)

    # footer: palette + look number
    fy = 2540
    draw_tracked(d, MARGIN, fy - 2, "THE PALETTE", font(SANS_MED, 22), MUTED, tracking=7)
    f_sw = font(SANS, 20)
    x = MARGIN
    for sw in cfg["palette"]:
        d.ellipse([x, fy + 22, x + 66, fy + 88], fill=sw["hex"], outline=(255, 255, 255), width=4)
        draw_tracked(d, x + 33, fy + 124, sw["name"].upper(), f_sw, INK, tracking=4, align="center")
        x += 140
    d.text((W - MARGIN, fy + 112), cfg["number"], font=font(SERIF_LIGHT_IT, 170), fill=INK, anchor="rs")
    draw_tracked(d, W - MARGIN - 175, fy + 40, "NO.", font(SANS_MED, 22), MUTED, tracking=7, align="right")
    d.text((W / 2, fy + 100), cfg["kicker"], font=font(SERIF_IT, 36), fill=MUTED, anchor="ms")

    out = ROOT / cfg["output"]
    out.parent.mkdir(exist_ok=True)
    page.convert("RGB").save(out, optimize=True)
    page.convert("RGB").save(out.with_suffix(".jpg"), quality=95, subsampling=0)
    print("wrote", out)


if __name__ == "__main__":
    for p in sys.argv[1:] or [str(ROOT / "looks" / "look-01.json")]:
        build(p)
