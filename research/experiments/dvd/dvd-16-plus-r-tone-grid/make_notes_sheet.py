"""Printable note sheet for the dvd-16 tone grid (prepared 2026-11-12 by Claude).

Page 1: the disc map at actual size (120 mm), as seen from the shiny (burned) side (checked against the photo
IMG_0089: the numbers read the right way round there), with every patch outlined and numbered. Page 2: the legend, with blank boxes to rate each sample in each band.
Output: tone-grid-notes.pdf (US Letter, print at 100 % / actual size) plus PNG previews of both pages.
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
DPI = 300
MM = DPI / 25.4
W, H = round(8.5 * DPI), round(11 * DPI)
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"
R_IN, R_OUT = 24.1613051103722, 57.91445886648169
BAND = {"inner": (0, 120, 110), "middle": (205, 95, 20), "outer": (110, 60, 170)}
INK, GREY, LIGHT = (20, 20, 20), (110, 110, 110), (200, 200, 200)


def f(size_mm, bold=False):
    return ImageFont.truetype(FONT, round(size_mm * MM), index=1 if bold else 0)


def mm(v):
    return round(v * MM)


def page_map(layout):
    img = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(img)
    d.text((mm(14), mm(12)), "DVD+R tone grid (disc dvd-16) - disc map", font=f(5.2, True), fill=INK)
    y = mm(19.5)
    for line in wrap("Actual size: print at 100 % and check the 50 mm bar. Drawn as seen from the shiny (burned) side, "
                     "the same way round as the numbers on the disc.", f(2.6), W - mm(28), d):
        d.text((mm(14), y), line, font=f(2.6), fill=GREY); y += mm(3.8)
    cx, cy = W / 2, mm(32 + 62)

    def circ(r, **kw):
        d.ellipse((cx - mm(r), cy - mm(r), cx + mm(r), cy + mm(r)), **kw)

    def dashed(r, colour, n=180):
        box = (cx - mm(r), cy - mm(r), cx + mm(r), cy + mm(r))
        for i in range(n):
            d.arc(box, i * 360 / n, i * 360 / n + 360 / n * 0.5, fill=colour, width=3)

    circ(60, outline=INK, width=5)
    circ(7.5, outline=INK, width=4, fill=(235, 235, 235))
    dashed(R_IN, GREY); dashed(R_OUT, GREY)
    num = f(2.1, True)
    for c in layout["cells"]:
        x, y = cx + mm(c["x_mm"]), cy + mm(c["y_mm"])
        h = mm(c["size_mm"]) / 2
        col = BAND[c["band"]]
        fill = INK if c["id"] == "B" else None
        d.rectangle((x - h, y - h, x + h, y + h), outline=col, width=5, fill=fill)
        d.text((x, y + h + mm(1.6)), c["id"], font=num, fill=INK, anchor="mm")
    # Scale bar.
    y = mm(160); x0 = mm(14)
    d.line((x0, y, x0 + mm(50), y), fill=INK, width=5)
    for t in (0, 10, 20, 30, 40, 50):
        d.line((x0 + mm(t), y - mm(1.5 if t % 50 else 2.5), x0 + mm(t), y), fill=INK, width=4)
    d.text((x0 + mm(25), y + mm(3)), "50 mm", font=f(2.4), fill=INK, anchor="mm")
    # Band key.
    kx = mm(80); ky = mm(157)
    for i, (name, col) in enumerate(BAND.items()):
        d.rectangle((kx + mm(i * 38), ky, kx + mm(i * 38 + 4.5), ky + mm(4.5)), outline=col, width=5)
        d.text((kx + mm(i * 38 + 6.5), ky + mm(2.25)), f"{name} band", font=f(2.6, True), fill=col, anchor="lm")
    tips = ["How to read it",
            "Each band (inner, middle, outer) holds the same samples 1-36 plus the references B (black, filled here) "
            "and W (white).",
            "Seen from the shiny side, the numbers run clockwise from each B. Lay the disc shiny side up over "
            "this page or turn the page until the B patches line up.",
            "Look under one bright light, turning the disc until the patches show the strongest contrast. The colour "
            "shifts with the angle, so compare patches with each other, not with this page."]
    y = mm(168)
    for i, t in enumerate(tips):
        bold = i == 0
        if bold:
            y += mm(2) if i else 0
            d.text((mm(14), y), t, font=f(3.2, True), fill=INK); y += mm(5.5)
        else:
            for line in wrap(t, f(2.7), W - mm(28), d):
                d.text((mm(14), y), line, font=f(2.7), fill=INK); y += mm(4.2)
            y += mm(1)
    y += mm(2)
    d.text((mm(14), y), "Questions this disc answers", font=f(3.2, True), fill=INK); y += mm(6)
    for q in ["How many separate steps can you see in 1-16?  ______     Which neighbours look the same?  ______________",
              "Smoother ladder: byte mix (17-23) or pixel dither (24-30)?  __________     Steps in each:  ____ / ____",
              "Is 32 (current black) clearly lighter than B?  ______     Does 33 or 34 get closer?  ______",
              "Does the same number look different in the inner, middle and outer bands?  ______________"]:
        d.text((mm(14), y), q, font=f(2.7), fill=INK); y += mm(7)
    y += mm(1)
    d.text((mm(14), y), "Notes", font=f(3.2, True), fill=INK); y += mm(9)
    while y < H - mm(14):
        d.line((mm(14), y, W - mm(14), y), fill=LIGHT, width=3); y += mm(8)
    return img


def wrap(text, font, width, d):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) > width and cur:
            out.append(cur); cur = w
        else:
            cur = t
    return out + [cur]


GROUPS = [
    ("References", "Plain bytes used as the yardstick for everything else.",
     [("B", "Reference black: plain A5, the darkest byte. Large solid areas of it make this disc fail.", 1.0),
      ("W", "Reference white: plain 92, the lightest byte.", 0.0)]),
    ("1-16  Single bytes", "Each patch repeats one byte, lightest (1) to darkest (16) by prediction. How many "
     "separate greys can the dye show on its own?", None),
    ("17-23  Byte mix", "A5 and 92 mixed byte by byte, 1/8 to 7/8 black. Finer than the eye can see, so it "
     "should look like an even grey.", None),
    ("24-30  Pixel dither", "Black and white picture dots, 1/8 to 7/8 black: what the app does today. May "
     "look grainy.", None),
    ("31-36  Write-safe and controls", "The safety patterns that stop long black runs from failing the burn.",
     [("31", "Write-safe 2 black (older safety pattern)", None),
      ("32", "Write-safe 3 black, keep 1/4: the app's current black on this disc (the rita background)", None),
      ("33", "Write-safe 3 black, keep 2/4 (the dvd-15 'darker' test)", None),
      ("34", "Write-safe 3 black, keep 3/4", None),
      ("35", "Random data: what an ordinary data disc looks like", None),
      ("36", "Write-safe 2 white: the app's white", None)]),
]


def page_legend(items):
    img = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(img)
    d.text((mm(14), mm(12)), "DVD+R tone grid - legend and ratings", font=f(5.2, True), fill=INK)
    yy = mm(19.5)
    for line in wrap("Rate each patch in each band against B (5) and W (0): 0 = as light as W, 5 = as dark as B. "
                     "Mark = for 'same as the one above'. Predicted is from the data, not a promise.",
                     f(2.6), W - mm(28), d):
        d.text((mm(14), yy), line, font=f(2.6), fill=GREY); yy += mm(3.8)
    by_id = {it["id"]: it for it in items}
    cols = [("#", 14, 9), ("Sample", 23, 103), ("Predicted", 126, 17), ("Inner", 143, 14), ("Middle", 157, 14),
            ("Outer", 171, 14), ("Note", 185, 17)]
    y = mm(29)
    hf, rf, sf = f(2.5, True), f(2.45), f(2.2)
    for name, x, w in cols:
        col = BAND.get(name.lower(), INK)
        d.text((mm(x + 1), y), name, font=hf, fill=col)
    y += mm(5)
    rowh = mm(5.05)

    def row(rid, text, dark):
        nonlocal y
        d.text((mm(15), y + rowh / 2), rid, font=f(2.6, True), fill=INK, anchor="lm")
        d.text((mm(24), y + rowh / 2), text, font=rf, fill=INK, anchor="lm")
        if dark is not None:
            g = round(255 * (1 - dark))
            d.rectangle((mm(128), y + mm(0.6), mm(136), y + rowh - mm(0.6)), fill=(g, g, g), outline=GREY, width=2)
            d.text((mm(137.5), y + rowh / 2), f"{dark:.2f}", font=sf, fill=GREY, anchor="lm")
        for _, x, w in cols[3:]:
            d.rectangle((mm(x), y + mm(0.4), mm(x + w - 1), y + rowh - mm(0.4)), outline=LIGHT, width=3)
        y += rowh

    for title, blurb, rows in GROUPS:
        y += mm(1.5)
        d.text((mm(14), y), title, font=f(2.9, True), fill=(24, 110, 106))
        d.text((mm(64), y + mm(0.3)), blurb if len(blurb) < 95 else "", font=f(2.2), fill=GREY)
        y += mm(4.4)
        if len(blurb) >= 95:
            for line in wrap(blurb, f(2.2), W - mm(28), d):
                d.text((mm(14), y), line, font=f(2.2), fill=GREY); y += mm(3.3)
            y += mm(0.6)
        if rows is None:
            a, b = (int(v) for v in title.split()[0].split("-"))
            rows = [(str(i), sample_text(by_id[str(i)]), None) for i in range(a, b + 1)]
        for rid, text, dark in rows:
            if dark is None and rid in by_id:
                dark = by_id[rid]["darkness"]
            row(rid, text, dark)
    return img


def sample_text(it):
    g = it["group"]
    if g == "single byte":
        return f"Byte {it['byte']:02X}"
    if g == "byte mix":
        return f"Byte mix, {it['k']}/8 black (A5 among 92)"
    if g == "pixel dither":
        return f"Pixel dither, {round(it['level'] * 8)}/8 black dots"
    return it["name"]


def main():
    layout = json.loads((HERE / "layout.json").read_text())
    p1, p2 = page_map(layout), page_legend(layout["items"])
    out = HERE / "tone-grid-notes.pdf"
    p1.save(out, resolution=DPI, save_all=True, append_images=[p2])
    p1.resize((W // 2, H // 2), Image.LANCZOS).save(HERE / "tone-grid-notes-p1.png")
    p2.resize((W // 2, H // 2), Image.LANCZOS).save(HERE / "tone-grid-notes-p2.png")
    print(out)


if __name__ == "__main__":
    main()
