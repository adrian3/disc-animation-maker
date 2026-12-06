"""Offline check of geo_ext.LadderX on the simulated DVD drive with a NON-constant-pitch spiral."""
import sys, math
sys.path.insert(0, sys.argv[1])
import numpy as np
from discprobe.sim import SimDrive
from discprobe.geo_ext import LadderX, DisModel
from discprobe.calib import SECTOR_BITS

TRUTH = [float(x) for x in sys.argv[2].split(",")]  # ri,ro,c1,c2,c3
T = 2298496

class DisSpiral:
    def __init__(self, p):
        self.m = DisModel(T, 133.3); self.p = p
        self.r0_mm = p[0]; self.pitch_mm = 0.74e-3
    def radius(self, sector): return float(self.m.radius(self.p, sector * SECTOR_BITS))
    def angle(self, sector): return float(self.m.theta(self.p, sector * SECTOR_BITS))

dev = SimDrive(mode="cav", seed=int(sys.argv[3]) if len(sys.argv) > 3 else 1, capacity=2297888, fua_honoured=True)
dev.spiral = DisSpiral(TRUTH); dev._head_r = TRUTH[0]
lad = LadderX(dev, total_sectors=T, r0_mm=24.0, pitch_um=0.74, bit_nm=133.3, reps=24, max_targets=28,
              speed_kbs=None, log=print)
res = lad.run()
print({k: res[k] for k in ("ri_mm", "ro_mm", "c1", "c2", "c3", "chi2_per_dof", "residual_rms_deg",
                           "angle_sigma_whole_disc_deg")})
# true vs fitted angle across the readable span, relative to the reference
m = DisModel(T, 133.3); fit = [res[k] for k in ("ri_mm", "ro_mm", "c1", "c2", "c3")]
ns = np.linspace(0.03, 0.97, 300) * 2297888 * SECTOR_BITS
nref = lad.n_ref
d = np.degrees((m.theta(fit, ns) - m.theta(fit, nref)) - (m.theta(TRUTH, ns) - m.theta(TRUTH, nref)))
print(f"angle error vs truth over 3-97% of the disc: max {np.max(np.abs(d - d.mean())):.2f} deg (after removing a constant)")
