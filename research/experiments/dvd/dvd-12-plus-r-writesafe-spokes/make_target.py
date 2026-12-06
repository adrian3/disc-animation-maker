#!/usr/bin/env python3
"""DVD-R spokes test (disc 8): white disc, 8 black spokes (8 deg wide, 26-57 mm) and thin black rings at 30/40/50 mm.
Canvas spans +/- the measured preset's outer radius, as DiscImageStudio's `solve` samples it.
Usage: make_target.py OUTPUT.png OUTER_RADIUS_MM INNER_RADIUS_MM
"""
import sys, numpy as np
out, outer, inner = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
n = 2400
a = (np.arange(n) + .5 - n / 2) * 2 * outer / n
x, y = np.meshgrid(a, a); r = np.hypot(x, y); ang = np.degrees(np.arctan2(y, x))
spokes = (np.abs((ang + 22.5) % 45 - 22.5) <= 4) & (r >= 26) & (r <= 57)
rings = np.zeros_like(r, bool)
for rr in (30, 40, 50): rings |= np.abs(r - rr) <= 0.4
black = (spokes | rings) & (r >= inner) & (r <= outer)
img = np.where(black, 0, 255).astype(np.uint8)
try:
    import cv2; cv2.imwrite(out, img)
except ImportError:
    from PIL import Image; Image.fromarray(img).save(out)
print(f"black fraction inside the drawing ring: {black[(r >= inner) & (r <= outer)].mean():.3f}")
