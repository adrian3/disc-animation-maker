# Moser Baer CD-R measured with drive timing

The earlier tests started from 74-minute or photo-estimated radii and showed no spokes. This test used the upstream 80-minute preset
`verbatim-azo-43438`: 24.837775–58.020875 mm, 359,848 geometry sectors, 1200 mm/s, zero
pitch coefficients. Output is 359,000 sectors, the same as discs 2–3.

Pattern: the official three-band AngleSweepBands coarse target (in `base/`) plus the
same four 20° black spoke segments as disc 3, placed only in the white gaps with 1.1 mm guards
(`make_spokes.py`, adapted from disc 3's `make_hybrid.py`).

How to read the result:
- Spokes visible and radial → the pack matches the 43438 preset closely. Use that geometry
  (then the boundary/fine stages) for artwork.
- Rings only → photograph it anyway. The bands now start much closer to the true geometry,
  so the coarse angle reader has a real chance on a full-resolution photo.

The disc was written at 10× in session-at-once mode. To try this geometry in the app, use the **80-minute CD-R trial** preset.

## Result (2026-11-09, Ade)
Burned OK: cdrecord exit 0, 503.7 s writing, BURN-Free used 6 times (as on discs 2–3).
**All rings visible; no spoke wedges.** The pack does not match the 43438 preset closely
enough for angular placement. Next: photograph this disc at full resolution (original camera
file into `photos/`), then run the coarse six-edge measurement and the angle reader on it. Disc 3's
existing 4032×3024 photo can be run the same way. Both discs' generation radii are
within the pilots' ±0.65 mm lock range of both estimates.

## Photo analysis (2026-11-09, Claude)
`photos/IMG_0066.HEIC` (3024×4032) and `photos/disc4-photo-analysis.json`. Rim and hole fits
are clean (0.67 / 0.52 px RMS; diameter ratio 8.01). The six band edges are visible at about 3–5 grey
levels after enhancement. Radial-only estimate (359,848 sectors): r0 ≈ 24.62–24.75 mm,
r1 ≈ 57.35–57.53 mm. **The fine angular pilot stripes are not visible**, so the photo route has hit its
contrast limit for angle calibration. Recommended next: drive-timing measurement of this burned
disc with `local/tools/discprobe-macos` (photo-free; measured 0.17° on a DVD-R). It needs a
CD adaptation: `calib.SECTOR_BITS` is DVD's 38,688; a CD sector is 98 × 588 = 57,624 channel bits,
with a 1.2 m/s-equivalent bit of about 277.7 nm. The result then needs converting to a DIS CD preset.

## Drive-timing measurement
- `local/tools/discprobe-macos/discprobe/geo.py` patched for CD: 57,624 channel bits per sector,
  1-sector reads, chosen automatically when the disc is a CD. The DVD path is unchanged (original saved as
  `geo.py.dvd-original`; upstream selftest passes).
- `timing/sim_cd_test.py`: offline check on a simulated CD drive (cache-evict strategy). It recovered r0
  24.62611 mm vs truth 24.62610, pitch 1.463611 vs 1.463609 µm, worst angle error 0.73°. It needs
  `--host-delay-ms 300`: with the 25 ms default, evict-mode reads are spaced so regularly that the
  period estimator locks onto an alias.
- **Read commands.** In a [patched discprobe-macos checkout](../../../tools/discprobe-extensions/README.md), replace
  `disk10` with the ID from `python3 -m discprobe list`. The speed value 65535 requests the drive's maximum read speed.

  ```sh
  python3 -m discprobe timing --drive disk10 --speed 65535 --reps 24 --period-reads 40 --host-delay-ms 300
  python3 -m discprobe geo --drive disk10 --speed 65535 --reps 24 --max-targets 22 --host-delay-ms 300 \
    --r0-mm 24.68 --pitch-um 1.47 --bit-nm 277.6621
  ```

- Converting to a DIS CD preset (no pitch terms): r0 = u·b, p = v·b with b = 277.6621 nm;
  r1 = sqrt(r0² + p·L/π) with L = sectors × 16 mm (use 359,848).
