#!/usr/bin/env python3
"""The Weekly Style Diary: cover + outfit slides (4:5, 2160x2700).

    python3 build.py cover 05            # week 01: cover + one look
    python3 build.py --week 02 all       # a whole weekly issue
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
# One entry per weekly issue: which photos, which look leads the cover, where files go.
WEEKS = {
    "01": dict(looks=LOOKS, hero="03", out=OUT, prefix="style-diary"),
    "02": dict(looks=["06", "07", "08", "09", "10"], hero="09", out=OUT / "week-02", prefix="style-diary-w02"),
}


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
def cover_html(geo, keys, labels, hero="03", others=("01", "02", "04", "05"), tag="Five looks · one week"):
    grid = [(n, x, y) for n, (x, y) in zip(others, [(624, 556), (830, 556), (624, 904), (830, 904)])]
    cw, ch = 190, 332
    cards = []
    for n, x, y in grid:
        cards.append(f'<div class="abs" style="left:{x}px;top:{y}px;width:{cw}px;height:{ch}px;'
                     f'background:{tint(keys[n], .30)}"></div>')
        cards.append(figure(f"cut-{n}.png", geo[n], 346, x + cw / 2, y + ch - 10, z=3, ground=False))
        cards.append(f'<div class="abs it" style="left:{x + 10}px;top:{y + 8}px;font-size:17px;z-index:4">{labels[n]}</div>')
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
<div class="abs caps" style="right:60px;top:40px">{tag}</div>
<div class="mast">{nameplate(104)}</div>
<div class="rule" style="top:196px"></div>
<div class="abs" style="left:60px;top:330px;width:540px;height:912px;background:{tint(keys[hero], .34)}"></div>
<div class="abs it" style="left:76px;top:342px;font-size:20px;z-index:4">{labels[hero]}</div>
{figure(f"cut-{hero}.png", geo[hero], 975, 330, 1232, z=3, ground=False)}
<div class="abs it" style="left:626px;top:214px;font-size:58px;line-height:1">The Weekly</div>
<div class="abs" style="left:620px;top:266px;font:500 132px/1 Bod;letter-spacing:-.02em">Style</div>
<div class="abs it" style="left:752px;top:384px;font-size:132px;line-height:1">Edit</div>
<div class="abs" style="left:626px;top:540px;width:120px;height:1px;background:var(--ink)"></div>
{''.join(cards)}
<div class="abs caps" style="left:60px;top:1268px;color:var(--muted)">The style diary</div>
<div class="abs caps" style="right:60px;top:1268px;color:var(--muted)">Swipe for each look →</div>
</body></html>"""


# ---- outfit slides ---------------------------------------------------------------------
# Each look gets its own layout; the header, type and paper keep the series together.
SLIDE_CSS = """<style>
.cap{position:absolute;font:400 italic 17px Bod;color:var(--ink);z-index:6}
.cap em{font:500 10px Jost;letter-spacing:.3em;font-style:normal;color:var(--muted);margin-right:8px}
.cr{display:flex;align-items:baseline;gap:12px;padding:3px 0 4px;border-bottom:1px solid var(--hair)}
.cr .caps{width:92px;flex:none;font-size:9.5px;letter-spacing:.28em;color:var(--muted)}
.cr .it{font-size:18px;white-space:nowrap}
.chip b{font:500 9px Jost;letter-spacing:.2em;text-transform:uppercase;white-space:nowrap}
.chip span{font:400 9px Jost;letter-spacing:.14em;color:var(--muted)}
.chip i{display:block;box-shadow:inset 0 0 0 1px rgba(0,0,0,.06)}
.ttl{position:absolute;line-height:.92;letter-spacing:-.02em;white-space:nowrap;z-index:5}
.ttl .r{font:500 1em/.92 Bod} .ttl .i{font:400 italic 1em/.92 Bod}
</style>"""


def header(cfg):
    label = cfg.get("label", cfg["number"])
    week = f'Week {cfg["week"]} <span style="margin:0 .6em;color:var(--muted)">·</span> ' if cfg.get("week") else ""
    return (f'{MARKS}<div class="abs" style="left:60px;top:40px;line-height:1;white-space:nowrap;z-index:6">'
            f'{nameplate(22, ".12em")}</div><div class="abs caps" style="right:60px;top:44px;z-index:6">'
            f'{week}Look {label} / {len(LOOKS):02d}</div>'
            f'<div class="abs" style="left:60px;right:60px;top:78px;height:1px;background:var(--hair);z-index:6"></div>')


