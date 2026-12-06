# DVD-RW random data for timing (2026-11-10)
The Memorex DVD-RW (CMCW03) is erased and refilled with `../dvd-05-random-control/random.iso`, so it can be measured with an extended ladder (non-constant pitch).

## Extended ladder (2026-11-10, Claude)
- `discprobe/geo_ext.py` (`LadderX`): the model is DiscImageStudio's own DVD family (ri, ro, cubic relative pitch) plus
  the phase constant. It has loose priors (ri ±0.3 mm, ro ±0.5 mm, shape ±0.02), and the full covariance sets each step's
  safe reach. The fitted values are a DIS preset directly. The stock `geo.py` is unchanged.
- `discprobe/geo_ext_run.py`: CLI runner (`python3 -m discprobe.geo_ext_run --drive diskN --out DIR`). Default
  readable range is 2–97% of the disc (the stock tool uses 3–85%); max 30 rungs; writes `dis_preset.json`.
- Simulation (`timing/sim_ext_test.py`, noise about 0.8° per rung): non-constant truths recovered (e.g. 24.05/58.15/
  0.004/−0.008/0.006 → 24.04994/58.14975/0.0039/−0.0077/0.0057). Max angle error 2–5° over 3–97% of the disc.
  The real drive is about 4× less noisy.
- Run: `Measure DVD-RW (read-only).command` after `DVD-RW Random Burn.command`.

## Run 1 (2026-11-10 18:39)
Stopped at rung 8: chi2/dof 28.8, worst residual 1.2 deg. Offline refits with every whole-turn alternative for rungs 7-8 confirm the original counts (chi2 59 vs >10,000). This disc simply has about 1 deg of local scatter around the smooth DIS model (rung 4: +1.25 deg). The run script now passes --min-sigma-deg 0.7 and --chi2-abort 100; the 90-degree whole-turn check is unchanged.

## Run 2 (2026-11-10 18:56) and the wave
26 rungs; it stopped at rung 26 (chi2/dof 137). The residuals against the best cubic DIS fit oscillate by about ±10° with a
period of about 450k sectors (e.g. +6.8, −11.8, +7.0, −10.0, +11.8, −13.0). That's a wave no smooth DIS preset can represent;
adding polynomial terms only reduces it to about 3° RMS.
**Approach:** `discprobe/geo_chain.py` walks in short checked steps (2k, 6k and 16k sectors, then 48k), predicting each rung from
the smooth fit plus the residual interpolated or extrapolated from neighbouring rungs. A rung more than 40° from its prediction is
discarded and the halfway point measured instead. Earlier rungs with the same reference can be reused after a re-measure check.
Outputs `warp.csv` (residual angle per rung) for **pre-rotating the artwork** by Δθ(r) before `solve`. DIS samples the image at
polar angle −trackAngle (clockwise), so source S(r, φ) = I(r, φ − Δθ(r)) with φ = atan2(y_down, x).
Simulation (`timing/sim_chain_test.py`, ±10° wave, two-part run like the real one): max angle error 12.6° → **1.95° with the warp**
(RMS 0.73°).
Part 2: `Measure DVD-RW Part 2 (read-only).command` reuses the 24 run-2 rungs with LBA ≤ 1,144,352. Rungs at 1,389,312 and
1,578,944 are dropped as untrusted.
