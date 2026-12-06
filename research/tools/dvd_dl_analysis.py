#!/usr/bin/env python3
"""Offline DVD+R DL addressing analysis. Never opens an optical device.

ECMA-364 (3rd edition), sections 13.2, 14.2, 16.2 and 31.1.
This is an addressing/nominal-radius prototype, not a calibrated image exporter.
"""
import argparse
from collections import Counter
from dataclasses import dataclass
import json
import math
from pathlib import Path
import hashlib
import random

SEEDS = (1, 0x5500, 2, 0x2A00, 4, 0x5400, 8, 0x2800,
         0x10, 0x5000, 0x20, 0x2001, 0x40, 0x4002, 0x80, 5)
SECTOR_BITS = 38688
SECTOR_BYTES = 2048


def scrambler_mask(psn):
    """Main-data mask selected by bits 7..4 of the physical sector number."""
    reg = SEEDS[(psn >> 4) & 15]
    out = bytearray(SECTOR_BYTES)
    for i in range(SECTOR_BYTES):
        out[i] = reg & 255
        for _ in range(8):
            reg = ((reg << 1) | (((reg >> 14) ^ (reg >> 10)) & 1)) & 0x7FFF
    return bytes(out)


MASKS = tuple(scrambler_mask(i << 4) for i in range(16))


@dataclass(frozen=True)
class OtpLayout:
    layer_break: int
    total_sectors: int
    r0_mm: float = 24.0
    pitch_um: float = 0.74
    bit_nm: float = 146.6

    def __post_init__(self):
        if self.layer_break <= 0 or self.layer_break % 16:
            raise ValueError('Layer break must be positive and ECC-block aligned')
        if not self.layer_break <= self.total_sectors <= 2 * self.layer_break:
            raise ValueError('OTP layer 1 cannot exceed the radial extent of layer 0')
        if self.total_sectors % 16:
            raise ValueError('Image must contain complete 16-sector ECC blocks')
        if min(self.r0_mm, self.pitch_um, self.bit_nm) <= 0:
            raise ValueError('Geometry parameters must be positive')

    def psn(self, lba):
        if not 0 <= lba < self.total_sectors:
            raise ValueError('LBA outside image')
        if lba < self.layer_break:
            return 0x30000 + lba
        end_l0 = 0x30000 + self.layer_break - 1
        return ((~end_l0) & 0xFFFFFF) + lba - self.layer_break

    def scrambled(self, payload, lba):
        if len(payload) != SECTOR_BYTES:
            raise ValueError('Expected one 2048-byte user-data sector')
        mask = MASKS[(self.psn(lba) >> 4) & 15]
        return bytes(a ^ b for a, b in zip(payload, mask))

    def nominal_radius(self, lba, fraction=0.5):
        """Constant-pitch estimate; fraction is a physical-sector arc fraction.

        Layer registration, local pitch variations and drive-specific offsets
        remain unmeasured. Never use this nominal value as a calibrated radius.
        """
        self.psn(lba)  # bounds check
        if not 0 <= fraction <= 1:
            raise ValueError('Fraction must be in 0..1')
        radial_sector = lba + fraction if lba < self.layer_break else (
            2 * self.layer_break - lba - fraction)
        length_mm = radial_sector * SECTOR_BITS * self.bit_nm * 1e-6
        return math.sqrt(self.r0_mm ** 2 + self.pitch_um * 1e-3 * length_mm / math.pi)


def audit(iso, layout, count=256):
    """Compare intended tone bytes with bytes after the actual DL scrambling."""
    if iso.stat().st_size != layout.total_sectors * SECTOR_BYTES:
        raise ValueError('ISO size differs from supplied layout')
    regions = []
    with iso.open('rb') as f:
        for start in (0, layout.layer_break, layout.total_sectors - count):
            counts = Counter()
            intended = Counter()
            end = min(start + count, layout.total_sectors)
            f.seek(start * SECTOR_BYTES)
            for lba in range(start, end):
                p = f.read(SECTOR_BYTES)
                counts.update(layout.scrambled(p, lba))
                old = MASKS[((0x30000 + lba) >> 4) & 15]
                intended.update(a ^ b for a, b in zip(p, old))
            total = sum(counts.values())
            regions.append(dict(start_lba=start, sectors=end-start,
                first_actual_psn=f'0x{layout.psn(start):06X}',
                nominal_radius_mm=layout.nominal_radius(start),
                intended_tone_fraction=sum(intended[q] for q in (0xA5,0x92,0x9B))/total,
                actual_tone_fraction=sum(counts[q] for q in (0xA5,0x92,0x9B))/total,
                most_common_actual_q={f'{q:02X}': n for q,n in counts.most_common(6)}))
    return dict(scope='offline payload audit; not optical prediction',
        layer_break=layout.layer_break, total_sectors=layout.total_sectors,
        nominal_bit_nm=layout.bit_nm,
        nominal_written_outer_radius_mm=layout.nominal_radius(layout.layer_break-1,1),
        regions=regions)