def credits(cfg, left, top, width, label=92, size=18, tight=False):
    lh = "line-height:1.3;padding:2px 0 3px;" if tight else ""
    rows = "".join(f'<div class="cr" style="{lh}"><span class="caps" style="width:{label}px">{k}</span>'
                   f'<span class="it" style="font-size:{size}px">{v}</span></div>' for k, v in cfg["credits"])
    return (f'<div class="abs" style="left:{left}px;top:{top}px;width:{width}px;z-index:5">'
            f'<div class="caps" style="margin-bottom:12px">On Eman</div>{rows}</div>')


def chips_row(pal, left, top, w=74, h=50, gap=9):
    c = "".join(f'<div class="chip" style="display:flex;flex-direction:column;gap:5px">'
                f'<i style="width:{w}px;height:{h}px;background:{c}"></i><b>{nm}</b><span>{c}</span></div>'
                for nm, c in pal)
    return f'<div class="abs" style="left:{left}px;top:{top}px;display:flex;gap:{gap}px;z-index:5">{c}</div>'


def photo(src, left, top, w, h, rot=0, z=4, radius=None):
    r = f"border-radius:{radius};" if radius else ""
    ir = f' style="border-radius:{radius}"' if radius else ""
    return (f'<div class="photo" style="left:{left}px;top:{top}px;width:{w}px;height:{h}px;{r}'
            f'transform:rotate({rot}deg);z-index:{z}"><img src="{src}"{ir}></div>')


def cap(num, text, left, top, width=None):
    w = f"width:{width}px;" if width else "white-space:nowrap;"
    return f'<div class="cap" style="left:{left}px;top:{top}px;{w}"><em>{num}.</em>{text}</div>'


def pt(g, height, cx, feet, xs, ys):
    """Source-pixel point -> page position of a figure placed with figure()."""
    s = height / g["h"] * prep.K
    left = cx - g["feet_x"] * s
    return left + (xs - g["box"][0]) * s, feet - height + (ys - g["box"][1]) * s


def layout_panel(cfg, g, pal, key):
    """Look 05: colour panel bleeding off the left, pasted photos on the right."""
    n, (d1, d2) = cfg["number"], cfg["details"]
    return f"""{header(cfg)}
<div class="abs" style="left:0;top:118px;width:560px;height:1232px;background:{tint(key, .40)}"></div>
{figure(f"cut-{n}.png", g, 1120, 300 + cfg.get("fig_dx", 0), 1262, z=3)}
<div class="ttl" style="left:548px;top:104px;font-size:{cfg.get("title_size", 128)}px"><span class="i" style="display:block">{cfg['title'][0]}</span>
<span class="i" style="display:block;margin-left:96px">{cfg['title'][1]}</span></div>
{photo(f"detail-{n}-1.jpg", 612, 420, 236, 236, -1.6)}{cap("I", d1["caption"], 614, 672)}
{photo(f"detail-{n}-2.jpg", 790, 520, 232, 298, 1.2, z=5)}{cap("II", d2["caption"], 792, 834)}
{credits(cfg, 612, 894, 410)}{chips_row(pal, 612, 1200)}"""


def layout_circle(cfg, g, pal, key):
    """Look 01: figure on the right; a round crop echoes the eyelet rings."""
    n, (d1, d2) = cfg["number"], cfg["details"]
    return f"""{header(cfg)}
<div class="abs" style="left:480px;top:118px;width:600px;height:1232px;background:{tint(key, .42)}"></div>
{figure(f"cut-{n}.png", g, 1130, 775 + cfg.get("fig_dx", 0), 1266, z=3)}
<div class="abs" style="left:128px;top:100px;width:300px;height:300px;border:1px solid var(--ink);border-radius:50%;opacity:.45"></div>
{photo(f"detail-{n}-1.jpg", 72, 112, 286, 286, 0, radius="50%")}{cap("I", d1["caption"], 84, 424)}
{photo(f"detail-{n}-2.jpg", 112, 478, 316, 203, -1.4)}{cap("II", d2["caption"], 116, 706)}
<div class="ttl" style="left:58px;top:772px;font-size:{cfg.get("title_size", 122)}px"><span class="r" style="display:block">{cfg['title'][0]}</span>
<span class="i" style="display:block;margin-left:58px">{cfg['title'][1]}</span></div>
{credits(cfg, 60, 1000, 392, label=86, size=17, tight=True)}{chips_row(pal, 60, 1226, w=70, h=40, gap=8)}"""


