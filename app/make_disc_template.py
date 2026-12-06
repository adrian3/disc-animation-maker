#!/usr/bin/env python3
"""Draw the disc sizing template for still images (static/disc-image-template.png).

The app maps a still PNG/JPG onto the full 120 mm disc square, so artwork made on this
2835 x 2835 px (600 DPI) square lands exactly where the guides show. Use it as a top layer:
the writable ring is transparent, the areas that never reach a burned disc are tinted.

Needs Pillow:  python3 make_disc_template.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

DPI = 600
DISC_MM = 120.0
SIZE = round(DISC_MM / 25.4 * DPI)  # 2835 px
PX_PER_MM = SIZE / DISC_MM
C = SIZE / 2

# Radii in mm, from app/disc-presets.json (calibrated presets, rounded outward to be safe).
HOLE_R = 7.5
BURN_INNER_R = 25.0   # CD-R 25.06; the DVDs start a little earlier (~24)
DVD_INNER_R = 24.0
BURN_OUTER_R = 58.0
# The DVD+R DL *half* type (layer 0 only half filled) burns 24.18-46.28 mm, so the app shrinks the picture (x0.80) to keep the
# outer edge. On this template that loses everything inside r 24.18 * 58 / 46.28 = 30.3 mm.
DL_INNER_ON_TEMPLATE_R = 30.3
DISC_R = 60.0

OUTSIDE = (120, 120, 120, 150)
UNWRITTEN = (67, 179, 174, 90)
HOLE = (60, 60, 60, 255)
LINE = (30, 30, 30, 255)
TEAL = (24, 110, 106, 255)
DL = (200, 90, 30, 255)

FONT_PATH = "/System/Library/Fonts/HelveticaNeue.ttc"


def font(size_mm: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, round(size_mm * PX_PER_MM))


def px(mm: float) -> float:
    return mm * PX_PER_MM


def circle(draw: ImageDraw.ImageDraw, r_mm: float, **kw) -> None:
    r = px(r_mm)
    draw.ellipse((C - r, C - r, C + r, C + r), **kw)


def dashed_circle(draw: ImageDraw.ImageDraw, r_mm: float, fill, width: int, dashes: int = 120) -> None:
    r = px(r_mm)
    box = (C - r, C - r, C + r, C + r)
    step = 360 / dashes
    for i in range(dashes):
        a = i * step
        draw.arc(box, a, a + step * 0.55, fill=fill, width=width)


def label(draw, xy_mm, text, size_mm=2.4, fill=LINE, anchor="mm") -> None:
    x, y = xy_mm
    draw.text((C + px(x), C + px(y)), text, font=font(size_mm), fill=fill, anchor=anchor)


def main() -> Path:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))

    # Tint layer: outside the disc, the unwritten rim, and the hub.
    tint = Image.new("RGBA", (SIZE, SIZE), OUTSIDE)
    td = ImageDraw.Draw(tint)
    circle(td, DISC_R, fill=UNWRITTEN)
    circle(td, BURN_OUTER_R, fill=(0, 0, 0, 0))
    circle(td, BURN_INNER_R, fill=UNWRITTEN)
    circle(td, HOLE_R, fill=HOLE)
    img = Image.alpha_composite(img, tint)

    d = ImageDraw.Draw(img)
    thin = max(2, round(px(0.12)))
    bold = max(3, round(px(0.25)))

    # Centre crosshair and edge ticks.
    tick = px(3)
    d.line((C - tick, C, C + tick, C), fill=(255, 255, 255, 255), width=thin)
    d.line((C, C - tick, C, C + tick), fill=(255, 255, 255, 255), width=thin)
    for t in (C,):
        d.line((t, 0, t, px(4)), fill=LINE, width=thin)
        d.line((t, SIZE - px(4), t, SIZE), fill=LINE, width=thin)
        d.line((0, t, px(4), t), fill=LINE, width=thin)
        d.line((SIZE - px(4), t, SIZE, t), fill=LINE, width=thin)

    # Guides.
    circle(d, DISC_R - 0.1, outline=LINE, width=bold)
    circle(d, HOLE_R, outline=LINE, width=bold)
    circle(d, BURN_OUTER_R, outline=TEAL, width=bold)
    circle(d, BURN_INNER_R, outline=TEAL, width=bold)
    dashed_circle(d, DVD_INNER_R, TEAL, thin)
    dashed_circle(d, DL_INNER_ON_TEMPLATE_R, DL, bold)

    # Ring labels along the top-centre line, each just inside its ring.
    label(d, (0, -55.6), "Burn outer edge  r 58 mm", 1.9, TEAL)
    label(d, (0, -32.2), "DVD+R DL half type only: art inside here is lost", 1.6, DL)
    label(d, (0, -22.0), "Burn inner edge  r 25 mm", 1.4, TEAL)
    label(d, (0, -19.9), "(DVD r 24, dashed)", 1.3, TEAL)
    label(d, (0, -15.2), "Not burned", 2.0, TEAL)
    label(d, (0, -12.7), "(printed on the print template)", 1.4, TEAL)
    label(d, (0, 9.6), "Hole  15 mm", 1.6, TEAL)

    # Big title inside the writable ring (bottom), so it's readable at a glance.
    label(d, (0, 34.0), "BURNED PICTURE AREA", 3.2, TEAL)
    label(d, (0, 38.2), "everything between the two solid teal rings", 1.9, TEAL)
    label(d, (0, 40.8), "reaches the disc", 1.9, TEAL)
    label(d, (0, 44.6), "The DVD+R DL half type shrinks the picture to fit;", 1.6, DL)
    label(d, (0, 46.8), "the full DL type burns to the edge like the others", 1.6, DL)

    # Corner notes in the grey area outside the disc (kept short so they clear the edge).
    white = (255, 255, 255, 255)
    corner = font(1.9)
    small = font(1.5)
    m = px(2.0)
    d.text((m, m), "Disc image template", font=corner, fill=white)
    d.text((m, m + px(2.6)), f"{SIZE} x {SIZE} px", font=small, fill=white)
    d.text((m, m + px(4.6)), f"{DPI} DPI · 120 mm", font=small, fill=white)
    d.text((SIZE - m, m), "Disc edge 120 mm", font=small, fill=white, anchor="ra")
    d.text((SIZE - m, m + px(2.2)), "Hole 15 mm", font=small, fill=white, anchor="ra")
    d.text((m, SIZE - m - px(2.2)), "Make artwork this", font=small, fill=white, anchor="ld")
    d.text((m, SIZE - m), "exact square size", font=small, fill=white, anchor="ld")
    d.text((SIZE - m, SIZE - m - px(2.2)), "Hide this layer", font=small, fill=white, anchor="rd")
    d.text((SIZE - m, SIZE - m), "before export", font=small, fill=white, anchor="rd")

    out = Path(__file__).resolve().parent / "static" / "disc-image-template.png"
    img.save(out, dpi=(DPI, DPI))
    return out


if __name__ == "__main__":
    print(main())
