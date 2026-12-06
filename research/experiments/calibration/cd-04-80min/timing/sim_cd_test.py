"""Offline check of the CD patch to discprobe's geo ladder, using a simulated CD drive.

Truth: r0 24.70 mm, pitch 1.468 um, 16.048 mm per sector (0.3 % off DIS's 16.000 mm).
Re-expressed at 16.000 mm per sector, that is r0 24.6261 mm, pitch 1.46361 um, which is
what the fit should report when run with --bit-nm 277.6621.
"""
import math, sys, os
sys.path.insert(0, sys.argv[1])
from discprobe.sim import SimDrive
from discprobe.geometry import Spiral, CD_SECTOR_MM
from discprobe.scsi import ScsiResult, Sense, check_allowed
from discprobe.geo import Ladder

class SimCD(SimDrive):
    def __init__(self, **kw):
        super().__init__(capacity=359000, rev_period_ms=12.0, fua_honoured=False, **kw)
        self.block = 1
        self.spiral = Spiral(24.70, 1.468e-3, CD_SECTOR_MM * 1.003)
        self._head_r = self.spiral.r0_mm
    def execute(self, cdb, data_len=0, direction=1, timeout_s=30):
        op = cdb[0]
        if op == 0x46:
            res = super().execute(cdb, data_len, direction, timeout_s)
            return ScsiResult(0, bytes([0, 0, 0, 4, 0, 0, 0x00, 0x09])[:data_len], None, res.t_start_ns, res.t_end_ns)
        if op == 0x43:
            res = super().execute(cdb, data_len, direction, timeout_s)
            d = bytes([0, 18, 1, 1, 0, 0x10, 1, 0, 0, 0, 0, 0, 0, 0x10, 0xAA, 0, *self.capacity.to_bytes(4, "big")])
            return ScsiResult(0, d[:data_len], None, res.t_start_ns, res.t_end_ns)
        if op == 0xBE:
            check_allowed(cdb)
            lba = int.from_bytes(cdb[2:6], "big"); count = int.from_bytes(cdb[6:9], "big")
            t_issue = self._clock + 15e-6 + self.rng.uniform(0, 10e-6)
            if count == 0 or lba + count > self.capacity:
                self._clock = t_issue + 2e-4
                return ScsiResult(2, b"", Sense(5, 0x21, 0), int(t_issue * 1e9), int(self._clock * 1e9))
            t_end = self._read(t_issue, lba, count, False)
            self._clock = t_end
            return ScsiResult(0, bytes(min(data_len, 2352 * count)), None, int(t_issue * 1e9), int(t_end * 1e9))
        return super().execute(cdb, data_len, direction, timeout_s)

dev = SimCD(mode="cav", seed=3)
lad = Ladder(dev, r0_mm=24.68, pitch_um=1.47, bit_nm=277.6621, reps=24, max_targets=22, speed_kbs=None, host_delay_ms=300.0,
             log=print)
res = lad.run()
print("method", lad.tp.method, "strategy", lad.tp.strategy, "blk", lad.blk, "bits", lad.sector_bits)
r0 = res["r0_mm_at_bit"]; p = res["pitch_um_at_bit"]
print(f"fit r0 {r0:.5f} mm (truth 24.62610), pitch {p:.6f} um (truth 1.463609), "
      f"angle sigma {res['angle_sigma_measured_span_deg']:.3f} deg, chi2/dof {res['chi2_per_dof']:.2f}")
# angle error of the fit against truth across the CD, in degrees
b = 277.6621e-6; u, v = res["u"], res["v"]
true = Spiral(24.70, 1.468e-3, CD_SECTOR_MM * 1.003)
worst = 0.0
for s in range(1000, 359000, 3000):
    n = s * 57624
    th_fit = 2 * n / (math.sqrt(u * u + v * n / math.pi) + u)
    worst = max(worst, abs(math.degrees(th_fit - true.angle(s)) - math.degrees(2 * 1000 * 57624 / (math.sqrt(u*u+v*1000*57624/math.pi)+u) - true.angle(1000))))
print(f"worst angle error vs truth (relative to sector 1000): {worst:.2f} deg")
