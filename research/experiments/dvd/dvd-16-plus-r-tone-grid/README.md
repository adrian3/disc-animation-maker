# DVD+R disc 6: tone grid (prepared 2026-11-12 by Claude)

Memorex DVD+R M01, measured spiral (dvd-13), 4x SAO. 120 patches (4.5 mm, 7.5 mm pitch) testing 36 tones three times
(inner/middle/outer band) plus plain A5/92 references. `preview.png` (predicted look), `legend.png` (numbers -> tones).
- Tones (`tones.py`): 16 single bytes spanning 92 -> A5 by predicted darkness; A5/92 byte mixes 1/8-7/8;
  pixel dither 1/8-7/8 (drawn by DIS); write-safe 2 black/white, level 3 keep 1/2/3, random.
  Predicted darkness = NRZI transition density from DIS `encode` (pit share is always 50%; A5 = 5 transitions per
  codeword, 92 = 2), normalised 92 -> 0, A5 -> 1.
- Build: DIS `solve` of `grid-A.png` (byte patches only) and `grid-B.png` (everything DIS draws); `build_iso.py` takes
  B and rewrites every byte that is A5 in A with its patch's pattern, placed by `geometry.py` (DIS's own pitch model;
  99.65% of A's A5 bytes land on black pixels). Stats (`out/build-stats.json`): 1,083,195,345 patch bytes, 0
  unassigned, max 0.017 mm outside a patch, no empty patch.
- Burn safety: worst 64-sector window 22% plain A5 (the [50% true-black experiment](../../../notes/dvd-plus-r-write-safe.md) had about 43%), predicted darkness 30%.
- `decoded-check.png`: the finished ISO rendered back through the model (sparse sampling, hence stripes).

## Result (2026-11-12)
**Burned in full**: 4,700,372,992 bytes, 3.8x average, min drive buffer 96%, BURN-Free 11 times, fixated, exit 0.
Physical tone comparisons were pending at the end of this experiment.
