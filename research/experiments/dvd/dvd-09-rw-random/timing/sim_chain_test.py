"""Offline check of geo_chain on a simulated DVD whose angle map has a +/-10 deg wave (period 450k sectors)
around a cubic-pitch DIS spiral. Run 1 measures 2-50 %; run 2 reuses it (same reference) and extends to 97 %."""
import sys, math, os, glob, csv, shutil
sys.path.insert(0, sys.argv[1])
import numpy as np
from discprobe.sim import SimDrive
from discprobe.geo_ext import DisModel
from discprobe.calib import SECTOR_BITS
from discprobe import __main__ as M, geo_chain as C
T = 2298496; P = [24.10, 57.88, 0.03, -0.01, -0.04]; A = math.radians(10); PER = 450000 * SECTOR_BITS
m = DisModel(T, 133.3)
def true_theta(n): return float(m.theta(P, n)) + A * math.sin(2 * math.pi * n / PER + 0.7)
class Wavy:
    r0_mm = P[0]; pitch_mm = 0.74e-3
    def radius(self, s): return float(m.radius(P, s * SECTOR_BITS))
    def angle(self, s): return true_theta(s * SECTOR_BITS)
def opener(args):
    d = SimDrive(mode="cav", seed=7, capacity=2297888, fua_honoured=True); d.spiral = Wavy(); d._head_r = P[0]; return d
M._open = opener
out = "/tmp/chain-test"; shutil.rmtree(out, ignore_errors=True)
REF = 1137440
C.main(["--drive", "sim", "--out", out, "--ref-lba", str(REF), "--range", "0.02-0.50", "--speed", "0"])
d1 = sorted(glob.glob(out + "/geochain-*"))[-1]
C.main(["--drive", "sim", "--out", out, "--ref-lba", str(REF), "--prev", d1 + "/targets.csv",
        "--prev-summary", d1 + "/summary.json", "--speed", "0"])
d2 = sorted(glob.glob(out + "/geochain-*"))[-1]
import json
pr = json.load(open(d2 + "/dis_preset.json"))["preset"]
fitp = [pr["innerRadiusMm"], pr["outerRadiusMm"], pr["pitchLinear"], pr["pitchQuadratic"], pr["pitchCubic"]]
w = list(csv.DictReader(open(d2 + "/warp.csv")))
wn = np.array([float(x["n_bits"]) for x in w]); wr = np.radians([float(x["residual_deg"]) for x in w])
ns = np.linspace(0.03, 0.96, 400) * 2297888 * SECTOR_BITS
nref = (REF // 16 + 1) * 16 * SECTOR_BITS
est = (m.theta(fitp, ns) - float(m.theta(fitp, nref))) + np.interp(ns, wn, wr)
tru = np.array([true_theta(x) - true_theta(nref) for x in ns])
d = np.degrees(est - tru); d -= np.mean(d)
smooth_only = np.degrees((m.theta(fitp, ns) - float(m.theta(fitp, nref))) - tru); smooth_only -= smooth_only.mean()
print(f"\nangle error, smooth preset only: max {np.max(np.abs(smooth_only)):.2f} deg; with warp: max {np.max(np.abs(d)):.2f} deg, rms {np.sqrt(np.mean(d**2)):.2f}")
shutil.rmtree(out, ignore_errors=True)
