#!/usr/bin/env python3
"""Build the full carousel: cover + one slide per look (4:5).

    python3 build.py            # everything
    python3 build.py 03         # one look slide (cover is skipped)

Figure layers come from figures.py; pages are laid out in HTML/CSS (proper
Arabic shaping) and exported with headless Chromium at 2160x2700.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

import enhance
import figures

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
OUT = ROOT / "output"
LOOKS = ["01", "02", "03", "04", "05"]
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
ORDINAL = {"01": "الأولى", "02": "الثانية", "03": "الثالثة", "04": "الرابعة", "05": "الخامسة"}

# slide geometry, CSS px (rendered at 2x)
FIG_H = 965
FEET = 1196
FLOOR = 1212
ARCH = dict(left=310, width=460, top=318)
COL_IN_LEFT, COL_IN_RIGHT = 286, 794


def ar(n):
    return str(n).translate(AR_DIGITS)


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


HEAD = """<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8"><style>
@font-face{font-family:Reem;font-weight:700;src:url(../fonts/reem-kufi-arabic-700-normal.woff2)}
@font-face{font-family:Alex;font-weight:100;src:url(../fonts/alexandria-arabic-100-normal.woff2)}
@font-face{font-family:Alex;font-weight:200;src:url(../fonts/alexandria-arabic-200-normal.woff2)}
@font-face{font-family:Alex;font-weight:300;src:url(../fonts/alexandria-arabic-300-normal.woff2)}
@font-face{font-family:Alex;font-weight:500;src:url(../fonts/alexandria-arabic-500-normal.woff2)}
:root{--ink:#2E2428;--muted:#7D6E62;--hair:#BEB0A0;--arch:#E3D9CC;--line:#FAF7F2}
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;position:relative;overflow:hidden;color:var(--ink);
 font-family:Alex;background:#EFE9E1 url(paper.png) 0 0/1080px 1350px}
.abs{position:absolute}
.frame{position:absolute;inset:30px;border:1px solid var(--hair)}
.hair{position:absolute;height:1px;background:var(--hair)}
/* name lockup: bold kufi + hairline sans */
.mast{position:absolute;left:0;right:0;display:flex;justify-content:center;align-items:baseline;line-height:1;white-space:nowrap}
.mast .b{font-family:Reem;font-weight:700}
.mast .t{font-family:Alex;font-weight:100}
.arch{position:absolute;background:var(--arch)}
.arch:after{content:'';position:absolute;inset:13px 13px 0 13px;border:1.5px solid var(--line);border-bottom:0}
.fig{position:absolute}
.small{font:500 14px Alex;color:var(--ink)}
.muted{color:var(--muted)}
</style></head><body>
"""


def mast(top, size, gap):
    return (f'<div class="mast" style="top:{top}px;gap:{gap}px">'
            f'<span class="b" style="font-size:{size}px">إيمان</span>'
            f'<span class="t" style="font-size:{size}px">رياض</span></div>')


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


def layout_column(items, lo=262, hi=1150, gap=104):
    items.sort(key=lambda it: it["ay"])
    y = lo
    for it in items:
        it["ty"] = max(it["ay"], y)
        y = it["ty"] + gap
    over = items[-1]["ty"] - hi if items else 0
    if over > 0:
        for it in reversed(items):
            it["ty"] -= over
            nxt = it["ty"] - gap
            prev = [p for p in items if p["ty"] > nxt and p is not it and p["ty"] < it["ty"]]
            if not prev:
                break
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
            ly = it["ty"] + 9
            if side == "left":
                x0, knee = COL_IN_LEFT + 8, a_l + 22
                box = f'left:60px;width:{COL_IN_LEFT - 60}px;text-align:right'
            else:
                x0, knee = COL_IN_RIGHT - 8, a_r - 22
                box = f'left:{COL_IN_RIGHT}px;width:{1020 - COL_IN_RIGHT}px;text-align:left'
            svg.append(f'<polyline points="{x0},{ly} {knee},{ly} {it["ax"]:.1f},{it["ay"]:.1f}" />')
            svg.append(f'<circle cx="{it["ax"]:.1f}" cy="{it["ay"]:.1f}" r="5.5" class="ring"/>'
                       f'<circle cx="{it["ax"]:.1f}" cy="{it["ay"]:.1f}" r="3.6" class="dot"/>')
            notes.append(f'<div class="abs note" style="top:{it["ty"]}px;{box}">'
                         f'<div class="k">{it["title"]}</div><div class="v">{it["text"]}</div></div>')

    swatches = "".join(
        f'<div class="sw"><i style="background:{p["hex"]}"></i><span>{p["name"]}</span></div>'
        for p in cfg["palette"])
    return HEAD + f"""
<style>
.note .k{{font:500 13px Alex;color:var(--muted);margin-bottom:3px}}
.note .v{{font:300 21px/1.4 Alex;color:var(--ink);white-space:nowrap}}
svg.lines{{position:absolute;inset:0;z-index:3}}
svg.lines polyline{{fill:none;stroke:#8C7B6E;stroke-width:1}}
svg.lines .ring{{fill:#fff}} svg.lines .dot{{fill:var(--ink)}}
.foot{{position:absolute;left:60px;right:60px;bottom:46px;display:flex;justify-content:space-between;align-items:flex-end}}
.pal .lbl{{font:500 13px Alex;color:var(--muted);margin-bottom:9px}}
.pal .row{{display:flex;gap:16px}}
.sw{{display:flex;flex-direction:column;align-items:center;gap:6px;width:48px}}
.sw i{{width:34px;height:34px;border-radius:50%;border:2.5px solid #fff;box-shadow:0 1px 3px rgba(60,40,30,.18)}}
.sw span{{font:300 12px Alex;color:var(--ink);white-space:nowrap}}
.num{{text-align:left;line-height:1}}
.num .lbl{{font:500 13px Alex;color:var(--muted)}}
.num .n{{font:700 46px Reem;line-height:1.1;margin-top:4px}}
</style>
<div class="frame"></div>
<div class="abs small" style="top:46px;right:60px">إطلالات الأسبوع</div>
<div class="abs small muted" style="top:46px;left:60px">{ar(int(n))} من {ar(len(LOOKS))}</div>
<div class="hair" style="top:82px;left:60px;right:60px"></div>
{mast(92, 112, 20)}
{arch_div(ARCH['left'], ARCH['width'], ARCH['top'], FLOOR)}
<div class="hair" style="top:{FLOOR}px;left:60px;right:60px"></div>
{img}
<svg class="lines" width="1080" height="1350">{''.join(svg)}</svg>
{''.join(notes)}
<div class="foot">
 <div class="pal"><div class="lbl">لوحة الألوان</div><div class="row">{swatches}</div></div>
 <div class="num"><div class="lbl">الإطلالة</div><div class="n">{ORDINAL[n]}</div></div>
</div>
</body></html>"""


# ---- cover -------------------------------------------------------------------------
COVER = [  # look, figure height (CSS px), centre x, feet y, depth
    ("02", 640, 158, 1098, 1),
    ("04", 640, 922, 1098, 1),
    ("05", 742, 336, 1134, 2),
    ("03", 742, 744, 1134, 2),
    ("01", 868, 540, 1172, 3),
]


def cover_html(metas):
    imgs = []
    for n, h, cx, feet, z in COVER:
        img, _, _ = fig_img(f"cover-{n}.png", metas[n], cx, feet, z)
        imgs.append(img)
    return HEAD + f"""
<style>
.head{{position:absolute;right:60px;bottom:52px;text-align:right}}
.head .h{{font:700 60px/1 Reem;color:var(--ink)}}
.head .s{{font:300 19px Alex;color:var(--muted);margin-top:12px}}
.swipe{{position:absolute;left:60px;bottom:58px;font:500 15px Alex;color:var(--ink);display:flex;align-items:center;gap:10px}}
.swipe b{{font:200 26px Alex}}
.ring{{position:absolute;border:1px solid var(--hair);border-radius:50%}}
</style>
<div class="frame"></div>
{mast(62, 196, 30)}
<div class="hair" style="top:322px;left:60px;width:150px"></div>
<div class="hair" style="top:322px;right:60px;width:150px"></div>
{arch_div(170, 740, 352, 1196)}
<div class="hair" style="top:1196px;left:60px;right:60px"></div>
{''.join(imgs)}
<div class="head"><div class="h">إطلالات الأسبوع</div><div class="s">خمس إطلالات بتوقيع الأناقة</div></div>
<div class="swipe"><b>←</b> اسحبي للتفاصيل</div>
</body></html>"""


def shoot(html_name, out_png):
    subprocess.run(["node", str(ROOT / "shot.js"), str(BUILD / html_name), str(out_png),
                    "1080", "1350", "2"], check=True)
    im = Image.open(out_png).convert("RGB")
    im.save(out_png, optimize=True)
    im.save(out_png.with_suffix(".jpg"), quality=95, subsampling=0)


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
        metas = {}
        for n, h, *_ in COVER:
            metas[n] = figures.render_layer(cfgs[n], target, h * 2, BUILD / f"cover-{n}.png",
                                            outline=figures.OUTLINE)
        (BUILD / "cover.html").write_text(cover_html(metas))
        shoot("cover.html", OUT / "eman-reyad-01-cover.png")
        print("cover")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
