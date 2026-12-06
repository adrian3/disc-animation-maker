"""Tone candidates for the DVD+R tone grid, and their predicted darkness from DiscImageStudio's own encoder.

Every pattern is a function of the absolute tone index (LBA*2048 + offset) in the *scrambled* domain, the same domain
disc_tools.writesafe works in. Darkness is predicted from the NRZI transition density of one encoded ECC block:
EFMPlus keeps pits at 50% of the track for every byte (DSV control), so tone comes from mark length: A5 (DIS black)
gives short marks / many transitions, 92 (DIS white) long marks / few. darkness = (m - m92) / (mA5 - m92).
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "app"))
import disc_tools as T  # noqa: E402

CLI = ROOT / "local/tools/disc-image-studio/disc-image-studio"
STRONG = np.array([0x58, 0x5D, 0xB0, 0xB7], np.uint8)
LIGHT = np.array([0x90, 0x94, 0x98, 0x9D], np.uint8)
ORDER8 = np.array([0, 4, 2, 6, 1, 5, 3, 7])  # ordered spread of k-of-8 positions


def _rand(idx):
    # Seeded per-byte pseudo-random value from the tone index (stateless, so any chunk gives the same bytes).
    x = (idx.astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)) ^ np.uint64(0xD1B54A32D192ED03)
    x ^= x >> np.uint64(29); x *= np.uint64(0xBF58476D1CE4E5B9); x ^= x >> np.uint64(32)
    return (x & np.uint64(255)).astype(np.uint8)


def pattern(spec, idx):
    """Scrambled bytes for tone spec at tone indices idx (int64 array)."""
    kind = spec["kind"]
    if kind == "byte":
        return np.full(idx.shape, spec["byte"], np.uint8)
    if kind == "mix":  # k of every 8 bytes A5, the rest 92, spread
        rank = np.argsort(ORDER8)[idx % 8]
        return np.where(rank < spec["k"], 0xA5, 0x92).astype(np.uint8)
    if kind == "random":
        return _rand(idx)
    if kind == "ws2black":
        return np.where(idx % 2 == 0, STRONG[(idx // 2) % 4], 0xA5).astype(np.uint8)
    if kind == "ws2white":
        return np.where(idx % 4 == 0, LIGHT[(idx // 4) % 4], 0x92).astype(np.uint8)
    if kind == "ws3black":  # disc_tools level 3 in a heavy sector, keep k of 4
        q = idx % 4; kept = np.isin(q, (0, 2, 3)[:spec["keep"]])
        out = np.where(q == 1, STRONG[(idx // 2) % 4], _rand(idx))
        return np.where(kept, 0xA5, out).astype(np.uint8)
    raise ValueError(kind)


def _transitions(scr, tmp):
    mask = np.frombuffer(bytes(T._mask(0x30000)), np.uint8)
    (tmp / "p.bin").write_bytes((scr ^ mask).astype(np.uint8).tobytes())
    subprocess.run([CLI, "encode", "--input", tmp / "p.bin", "--output", tmp / "c.bin"], capture_output=True, check=True)
    bits = np.unpackbits(np.frombuffer((tmp / "c.bin").read_bytes(), np.uint8)).astype(np.int8)
    return float((np.diff(bits) != 0).mean())


def predict(specs, tmp):
    tmp.mkdir(parents=True, exist_ok=True)
    idx = np.arange(16 * 2048, dtype=np.int64).reshape(16, 2048) + 1_000_000 * 2048
    m = [_transitions(pattern(s, idx), tmp) for s in specs]
    lo = _transitions(np.full((16, 2048), 0x92, np.uint8), tmp); hi = _transitions(np.full((16, 2048), 0xA5, np.uint8), tmp)
    return [{"transitions": v, "darkness": (v - lo) / (hi - lo)} for v in m]


def single_byte_table(tmp):
    """Transition density of every constant byte (cached)."""
    f = HERE / "single-byte-transitions.json"
    if f.is_file():
        return {int(k): v for k, v in json.loads(f.read_text()).items()}
    tmp.mkdir(parents=True, exist_ok=True)
    res = {x: _transitions(np.full((16, 2048), x, np.uint8), tmp) for x in range(256)}
    f.write_text(json.dumps(res, indent=0)); return res