def wrap_layer0(layer0_iso, output_iso, layer_break, seed=20261108, layer1_iso=None):
    """Package an outward L0 drawing and ordinary random L1 data, offline only.

    The neutral second layer avoids an unregistered second picture. It does NOT
    promise uniform optical brightness. The fixed break must also be supplied
    to the burner; automatic rebalancing of a different-sized file is unsafe.
    """
    layout = OtpLayout(layer_break, 2 * layer_break)
    if layer0_iso.resolve() == output_iso.resolve():
        raise ValueError('Input and output must differ')
    if layer0_iso.stat().st_size != layer_break * SECTOR_BYTES:
        raise ValueError('Layer-0 ISO size must exactly match the fixed layer break')
    if layer1_iso is not None:
        if layer1_iso.resolve() == output_iso.resolve():
            raise ValueError('Layer-1 source and output must differ')
        if layer1_iso.stat().st_size != 2*layer_break*SECTOR_BYTES:
            raise ValueError('Existing image must have exactly the same balanced layout')
    sidecar = Path(str(layer0_iso)+'.json')
    meta = json.loads(sidecar.read_text())
    mapping = meta.get('imageMapping',{})
    if abs(mapping.get('channelBitLengthNm',0)-layout.bit_nm)>0.05:
        raise ValueError('Layer-0 drawing must use the DVD+R DL bit length, 146.6 nm')
    if mapping.get('totalSectors') != layer_break or meta.get('fillSectors') != layer_break:
        raise ValueError('Layer-0 drawing must be generated for this per-layer extent')
    if meta.get('startLba') != 0 or meta.get('psnOffset') != '0x30000':
        raise ValueError('Layer-0 drawing must begin at LBA 0 / PSN 0x30000')
    digest = hashlib.sha256()
    l0_digest = hashlib.sha256()
    rng = random.Random(seed)
    with layer0_iso.open('rb') as src, output_iso.open('xb') as dst:
        while block:=src.read(1024*1024):
            dst.write(block);digest.update(block);l0_digest.update(block)
        remaining=layer_break*SECTOR_BYTES
        if layer1_iso is None:
            while remaining:
                block=rng.randbytes(min(remaining,1024*1024))
                dst.write(block);digest.update(block);remaining-=len(block)
        else:
            with layer1_iso.open('rb') as previous:
                previous.seek(remaining)
                while remaining:
                    block=previous.read(min(remaining,1024*1024))
                    if not block:raise ValueError('Layer-1 source became shorter during packaging')
                    dst.write(block);digest.update(block);remaining-=len(block)
    report=dict(format='experimental-dvd-plus-r-dl-l0-picture-v1',
        output=str(output_iso.resolve()),bytes=layout.total_sectors*SECTOR_BYTES,
        layerBreak=layer_break,sha256=digest.hexdigest(),
        layer0Sha256=l0_digest.hexdigest(),sourceMetadata=meta,
        layer1=('unchanged from '+str(layer1_iso.resolve()) if layer1_iso else
                'seeded ordinary random payload; no second picture'),randomSeed=seed if layer1_iso is None else None,
        requiredBurnDriverOption=f'layerbreak={layer_break}',
        status='offline package only; not physically validated',
        limitations=['Layer-0 geometry still needs measured calibration',
                     'Layer-1 optical background is not measured',
                     'Preview of layer 0 does not predict the combined optical result'])
    Path(str(output_iso)+'.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iso', type=Path)
    parser.add_argument('--layer-break',type=int,required=True)
    parser.add_argument('--sectors',type=int,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=audit(args.iso,OtpLayout(args.layer_break,args.sectors))
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
