"""`geo` ladder for discs whose track pitch is NOT constant (added 2026-11-10 by Claude).

The stock ladder (geo.py) predicts phases with a constant-pitch spiral (u, v). A Memorex
DVD-RW (CMCW03) broke that: a rung landed ~7 sigma from its prediction. This variant
uses DiscImageStudio's own DVD family as the model instead -- inner/outer radius plus a
cubic relative pitch p(x) = p0 (1 + c1 x + c2 x^2 + c3 x^3), x = (r - ri)/(ro - ri), p0 set
by the total track length -- so the fitted parameters ARE a DiscImageStudio preset.

Unknowns: ri, ro, c1, c2, c3 and the phase constant c, with loose priors on the first
five. Every prediction carries the full covariance, so while the pitch shape is still
unknown the "safe" reach stays short and the ladder climbs in small steps; it widens as
the shape gets pinned down. Requires numpy (measurement path only).
"""
from __future__ import annotations

import math

import numpy as np

from .calib import SECTOR_BITS
from .geo import CHI2_ABORT, TURN_ABORT_DEG, Ladder

GRID = 20001
NAMES = ("ri_mm", "ro_mm", "c1", "c2", "c3", "c_rad")


class DisModel:
    def __init__(self, total_sectors: int, bit_nm: float, sector_bits: int = SECTOR_BITS):
        self.T, self.b, self.sb = total_sectors, bit_nm * 1e-6, sector_bits
        self._key, self._maps = None, None

    def maps(self, p):
        key = tuple(float(x) for x in p[:5])
        if key == self._key:
            return self._maps
        ri, ro, c1, c2, c3 = key
        if ro <= ri:
            raise ValueError("outer radius below inner radius")
        r = np.linspace(ri, ro, GRID)
        x = (r - ri) / (ro - ri)
        s = 1.0 + c1 * x + c2 * x * x + c3 * x ** 3
        if np.any(s <= 0):
            raise ValueError("non-positive pitch shape")
        dr = r[1] - r[0]
        f1, f2 = 2 * np.pi * r / s, 2 * np.pi / s
        su = np.concatenate([[0.0], np.cumsum((f1[1:] + f1[:-1]) * 0.5 * dr)])
        an = np.concatenate([[0.0], np.cumsum((f2[1:] + f2[:-1]) * 0.5 * dr)])
        p0 = su[-1] / (self.T * self.sb * self.b)
        self._key, self._maps = key, (su / p0 / self.b, an / p0, r)
        return self._maps

    def theta(self, p, n):
        nb, th, _ = self.maps(p)
        return np.interp(n, nb, th)

    def radius(self, p, n):
        nb, _, r = self.maps(p)
        return np.interp(n, nb, r)


STEPS = np.array([1e-5, 1e-5, 1e-6, 1e-6, 1e-6])


