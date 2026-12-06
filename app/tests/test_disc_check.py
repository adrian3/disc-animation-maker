import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disc_engine import Burner, find_preset


class DiscCheckTests(unittest.TestCase):
    def setUp(self):
        self.burner = Burner()
        _, self.cd = find_preset("verbatim-azo-43438")
        _, self.dvd = find_preset("memorex-dvd+r-cmc-m01")
        _, self.rw = find_preset("ade-memorex-dvd-rw-cmcw03-gx40n")

    def check(self, preset, **media_overrides):
        media = {
            "mediaType": "CD-R",
            "diskStatus": "empty",
            "manufacturer": "Moser Baer",
            "mediaCode": "",
            "remainingSectors": 359847,
            "noDisc": False,
        } | media_overrides
        with patch.object(self.burner, "find_device", return_value="1,0,0"):
            with patch.object(self.burner, "media", return_value=media):
                return self.burner.check({"preset": preset})

    def test_finds_optical_drives_by_device_type(self):
        scan = (
            "1,0,0 100) 'Example' 'USB Writer 1000' '1.00' Removable CD-ROM\n"
            "1,1,0 101) 'Example' 'Storage' '1.00' Disk\n"
        )
        with patch("disc_engine.shutil.which", return_value="/opt/homebrew/bin/cdrecord"):
            with patch.object(self.burner, "release"), patch("disc_engine._sh", return_value=scan):
                self.assertEqual(self.burner.find_device(), "1,0,0")

    def test_multiple_optical_drives_are_never_selected_automatically(self):
        scan = "1,0,0 100) 'Writer A' Removable CD-ROM\n1,1,0 101) 'Writer B' Removable CD-ROM\n"
        with patch("disc_engine.shutil.which", return_value="/opt/homebrew/bin/cdrecord"):
            with patch.object(self.burner, "release"), patch("disc_engine._sh", return_value=scan):
                with self.assertRaisesRegex(ValueError, "More than one"):
                    self.burner.find_device()

    def test_cd_trial_distinguishes_cd_r_from_cd_rw_and_shorter_cd_r(self):
        self.assertTrue(self.check(self.cd)["ok"])
        self.assertFalse(self.check(self.cd, mediaType="CD-RW")["ok"])
        too_short = self.check(self.cd, remainingSectors=333000)
        self.assertFalse(too_short["ok"])
        self.assertIn("80-minute", too_short["message"])

    def test_single_layer_preset_rejects_dual_layer(self):
        media = {"manufacturer": "CMC MAG", "mediaCode": "M01"}
        self.assertTrue(self.check(self.dvd, mediaType="DVD+R", **media)["ok"])
        for disc_type in ("DVD+R/DL", "DVD+R DL"):
            self.assertFalse(self.check(self.dvd, mediaType=disc_type, **media)["ok"])

    def test_nonblank_rewritable_disc_requires_separate_erase_confirmation(self):
        check = self.check(
            self.rw, mediaType="DVD-RW sequential recording", diskStatus="complete", manufacturer="CMCW03"
        )
        self.assertTrue(check["willErase"])
        with tempfile.TemporaryDirectory() as folder:
            job = {"preset": self.rw, "image": str(Path(folder) / "disc.iso")}
            with patch.object(self.burner, "check", return_value=check):
                with patch("disc_engine.subprocess.run") as run:
                    self.burner._burn(job)
                run.assert_not_called()
        self.assertIn("erase was not confirmed", self.burner.status()["message"])


if __name__ == "__main__":
    unittest.main()
