"""Combine the two DIS images into the tone-grid ISO (2026-11-12, Claude).

out/B.iso is what DIS draws from grid-B.png (patches, pixel-dither patches, numbers). out/A.iso has only the byte
patches black. Every byte that is A5 in A.iso belongs to a byte patch: geometry.py places it, the 7.5 mm grid cell
names the patch, and tones.pattern() gives its scrambled byte. Everything else is B.iso unchanged.
Also reports, per 64-sector window, the plain-A5 share and the predicted darkness, for the burn-safety check.
"""
import json, sys
import numpy as np
from geometry import Geometry
from tones import pattern
sys.path.insert(0, "../../../../app"); import disc_tools as T  # noqa: E402

L = json.load(open("layout.json")); PITCH = L["pitch_mm"]; HALFP = L["patch_mm"] / 2
cells = [c for c in L["cells"] if c["kind"] != "pixel"]
key = {(int(np.floor(c["x_mm"] / PITCH)), int(np.floor(c["y_mm"] / PITCH))): n for n, c in enumerate(cells)}
grid = np.full((20, 20), -1, np.int32)
for (i, j), n in key.items():
    grid[i + 10, j + 10] = n
g = Geometry("out/A.iso.json")
masks = np.array([np.frombuffer(bytes(T._mask(0x30000 + (k << 4))), np.uint8) for k in range(16)])
CH = 4096; off = np.arange(2048, dtype=np.int64)
stats = {"patchBytes": 0, "unassigned": 0, "notBlackInB": 0, "maxOutsideMm": 0.0}
per_cell = np.zeros(len(cells), np.int64)
a5_share, dark = [], []
dk = np.array([max(0.0, min(1.0, c["darkness"])) for c in cells])
with open("out/A.iso", "rb") as fa, open("out/B.iso", "rb") as fb, open("out/tone-grid.iso", "wb") as fo:
    lba = 0
    while True:
        a = fa.read(CH * 2048); b = fb.read(CH * 2048)
        if not a:
            break
        n = len(a) // 2048; lbas = np.arange(lba, lba + n, dtype=np.int64); m = masks[(lbas >> 4) & 15]
        sa = np.frombuffer(a, np.uint8).reshape(n, 2048) ^ m
        sb = (np.frombuffer(b, np.uint8).reshape(n, 2048) ^ m).copy()
        rows, cols = np.nonzero(sa == 0xA5)
        d = np.zeros((n, 2048), np.float32); d[sb == 0xA5] = 1.0
        if rows.size:
            r, th = g.position(lbas[rows], cols.astype(np.int64))
            x, y = r * np.cos(th), r * np.sin(th)
            ci = np.clip(np.floor(x / PITCH).astype(int) + 10, 0, 19); cj = np.clip(np.floor(y / PITCH).astype(int) + 10, 0, 19)
            cell = grid[ci, cj]; ok = cell >= 0
            stats["unassigned"] += int((~ok).sum()); stats["notBlackInB"] += int((sb[rows, cols] != 0xA5).sum())
            rows, cols, cell, x, y = rows[ok], cols[ok], cell[ok], x[ok], y[ok]
            cx = np.array([c["x_mm"] for c in cells])[cell]; cy = np.array([c["y_mm"] for c in cells])[cell]
            out = np.maximum(np.abs(x - cx), np.abs(y - cy)) - HALFP
            if out.size: stats["maxOutsideMm"] = max(stats["maxOutsideMm"], float(out.max()))
            idx = lbas[rows] * 2048 + cols
            for k in np.unique(cell):
                sel = cell == k
                sb[rows[sel], cols[sel]] = pattern(cells[k], idx[sel])
                per_cell[k] += int(sel.sum())
            d[rows, cols] = dk[cell]
            stats["patchBytes"] += int(rows.size)
        a5_share.append((sb == 0xA5).mean(axis=1)); dark.append(d.mean(axis=1))
        fo.write((sb ^ m).tobytes()); lba += n
stats["sectors"] = lba
def win(v, w=64):
    c = np.concatenate([[0], np.cumsum(v)]); return (c[w:] - c[:-w]) / w
a5 = win(np.concatenate(a5_share)); dd = win(np.concatenate(dark))
stats["maxWindowPlainA5"] = float(a5.max()); stats["maxWindowDarkness"] = float(dd.max())
stats["meanDarkness"] = float(dd.mean())
stats["emptyCells"] = [cells[k]["id"] + "/" + cells[k]["band"] for k in range(len(cells)) if per_cell[k] == 0]
json.dump(stats, open("out/build-stats.json", "w"), indent=1)
np.save("out/window-darkness.npy", dd.astype(np.float32)); np.save("out/window-a5.npy", a5.astype(np.float32))
print(json.dumps(stats))
