"""Tone test grid for Memorex DVD+R (M01): layout, source images and preview (prepared 2026-11-12 by Claude).

120 square patches (4.5 mm, 7.5 mm pitch) inside 25-57.2 mm, split by radius into 3 bands of 40. Each band holds the
same 36 tone samples plus 4 references (B = plain A5 black, W = plain 92 white), in order clockwise from the top.
Outputs: grid-A.png (patch masks: every byte-pattern patch black, nothing else), grid-B.png (what DIS draws: the same
patches, the pixel-dither patches, and the numbers), layout.json, preview.png, legend.png.
"""
import json, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from tones import predict, single_byte_table

HERE = Path(__file__).resolve().parent
TMP = HERE / "tmp"
R_IN, R_OUT = 24.1613051103722, 57.91445886648169      # measured M01 spiral (dvd-13)
HALF = R_OUT                                         # DIS maps the image half-width to the outer radius
PX = 4096; S = PX / (2 * HALF); C = PX / 2
PITCH, PATCH = 7.5, 4.5
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"


def specs():
    table = single_byte_table(TMP)
    lo, hi = table[0x92], table[0xA5]
    items, used = [], {0x92, 0xA5}
    targets = [lo + (hi - lo) * i / 15 for i in range(16)]
    for i, t in enumerate(targets):
        if i == 0: b = 0x92
        elif i == 15: b = 0xA5
        else:
            b = min((x for x in table if x not in used and x != 0x9B), key=lambda x: abs(table[x] - t)); used.add(b)
        items.append({"kind": "byte", "byte": b, "name": f"byte {b:02X}", "group": "single byte"})
    for k in range(1, 8):
        items.append({"kind": "mix", "k": k, "name": f"A5/92 mix {k}/8 black", "group": "byte mix"})
    for k in range(1, 8):
        items.append({"kind": "pixel", "level": k / 8, "name": f"pixel dither {k}/8 black", "group": "pixel dither"})
    items += [{"kind": "ws2black", "name": "write-safe 2 black", "group": "write-safe"},
              {"kind": "ws3black", "keep": 1, "name": "write-safe 3 black (keep 1/4, app default)", "group": "write-safe"},
              {"kind": "ws3black", "keep": 2, "name": "write-safe 3 black (keep 2/4)", "group": "write-safe"},
              {"kind": "ws3black", "keep": 3, "name": "write-safe 3 black (keep 3/4)", "group": "write-safe"},
              {"kind": "random", "name": "random data", "group": "write-safe"},
              {"kind": "ws2white", "name": "write-safe 2 white", "group": "write-safe"}]
    for n, it in enumerate(items, 1):
        it["id"] = str(n)
    byte_specs = [it for it in items if it["kind"] != "pixel"]
    for it, pr in zip(byte_specs, predict(byte_specs, TMP)):
        it.update(pr)
    for it in items:
        if it["kind"] == "pixel":
            it["darkness"] = it["level"]  # area average of A5/92 dots
    return items


def cells():
    h = PATCH / 2; out = []
    for i in range(-10, 10):
        for j in range(-10, 10):
            cx, cy = (i + 0.5) * PITCH, (j + 0.5) * PITCH
            rmin = math.hypot(max(abs(cx) - h, 0), max(abs(cy) - h, 0))
            rmax = max(math.hypot(cx + dx, cy + dy) for dx in (-h, h) for dy in (-h, h))
            if rmin >= 25.0 and rmax <= 57.2:
                out.append((cx, cy))
    return out


def fs_dither(n, level, seed):
    g = np.full((n, n), 255.0 * (1 - level)); g += np.random.default_rng(seed).normal(0, 0.5, g.shape)
    out = np.zeros((n, n), np.uint8)
    for y in range(n):
        for x in range(n):
            v = 255 if g[y, x] >= 128 else 0; e = g[y, x] - v; out[y, x] = v
            if x + 1 < n: g[y, x + 1] += e * 7 / 16
            if y + 1 < n:
                if x: g[y + 1, x - 1] += e * 3 / 16
                g[y + 1, x] += e * 5 / 16
                if x + 1 < n: g[y + 1, x + 1] += e / 16
    return out


def to_px(x_mm, y_mm):
    return C + x_mm * S, C + y_mm * S


