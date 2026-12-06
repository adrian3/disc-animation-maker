# DVD+R disc 2: nominal geometry + write-safe spokes (prepared 2026-11-11 by Claude)

Same media, geometry, pattern and burn as disc 1 (`../dvd-11-plus-r-nominal-spokes/`), with the app preset's
`writeSafe: true`: PR #188 write-safe level 2 (`app/disc_tools.py writesafe`, PSN = 0x30000 + LBA, which matches the
DVD+R's physical start 0x30000). Counts: A5 1,038,129,071 (half replaced: 519,064,896), 92 3,433,353,838
(686,670,795 replaced), 2,295,104 sectors. DIS `simulate` classifies only plain A5/92, so it can't preview this image.

Built (`build.py`) and to be burned (`burn.py`) through the app's own engine.
Expect lighter blacks than plain. If it burns: straight spokes = nominal geometry fits; curving spokes = measure this
disc read-only (discprobe geo) and burn a third with the measured geometry.

## Result (2026-11-11)
**Write failed at the same place as disc 1**: 510,230,528 bytes (disc 1: 510,066,688), deferred medium error 0C/00,
buffer 98%, BURN-Free once, partial disc fixated. Speed had settled at 4.0x from about 360 MB on both discs.
Write-safe level 2 made no difference. Both failures sit at the start of the 30 mm black ring, the first place where
whole sectors are black (one sector spans about 11 degrees at 27 mm, wider than an 8-degree spoke). Not yet ruled out:
a position/strategy problem with M01 at 4x. Next discriminating test: seeded random data (no long runs) at 4x.
If that also fails near 486 MiB, the cause is position/speed, not the pattern.
