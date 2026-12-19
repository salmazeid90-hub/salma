#!/usr/bin/env python3
"""The Weekly Style Diary, 'pop' issue: colour, big type and handwritten notes.

Same people-first rules as the other issues: natural proportions, the photo
untouched apart from background removal, gentle grading and upscaling. Only the
page around her gets louder.

    python3 pop.py all            # cover + five looks of week 03
    python3 pop.py cover 11 13    # some of them
"""
import math
import sys

import build as B
import prep

WEEK, LOOKS, HERO = "03", ["11", "12", "13", "14", "15"], "13"
OUT = B.OUT / "week-03"
PREFIX = "style-diary-w03"
INK = "#1E1A1B"

CSS = """<style>
@font-face{font-family:Hand;font-weight:500;src:url(../fonts/caveat-latin-500-normal.woff2)}
@font-face{font-family:Hand;font-weight:700;src:url(../fonts/caveat-latin-700-normal.woff2)}
body{background:var(--bg)}
.grain{position:absolute;inset:0;background:url(paper.png) 0 0/1080px 1350px;mix-blend-mode:multiply;opacity:.55;z-index:0}
.big{position:absolute;left:0;right:0;text-align:center;line-height:1;font:500 300px/1 Bod;letter-spacing:-.02em;white-space:nowrap;z-index:1}
.script{position:absolute;font:700 58px/1 Hand;white-space:nowrap;z-index:5}
.note{position:absolute;font:500 31px/1.05 Hand;color:var(--ink);white-space:nowrap;z-index:6}
.pol{position:absolute;background:#fff;padding:9px 9px 40px;box-shadow:0 3px 4px rgba(0,0,0,.10),0 16px 30px rgba(0,0,0,.20);z-index:4}
.pol img{display:block;width:100%;height:100%;object-fit:cover}
.pol b{position:absolute;left:0;right:0;bottom:7px;text-align:center;font:500 25px/1 Hand;color:#2a2526}
.tape{position:absolute;width:96px;height:28px;left:50%;top:-14px;margin-left:-48px;opacity:.82;
 box-shadow:0 1px 2px rgba(0,0,0,.08)}
.tag{position:absolute;width:250px;background:#FFFDF8;padding:40px 16px 14px;z-index:5;
 clip-path:polygon(22px 0,calc(100% - 22px) 0,100% 22px,100% 100%,0 100%,0 22px);
 filter:drop-shadow(0 10px 16px rgba(0,0,0,.18))}
.tag:before{content:"";position:absolute;left:50%;top:13px;width:14px;height:14px;margin-left:-7px;border-radius:50%;
 background:var(--bg);box-shadow:inset 0 1px 2px rgba(0,0,0,.35)}
.tag .h{font:500 10px Jost;letter-spacing:.34em;text-transform:uppercase;text-align:center;margin-bottom:8px}
.tag .r{display:grid;grid-template-columns:68px 1fr;align-items:center;padding:4px 0;border-top:1px dashed #d8cfc4}
.tag .r span{font:500 8.5px/1 Jost;letter-spacing:.22em;text-transform:uppercase;color:#8A7F76}
.tag .r i{font:400 italic 15px/1.1 Bod;text-align:right;white-space:nowrap}
.tag .pal{display:flex;justify-content:space-between;margin-top:10px;padding-top:9px;border-top:1px solid #d8cfc4}
.tag .pal div{display:flex;flex-direction:column;align-items:center;gap:4px}
.tag .pal i{width:30px;height:30px;border-radius:50%;box-shadow:inset 0 0 0 1px rgba(0,0,0,.08)}
.tag .pal span{font:500 6.5px Jost;letter-spacing:.06em;color:#6d645c}
.dots{position:absolute;display:flex;z-index:5}
.dot{display:flex;flex-direction:column;align-items:center;width:48px;margin-right:2px}
.dot i{width:46px;height:46px;border-radius:50%;border:3px solid #FFFDF8;box-shadow:0 3px 6px rgba(0,0,0,.18)}
.dot span{font:500 7.5px Jost;letter-spacing:.12em;margin-top:4px;color:var(--ink)}
.pill{position:absolute;right:60px;top:36px;padding:7px 14px 6px;border:1.2px solid var(--ink);border-radius:20px;
 font:500 10.5px Jost;letter-spacing:.3em;text-transform:uppercase;z-index:6}
</style>
<script>
// Fit each .fit element to its data-w width (the big words), after fonts load.
document.fonts.load('500 300px Bod').then(() => document.querySelectorAll('.fit').forEach(e => {
  const s = e.querySelector('span');
  const fit = parseFloat(getComputedStyle(e).fontSize) * (+e.dataset.w) / s.getBoundingClientRect().width;
  e.style.fontSize = Math.min(fit, +(e.dataset.max || 1e9)) + 'px';
}));
</script>"""


