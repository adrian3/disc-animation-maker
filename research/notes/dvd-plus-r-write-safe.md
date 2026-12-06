# Writing dark artwork on Memorex DVD+R

Media was Memorex DVD+R 16× (CMC MAG M01), written on an HL-DT-ST GX40N at 4× in session-at-once mode. [Drive timing](../experiments/dvd/dvd-13-plus-r-random-control/README.md) gave inner and outer radii of 24.16131 and 57.91446 mm, with a cubic pitch fit and an RMS angular error of 0.15°.

The plain picture and level-2 [spoke](../experiments/dvd/dvd-12-plus-r-writesafe-spokes/README.md) trials helped isolate the failure. A [random-data control](../experiments/dvd/dvd-13-plus-r-random-control/README.md) wrote successfully. Long stretches of dark picture bytes were the failure case.

Level 3 in [`disc_tools.py`](../../app/disc_tools.py) applies the level-2 substitutions and checks the share of black tone bytes in a rolling 64-sector window. Above 40% black, it mixes the dark bytes with strong tones and seeded random bytes. The default keeps one in four black bytes at the original black value. Thin dark features retain more of their contrast.

| Test | Black bytes kept in dark areas | Result |
| --- | --- | --- |
| Artwork with 86% black in the writable ring | 25% | Wrote 4,700,372,992 bytes, fixated, and exited successfully. |
| Same artwork | 50% | Also wrote the full disc. A side-by-side visual check found no clear darkening, so the preset still uses 25%. |

The [tone grid](../experiments/dvd/dvd-16-plus-r-tone-grid/README.md) compares additional ways to make intermediate tones. The disc wrote successfully. Its physical tones were awaiting evaluation in the recorded experiment.