class LadderX(Ladder):
    def __init__(self, dev, total_sectors: int = 2298496, ri_sigma=0.3, ro_sigma=0.5, shape_sigma=0.02, **kw):
        super().__init__(dev, **kw)
        self.model = DisModel(total_sectors, self.prior.bit_nm)
        L = total_sectors * SECTOR_BITS * self.prior.bit_nm * 1e-6
        ri0 = self.prior.r0_mm
        ro0 = math.sqrt(ri0 ** 2 + self.prior.pitch_um * 1e-3 * L / math.pi)
        self.p_prior = np.array([ri0, ro0, 0.0, 0.0, 0.0])
        self.p_sig = np.array([ri_sigma, ro_sigma, shape_sigma, shape_sigma, shape_sigma])
        self.p = self.p_prior.copy()
        self.covx = None

    # ---------------------------------------------------------------- model
    def _th(self, p, n):
        return float(self.model.theta(p, n))

    def _predict(self, n):
        return self._th(self.p, n) - self._th(self.p, self.n_ref) + self.c

    def _grad(self, n):
        """d(predicted phase)/d(ri, ro, c1, c2, c3, c) at channel bit n."""
        g = []
        for i, h in enumerate(STEPS):
            up, dn = self.p.copy(), self.p.copy()
            up[i] += h; dn[i] -= h
            fu = self._th(up, n) - self._th(up, self.n_ref)
            fd = self._th(dn, n) - self._th(dn, self.n_ref)
            g.append((fu - fd) / (2 * h))
        g.append(1.0)
        return np.array(g)

    def _sigma_pred_deg(self, n) -> float:
        if self.covx is None:
            return float("inf")
        g = self._grad(n)
        return math.degrees(math.sqrt(max(float(g @ self.covx @ g), 0.0)))

    def _span_grad(self):
        lo = self._n_end(min(a for a, _ in self.ranges))
        hi = self._n_end(max(b for _, b in self.ranges) - self.blk)
        g = self._grad(hi) - self._grad(lo)
        g[5] = 0.0
        return g

    def _span_variance_after(self, lba: int) -> float:
        g = self._span_grad()
        h = self._grad(self._n_end(lba))
        s2 = math.radians(float(np.median([t["sigma_deg"] for t in self.targets]))) ** 2
        ch = self.covx @ h
        return float(g @ self.covx @ g - (g @ ch) ** 2 / (s2 + h @ ch))

    def _lba_at_turns(self, turns: float) -> int:
        d = 1e6
        rate = (self._th(self.p, self.n_ref + d) - self._th(self.p, self.n_ref - d)) / (2 * d)
        n = self.n_ref + 2 * math.pi * turns / rate
        return int(n // self.sector_bits) // self.blk * self.blk

    # ---------------------------------------------------------------- fit
    def fit(self, iters: int = 40) -> None:
        n = np.array([t["n"] for t in self.targets])
        y = np.radians([t["unwrapped_deg"] for t in self.targets])
        w = 1.0 / np.radians([t["sigma_deg"] for t in self.targets])
        x = np.concatenate([self.p, [self.c]])

        def resid(x):
            p = x[:5]
            th = self.model.theta(p, n) - self._th(p, self.n_ref) + x[5]
            return np.concatenate([(y - th) * w, (self.p_prior - p) / self.p_sig])

        def jac(x):
            cols = []
            for i in range(6):
                h = STEPS[i] if i < 5 else 1e-6
                up, dn = x.copy(), x.copy(); up[i] += h; dn[i] -= h
                cols.append((resid(up) - resid(dn)) / (2 * h))
            return -np.array(cols).T  # d(model)/dx

        lam = 1e-3
        r = resid(x); cost = r @ r
        for _ in range(iters):
            J = jac(x)
            sc = np.maximum(np.linalg.norm(J, axis=0), 1e-300)
            Js = J / sc
            A = Js.T @ Js; g = Js.T @ r
            try:
                step = np.linalg.solve(A + lam * np.diag(np.diag(A)), g) / sc
            except np.linalg.LinAlgError:
                break
            xt = x + step
            try:
                rt = resid(xt); ct = rt @ rt
            except ValueError:
                lam *= 10; continue
            if ct < cost:
                done = abs(cost - ct) <= 1e-12 * max(cost, 1e-30)
                x, r, cost = xt, rt, ct
                lam = max(lam * 0.3, 1e-12)
                if done:
                    break
            else:
                lam *= 10
                if lam > 1e9:
                    break
        J = jac(x)
        n_obs = len(n)
        chi2 = float(np.sum(r[:n_obs] ** 2))
        dof = max(1, n_obs - 1)  # priors carry the shape until enough rungs exist
        try:
            cov = np.linalg.inv(J.T @ J)
        except np.linalg.LinAlgError:
            cov = np.linalg.pinv(J.T @ J)
        self.p, self.c = x[:5].copy(), float(x[5])
        self.chi2_dof = chi2 / max(1, n_obs - 6) if n_obs > 6 else chi2 / dof
        self.covx = cov * max(1.0, self.chi2_dof)
        self.cov = self.covx  # parent checks `cov is not None`
        model = self.model.theta(self.p, n) - self._th(self.p, self.n_ref) + self.c
        for t, m in zip(self.targets, model):
            t["model_deg"] = math.degrees(float(m))
            t["residual_deg"] = t["unwrapped_deg"] - t["model_deg"]

    # ---------------------------------------------------------------- report
    def result(self) -> dict:
        n_meas = [t["n"] for t in self.targets] + [self.n_ref]
        lo, hi = min(n_meas), max(n_meas)
        g = self._grad(hi) - self._grad(lo); g[5] = 0
        sig_span = math.degrees(math.sqrt(max(float(g @ self.covx @ g), 0.0)))
        n_all_lo = 0.0
        n_all_hi = self.model.T * self.sector_bits
        g2 = self._grad(n_all_hi * 0.999) - self._grad(n_all_lo + 1); g2[5] = 0
        sig_all = math.degrees(math.sqrt(max(float(g2 @ self.covx @ g2), 0.0)))
        sd = np.sqrt(np.diag(self.covx))
        return {
            "model": "DiscImageStudio DVD family (ri, ro, cubic relative pitch) fitted directly",
            "ri_mm": float(self.p[0]), "ro_mm": float(self.p[1]),
            "c1": float(self.p[2]), "c2": float(self.p[3]), "c3": float(self.p[4]),
            "sigmas": {k: float(v) for k, v in zip(NAMES, sd)},
            "c_deg": math.degrees(self.c), "chi2_per_dof": self.chi2_dof,
            "residual_rms_deg": math.sqrt(sum(t["residual_deg"] ** 2 for t in self.targets) / len(self.targets)),
            "measured_span_mm": [float(self.model.radius(self.p, lo)), float(self.model.radius(self.p, hi))],
            "angle_sigma_measured_span_deg": sig_span, "angle_sigma_whole_disc_deg": sig_all,
            "period_ms": self.T * 1e3, "reference_lba": self.ref,
            "total_sectors": self.model.T, "bit_nm": self.prior.bit_nm,
            "dis_preset": {"totalSectors": self.model.T, "innerRadiusMm": float(self.p[0]),
                           "outerRadiusMm": float(self.p[1]), "channelBitLengthNm": self.prior.bit_nm,
                           "pitchLinear": float(self.p[2]), "pitchQuadratic": float(self.p[3]),
                           "pitchCubic": float(self.p[4])},
        }
