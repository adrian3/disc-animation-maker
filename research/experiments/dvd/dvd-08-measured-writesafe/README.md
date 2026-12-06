# DVD-R disc 8: measured geometry + write-safe bytes (prepared 2026-11-10 by Claude)

- **Geometry:** this drive's own timing measurement of a Memorex DVD-R RITEKF1 (`../dvd-06-random-control-dvd-r/timing/`):
  22 rungs, 0.159° RMS, σ about 0.16° over 24–58 mm; 5 independent targets within 0.19°. DIS preset (`preset.json`, via
  `discprobe disexport`): inner 23.934850, outer 58.011881 mm, 2,298,496 sectors, 133.3 nm, near-zero cubic terms.
  The borrowed `ritek-dvd-r-e-series` preset (MATSHITA drive, 24.0631/58.2337) differs by about 0.5% in u.
- **Pattern** (`make_target.py`): mostly white; 8 black 8° spokes from 26 to 57 mm, plus 0.8 mm black rings at 30, 40 and 50 mm.
  About 22% black (the failing dvd-01 target was about 50% black from LBA 0).
- **Write-safe** (`write_safe.py`): reproduces PR #188 `ApplyWriteSafe` level 2 in the scrambled domain. Black A5 → every 2nd
  byte cycles 58/5D/B0/B7; white 92 → every 4th byte cycles 90/94/98/9D; 9B guards untouched. Tone index = LBA×2048 + offset.
  Verified: the synthetic test matches the scalar reference rule exactly, and the scrambler unscrambles the real dvd-01 ISO
  to only A5/92/9B. Expect lighter blacks.
- **Burn:** 4× (the speed the geometry was measured at), SAO, BURNFREE, same as the failures. If it fails, try 8× next
  (PR #188's write-safe successes were at 8×) or another DVD-R brand.
To try this geometry and byte treatment, use **Memorex DVD-R: measured (write-safe)** in the app with the built-in test pattern.

## Result (2026-11-10, Ade)
**Success: the burn completed and the spokes image is visible.** First working DVD-R picture on this drive. Recipe: drive-measured RITEKF1 geometry, PR #188-style write-safe level 2, a mostly white pattern, 4x SAO.
