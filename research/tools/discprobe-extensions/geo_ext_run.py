"""Run the non-constant-pitch ladder (geo_ext.LadderX) on a real drive.

python3 -m discprobe.geo_ext_run --drive disk11 --out DIR [--total-sectors 2298496] [--range 0.02-0.97]
Writes targets.csv, summary.json, events.csv and dis_preset.json into a timestamped folder under DIR.
"""
import argparse, json, os, sys
from . import __main__ as M
from . import geo as G
from .geo import write_outputs
from .geo_ext import LadderX


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--drive", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--total-sectors", type=int, default=2298496)
    ap.add_argument("--range", default="0.02-0.97", help="readable fraction range of the recorded area")
    ap.add_argument("--speed", type=int, default=5540)
    ap.add_argument("--reps", type=int, default=24)
    ap.add_argument("--max-targets", type=int, default=30)
    ap.add_argument("--host-delay-ms", type=float, default=100.0)
    ap.add_argument("--r0-mm", type=float, default=24.0)
    ap.add_argument("--pitch-um", type=float, default=0.74)
    ap.add_argument("--min-sigma-deg", type=float, default=0.2,
                    help="floor on each rung's phase uncertainty; raise it for discs with ~1 deg local scatter")
    ap.add_argument("--chi2-abort", type=float, default=25.0,
                    help="stop if chi2/dof exceeds this; the worst-residual (whole-turn) check stays at 90 deg")
    a = ap.parse_args(argv)
    G.MIN_SIGMA_DEG = a.min_sigma_deg   # read by Ladder.measure at call time
    G.CHI2_ABORT = a.chi2_abort         # read by Ladder.run at call time
    args = argparse.Namespace(sim=None, drive=a.drive, seed=1, out=a.out)
    dev = M._open(args)
    lo, hi = (float(x) for x in a.range.split("-"))
    last = a.total_sectors - 609  # refined below from the disc's capacity
    lad = LadderX(dev, total_sectors=a.total_sectors, r0_mm=a.r0_mm, pitch_um=a.pitch_um, bit_nm=133.3,
                  reps=a.reps, max_targets=a.max_targets, speed_kbs=a.speed, host_delay_ms=a.host_delay_ms)
    orig_run = lad.run

    def run_with_ranges():
        lad.ranges_arg = None
        tp = lad.tp
        real_setup = tp.setup

        def setup():
            real_setup()
            n = tp.last_lba
            lad.ranges_arg = [(int(n * lo), int(n * hi))]
        tp.setup = setup
        return orig_run()

    out = M._outdir(args, "geoext", dev)
    res = None
    try:
        res = run_with_ranges()
    except RuntimeError as e:
        print(f"stopped: {e}")
    finally:
        dev.close() if hasattr(dev, "close") else None
        if lad.targets and lad.cov is not None:
            write_outputs(lad, out)
    if res:
        preset = dict(res["dis_preset"], id="ade-memorex-dvd-rw-cmcw03-gx40n",
                      displayName="Memorex DVD-RW CMCW03 (GX40N drive-timing, cubic pitch)")
        with open(os.path.join(out, "dis_preset.json"), "w") as f:
            json.dump({"preset": preset, "fit": res}, f, indent=2)
        print()
        print(f"DIS preset: inner {res['ri_mm']:.6f} mm, outer {res['ro_mm']:.6f} mm, "
              f"pitch shape {res['c1']:.3e} {res['c2']:.3e} {res['c3']:.3e}")
        print(f"chi2/dof {res['chi2_per_dof']:.2f}, residual rms {res['residual_rms_deg']:.3f} deg, "
              f"angle sigma measured span {res['angle_sigma_measured_span_deg']:.2f} deg "
              f"({res['measured_span_mm'][0]:.2f}-{res['measured_span_mm'][1]:.2f} mm), whole disc "
              f"{res['angle_sigma_whole_disc_deg']:.2f} deg")
        print(f"files: {out}")
        print("GEOEXT DONE")
    return 0 if res else 1


if __name__ == "__main__":
    sys.exit(main())
