# DVD-RW disc 10: chain-measured geometry plus artwork pre-rotation (prepared 2026-11-10 by Claude)

Geometry: `../dvd-09-rw-random/timing/results/geochain-disk11-20261110-191359` (50 rungs, 25.13–57.24 mm). Re-measure
check +0.32°; every new rung within 11° of its prediction. Smooth DIS preset (`preset.json`): inner 23.98829, outer 57.96903 mm,
pitch shape −0.02415 / +0.02939 / −0.01715. Residual wave (`warp.csv`): −23.3…+18.1° (largest near the inner edge), RMS 7.9°.
Artwork: `make_target_warp.py`. Δθ(r) is interpolated with PCHIP. Set A (spokes at 0/90/180/270°) uses S(r,φ) = I(r, φ − Δθ(r)),
the sign derived from DIS's clockwise sampling (image angle = −trackAngle). Set B (45/135/225/315°, drawn **dashed**, 2 mm on/off) uses the opposite sign, as an
in-burn sign test. Rings at 30/40/50 mm. No write-safe bytes (the DVD-RW burned the plain picture fine). 4× SAO after `drutil erase full`.
Expected: solid (set A) straight if the derived sign is right, dashed straight if not; one set straight, the other snaking about ±2Δθ. Inner rungs are spaced about 56k sectors where the wave is steepest,
so the inner 25–30 mm may be less accurate.
The app applies the confirmed sign in its **Memorex DVD-RW (CMCW03)** preset. The built-in test pattern then checks the corrected geometry.

## Result (2026-11-10)
Burned OK, and the image is visible. **The DASHED spokes (set B) are straight**: dashes line up radially. The solid spokes (set A) snake.
So the correct pre-rotation is **S(r, φ) = I(r, φ + Δθ(r))** with φ = atan2(y_down, x), Δθ from `warp.csv`. That's the opposite
of the sign derived from DIS's sampling code; the residual sign convention between discprobe and DIS evidently differs. Use set B's
sign for all future DVD-RW artwork. Small dash-to-dash offsets remain (≈ 1–2°), consistent with the measurement scatter.

[Photograph of the burned disc](../../../images/dvd-rw-calibration.jpg).
