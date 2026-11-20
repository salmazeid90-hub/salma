#!/usr/bin/env python3
"""Build the full carousel: cover + one slide per look (4:5).

    python3 build.py            # everything
    python3 build.py 03         # one look slide (cover is skipped)

Figure layers come from figures.py; pages are laid out in HTML/CSS and
exported with headless Chromium at 2160x2700.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

import figures

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
OUT = ROOT / "output"
LOOKS = ["01", "02", "03", "04", "05"]

# slide geometry, CSS px (rendered at 2x)
FIG_H = 1040
FEET = 1196
FLOOR = 1212
ARCH = dict(left=290, width=500, top=250)
COL_IN_LEFT, COL_IN_RIGHT = 266, 814


# ---- shared assets -----------------------------------------------------------------
def paper():
    p = BUILD / "paper.png"
    if p.exists():
        return
    W, H = 2160, 2700
    rng = np.random.default_rng(7)
    base = np.ones((H, W, 3), np.float32) * np.array([239, 233, 225], np.float32)
    grain = nd.gaussian_filter(rng.normal(0, 1, (H, W)).astype(np.float32), 0.8) * 4.5
    fib = nd.gaussian_filter(rng.normal(0, 1, (H // 4, W // 4)).astype(np.float32), 6) * 13
    fib = np.asarray(Image.fromarray(fib).resize((W, H), Image.BICUBIC))
    yy, xx = np.linspace(-1, 1, H)[:, None], np.linspace(-1, 1, W)[None, :]
    base += (grain + fib - 9 * (xx ** 2 + yy ** 2))[..., None]
    Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).save(p)


def skin_target(cfgs):
    p = ROOT / "cache" / "skin-target.npy"
    if not p.exists():
        np.save(p, np.mean([figures.skin_median(c) for c in cfgs], 0))
    return np.load(p)


HEAD = """<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
@font-face{font-family:Corm;font-style:italic;font-weight:300;src:url(../fonts/cormorant-garamond-latin-300-italic.woff2)}
@font-face{font-family:Corm;font-style:italic;font-weight:400;src:url(../fonts/cormorant-garamond-latin-400-italic.woff2)}
@font-face{font-family:Corm;font-style:italic;font-weight:500;src:url(../fonts/cormorant-garamond-latin-500-italic.woff2)}
@font-face{font-family:Jost;font-weight:300;src:url(../fonts/jost-latin-300-normal.woff2)}
@font-face{font-family:Jost;font-weight:400;src:url(../fonts/jost-latin-400-normal.woff2)}
@font-face{font-family:Jost;font-weight:500;src:url(../fonts/jost-latin-500-normal.woff2)}
:root{--ink:#2E2428;--muted:#7D6E62;--hair:#BEB0A0;--arch:#E3D9CC;--line:#FAF7F2}
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;position:relative;overflow:hidden;color:var(--ink);
 font-family:Jost;background:#EFE9E1 url(paper.png) 0 0/1080px 1350px}
.abs{position:absolute}
.frame{position:absolute;inset:30px;border:1px solid var(--hair)}
.hair{position:absolute;height:1px;background:var(--hair)}
.caps{font:500 13px Jost;letter-spacing:.32em;text-transform:uppercase}
.arch{position:absolute;background:var(--arch)}
.arch:after{content:'';position:absolute;inset:13px 13px 0 13px;border:1.5px solid var(--line);border-bottom:0}
.fig{position:absolute}
</style></head><body>
"""


def arch_div(left, width, top, bottom):
    r = width / 2
    return (f'<div class="arch" style="left:{left}px;width:{width}px;top:{top}px;height:{bottom - top}px;'
            f'border-radius:{r}px {r}px 0 0"></div>'
            f'<style>.arch:after{{border-radius:{r - 13}px {r - 13}px 0 0}}</style>')


def fig_img(src, meta, cx, feet, z=1):
    w, h = meta["w"] / 2, meta["h"] / 2
    left, top = cx - meta["cx"] / 2, feet - meta["feet"] / 2
    return (f'<img class="fig" src="{src}" style="left:{left:.1f}px;top:{top:.1f}px;'
            f'width:{w:.1f}px;height:{h:.1f}px;z-index:{z}">', left, top)


def layout_column(items, lo=150, hi=1140, gap=100):
    """Put each note level with its point, pushing notes apart where they collide."""
    items.sort(key=lambda it: it["ay"])
    y = lo
    for it in items:
        it["ty"] = max(it["ay"] - 22, y)
        y = it["ty"] + gap
    over = (items[-1]["ty"] - hi) if items else 0
    if over > 0:
        for it in items:
            it["ty"] -= over
    return items


def slide_html(cfg, meta, layer_name):
    n = cfg["number"]
    img, left, top = fig_img(layer_name, meta, 540, FEET, 2)
    anchors = [(left + ax / 2, top + ay / 2) for ax, ay in meta["anchors"]]
    sides = {"left": [], "right": []}
    for ann, (ax, ay) in zip(cfg["annotations"], anchors):
        sides[ann["side"]].append(dict(ann, ax=ax, ay=ay))
    for k in sides:
        layout_column(sides[k])

    svg, notes = [], []
    a_l, a_r = ARCH["left"], ARCH["left"] + ARCH["width"]
    for side, items in sides.items():
        for it in items:
            ly = it["ty"] + 22
            if side == "left":
                x0, knee = COL_IN_LEFT + 10, a_l + 24
                box = f'left:60px;width:{COL_IN_LEFT - 60}px;text-align:right'
            else:
                x0, knee = COL_IN_RIGHT - 10, a_r - 24
                box = f'left:{COL_IN_RIGHT}px;width:{1020 - COL_IN_RIGHT}px;text-align:left'
            svg.append(f'<polyline points="{x0},{ly} {knee},{ly} {it["ax"]:.1f},{it["ay"]:.1f}" />')
            svg.append(f'<circle cx="{it["ax"]:.1f}" cy="{it["ay"]:.1f}" r="5.5" class="ring"/>'
                       f'<circle cx="{it["ax"]:.1f}" cy="{it["ay"]:.1f}" r="3.6" class="dot"/>')
            notes.append(f'<div class="abs note" style="top:{it["ty"]}px;{box}">'
                         f'<div class="k caps">{it["title"]}</div><div class="v">{it["text"]}</div></div>')

    swatches = "".join(
        f'<div class="sw"><i style="background:{p["hex"]}"></i><span class="caps">{p["name"]}</span></div>'
        for p in cfg["palette"])
    return HEAD + f"""
<style>
.note .k{{font-size:11px;color:var(--muted);letter-spacing:.28em;margin-bottom:5px}}
.note .v{{font:500 italic 25px/1.2 Corm;color:var(--ink);white-space:nowrap}}
svg.lines{{position:absolute;inset:0;z-index:3}}
svg.lines polyline{{fill:none;stroke:#8C7B6E;stroke-width:1}}
svg.lines .ring{{fill:#fff}} svg.lines .dot{{fill:var(--ink)}}
.foot{{position:absolute;left:60px;right:60px;bottom:44px;display:flex;justify-content:space-between;align-items:flex-end}}
.pal .lbl{{font-size:11px;color:var(--muted);margin-bottom:10px}}
.pal .row{{display:flex;gap:14px}}
.sw{{display:flex;flex-direction:column;align-items:center;gap:7px;width:58px}}
.sw i{{width:34px;height:34px;border-radius:50%;border:2.5px solid #fff;box-shadow:0 1px 3px rgba(60,40,30,.18)}}
.sw span{{font-size:9.5px;letter-spacing:.18em;white-space:nowrap;margin-right:-.18em}}
.num{{display:flex;align-items:baseline;gap:12px;line-height:1}}
.num .lbl{{font-size:11px;color:var(--muted)}}
.num .n{{font:300 italic 86px/0.8 Corm}}
</style>
<div class="frame"></div>
<div class="abs caps" style="top:48px;left:60px">The Weekly Edit</div>
<div class="abs caps" style="top:48px;right:60px;color:var(--muted)">{n} / {len(LOOKS):02d}</div>
<div class="hair" style="top:82px;left:60px;right:60px"></div>
{arch_div(ARCH['left'], ARCH['width'], ARCH['top'], FLOOR)}
<div class="hair" style="top:{FLOOR}px;left:60px;right:60px"></div>
{img}
<svg class="lines" width="1080" height="1350">{''.join(svg)}</svg>
{''.join(notes)}
<div class="foot">
 <div class="pal"><div class="lbl caps">The Palette</div><div class="row">{swatches}</div></div>
 <div class="num"><span class="lbl caps">Look</span><span class="n">{n}</span></div>
</div>
</body></html>"""


# ---- cover -------------------------------------------------------------------------
COVER = [  # look, figure height (CSS px), centre x, feet y, depth
    ("02", 690, 160, 1196, 1),
    ("04", 690, 920, 1196, 1),
    ("05", 800, 338, 1238, 2),
    ("03", 800, 742, 1238, 2),
    ("01", 930, 540, 1282, 3),
]


def cover_html(metas):
    imgs = [fig_img(f"cover-{n}.png", metas[n], cx, feet, z)[0] for n, h, cx, feet, z in COVER]
    return HEAD + f"""
<style>
.title{{position:absolute;left:0;right:0;top:62px;text-align:center;line-height:1}}
.title .a{{font:300 italic 196px/0.9 Corm;letter-spacing:-.01em}}
.title .b{{font:400 30px Jost;letter-spacing:.62em;margin-right:-.62em;text-transform:uppercase;margin-top:44px}}
</style>
<div class="frame"></div>
<div class="title"><div class="a">Outfit</div><div class="b">Inspirations</div></div>
<div class="hair" style="top:322px;left:60px;width:170px"></div>
<div class="hair" style="top:322px;right:60px;width:170px"></div>
{arch_div(190, 700, 380, 1290)}
<div class="hair" style="top:1290px;left:60px;right:60px"></div>
{''.join(imgs)}
</body></html>"""


def shoot(html_name, out_png):
    subprocess.run(["node", str(ROOT / "shot.js"), str(BUILD / html_name), str(out_png),
                    "1080", "1350", "2"], check=True)
    im = Image.open(out_png).convert("RGB")
    im.save(out_png, optimize=True)
    im.save(out_png.with_suffix(".jpg"), quality=95, subsampling=0)
    small = OUT / "1080x1350"
    small.mkdir(exist_ok=True)
    im.resize((1080, 1350), Image.LANCZOS).save(small / (out_png.stem + ".jpg"), quality=95, subsampling=0)


def main(only=None):
    BUILD.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    paper()
    cfgs = {n: figures.load_look(n) for n in LOOKS}
    target = skin_target(list(cfgs.values()))

    for n in (only or LOOKS):
        cfg = cfgs[n]
        meta = figures.render_layer(cfg, target, FIG_H * 2, BUILD / f"look-{n}.png")
        (BUILD / f"look-{n}.html").write_text(slide_html(cfg, meta, f"look-{n}.png"))
        shoot(f"look-{n}.html", OUT / f"eman-reyad-{int(n) + 1:02d}-look-{n}.png")
        print("slide", n)

    if not only:
        metas = {n: figures.render_layer(cfgs[n], target, h * 2, BUILD / f"cover-{n}.png")
                 for n, h, *_ in COVER}
        (BUILD / "cover.html").write_text(cover_html(metas))
        shoot("cover.html", OUT / "eman-reyad-01-cover.png")
        print("cover")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