def arrow(x0, y0, x1, y1, bend=0.22, col=INK, short=10):
    """Hand-drawn style curved arrow from (x0,y0) to just short of (x1,y1)."""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1
    x1, y1 = x1 - dx / L * short, y1 - dy / L * short
    cx, cy = (x0 + x1) / 2 - dy * bend, (y0 + y1) / 2 + dx * bend
    tx, ty = x1 - cx, y1 - cy  # tangent at the end
    a = math.atan2(ty, tx)
    h = [(x1 - 15 * math.cos(a + s), y1 - 15 * math.sin(a + s)) for s in (0.45, -0.45)]
    return (f'<path d="M{x0:.1f},{y0:.1f} Q{cx:.1f},{cy:.1f} {x1:.1f},{y1:.1f}" fill="none"/>'
            f'<path d="M{h[0][0]:.1f},{h[0][1]:.1f} L{x1:.1f},{y1:.1f} L{h[1][0]:.1f},{h[1][1]:.1f}" fill="none"/>')


def spark(p):
    return '' if not p else sparkle(*p, 16) + sparkle(*[v - 34 for v in p], 9)


def sparkle(x, y, s=18, col=INK):
    return (f'<path d="M{x},{y - s} C{x + s * .12},{y - s * .12} {x + s * .12},{y - s * .12} {x + s},{y} '
            f'C{x + s * .12},{y + s * .12} {x + s * .12},{y + s * .12} {x},{y + s} '
            f'C{x - s * .12},{y + s * .12} {x - s * .12},{y + s * .12} {x - s},{y} '
            f'C{x - s * .12},{y - s * .12} {x - s * .12},{y - s * .12} {x},{y - s}Z" fill="{col}" stroke="none"/>')


def slide(cfg, g, pal):
    n, f = cfg["number"], cfg["fig"]
    H, CX, FEET = f["h"], f["cx"], f["feet"]
    svg = []
    notes = []
    for nt in cfg["notes"]:
        x, y = nt["at"]
        w = len(nt["text"]) * 13.2  # Caveat 31px: about 13 px per character
        tx, ty = B.pt(g, H, CX, FEET, *nt["point"])
        sx = x + w + 8 if tx > x + w else x - 8   # start beside the text, on the target's side
        sy = y + 18
        if x <= tx <= x + w:  # target straight below/above: start under the text
            sx, sy = x + w / 2, y + 40
        svg.append(arrow(sx, sy, tx, ty, nt.get("bend", 0.22 if tx > sx else -0.22)))
        notes.append(f'<div class="note" style="left:{x}px;top:{y}px">{nt["text"]}</div>')
    pols = []
    for i, d in enumerate(cfg["details"], 1):
        pols.append(f'<div class="pol" style="left:{d["x"]}px;top:{d["y"]}px;width:{d["w"] + 18}px;height:{d["h"] + 49}px;'
                    f'transform:rotate({d["rot"]}deg)"><img src="detail-{n}-{i}.jpg">'
                    f'<b>{d["caption"]}</b><i class="tape" style="background:{d["tape"]};transform:rotate({-d["rot"] * 1.6 + (6 if i == 1 else -5)}deg)"></i></div>')
    rows = "".join(f'<div class="r"><span>{k}</span><i>{v}</i></div>' for k, v in cfg["credits"])
    t = cfg["tag"]
    dots = "".join(f'<div><i style="background:{c}"></i><span>{c}</span></div>' for _, c in pal)
    big_top = cfg.get("big_top", 92)
    sc = cfg.get("script_at", [640, 330, -7])
    return B.HEAD + CSS + f"""
<style>:root{{--bg:{cfg['bg']};--ink:{INK}}}</style>
<div class="grain"></div>
{B.MARKS}
<div class="abs" style="left:60px;top:40px;line-height:1;white-space:nowrap;z-index:6">{B.nameplate(22, '.12em')}</div>
<div class="pill">Week {WEEK} · Look {cfg['label']} / 05</div>
<div class="big fit" data-w="{cfg.get('big_w', 1000)}" data-max="172" style="top:{big_top}px;color:{cfg['big_col']}"><span>{cfg['big']}</span></div>
{B.figure(f"cut-{n}.png", g, H, CX, FEET, z=3)}
<div class="script" style="{'right' if len(sc) > 3 else 'left'}:{sc[0]}px;top:{sc[1]}px;text-align:{'right' if len(sc) > 3 else 'left'};color:{cfg['script_col']};transform:rotate({sc[2]}deg)">{cfg['script'].replace('|', '<br>')}</div>
<svg class="abs" style="left:0;top:0;z-index:5;overflow:visible" width="1080" height="1350">
<g stroke="#FFF8EE" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round" opacity=".55">{''.join(svg)}</g>
<g stroke="{INK}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">{''.join(svg)}</g>
{spark(cfg.get('spark', [1000, 150]))}</svg>
{''.join(notes)}{''.join(pols)}
<div class="tag" style="left:{t['x']}px;top:{t['y']}px;transform:rotate({t['rot']}deg)"><div class="h">On Eman</div>{rows}<div class="pal">{dots}</div></div>
</body></html>"""


