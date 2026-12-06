#!/usr/bin/env python3
"""Numpy helpers for DVD disc images, run as a subprocess by disc_engine (the web server itself stays stdlib-only).

  disc_tools.py warp IN.png OUT.png WARP.csv SIGN
      Pre-rotate a two-tone disc image ring by ring: S(r, phi) = I(r, phi + SIGN * delta(r)), phi = atan2(y_down, x),
      delta from WARP.csv (radius_mm, residual_deg; PCHIP-interpolated). The image spans +/- HALF_WIDTH_MM, given by
      the 'halfWidthMm' line in WARP.csv's sidecar or env DISC_HALF_WIDTH_MM. Nearest-neighbour, so it stays two-tone.
      Confirmed on a Memorex DVD-RW 2026-11-10 with SIGN = +1.
  disc_tools.py writesafe IN.iso OUT.iso
      PR #188 write-safe level 2 in the DVD scrambled domain (PSN = 0x30000 + LBA). Black A5: every 2nd tone byte cycles
      58/5D/B0/B7; white 92: every 4th cycles 90/94/98/9D; 9B guards untouched. Tone index = LBA*2048 + offset.
  disc_tools.py writesafe IN.iso OUT.iso 3 [WINDOW] [THRESHOLD] [KEEP]
      Level 3 (2026-11-12): level 2 everywhere, plus large dark areas are mixed with ordinary data. Pass 1 measures
      each sector's black (A5) share; a sector whose surrounding WINDOW sectors (default 64, ~1-2 turns) are more than
      THRESHOLD (default 0.4) black is "heavy". In heavy sectors, of every 4 black bytes KEEP (default 1) stay A5, one
      becomes the strong cycle and the rest seeded random bytes (KEEP 2 = 1/2 A5, 1/4 strong, 1/4 random: darker, less
      margin). Long unbroken dark runs (the Memorex DVD+R M01 failure: write error after ~100 turns of solid black,
      while 18%-black spokes and full random data burned fine) never reach the drive; thin dark features stay black.
"""
import csv, json, os, sys
import numpy as np


def _read_png(path):
    try:
        import cv2
        return cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    except ImportError:
        from PIL import Image
        return np.array(Image.open(path).convert("L"))


def _write_png(path, img):
    try:
        import cv2
        cv2.imwrite(path, img)
    except ImportError:
        from PIL import Image
        Image.fromarray(img).save(path)


def pchip(x, y, xq):
    x = np.asarray(x, float); y = np.asarray(y, float); h = np.diff(x); d = np.diff(y) / h
    m = np.zeros_like(y)
    for k in range(1, len(x) - 1):
        if d[k - 1] * d[k] > 0:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
            m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
    m[0], m[-1] = d[0], d[-1]
    xq = np.clip(xq, x[0], x[-1]); i = np.clip(np.searchsorted(x, xq) - 1, 0, len(x) - 2)
    t = (xq - x[i]) / h[i]
    return ((2*t**3 - 3*t**2 + 1) * y[i] + (t**3 - 2*t**2 + t) * h[i] * m[i]
            + (-2*t**3 + 3*t**2) * y[i + 1] + (t**3 - t**2) * h[i] * m[i + 1])


def warp(src, dst, warp_csv, sign, half_width_mm):
    img = _read_png(src)
    n = img.shape[0]
    rows = sorted(csv.DictReader(open(warp_csv)), key=lambda r: float(r["radius_mm"]))
    rr = np.array([float(r["radius_mm"]) for r in rows]); dd = np.array([float(r["residual_deg"]) for r in rows])
    keep = np.concatenate([[True], np.diff(rr) > 1e-3]); rr, dd = rr[keep], dd[keep]
    c = (n - 1) / 2.0
    mm_per_px = 2 * half_width_mm / n
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    x = (xx - c) * mm_per_px; y = (yy - c) * mm_per_px
    r = np.hypot(x, y); phi = np.arctan2(y, x)
    src_phi = phi + sign * np.radians(pchip(rr, dd, r))
    sx = np.clip(np.rint(r * np.cos(src_phi) / mm_per_px + c), 0, n - 1).astype(np.intp)
    sy = np.clip(np.rint(r * np.sin(src_phi) / mm_per_px + c), 0, n - 1).astype(np.intp)
    _write_png(dst, img[sy, sx])
    print(json.dumps({"warp": "ok", "deltaRangeDeg": [float(dd.min()), float(dd.max())],
                      "radiusRangeMm": [float(rr.min()), float(rr.max())], "sign": sign}))


SEEDS = (1, 0x5500, 2, 0x2A00, 4, 0x5400, 8, 0x2800, 0x10, 0x5000, 0x20, 0x2001, 0x40, 0x4002, 0x80, 5)


def _mask(psn):
    reg = SEEDS[(psn >> 4) & 15]; out = bytearray(2048)
    for i in range(2048):
        out[i] = reg & 255
        for _ in range(8):
            reg = ((reg << 1) | (((reg >> 14) ^ (reg >> 10)) & 1)) & 0x7FFF
    return out