def layout_arch(cfg, g, pal, key):
    """Look 02: symmetric arch, title across the top, notes in two side columns."""
    n, (d1, d2) = cfg["number"], cfg["details"]
    stack = "".join(f'<div style="padding:7px 0 8px;border-bottom:1px solid var(--hair)">'
                    f'<div class="caps" style="font-size:9px;letter-spacing:.28em;color:var(--muted)">{k}</div>'
                    f'<div class="it" style="font-size:17px;margin-top:4px;white-space:nowrap">{v}</div></div>'
                    for k, v in cfg["credits"])
    chips = "".join(f'<div class="chip" style="display:flex;align-items:center;gap:12px;margin-bottom:12px">'
                    f'<i style="width:58px;height:42px;background:{c}"></i><div style="display:flex;flex-direction:column;gap:4px">'
                    f'<b>{nm}</b><span>{c}</span></div></div>' for nm, c in pal)
    return f"""{header(cfg)}
<div class="ttl" style="left:0;right:0;top:100px;text-align:center;font-size:150px;z-index:1">
<span class="r">{cfg['title'][0]}</span> <span class="i">{cfg['title'][1]}</span></div>
<div class="abs" style="left:276px;top:262px;width:528px;height:1088px;border-radius:264px 264px 0 0;background:{tint(key, .42)};z-index:2"></div>
<div class="abs" style="left:262px;top:248px;width:556px;height:1102px;border-radius:278px 278px 0 0;border:1px solid var(--ink);border-bottom:0;opacity:.35;z-index:2"></div>
{figure(f"cut-{n}.png", g, 1060, 586 + cfg.get("fig_dx", 0), 1300, z=3)}
{photo(f"detail-{n}-1.jpg", 52, 300, 196, 196, -1.5)}{cap("I", d1["caption"], 54, 516, 200)}
<div class="abs" style="left:52px;top:600px;width:200px;z-index:5"><div class="caps" style="margin-bottom:6px">On Eman</div>{stack}</div>
<div class="abs" style="left:842px;top:300px;z-index:5"><div class="caps" style="margin-bottom:14px">Palette</div>{chips}</div>
{photo(f"detail-{n}-2.jpg", 836, 686, 196, 261, 1.4)}{cap("II", d2["caption"], 838, 972, 200)}"""


