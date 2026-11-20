# Weekly Outfit Edit: Eman Reyad

A fashion-editorial cutout layout for an Instagram carousel (4:5, 2160×2700).

Her face and outfit are taken straight from the original photo; nothing is redrawn.
The script cuts her out, enlarges the head a little with a smooth local zoom,
adds a white sticker outline and a soft shadow, and places the figure on a
neutral paper page with magazine-style type, outfit notes and a colour palette.

## Add a new weekly look

1. Put the photo in `source/` (e.g. `source/look-02.jpg`).
2. Copy `looks/look-01.json` to `looks/look-02.json` and edit:
   - `number`, `source`, `output`
   - `head.center` / `head.radius`: the face centre and head size in the photo's pixels
   - `mask_cuts`: polygons that remove background objects the cutout kept (optional)
   - `annotations`: the point on the outfit (photo pixels) plus the label text
   - `palette`: 5 colours from the outfit
3. Run `python3 generate.py looks/look-02.json`

Canvas size, outline thickness, figure height, head scale and typography are
fixed in `generate.py`, so every slide in the series matches.

Requirements: `pip install rembg scipy pillow numpy` (the first run downloads the
`birefnet-portrait` background-removal model). Fonts: Cormorant Garamond, Jost
and Playfair Display (SIL Open Font License), in `fonts/`.