def writesafe(src, dst, level=2, window=64, threshold=0.4, keep=1):
    if level >= 3:
        return writesafe3(src, dst, window, threshold, keep)
    masks = np.array([np.frombuffer(bytes(_mask(0x30000 + (k << 4))), np.uint8) for k in range(16)])
    strong = np.array([0x58, 0x5D, 0xB0, 0xB7], np.uint8); light = np.array([0x90, 0x94, 0x98, 0x9D], np.uint8)
    off = np.arange(2048, dtype=np.int64); lba = 0; counts = {"A5": 0, "92": 0, "blackReplaced": 0, "whiteReplaced": 0}
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        while True:
            buf = fi.read(8192 * 2048)
            if not buf:
                break
            a = np.frombuffer(buf, np.uint8).reshape(-1, 2048).copy(); n = a.shape[0]
            lbas = np.arange(lba, lba + n, dtype=np.int64); m = masks[(lbas >> 4) & 15]; s = a ^ m
            idx = lbas[:, None] * 2048 + off[None, :]
            black = s == 0xA5; white = s == 0x92
            counts["A5"] += int(black.sum()); counts["92"] += int(white.sum())
            b = black & (idx % 2 == 0); s[b] = strong[(idx[b] // 2) % 4]
            w = white & (idx % 4 == 0); s[w] = light[(idx[w] // 4) % 4]
            counts["blackReplaced"] += int(b.sum()); counts["whiteReplaced"] += int(w.sum())
            fo.write((s ^ m).tobytes()); lba += n
    counts["sectors"] = lba
    print(json.dumps(counts))


def writesafe3(src, dst, window=64, threshold=0.4, keep=1):
    if keep not in (1, 2, 3):
        raise ValueError("keep must be 1, 2 or 3 (of every 4 black bytes)")
    kept_q = (0, 2, 3)[:keep]
    masks = np.array([np.frombuffer(bytes(_mask(0x30000 + (k << 4))), np.uint8) for k in range(16)])
    strong = np.array([0x58, 0x5D, 0xB0, 0xB7], np.uint8); light = np.array([0x90, 0x94, 0x98, 0x9D], np.uint8)
    off = np.arange(2048, dtype=np.int64); chunk = 8192
    # Pass 1: black share per sector.
    shares = []; lba = 0
    with open(src, "rb") as fi:
        while True:
            buf = fi.read(chunk * 2048)
            if not buf:
                break
            a = np.frombuffer(buf, np.uint8).reshape(-1, 2048); n = a.shape[0]
            m = masks[(np.arange(lba, lba + n) >> 4) & 15]
            shares.append(((a ^ m) == 0xA5).mean(axis=1)); lba += n
    share = np.concatenate(shares); total = len(share)
    c = np.concatenate([[0.0], np.cumsum(share)]); h = window // 2
    lo = np.clip(np.arange(total) - h, 0, total); hi = np.clip(np.arange(total) + h + 1, 0, total)
    heavy = (c[hi] - c[lo]) / (hi - lo) > threshold
    counts = {"level": 3, "window": window, "threshold": threshold, "keep": f"{keep}/4", "sectors": total, "heavySectors": int(heavy.sum()),
              "maxLocalBlack": float(((c[hi] - c[lo]) / (hi - lo)).max()), "A5": 0, "92": 0,
              "blackKept": 0, "blackStrong": 0, "blackRandom": 0, "whiteReplaced": 0}
    # Pass 2: rewrite.
    lba = 0
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        while True:
            buf = fi.read(chunk * 2048)
            if not buf:
                break
            a = np.frombuffer(buf, np.uint8).reshape(-1, 2048).copy(); n = a.shape[0]
            lbas = np.arange(lba, lba + n, dtype=np.int64); m = masks[(lbas >> 4) & 15]; s = a ^ m
            idx = lbas[:, None] * 2048 + off[None, :]; hv = heavy[lba:lba + n][:, None]
            black = s == 0xA5; white = s == 0x92
            counts["A5"] += int(black.sum()); counts["92"] += int(white.sum())
            q = idx % 4
            st = black & (np.where(hv, q == 1, q % 2 == 0))
            rn = black & hv & (q != 1) & ~np.isin(q, kept_q)
            rnd = np.random.default_rng(lba).integers(0, 256, size=s.shape, dtype=np.uint8)
            s[st] = strong[(idx[st] // 2) % 4]; s[rn] = rnd[rn]
            w = white & (q == 0); s[w] = light[(idx[w] // 4) % 4]
            counts["blackStrong"] += int(st.sum()); counts["blackRandom"] += int(rn.sum())
            counts["whiteReplaced"] += int(w.sum())
            fo.write((s ^ m).tobytes()); lba += n
    counts["blackKept"] = counts["A5"] - counts["blackStrong"] - counts["blackRandom"]
    print(json.dumps(counts))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "warp":
        warp(sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5]), float(sys.argv[6]))
    elif cmd == "writesafe":
        extra = sys.argv[4:]
        writesafe(sys.argv[2], sys.argv[3], int(extra[0]) if extra else 2,
                  int(extra[1]) if len(extra) > 1 else 64, float(extra[2]) if len(extra) > 2 else 0.4,
                  int(extra[3]) if len(extra) > 3 else 1)
    else:
        sys.exit(f"unknown command {cmd}")
