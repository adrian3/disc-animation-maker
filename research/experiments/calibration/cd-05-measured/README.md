# Disc 5: drive-measured geometry (prepared 2026-11-10 by Claude)

Geometry comes from the drive-timing measurement of disc 4 (`../cd-04-80min/timing/`):
u = 90267.368, v = 5.3895986 → r0 25.063827 mm, pitch 1.496487 µm at 16.000 mm/sector
(DiscImageStudio's 1200 mm/s convention), r1 58.058604 mm for 359,849 sectors. Fit: 22 rungs,
0.099° RMS, angle σ about 0.15° over 24–58 mm. Independent check against the 5 phase targets from the timing run
(different reference LBA): within +0.10, +0.13, −0.06, +0.34, +0.18°.
The photo estimate's radii (24.68 / 57.47) are about 1.5% smaller. That's consistent with a real linear
velocity of about 1.18 m/s. In the DIS convention it is a uniform scale, so angles are unaffected.

Pattern: identical to discs 3–4 (official three-band coarse target plus four 20° spoke segments in the white
gaps). Only the geometry changes, so this is a direct test. Same pack, drive (GX40N) and 10× speed.
To try this geometry, use **Verbatim CD-R (Moser Baer)** in the app with the built-in test pattern.
Expected: the spoke segments appear as straight radial wedges, inner and outer segments aligned.

## Result (2026-11-10, Ade)
**Spokes appear correctly.** The drive-timing geometry is confirmed for this pack, GX40N and 10×. This is the
first successful angular calibration in the project.