def layout_column(cfg, g, pal, key):
    """Look 03: figure stands on the edge of a colour block; notes in a ruled column with leader lines."""
    n, (d1, d2) = cfg["number"], cfg["details"]
    H, CX, FEET = 1100, 370 + cfg.get("fig_dx", 0), 1240
    p1, p2 = (pt(g, H, CX, FEET, *d["point"]) for d in (d1, d2))
    a1, a2 = (770, 360 + 120), (780, 660 + 150)
    lines = "".join(f'<line x1="{p[0]:.1f}" y1="{p[1]:.1f}" x2="{a[0]}" y2="{a[1]}"/>'
                    f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="3.2"/>' for p, a in ((p1, a1), (p2, a2)))
    return f"""{header(cfg)}
<div class="abs" style="left:40px;top:118px;width:680px;height:1122px;background:{tint(key, .38)}"></div>
{figure(f"cut-{n}.png", g, H, CX, FEET, z=3)}
<svg class="abs" style="left:0;top:0;z-index:4" width="1080" height="1350"><g stroke="#1E1A1B" stroke-width="1" fill="#1E1A1B" opacity=".7">{lines}</g></svg>
<div class="ttl" style="left:752px;top:118px;font-size:{cfg.get("title_size", 124)}px"><span class="i" style="display:block;font-size:84px;margin:0 0 4px 6px">{cfg['title'][0]}</span>
<span class="r" style="display:block">{cfg['title'][1]}</span></div>
{photo(f"detail-{n}-1.jpg", 770, 360, 240, 240)}{cap("I", d1["caption"], 772, 618)}
{photo(f"detail-{n}-2.jpg", 780, 660, 230, 303)}{cap("II", d2["caption"], 782, 980)}
{credits(cfg, 772, 1030, 268, label=70, size=16)}
{chips_row(pal, 60, 1256, w=124, h=26, gap=10)}"""


def layout_plate(cfg, g, pal, key):
    """Look 04: one large framed detail plate, figure on a tall strip to the right."""
    n, (d1, d2) = cfg["number"], cfg["details"]
    total = 500
    bar = "".join(f'<div class="chip" style="display:flex;flex-direction:column;gap:5px;width:{total // len(pal)}px">'
                  f'<i style="height:34px;background:{c}"></i><b>{nm}</b><span>{c}</span></div>' for nm, c in pal)
    return f"""{header(cfg)}
<div class="abs" style="left:610px;top:118px;width:410px;height:1144px;background:{tint(key, .34)}"></div>
{figure(f"cut-{n}.png", g, 1124, 815 + cfg.get("fig_dx", 0), 1262, z=3)}
<div class="abs" style="left:72px;top:130px;width:470px;height:588px;border:1px solid var(--ink);opacity:.45"></div>
<div class="abs" style="left:60px;top:118px;width:470px;height:588px;z-index:4;box-shadow:0 14px 28px rgba(40,30,25,.16)">
<img src="detail-{n}-1.jpg" style="width:100%;height:100%;object-fit:cover;display:block"></div>
{cap("I", d1["caption"], 62, 734)}
<div class="ttl" style="left:56px;top:774px;font-size:{cfg.get("title_size", 150)}px"><span class="r">{cfg['title'][0]}</span> <span class="i">{cfg['title'][1]}</span></div>
{credits(cfg, 60, 956, 272, label=74, size=16, tight=True)}
{photo(f"detail-{n}-2.jpg", 356, 984, 176, 122, 2)}{cap("II", d2["caption"], 358, 1126, 176)}
<div class="abs" style="left:60px;top:1202px;display:flex;gap:0;z-index:5">{bar}</div>"""


LAYOUTS = dict(panel=layout_panel, circle=layout_circle, arch=layout_arch, column=layout_column, plate=layout_plate)


def slide_html(cfg, g, pal, key):
    return HEAD + SLIDE_CSS + LAYOUTS[cfg["layout"]](cfg, g, pal, key) + "\n</body></html>"


def shoot(name, out):
    subprocess.run(["node", str(SHOT), str(BUILD / f"{name}.html"), str(out), "1080", "1350", "2"], check=True)
    im = Image.open(out).convert("RGB")
    im.save(out, optimize=True)
    im.save(out.with_suffix(".jpg"), quality=95, subsampling=0)
    small = out.parent / "1080x1350"
    small.mkdir(exist_ok=True)
    im.resize((1080, 1350), Image.LANCZOS).save(small / (out.stem + ".jpg"), quality=95, subsampling=0)


def main(week, what):
    W = WEEKS[week]
    looks, out = W["looks"], W["out"]
    BUILD.mkdir(exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    paper()
    cfgs = {n: prep.load(n) for n in looks}
    target = prep.skin_target(list(cfgs.values()))  # cached from week 01: same grade every week
    geo = {n: prep.cutout(cfgs[n], target, BUILD / f"cut-{n}.png") for n in looks}
    keys = {n: prep.region_colour(cfgs[n], cfgs[n]["key"], cfgs[n].get("key_tone")) for n in looks}
    labels = {n: cfgs[n].get("label", n) for n in looks}
    if "all" in what:
        what = ["cover"] + looks
    if "cover" in what:
        others = [n for n in looks if n != W["hero"]]
        tag = "Five looks · one week" if week == "01" else f"Week {week} · five looks"
        (BUILD / f"cover-w{week}.html").write_text(cover_html(geo, keys, labels, W["hero"], others, tag))
        shoot(f"cover-w{week}", out / f"{W['prefix']}-00-cover.png")
    for n in [w for w in what if w in looks]:
        cfg = cfgs[n]
        for i, d in enumerate(cfg["details"], 1):
            prep.crop(cfg, target, d["box"], BUILD / f"detail-{n}-{i}.jpg")
        (BUILD / f"look-{n}.html").write_text(slide_html(cfg, geo[n], prep.named_palette(cfg), keys[n]))
        shoot(f"look-{n}", out / f"{W['prefix']}-{labels[n]}-look.png")


if __name__ == "__main__":
    args = sys.argv[1:]
    week = "01"
    if args[:1] == ["--week"]:
        week, args = args[1], args[2:]
    main(week, args or ["all"])