def main():
    items = specs(); cs = cells(); assert len(cs) == 120, len(cs)
    cs.sort(key=lambda c: math.hypot(*c))
    bands = [cs[0:40], cs[40:80], cs[80:120]]
    refs = {0: {"id": "B", "kind": "byte", "byte": 0xA5, "name": "reference black (plain A5)", "darkness": 1.0},
            10: {"id": "W", "kind": "byte", "byte": 0x92, "name": "reference white (plain 92)", "darkness": 0.0},
            20: {"id": "B", "kind": "byte", "byte": 0xA5, "name": "reference black (plain A5)", "darkness": 1.0},
            30: {"id": "W", "kind": "byte", "byte": 0x92, "name": "reference white (plain 92)", "darkness": 0.0}}
    layout = []
    for bi, band in enumerate(bands):
        band.sort(key=lambda c: math.atan2(c[0], -c[1]) % (2 * math.pi))  # clockwise from 12 o'clock
        seq = iter(items)
        for k, (cx, cy) in enumerate(band):
            it = refs[k] if k in refs else next(seq)
            layout.append({**it, "band": ["inner", "middle", "outer"][bi], "x_mm": cx, "y_mm": cy,
                           "r_mm": math.hypot(cx, cy), "size_mm": PATCH})
    A = Image.new("L", (PX, PX), 255); B = Image.new("L", (PX, PX), 255); P = Image.new("L", (PX, PX), 255)
    da, db, dp = ImageDraw.Draw(A), ImageDraw.Draw(B), ImageDraw.Draw(P)
    font = ImageFont.truetype(FONT, round(1.7 * S))
    for n, c in enumerate(layout):
        x0, y0 = to_px(c["x_mm"] - PATCH / 2, c["y_mm"] - PATCH / 2); x1, y1 = to_px(c["x_mm"] + PATCH / 2, c["y_mm"] + PATCH / 2)
        box = (round(x0), round(y0), round(x1) - 1, round(y1) - 1)
        if c["kind"] == "pixel":
            d = fs_dither(box[2] - box[0] + 1, c["level"], n)
            tile = Image.fromarray(d); B.paste(tile, box[:2]); P.paste(tile, box[:2])
        else:
            da.rectangle(box, fill=0); db.rectangle(box, fill=0)
            dp.rectangle(box, fill=round(255 * (1 - max(0.0, min(1.0, c["darkness"])))))
        lx, ly = to_px(c["x_mm"], c["y_mm"] + PATCH / 2 + 1.5)
        for d_ in (db, dp):
            d_.text((lx, ly), c["id"], font=font, fill=0, anchor="mm")
    A.save(HERE / "grid-A.png"); B.save(HERE / "grid-B.png")
    # Preview: predicted look on the disc, with the unwritable hub and rim greyed.
    prev = P.convert("RGB"); m = Image.new("L", (PX, PX), 0); dm = ImageDraw.Draw(m)
    dm.ellipse((C - R_OUT * S, C - R_OUT * S, C + R_OUT * S, C + R_OUT * S), fill=255)
    dm.ellipse((C - R_IN * S, C - R_IN * S, C + R_IN * S, C + R_IN * S), fill=0)
    bg = Image.new("RGB", (PX, PX), (205, 205, 205)); bg.paste(prev, (0, 0), m); dd = ImageDraw.Draw(bg)
    for r in (R_IN, R_OUT):
        dd.ellipse((C - r * S, C - r * S, C + r * S, C + r * S), outline=(40, 120, 115), width=6)
    bg.resize((1400, 1400), Image.LANCZOS).save(HERE / "preview.png")
    (HERE / "layout.json").write_text(json.dumps({"items": items, "cells": layout, "pitch_mm": PITCH, "patch_mm": PATCH,
                                                  "image_px": PX, "half_width_mm": HALF}, indent=1))
    legend(items)


def legend(items):
    W, rowh = 1400, 44; groups = ["single byte", "byte mix", "pixel dither", "write-safe"]
    H = 110 + rowh * (16 + 7 + 2) + 40
    im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 24); fb = ImageFont.truetype(FONT, 30)
    d.text((30, 25), "Tone grid legend: the same 1-36 in the inner, middle and outer band; B = plain black, W = plain white",
           font=f, fill="black")
    d.text((30, 60), "Swatch = predicted darkness from the encoder (short marks = dark). Your eye decides the real shade.",
           font=f, fill=(90, 90, 90))
    col_x = [30, 720]; y0 = 110
    for col, gs in enumerate((groups[:2], groups[2:])):
        y = y0
        for g in gs:
            d.text((col_x[col], y), g.upper(), font=fb, fill=(24, 110, 106)); y += rowh
            for it in [i for i in items if i["group"] == g]:
                v = round(255 * (1 - max(0, min(1, it["darkness"]))))
                d.rectangle((col_x[col], y + 4, col_x[col] + 34, y + 36), fill=(v, v, v), outline=(120, 120, 120))
                d.text((col_x[col] + 50, y + 8), f'{it["id"]:>2}  {it["name"]}', font=f, fill="black")
                d.text((col_x[col] + 560, y + 8), f'{it["darkness"]:.2f}', font=f, fill=(90, 90, 90))
                y += rowh
            y += 10
    im.save(HERE / "legend.png")


if __name__ == "__main__":
    main()