def cover(geo, cfgs):
    order = LOOKS
    W = 1080 / len(order)
    strips, figs, nums = [], [], []
    for i, n in enumerate(order):
        c = cfgs[n]
        x0, x1 = (0 if i == 0 else 40 + i * 200), (1080 if i == len(order) - 1 else 240 + i * 200)
        strips.append(f'<div class="abs" style="left:{x0}px;top:470px;width:{x1 - x0 + .5}px;bottom:0;background:{c["bg"]}"></div>')
        cx = 140 + i * 200
        figs.append(B.figure(f"cut-{n}.png", geo[n], 720, cx, 1262, z=3 + (i % 2)))
        nums.append(f'<div class="abs" style="left:{140 + i * 200 - 17}px;top:1282px;width:34px;height:34px;border-radius:50%;'
                    f'background:#FFFDF8;font:500 13px/34px Jost;letter-spacing:.06em;text-align:center;z-index:6">{c["label"]}</div>')
    return B.HEAD + CSS + f"""
<style>:root{{--bg:#F4F0EA;--ink:{INK}}} body{{background:#F4F0EA}}</style>
{''.join(strips)}
<div class="grain"></div>
{B.MARKS}
<div class="abs caps" style="left:60px;top:40px;z-index:6">Outfit Inspirations</div>
<div class="pill">Week {WEEK}</div>
<div class="abs" style="left:0;right:0;top:70px;text-align:center;line-height:1;white-space:nowrap;z-index:6">{B.nameplate(96)}</div>
<div class="abs" style="left:60px;right:60px;top:186px;height:3px;border-top:1px solid {INK};border-bottom:.5px solid {INK};z-index:6"></div>
<div class="abs" style="left:0;right:0;top:212px;text-align:center;white-space:nowrap;z-index:2;line-height:.9">
 <span style="font:400 italic 74px Bod">The Weekly </span><span style="font:500 128px Bod;letter-spacing:-.02em">Style Edit</span></div>
<div class="script" style="left:0;right:0;text-align:center;top:392px;color:#C8402A;font-size:56px;transform:rotate(-3deg);z-index:7">five looks, five moods!</div>
{''.join(figs)}{''.join(nums)}
<svg class="abs" style="left:0;top:0;z-index:7" width="1080" height="1350">{sparkle(836, 404, 13, '#C8402A')}{sparkle(860, 382, 8, '#C8402A')}</svg>
</body></html>"""


def main(what):
    B.BUILD.mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    B.paper()
    cfgs = {n: prep.load(n) for n in LOOKS}
    target = prep.skin_target(list(cfgs.values()))  # the series grade, cached from week 01
    geo = {n: prep.cutout(cfgs[n], target, B.BUILD / f"cut-{n}.png") for n in LOOKS}
    if "all" in what:
        what = ["cover"] + LOOKS
    if "cover" in what:
        (B.BUILD / f"cover-w{WEEK}.html").write_text(cover(geo, cfgs))
        B.shoot(f"cover-w{WEEK}", OUT / f"{PREFIX}-00-cover.png")
    for n in [w for w in what if w in LOOKS]:
        cfg = cfgs[n]
        for i, d in enumerate(cfg["details"], 1):
            prep.crop(cfg, target, d["box"], B.BUILD / f"detail-{n}-{i}.jpg")
        (B.BUILD / f"look-{n}.html").write_text(slide(cfg, geo[n], prep.named_palette(cfg)))
        B.shoot(f"look-{n}", OUT / f"{PREFIX}-{cfg['label']}-look.png")


if __name__ == "__main__":
    main(sys.argv[1:] or ["all"])
