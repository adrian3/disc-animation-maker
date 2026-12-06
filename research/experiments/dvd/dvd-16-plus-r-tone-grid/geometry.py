"""Byte position -> disc position for a DIS `solve` image (DVD, PSN 0x30000), from the solver's own model:
pitch(r) = p0 (1 + a1 x + a2 x^2 + a3 x^3), x = (r - ri) / (ro - ri); track starts at ri, angle 0, clockwise.
A data byte's channel offset inside its sector follows the DVD recording frame (12-byte ID header, 172-byte rows,
10 PI bytes per row, 32-bit sync per 91-byte half row); exact enough to tell 7.5 mm grid cells apart.
"""
import json
import numpy as np

BITS_PER_SECTOR = 13 * 2 * 1488   # 38688 channel bits (12 data rows + 1 PO row)


class Geometry:
    def __init__(self, iso_json):
        m = json.load(open(iso_json))
        im, pp = m["imageMapping"], m["pitchPolynomial"]
        self.ri, self.ro = im["innerRadiusMm"], im["outerRadiusMm"]
        self.bit_mm = im["channelBitLengthNm"] * 1e-6
        a = (pp["constant"], pp["linear"], pp["quadratic"], pp["cubic"])  # micrometres
        r = np.linspace(self.ri, self.ro, 400001); x = (r - self.ri) / (self.ro - self.ri)
        p = (a[0] + a[1] * x + a[2] * x * x + a[3] * x ** 3) * 1e-3          # mm
        dr = np.diff(r)
        s = np.concatenate([[0], np.cumsum(2 * np.pi * 0.5 * (r[1:] / p[1:] + r[:-1] / p[:-1]) * dr)])
        th = np.concatenate([[0], np.cumsum(2 * np.pi * 0.5 * (1 / p[1:] + 1 / p[:-1]) * dr)])
        self.r_tab, self.s_tab, self.th_tab = r, s, th
        self.track_mm = s[-1]

    def channel_offset(self, j):
        q = j + 12; row = q // 172; col = q % 172
        return row * 2976 + np.where(col < 91, 32 + col * 16, 1488 + 32 + (col - 91) * 16)

    def position(self, lba, j):
        """(r_mm, theta_rad) for sector lba, data byte j (arrays broadcast)."""
        s = (lba * BITS_PER_SECTOR + self.channel_offset(j)) * self.bit_mm
        r = np.interp(s, self.s_tab, self.r_tab); th = np.interp(s, self.s_tab, self.th_tab)
        return r, th
