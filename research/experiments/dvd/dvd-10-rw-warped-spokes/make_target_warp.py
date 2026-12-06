#!/usr/bin/env python3
"""DVD-RW spokes test with artwork pre-rotation (disc 10). Usage:
make_target_warp.py OUTPUT.png PRESET.json WARP.csv

Delta(r) = measured angle minus the smooth DIS preset (warp.csv, interpolated with PCHIP in radius).
DiscImageStudio samples byte n at image angle phi = -trackAngle (clockwise; phi = atan2(y_down, x)), so to land
artwork I correctly the source must be S(r, phi) = I(r, phi - Delta(r))  ["set A"].
Sign test: SOLID spokes (0/90/180/270 deg) use set A; DASHED spokes (45/135/225/315) use the opposite sign ["set B"].
Whichever set burns straight shows the right sign.
RESULT 2026-11-10: the DASHED set (phi + delta) burned straight, so use S(r, phi) = I(r, phi + Delta(r)). Rings at 30/40/50 mm don't depend on angle.
"""
import sys, json, csv
import numpy as np

def pchip(x, y, xq):
    x = np.asarray(x, float); y = np.asarray(y, float); h = np.diff(x); d = np.diff(y) / h
    m = np.zeros_like(y)
    for k in range(1, len(x) - 1):
        if d[k - 1] * d[k] > 0:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
            m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
    m[0], m[-1] = d[0], d[-1]
    xq = np.clip(xq, x[0], x[-1]); i = np.clip(np.searchsorted(x, xq) - 1, 0, len(x) - 2)
    t = (xq - x[i]) / h[i]; h00 = 2*t**3 - 3*t**2 + 1; h10 = t**3 - 2*t**2 + t; h01 = -2*t**3 + 3*t**2; h11 = t**3 - t**2
    return h00 * y[i] + h10 * h[i] * m[i] + h01 * y[i + 1] + h11 * h[i] * m[i + 1]

out, preset_path, warp_path = sys.argv[1:4]
pr = json.load(open(preset_path))["preset"]
outer, inner = pr["outerRadiusMm"], pr["innerRadiusMm"]
rows = sorted(csv.DictReader(open(warp_path)), key=lambda r: float(r["radius_mm"]))
rr = np.array([float(r["radius_mm"]) for r in rows]); dd = np.array([float(r["residual_deg"]) for r in rows])
keep = np.concatenate([[True], np.diff(rr) > 1e-3]); rr, dd = rr[keep], dd[keep]
n = 2400
a = (np.arange(n) + .5 - n / 2) * 2 * outer / n
x, y = np.meshgrid(a, a); r = np.hypot(x, y); phi = np.degrees(np.arctan2(y, x))
delta = pchip(rr, dd, r)
def spokes(angle_deg, parity):
    q = np.round(angle_deg / 45.0)
    near = np.abs(angle_deg - 45.0 * q) <= 4.0
    return near & ((q.astype(int) % 2) == parity)
setA = spokes(phi - delta, 0)   # 0/90/180/270, predicted-correct sign
setB = spokes(phi + delta, 1) & (np.floor(r / 2.0) % 2 == 0)   # 45/135/225/315, opposite sign, DASHED (2 mm on/off)
band = (r >= 26) & (r <= 57)
rings = np.zeros_like(r, bool)
for q in (30, 40, 50): rings |= np.abs(r - q) <= 0.4
black = ((setA | setB) & band | rings) & (r >= inner) & (r <= outer)
img = np.where(black, 0, 255).astype(np.uint8)
try:
    import cv2; cv2.imwrite(out, img)
except ImportError:
    from PIL import Image; Image.fromarray(img).save(out)
print(f"black fraction {black[(r >= inner) & (r <= outer)].mean():.3f}; delta range {dd.min():.1f}..{dd.max():.1f} deg "
      f"over {rr.min():.2f}-{rr.max():.2f} mm")
