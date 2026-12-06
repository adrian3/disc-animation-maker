# DVD-R control: random data on Memorex DVD-R (RITEKF1), 2026-11-10

Same drive, media, size, command and 4× speed as the failed picture burns (`dvd-01-test`, `dvd-02-retry-4x`).
**Burned and finalized OK**: 904.5 s writing, 3.8× average, min drive buffer 98%, exit 0. BURN-Free was used 11
times (the DVD-RW random burn used it once). Combined with `dvd-07-rw-picture-test` (the picture ISO burned OK on DVD-RW):
**the failure needs both the picture data and RITEKF1 DVD-R.** That's the pattern-dependent write failure
described in upstream PR #188 for another LG slim drive.
This disc (full random data) is the substrate for discprobe geometry timing: `timing/`.
Next: (1) timing measurement; (2) picture burn with write-safe black bytes (PR #188 approach) and the measured geometry.
