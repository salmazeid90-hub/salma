# Outfit Inspirations: weekly carousel

An Instagram fashion-editorial carousel: one cover plus one slide per look.

| file | slide |
|---|---|
| `output/eman-reyad-01-cover.png` | cover with all 5 looks |
| `output/eman-reyad-02-look-01.png` … `06-look-05.png` | one slide per look |

The masters are 2160×2700 (4:5) PNG and JPG. Upload-ready 1080×1350 JPGs are in
`output/1080x1350/`.

## What the pipeline does (nothing is redrawn)
1. **Cutout** – `birefnet-portrait` background removal, then per-look fixes in
   `looks/look-XX.json`: `mask_cuts` polygons remove chairs and tables, and
   `clone_patches` hides a prop that sits in front of the outfit by copying the
   same fabric from just above it.
2. **Enhancement** (`enhance.py`) – Real-ESRGAN *general v3* upscaling, run
   through ONNX. It is blended 70/30 with a plain Lanczos upscale so skin keeps
   its real texture. No face-restoration model is used, so features stay exactly
   hers. Grading is gentle: skin exposure is evened out across the five photos,
   with a gain within ±10 %.
3. **Figure** (`figures.py`) – a 1.28× head zoom that only scales the face,
   a 26 px white sticker outline and a soft paper shadow. These are identical
   on every slide.
4. **Pages** (`build.py`) – HTML/CSS laid out right to left, so the Arabic is
   shaped correctly, then exported with headless Chromium.

## Type
- Cover title: *Outfit* in Cormorant Garamond Light Italic, with INSPIRATIONS in tracked Jost caps.
- Slides: small tracked Jost caps for labels, Cormorant italic for notes and the look number.
- The slides carry no name masthead, so the figures are larger.
- Fonts are in `fonts/` (SIL Open Font License).

## Add a look
Add `source/look-06.jpg` and `looks/look-06.json`: copy an existing file and set
the head centre and radius, the annotation anchors (photo pixels) and the palette.
Then add `"06"` to `LOOKS` in `build.py` (and to `COVER` if it should be on the
cover). Run:

    pip install rembg scipy pillow numpy onnx onnxruntime
    python3 build.py          # all slides + cover
    python3 build.py 06       # one slide

## Animated test (one slide)
`python3 animate.py 01` writes `output/look-01-animated.mp4`: a 5 s seamless loop,
1080×1350, 30 fps, H.264. Only rigid moves of existing layers are used. The cutout
sways ±0.75° from the feet and floats a few pixels; the shadow stays grounded;
the arch drifts for parallax and catches a soft light sheen; the palette swatches
breathe in a wave; the outfit notes draw in from the garment outward, then
retract, so the last frame meets the first. The face and outfit are never warped.
