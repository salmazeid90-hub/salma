#!/usr/bin/env python3
"""The Weekly Style Diary: cover + outfit slides (4:5, 2160x2700).

    python3 build.py cover 05     # what to build
"""
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

import prep

HERE = prep.HERE
BUILD, OUT = HERE / "build", HERE / "output"
SHOT = HERE.parent / "shot.js"
LOOKS = ["01", "02", "03", "04", "05"]


def paper():
    p = BUILD / "paper.png"
    if p.exists():
        return
    W, H = 2160, 2700
    rng = np.random.default_rng(21)
    base = np.ones((H, W, 3), np.float32) * np.array([244, 240, 234], np.float32)
    grain = nd.gaussian_filter(rng.normal(0, 1, (H, W)).astype(np.float32), 0.7) * 4.0
    fib = nd.gaussian_filter(rng.normal(0, 1, (H // 3, W // 3)).astype(np.float32), 9) * 9
    fib = np.asarray(Image.fromarray(fib).resize((W, H), Image.BICUBIC))
    base += (grain + fib)[..., None]
    Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).save(p)


def tint(hexc, amount):
    """Mix a colour toward the paper tone (amount 0 = paper, 1 = colour)."""
    c = np.array([int(hexc[i:i + 2], 16) for i in (1, 3, 5)], float)
    p = np.array([244, 240, 234], float)
    return "#%02X%02X%02X" % tuple(int(v) for v in p + (c - p) * amount)


HEAD = """<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
@font-face{font-family:Bod;font-weight:400;src:url(../fonts/bodoni-moda-latin-400-normal.woff2)}
@font-face{font-family:Bod;font-weight:500;src:url(../fonts/bodoni-moda-latin-500-normal.woff2)}
@font-face{font-family:Bod;font-style:italic;font-weight:400;src:url(../fonts/bodoni-moda-latin-400-italic.woff2)}
@font-face{font-family:Bod;font-style:italic;font-weight:500;src:url(../fonts/bodoni-moda-latin-500-italic.woff2)}
@font-face{font-family:Jost;font-weight:300;src:url(../fonts/jost-latin-300-normal.woff2)}
@font-face{font-family:Jost;font-weight:400;src:url(../fonts/jost-latin-400-normal.woff2)}
@font-face{font-family:Jost;font-weight:500;src:url(../fonts/jost-latin-500-normal.woff2)}
:root{--ink:#1E1A1B;--muted:#8A7F76;--hair:#CFC6BB}
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;position:relative;overflow:hidden;color:var(--ink);font-family:Jost;
 background:#F4F0EA url(paper.png) 0 0/1080px 1350px}
.abs{position:absolute}
.caps{font:500 11px Jost;letter-spacing:.34em;text-transform:uppercase}
.it{font-family:Bod;font-style:italic}
.fig{position:absolute;filter:drop-shadow(9px 12px 14px rgba(45,32,26,.20))}
.ground{position:absolute;height:22px;border-radius:50%;
 background:radial-gradient(closest-side,rgba(45,32,26,.28),rgba(45,32,26,0))}
.mark{position:absolute;width:18px;height:18px;border-color:var(--ink);border-style:solid;opacity:.55}
.photo{position:absolute;background:#fff;padding:7px;box-shadow:0 2px 3px rgba(40,30,25,.10),0 12px 24px rgba(40,30,25,.14)}
.photo img{display:block;width:100%;height:100%;object-fit:cover}
</style></head><body>
"""

MARKS = """<div class="mark" style="left:26px;top:26px;border-width:1px 0 0 1px"></div>
<div class="mark" style="right:26px;top:26px;border-width:1px 1px 0 0"></div>
<div class="mark" style="left:26px;bottom:26px;border-width:0 0 1px 1px"></div>
<div class="mark" style="right:26px;bottom:26px;border-width:0 1px 1px 0"></div>"""


def nameplate(size, track=".06em"):
    return (f'<span class="it" style="font-size:{size}px;font-weight:400">Eman</span>'
            f'<span style="font:500 {size}px Bod;letter-spacing:{track};margin-left:.18em">REYAD</span>')


def figure(src, g, height, cx, feet, z=2, ground=True):
    """Place a cut-out by its feet at natural proportions."""
    s = height / g["h"]
    w = g["w"] * s
    left = cx - g["feet_x"] * prep.K * s
    top = feet - height
    html = (f'<img class="fig" src="{src}" style="left:{left:.1f}px;top:{top:.1f}px;'
            f'width:{w:.1f}px;height:{height:.1f}px;z-index:{z}">')
    if ground:
        html = (f'<div class="ground" style="left:{cx - w * .42:.1f}px;width:{w * .84:.1f}px;'
                f'top:{feet - 12:.1f}px;z-index:{z}"></div>') + html
    return html


# ---- cover --------------------------------------------------------------------------
def cover_html(geo, keys):
    hero = "03"
    grid = [("01", 624, 556), ("02", 830, 556), ("04", 624, 904), ("05", 830, 904)]
    cw, ch = 190, 332
    cards = []
    for n, x, y in grid:
        cards.append(f'<div class="abs" style="left:{x}px;top:{y}px;width:{cw}px;height:{ch}px;'
                     f'background:{tint(keys[n], .30)}"></div>')
        cards.append(figure(f"cut-{n}.png", geo[n], 346, x + cw / 2, y + ch - 10, z=3, ground=False))
        cards.append(f'<div class="abs it" style="left:{x + 10}px;top:{y + 8}px;font-size:17px;z-index:4">{n}</div>')
    return HEAD + f"""
<style>
.mast{{position:absolute;left:0;right:0;top:66px;text-align:center;line-height:1;white-space:nowrap}}
.rule{{position:absolute;left:60px;right:60px;height:3px;border-top:1px solid var(--ink);border-bottom:.5px solid var(--ink)}}
.head{{position:absolute;left:622px;top:220px;width:410px;line-height:.86}}
.head .a{{font:400 italic 58px Bod;display:block;margin-bottom:6px}}
.head .b{{font:500 132px Bod;letter-spacing:-.02em;display:block}}
.head .c{{font:400 italic 132px Bod;display:block;margin-left:118px;margin-top:-4px}}
</style>
{MARKS}
<div class="abs caps" style="left:60px;top:40px">Outfit Inspirations</div>
<div class="abs caps" style="right:60px;top:40px">Five looks · one week</div>
<div class="mast">{nameplate(104)}</div>
<div class="rule" style="top:196px"></div>
<div class="abs" style="left:60px;top:330px;width:540px;height:912px;background:{tint(keys[hero], .34)}"></div>
<div class="abs it" style="left:76px;top:342px;font-size:20px;z-index:4">{hero}</div>
{figure(f"cut-{hero}.png", geo[hero], 975, 330, 1232, z=3, ground=False)}
<div class="abs it" style="left:626px;top:214px;font-size:58px;line-height:1">The Weekly</div>
<div class="abs" style="left:620px;top:266px;font:500 132px/1 Bod;letter-spacing:-.02em">Style</div>
<div class="abs it" style="left:752px;top:384px;font-size:132px;line-height:1">Edit</div>
<div class="abs" style="left:626px;top:540px;width:120px;height:1px;background:var(--ink)"></div>
{''.join(cards)}
<div class="abs caps" style="left:60px;top:1268px;color:var(--muted)">The style diary</div>
<div class="abs caps" style="right:60px;top:1268px;color:var(--muted)">Swipe for each look →</div>
</body></html>"""


# ---- outfit slide ----------------------------------------------------------------------
def slide_html(cfg, g, pal, key):
    n = cfg["number"]
    panel = tint(key, .40)
    d1, d2 = cfg["details"]
    credits = "".join(f'<div class="cr"><span class="caps">{k}</span><span class="it">{v}</span></div>'
                      for k, v in cfg["credits"])
    chips = "".join(f'<div class="chip"><i style="background:{c}"></i><b>{name}</b><span>{c}</span></div>'
                    for name, c in pal)
    return HEAD + f"""
<style>
.title{{position:absolute;left:548px;top:104px;font:400 italic 128px/0.92 Bod;letter-spacing:-.02em;z-index:5;white-space:nowrap}}
.title span{{display:block}} .title span+span{{margin-left:96px}}
.cap{{position:absolute;font:400 italic 17px Bod;color:var(--ink);z-index:6}}
.cap em{{font:500 10px Jost;letter-spacing:.3em;font-style:normal;color:var(--muted);margin-right:8px}}
.credits{{position:absolute;left:612px;top:894px;width:410px}}
.credits .h{{margin-bottom:12px}}
.cr{{display:flex;align-items:baseline;gap:12px;padding:3px 0 4px;border-bottom:1px solid var(--hair)}}
.cr .caps{{width:92px;font-size:9.5px;letter-spacing:.28em;color:var(--muted)}}
.cr .it{{font-size:18px}}
.chips{{position:absolute;left:612px;top:1200px;display:flex;gap:9px}}
.chip{{display:flex;flex-direction:column;gap:5px}}
.chip i{{width:74px;height:50px;display:block;box-shadow:inset 0 0 0 1px rgba(0,0,0,.06)}}
.chip b{{font:500 9px Jost;letter-spacing:.2em;text-transform:uppercase;white-space:nowrap}}
.chip span{{font:400 9px Jost;letter-spacing:.14em;color:var(--muted)}}
</style>
{MARKS}
<div class="abs" style="left:0;top:118px;width:560px;height:1232px;background:{panel}"></div>
<div class="abs" style="left:60px;top:40px;line-height:1;white-space:nowrap">{nameplate(22, '.12em')}</div>
<div class="abs caps" style="right:60px;top:44px">Look {n} / {len(LOOKS):02d}</div>
<div class="abs" style="left:60px;right:60px;top:78px;height:1px;background:var(--hair)"></div>
{figure(f"cut-{n}.png", g, 1120, 300, 1262, z=3)}
<div class="title"><span>{cfg['title'][0]}</span><span>{cfg['title'][1]}</span></div>
<div class="photo" style="left:612px;top:420px;width:236px;height:236px;transform:rotate(-1.6deg);z-index:4">
 <img src="detail-{n}-1.jpg"></div>
<div class="cap" style="left:614px;top:672px"><em>I.</em>{d1['caption']}</div>
<div class="photo" style="left:790px;top:520px;width:232px;height:298px;transform:rotate(1.2deg);z-index:5">
 <img src="detail-{n}-2.jpg"></div>
<div class="cap" style="left:792px;top:834px"><em>II.</em>{d2['caption']}</div>
<div class="credits"><div class="h caps">On Eman</div>{credits}</div>
<div class="chips">{chips}</div>
</body></html>"""


def shoot(name, out):
    subprocess.run(["node", str(SHOT), str(BUILD / f"{name}.html"), str(out), "1080", "1350", "2"], check=True)
    im = Image.open(out).convert("RGB")
    im.save(out, optimize=True)
    im.save(out.with_suffix(".jpg"), quality=95, subsampling=0)
    (OUT / "1080x1350").mkdir(exist_ok=True)
    im.resize((1080, 1350), Image.LANCZOS).save(OUT / "1080x1350" / (out.stem + ".jpg"), quality=95, subsampling=0)


def main(what):
    BUILD.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    paper()
    cfgs = {n: prep.load(n) for n in LOOKS}
    target = prep.skin_target(list(cfgs.values()))
    geo = {n: prep.cutout(cfgs[n], target, BUILD / f"cut-{n}.png") for n in LOOKS}
    keys = {n: prep.region_colour(cfgs[n], cfgs[n]["key"]) for n in LOOKS}
    if "cover" in what:
        (BUILD / "cover.html").write_text(cover_html(geo, keys))
        shoot("cover", OUT / "style-diary-00-cover.png")
    for n in [w for w in what if w in LOOKS]:
        cfg = cfgs[n]
        for i, d in enumerate(cfg["details"], 1):
            prep.crop(cfg, target, d["box"], BUILD / f"detail-{n}-{i}.jpg")
        (BUILD / f"look-{n}.html").write_text(slide_html(cfg, geo[n], prep.named_palette(cfg), keys[n]))
        shoot(f"look-{n}", OUT / f"style-diary-{n}-look.png")


if __name__ == "__main__":
    main(sys.argv[1:] or ["cover", "05"])
