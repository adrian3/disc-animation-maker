"""Chain measurement for discs whose angle map wobbles around any smooth spiral (added 2026-11-10, Claude).

The Memorex DVD-RW (CMCW03) shows a +/-10 deg wave (period ~450k sectors) around the best
DiscImageStudio cubic-pitch spiral, so a ladder that extrapolates a smooth model far ahead
fails. Here each new target is only STEP sectors beyond a measured one, and its phase is
predicted as  smooth DIS model + residual extrapolated linearly from the nearest rungs, so
the whole-turn count stays safe. Earlier rungs measured against the SAME reference LBA can
be loaded and reused (one of them is re-measured first as a consistency check).

Outputs: targets.csv, summary.json (smooth DIS fit), warp.csv (residual angle per rung, for
pre-rotating the artwork), dis_preset.json.

python3 -m discprobe.geo_chain --drive disk11 --out DIR --ref-lba 1137440 --prev targets.csv --prev-summary summary.json
"""
import argparse, csv, json, math, os, sys

import numpy as np

from . import __main__ as M
from . import geo as G
from .geo import write_outputs
from .geo_ext import LadderX


def load_prev(path, max_lba=None):
    out = []
    with open(path) as f:
        for r in csv.DictReader(f):
            lba = int(r["lba"])
            if max_lba is not None and lba > max_lba:
                continue
            out.append({"lba": lba, "n": float(r["n_bits"]), "phase_deg": float(r["phase_deg"]),
                        "sigma_deg": float(r["sigma_deg"]), "std_deg": float(r["std_deg"]), "used": int(r["used"]),
                        "predicted_deg": float(r["predicted_deg"]), "unwrapped_deg": float(r["unwrapped_deg"]),
                        "period_ms": float(r["period_ms"]), "source": "previous run"})
    return out


