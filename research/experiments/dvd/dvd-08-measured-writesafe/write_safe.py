#!/usr/bin/env python3
"""Apply PR #188-style write-safe bytes to a DiscImageStudio DVD drawing ISO (single-layer DVD-R/+R, PSN = 0x30000 + LBA).

DiscImageStudio writes payload bytes whose *scrambled* values are 0xA5 (black), 0x92 (white) or 0x9B (read guard).
This rewrites, in the scrambled domain, exactly as PR #188's DvdGrayscalePalette.ApplyWriteSafe (level 2):
  black 0xA5: tone index % 2 == 0 -> [0x58, 0x5D, 0xB0, 0xB7][(idx // 2) % 4]
  white 0x92: tone index % 4 == 0 -> [0x90, 0x94, 0x98, 0x9D][(idx // 4) % 4]
with tone index = LBA * 2048 + byte offset. 0x9B guard bytes and anything else are left alone.
Usage: write_safe.py INPUT.iso OUTPUT.iso
"""
import sys, hashlib, json
import numpy as np

SEEDS = (1, 0x5500, 2, 0x2A00, 4, 0x5400, 8, 0x2800, 0x10, 0x5000, 0x20, 0x2001, 0x40, 0x4002, 0x80, 5)

def mask(psn):
    reg = SEEDS[(psn >> 4) & 15]; out = bytearray(2048)
    for i in range(2048):
        out[i] = reg & 255
        for _ in range(8):
            reg = ((reg << 1) | (((reg >> 14) ^ (reg >> 10)) & 1)) & 0x7FFF
    return out

MASKS = np.array([np.frombuffer(bytes(mask(0x30000 + (k << 4))), np.uint8) for k in range(16)])  # index = (lba >> 4) & 15
BLACK_STRONG = np.array([0x58, 0x5D, 0xB0, 0xB7], np.uint8)
WHITE_LIGHT = np.array([0x90, 0x94, 0x98, 0x9D], np.uint8)
CHUNK = 8192  # sectors (16 MiB)

def process(src, dst):
    counts = {"A5": 0, "92": 0, "9B": 0, "other": 0, "blackReplaced": 0, "whiteReplaced": 0}
    after = np.zeros(256, np.int64)
    off = np.arange(2048, dtype=np.int64)
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        lba = 0
        while True:
            buf = fi.read(CHUNK * 2048)
            if not buf: break
            assert len(buf) % 2048 == 0
            a = np.frombuffer(buf, np.uint8).reshape(-1, 2048).copy()
            n = a.shape[0]
            lbas = np.arange(lba, lba + n, dtype=np.int64)
            m = MASKS[(lbas >> 4) & 15]
            s = a ^ m
            idx = lbas[:, None] * 2048 + off[None, :]
            black = s == 0xA5; white = s == 0x92
            counts["A5"] += int(black.sum()); counts["92"] += int(white.sum()); counts["9B"] += int((s == 0x9B).sum())
            counts["other"] += int(n * 2048 - black.sum() - white.sum() - (s == 0x9B).sum())
            bsel = black & (idx % 2 == 0)
            s[bsel] = BLACK_STRONG[(idx[bsel] // 2) % 4]
            wsel = white & (idx % 4 == 0)
            s[wsel] = WHITE_LIGHT[(idx[wsel] // 4) % 4]
            counts["blackReplaced"] += int(bsel.sum()); counts["whiteReplaced"] += int(wsel.sum())
            after += np.bincount(s.ravel(), minlength=256)
            fo.write((s ^ m).tobytes())
            lba += n
    counts["sectors"] = lba
    counts["scrambledBytesAfter"] = {f"{i:02X}": int(c) for i, c in enumerate(after) if c}
    return counts

if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    c = process(src, dst)
    print(json.dumps(c, indent=1))
    json.dump(c, open(dst + ".writesafe.json", "w"), indent=1)
