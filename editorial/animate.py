#!/usr/bin/env python3
"""Animate one finished slide into a seamless 5 s loop (4:5 MP4).

    python3 animate.py 01

Only rigid moves of the existing layers: the cutout sways and floats as one
piece (no warping, no face or clothing changes), the arch drifts for parallax
and catches a soft sheen, and the outfit notes draw in and out again so the
first and last frames match.
"""
import json
import shutil
import subprocess
import sys

import numpy as np

import build
import figures

FPS, SECONDS = 30, 5


def anim_html(cfg, meta):
    n = cfg["number"]
    left, top = 540 - meta["cx"] / 2, build.FEET - meta["feet"] / 2
    w, h = meta["w"] / 2, meta["h"] / 2
    anchors = [(left + ax / 2, top + ay / 2) for ax, ay in meta["anchors"]]

    sides = {"left": [], "right": []}
    for i, (ann, (ax, ay)) in enumerate(zip(cfg["annotations"], anchors)):
        sides[ann["side"]].append(dict(ann, ax=ax, ay=ay, i=i))
    notes, data = [], []
    a_l, a_r = build.ARCH["left"], build.ARCH["left"] + build.ARCH["width"]
    for side, items in sides.items():
        build.layout_column(items)
        for it in items:
            ly = it["ty"] + 22
            if side == "left":
                x0, knee, dx = build.COL_IN_LEFT + 10, a_l + 24, -1
                box = f'left:60px;width:{build.COL_IN_LEFT - 60}px;text-align:right'
            else:
                x0, knee, dx = build.COL_IN_RIGHT - 10, a_r - 24, 1
                box = f'left:{build.COL_IN_RIGHT}px;width:{1020 - build.COL_IN_RIGHT}px;text-align:left'
            notes.append(f'<div class="abs note" id="n{it["i"]}" style="top:{it["ty"]}px;{box}">'
                         f'<div class="k caps">{it["title"]}</div><div class="v">{it["text"]}</div></div>')
            data.append(dict(i=it["i"], x0=x0, y=ly, knee=knee, ax=it["ax"], ay=it["ay"], dx=dx))
    # stagger notes top-to-bottom, alternating sides
    data.sort(key=lambda d: d["ay"])
    for order, d in enumerate(data):
        d["order"] = order

    swatches = "".join(
        f'<div class="sw"><i style="background:{p["hex"]}"></i><span class="caps">{p["name"]}</span></div>'
        for p in cfg["palette"])
    r = build.ARCH["width"] / 2
    return build.HEAD + f"""
<style>
.note .k{{font-size:11px;color:var(--muted);letter-spacing:.28em;margin-bottom:5px}}
.note .v{{font:500 italic 25px/1.2 Corm;color:var(--ink);white-space:nowrap}}
.note{{opacity:0;will-change:transform,opacity,filter}}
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
#archwrap{{position:absolute;left:{build.ARCH['left']}px;top:{build.ARCH['top']}px;width:{build.ARCH['width']}px;
  height:{build.FLOOR - build.ARCH['top']}px}}
#archwrap .arch{{left:0;top:0;width:100%;height:100%;overflow:hidden;border-radius:{r}px {r}px 0 0}}
#sheen{{position:absolute;top:-10%;height:120%;width:220px;left:0;
  background:linear-gradient(100deg,rgba(255,255,255,0) 0%,rgba(255,252,246,.55) 50%,rgba(255,255,255,0) 100%);
  filter:blur(18px)}}
.fig{{transform-origin:{meta['cx'] / 2}px {meta['feet'] / 2}px;will-change:transform}}
</style>
<div class="frame"></div>
<div class="abs caps" style="top:48px;left:60px">The Weekly Edit</div>
<div class="abs caps" style="top:48px;right:60px;color:var(--muted)">{n} / {len(build.LOOKS):02d}</div>
<div class="hair" style="top:82px;left:60px;right:60px"></div>
<div id="archwrap"><div class="arch"><div id="sheen"></div></div></div>
<style>.arch:after{{border-radius:{r - 13}px {r - 13}px 0 0}}</style>
<div class="hair" style="top:{build.FLOOR}px;left:60px;right:60px"></div>
<img id="shadow" class="fig" src="anim-{n}-shadow.png" style="left:{left:.1f}px;top:{top:.1f}px;width:{w:.1f}px;height:{h:.1f}px;z-index:1">
<img id="figure" class="fig" src="anim-{n}.png" style="left:{left:.1f}px;top:{top:.1f}px;width:{w:.1f}px;height:{h:.1f}px;z-index:2">
<svg class="lines" width="1080" height="1350"><g id="lines"></g></svg>
{''.join(notes)}
<div class="foot">
 <div class="pal"><div class="lbl caps">The Palette</div><div class="row">{swatches}</div></div>
 <div class="num"><span class="lbl caps">Look</span><span class="n">{n}</span></div>
</div>
<script>
const T = {SECONDS};
const NOTES = {json.dumps(data)};
const PIVOT = [540, {build.FEET}];
const TAU = Math.PI * 2;
const clamp = x => Math.max(0, Math.min(1, x));
const easeOut = x => 1 - Math.pow(1 - x, 3);
const easeInOut = x => x < .5 ? 4*x*x*x : 1 - Math.pow(-2*x + 2, 3) / 2;
const backOut = x => {{ const c = 1.9; return 1 + (c+1)*Math.pow(x-1,3) + c*Math.pow(x-1,2); }};

// rigid figure motion: a gentle sway around the feet plus a slow float
function figPose(t) {{
  const p = TAU * t / T;
  return {{ rot: 0.75 * Math.sin(p), lift: 3.2 * (1 - Math.cos(p)) }};   // degrees, px
}}
function moveAnchor(x, y, pose) {{
  const a = pose.rot * Math.PI / 180, dx = x - PIVOT[0], dy = y - PIVOT[1];
  return [PIVOT[0] + dx*Math.cos(a) - dy*Math.sin(a), PIVOT[1] + dx*Math.sin(a) + dy*Math.cos(a) - pose.lift];
}}
function polyLen(pts) {{
  let L = 0; for (let k = 1; k < pts.length; k++) L += Math.hypot(pts[k][0]-pts[k-1][0], pts[k][1]-pts[k-1][1]);
  return L;
}}

window.render = function (t) {{
  const pose = figPose(t);
  document.getElementById('figure').style.transform = `translateY(${{-pose.lift}}px) rotate(${{pose.rot}}deg)`;
  // shadow stays on the ground, softening a touch as the cutout lifts
  const sh = document.getElementById('shadow');
  sh.style.transform = `rotate(${{pose.rot * .55}}deg) translateX(${{pose.lift * .8}}px)`;
  sh.style.opacity = 1 - pose.lift / 6.4 * .28;

  // background depth: arch drifts against the figure, sheen sweeps across once per loop
  const p = TAU * t / T;
  document.getElementById('archwrap').style.transform = `translate(${{-2.2*Math.sin(p)}}px, ${{1.6*(1-Math.cos(p))}}px)`;
  const sx = -260 + (t / T) * ({build.ARCH['width']} + 520);
  document.getElementById('sheen').style.transform = `translateX(${{sx}}px)`;

  // palette swatches breathe in a slow wave
  document.querySelectorAll('.sw i').forEach((el, k) => {{
    el.style.transform = `translateY(${{-2.2 * Math.sin(p - k * 0.7)}}px)`;
  }});

  // notes: draw in (0.25-2.1 s), hold, draw out (4.1-4.95 s)
  let svg = '';
  for (const d of NOTES) {{
    const inn = clamp((t - 0.25 - d.order * 0.17) / 0.75);
    const out = clamp((t - 4.1 - d.order * 0.06) / 0.5);
    const lineP = easeInOut(inn) * (1 - easeInOut(out));
    const [ax, ay] = moveAnchor(d.ax, d.ay, pose);
    const pts = [[ax, ay], [d.knee, d.y], [d.x0, d.y]];       // drawn from the outfit outwards
    const L = polyLen(pts);
    if (lineP > 0.001) {{
      svg += `<polyline points="${{pts.map(q => q.join(',')).join(' ')}}" stroke-dasharray="${{L}}" stroke-dashoffset="${{L * (1 - lineP)}}"/>`;
    }}
    const dotS = clamp(inn * 2.2) > 0 ? backOut(clamp(inn * 2.2)) * (1 - easeInOut(out)) : 0;
    if (dotS > 0.001) {{
      svg += `<circle cx="${{ax}}" cy="${{ay}}" r="${{5.5*dotS}}" class="ring"/><circle cx="${{ax}}" cy="${{ay}}" r="${{3.6*dotS}}" class="dot"/>`;
    }}
    const txt = easeOut(clamp((t - 0.55 - d.order * 0.17) / 0.8)) * (1 - easeInOut(out));
    const el = document.getElementById('n' + d.i);
    el.style.opacity = txt;
    el.style.transform = `translateX(${{d.dx * 14 * (1 - txt)}}px)`;
    el.style.filter = `blur(${{(1 - txt) * 3}}px)`;
  }}
  document.getElementById('lines').innerHTML = svg;
}};
window.render(0);
</script>
</body></html>"""


def main(n="01"):
    cfg = figures.load_look(n)
    target = np.load(build.ROOT / "cache" / "skin-target.npy")
    meta = figures.render_layer(cfg, target, build.FIG_H * 2, build.BUILD / f"anim-{n}.png",
                                shadow_path=build.BUILD / f"anim-{n}-shadow.png")
    (build.BUILD / f"anim-{n}.html").write_text(anim_html(cfg, meta))

    frames = build.BUILD / f"frames-{n}"
    shutil.rmtree(frames, ignore_errors=True)
    frames.mkdir()
    subprocess.run(["node", str(build.ROOT / "anim.js"), str(build.BUILD / f"anim-{n}.html"),
                    str(frames), str(FPS), str(SECONDS)], check=True)

    out = build.OUT / f"look-{n}-animated.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frames / "%04d.jpg"),
        "-vf", "scale=1080:1350:flags=lanczos,format=yuv420p",
        "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-profile:v", "high",
        "-movflags", "+faststart", "-r", str(FPS), str(out)], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main(*(sys.argv[1:] or ["01"]))