class Chain:
    def __init__(self, lad: LadderX, step: int, log=print):
        self.lad, self.step, self.log = lad, step, log

    def residuals(self):
        t = sorted(self.lad.targets, key=lambda x: x["n"])
        n = np.array([x["n"] for x in t])
        r = np.array([x["unwrapped_deg"] - math.degrees(self.lad._predict(x["n"])) for x in t])
        return n, r

    def predict_deg(self, n_new):
        n, r = self.residuals()
        if n_new <= n[0] or n_new >= n[-1]:
            side = slice(-3, None) if n_new >= n[-1] else slice(0, 3)
            nn, rr = n[side], r[side]
            if len(nn) >= 2:
                k, b = np.polyfit(nn, rr, 1)
                res = k * n_new + b
            else:
                res = rr[-1]
        else:
            res = float(np.interp(n_new, n, r))
        return math.degrees(self.lad._predict(n_new)) + res

    RAMP = (2000, 6000, 16000)   # first steps of every chain, before the full STEP
    MAX_JUMP = 40.0              # a rung further than this from its prediction is not kept

    def add(self, lba, prev_lba):
        """Measure lba; if it lands too far from its prediction, discard it and try halfway back.
        Returns the LBA actually accepted, or None if a measurement failed."""
        lad = self.lad
        for attempt in range(4):
            n = lad._n_end(lba)
            pred = self.predict_deg(n)
            m = lad._measure_retry(lba)
            if m is None:
                self.log(f"  LBA {lba}: skipped (no stable measurement)")
                return None
            k = round((pred - m["phase_deg"]) / 360.0)
            jump = m["phase_deg"] + 360.0 * k - pred
            if abs(jump) <= self.MAX_JUMP:
                lad._add(m, pred)
                m["source"] = "this run"
                lad.fit()
                self.log(f"  rung {len(lad.targets):2d}: LBA {lba:>8}  off prediction {jump:+7.2f} deg")
                return lba
            half = lad._allowed((lba + prev_lba) // 2)
            self.log(f"  LBA {lba}: {jump:+.1f} deg from prediction, not kept; trying {half} instead")
            if half is None or half == prev_lba or half == lba:
                break
            lba = half
        raise RuntimeError(f"could not extend the chain past LBA {prev_lba} safely")

    def _walk(self, start, sign, limit):
        lad = self.lad
        cur, i = start, 0
        have = {t["lba"] for t in lad.targets}
        while True:
            s = self.RAMP[i] if i < len(self.RAMP) else self.step
            nxt = lad._allowed(cur + sign * s)
            if nxt is None or nxt in have or (sign > 0 and nxt > limit) or (sign < 0 and nxt < limit) or nxt == cur:
                break
            acc = self.add(nxt, cur)
            if acc is None:
                cur = nxt  # unreadable spot: skip over it
            else:
                cur = acc; have.add(acc)
            i += 1

    def run(self, lo, hi):
        lbas = [t["lba"] for t in self.lad.targets]
        self._walk(max(lbas), +1, hi)
        self._walk(min(lbas), -1, lo)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--drive", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ref-lba", type=int, required=True)
    ap.add_argument("--prev", help="targets.csv of an earlier run with the same reference LBA")
    ap.add_argument("--prev-summary", help="its summary.json (for the phase constant)")
    ap.add_argument("--prev-max-lba", type=int, help="ignore earlier rungs beyond this LBA (untrusted)")
    ap.add_argument("--total-sectors", type=int, default=2298496)
    ap.add_argument("--range", default="0.02-0.97")
    ap.add_argument("--step", type=int, default=48000)
    ap.add_argument("--speed", type=int, default=5540)
    ap.add_argument("--reps", type=int, default=24)
    ap.add_argument("--host-delay-ms", type=float, default=100.0)
    ap.add_argument("--min-sigma-deg", type=float, default=0.7)
    a = ap.parse_args(argv)
    G.MIN_SIGMA_DEG = a.min_sigma_deg
    args = argparse.Namespace(sim=None, drive=a.drive, seed=1, out=a.out)
    dev = M._open(args)
    lad = LadderX(dev, total_sectors=a.total_sectors, r0_mm=24.0, pitch_um=0.74, bit_nm=133.3, reps=a.reps,
                  speed_kbs=a.speed, host_delay_ms=a.host_delay_ms, ref_lba=a.ref_lba)
    out = M._outdir(args, "geochain", dev)
    ok = False
    try:
        tp = lad.tp
        tp.setup(); tp.cache_test()
        last = tp.last_lba
        lo_f, hi_f = (float(x) for x in a.range.split("-"))
        lad.ranges = [(int(last * lo_f) // 16 * 16, int(last * hi_f) // 16 * 16)]
        lad.ref = lad._allowed(a.ref_lba)
        if lad.ref != a.ref_lba:
            raise RuntimeError(f"reference {a.ref_lba} is not usable (nearest {lad.ref})")
        lad.n_ref = lad._n_end(lad.ref)
        lad.log(f"Reference LBA {lad.ref}; range {lad.ranges}")
        lad.settle()
        if a.prev:
            lad.targets = load_prev(a.prev, a.prev_max_lba)
            if a.prev_summary:
                lad.c = math.radians(json.load(open(a.prev_summary))["fit"]["c_deg"])
            lad.fit()
            # consistency check against the earlier run
            check = max(lad.targets, key=lambda t: t["lba"])
            m = lad._measure_retry(check["lba"])
            if m is None:
                raise RuntimeError("could not re-measure the check rung")
            d = (m["phase_deg"] - check["phase_deg"] + 180) % 360 - 180
            lad.log(f"Re-measured LBA {check['lba']}: {m['phase_deg']:.2f} deg vs {check['phase_deg']:.2f} earlier ({d:+.2f})")
            if abs(d) > 5:
                raise RuntimeError("phase differs from the earlier run by more than 5 deg; earlier rungs can't be reused")
            lad.log(f"Loaded {len(lad.targets)} earlier rungs.")
        else:
            for i, turns in enumerate(G.FIRST_TURNS):
                lba = lad._allowed(lad._lba_at_turns(turns)); m = lad._measure_retry(lba)
                pred = math.degrees(lad._predict(m["n"]))
                if i == 0:
                    lad.c = math.radians(((m["phase_deg"] - pred + 180) % 360) - 180)
                    pred = math.degrees(lad._predict(m["n"]))
                lad._add(m, pred)
            lad.fit()
        Chain(lad, a.step, lad.log).run(*lad.ranges[0])
        ok = True
    except RuntimeError as e:
        print(f"stopped: {e}")
    finally:
        dev.close() if hasattr(dev, "close") else None
    if lad.targets and lad.cov is not None:
        write_outputs(lad, out)
        res = lad.result()
        ch = Chain(lad, a.step)
        n, r = ch.residuals()
        rad = lad.model.radius(lad.p, n)
        with open(os.path.join(out, "warp.csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["n_bits", "radius_mm", "residual_deg"])
            for a_, b_, c_ in zip(n, rad, r):
                w.writerow([f"{a_:.0f}", f"{b_:.5f}", f"{c_:.4f}"])
        preset = dict(res["dis_preset"], id="ade-memorex-dvd-rw-cmcw03-gx40n",
                      displayName="Memorex DVD-RW CMCW03 (GX40N chain measurement, smooth part)")
        json.dump({"preset": preset, "fit": res, "warp": "warp.csv: add residual_deg as artwork pre-rotation"},
                  open(os.path.join(out, "dis_preset.json"), "w"), indent=2)
        print(f"\nRungs: {len(lad.targets)}; smooth fit residual rms {np.sqrt(np.mean(r ** 2)):.2f} deg, "
              f"max {np.max(np.abs(r)):.2f} deg (this wave is corrected by pre-rotating the artwork)")
        print(f"Measured {float(rad.min()):.2f}-{float(rad.max()):.2f} mm. Files: {out}")
        if ok:
            print("GEOCHAIN DONE")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
