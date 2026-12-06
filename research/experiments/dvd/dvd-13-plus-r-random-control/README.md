# DVD+R disc 3: random-data control (prepared 2026-11-11 by Claude)

Discs 1 and 2 (`../dvd-11-*`, `../dvd-12-*`) both failed with 0C/00 at about 510 MB (nominal 29.6 mm), the start of
the first solid black ring, with plain and with write-safe bytes. This control keeps everything the same (Memorex
DVD+R CMC MAG M01, 4x SAO BURNFREE, the app's Burner and media check) except the content: the first 2,295,104 sectors
of `../dvd-05-random-control/random.iso` (seeded random, no long runs).
- Burns past 510 MB / completes: the black ring caused the failures. This disc is then the substrate for discprobe
  geometry timing (read-only).
- Fails near 486 MiB again: position/strategy with this media at 4x. Next: another speed.
Run: `python3 burn.py` from `app/` (it checks the disc first).

## Result (2026-11-12)
**Burned in full.** 4,700,372,992 / 4,700,372,992 bytes (2,295,104 sectors) in 14:44 at 3.8x average, min drive
buffer 89%, BURN-Free used 12 times, fixated cleanly, exit 0. Same drive, speed and media pack as dvd-11/12, which both
failed at ~510 MB (29.6 mm, the first solid black ring). So the M01 media and 4x are fine; long black A5 runs are what
this media/drive can't write, and the dvd-12 write-safe level wasn't strong enough to break them up.
Next: measure this disc read-only with discprobe (geo, then disexport) for the real spiral.

## Measurement (2026-11-12, read-only)
- `discprobe timing`: CAV, 2355 rpm. Stock `geo` (constant pitch) stopped at rung 15 with 1-2 deg residuals
  (chi2 guard), i.e. a slightly non-constant pitch, not a wrong turn count.
- `discprobe.geo_ext_run` (cubic DIS pitch, photo-analysis venv for numpy): 30 rungs, 25.28-57.19 mm,
  chi2/dof 0.06, residual rms 0.148 deg, no wave (unlike the DVD-RW). Angle sigma 0.82 deg over the measured span.
- **Preset:** inner 24.16131 mm, outer 57.91446 mm, pitch -2.107e-4 / 3.410e-4 / -1.776e-4
  (`timing/results/geoext-disk11-20261112-083235/dis_preset.json`; its id/name fields are the runner's DVD-RW
  defaults, ignore them). Applied to app preset `memorex-dvd+r-cmc-m01`, still marked not ready.
