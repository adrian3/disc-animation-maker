"""Boundary and corruption regressions for the experimental DL address map."""
import unittest
from dvd_dl_analysis import OtpLayout, MASKS, wrap_layer0
import json
import tempfile
from pathlib import Path


class DlAddressTests(unittest.TestCase):
    def test_recorded_disc_address_vectors(self):
        d=OtpLayout(1148944,2297888)
        self.assertEqual(d.psn(0),0x030000)
        self.assertEqual(d.psn(1148943),0x14880F)
        self.assertEqual(d.psn(1148944),0xEB77F0)
        self.assertEqual(d.psn(2297887),0xFCFFFF)

    def test_addresses_increase_in_recording_direction_on_each_layer(self):
        d=OtpLayout(1148944,2297888)
        for lba in (0,15,1148942,1148944,2297886):
            self.assertEqual(d.psn(lba+1)-d.psn(lba),1)
        self.assertEqual(d.psn(d.layer_break)^d.psn(d.layer_break-1),0xFFFFFF)

    def test_radius_reverses_continuously_at_layer_break(self):
        d=OtpLayout(1148944,2297888)
        self.assertEqual(d.nominal_radius(1148943,1),d.nominal_radius(1148944,0))
        self.assertLess(d.nominal_radius(0),d.nominal_radius(10000))
        self.assertGreater(d.nominal_radius(1148944),d.nominal_radius(1200000))
        self.assertAlmostEqual(d.nominal_radius(2297887,1),24)

    def test_wrong_single_layer_scrambler_destroys_second_layer_tone(self):
        d=OtpLayout(1148944,2297888);lba=d.layer_break
        wrong=MASKS[((0x30000+lba)>>4)&15]
        p=bytes(0xA5^m for m in wrong)
        q=d.scrambled(p,lba)
        self.assertLess(q.count(0xA5)/len(q),0.02)
        correct=MASKS[(d.psn(lba)>>4)&15]
        self.assertEqual(d.scrambled(bytes(0xA5^m for m in correct),lba),bytes([0xA5])*2048)

    def test_reject_ambiguous_or_impossible_layouts(self):
        for b,n in ((0,16),(17,32),(16,48),(32,16),(16,31)):
            with self.assertRaises(ValueError):OtpLayout(b,n)
        d=OtpLayout(16,32)
        for lba in (-1,32):
            with self.assertRaises(ValueError):d.psn(lba)

    def test_layer0_package_preserves_payload_and_refuses_old_geometry(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);src=p/'l0.iso';dst=p/'dl.iso'
            original=bytes(range(256))*128
            src.write_bytes(original)
            meta={'imageMapping':{'channelBitLengthNm':133.3,'totalSectors':16},
                  'fillSectors':16,'startLba':0,'psnOffset':'0x30000'}
            sidecar=Path(str(src)+'.json');sidecar.write_text(json.dumps(meta))
            with self.assertRaises(ValueError):wrap_layer0(src,dst,16)
            self.assertFalse(dst.exists())
            meta['imageMapping']['channelBitLengthNm']=146.6
            sidecar.write_text(json.dumps(meta))
            report=wrap_layer0(src,dst,16)
            self.assertEqual(dst.stat().st_size,65536)
            self.assertEqual(dst.read_bytes()[:32768],original)
            self.assertNotEqual(dst.read_bytes()[32768:],original)
            self.assertEqual(report['requiredBurnDriverOption'],'layerbreak=16')
            with self.assertRaises(FileExistsError):wrap_layer0(src,dst,16)
            old=p/'old.iso';old.write_bytes(bytes([3])*32768+bytes([7])*32768)
            dst2=p/'controlled.iso';wrap_layer0(src,dst2,16,layer1_iso=old)
            self.assertEqual(dst2.read_bytes(),original+bytes([7])*32768)


if __name__=='__main__':unittest.main()
