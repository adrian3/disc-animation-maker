# DVD+R disc 1: nominal geometry spokes (prepared 2026-11-11 by Claude)

Media: Memorex DVD+R 16x 4.7 GB, ATIP maker **CMC MAG**, media code **M01**. Format info from the blank disc
(`cdrecord -atip`): book type DVD+R 1.1, 1 layer, 0.267 um/bit (133.3 nm channel bit), 0.74 um/track,
2,295,104 sectors (PSN 0x30000-0x26053F).

- **Geometry (not measured):** nominal. Data starts at 24.0 mm; with 0.74 um pitch and 133.3 nm bits the area model
  puts 2,295,104 sectors out to 58.00 mm. Constant pitch. App preset `memorex-dvd+r-cmc-m01` (calibrated: false).
- **Pattern:** `make_target.py` from disc 8 (DVD-R): 8 black 8-degree spokes 26-57 mm, 0.8 mm rings at 30/40/50 mm,
  22% black.
- **Bytes:** plain A5/92 with the periodic 9B read-compatibility guard, no write-safe step (the CMC MAG DVD+R DL
  burned plain pictures fine).
- **Built and burned through the app's own engine** (`build.py`, `burn.py`), so the preset, the new media-code check
  and the Burner are exercised end to end. Pre-burn check: DVD+R, empty, CMC MAG, M01.
- Decode check (`encoded-preview.png`, DIS `simulate`): 36,721,664 / 36,721,664 samples classified.
- Burn: 4x SAO, BURNFREE.

What to look for: straight spokes = the nominal geometry already fits. Spokes that curve into spirals (more toward
the outside) = the spiral differs from nominal; disc 1 is then measured read-only with discprobe and disc 2 is
burned with the measured geometry.

## Result (2026-11-11)
**Write failed** at 510,066,688 bytes (LBA 249,056, nominal radius 29.64 mm): deferred medium error 0C/00, drive buffer
99% full, BURN-Free used once; cdrecord then fixated the partial disc (exit 254). The spokes (26 mm on) wrote fine; the
failure lines up with the first solid 0.8 mm black ring (29.6-30.4 mm), the first long unbroken A5 run. Same
pattern-dependent failure as Memorex DVD-R RITEKF1 (dvd-01/02), where write-safe bytes (dvd-08) fixed it.
Disc 1 holds only 24-29.6 mm of data: too short a span to measure the spiral. Next: dvd-12, write-safe.
