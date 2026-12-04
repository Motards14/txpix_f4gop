"""TxPix 0.46.11 : changement de fréquence avec la bonne bande latérale (rapport de M0GRY)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import radio  # noqa: E402


class FakeRig(radio.RigBase):
    model = "essai"

    def __init__(self, mode):
        self.m, self.f = mode, 7058000

    def freq(self):
        return self.f

    def mode(self):
        return self.m

    def set_freq(self, hz):
        self.f = hz

    def set_sideband(self, side):
        self.m = side

    def set_mode(self, which):
        if which == "data":
            self.m += "-DATA"
        return True, ""


class TestQsy(unittest.TestCase):
    def setUp(self):
        from unittest import mock
        p = mock.patch.object(radio.time, "sleep", lambda s: None)   # seulement pendant ce test
        p.start()
        self.addCleanup(p.stop)

    @staticmethod
    def side(hz):
        import txpix
        return txpix.App.sideband_for(hz)

    def test_bandes(self):
        for hz, s in ((1_840_000, "LSB"), (3_735_000, "LSB"), (5_357_000, "USB"), (7_058_000, "LSB"),
                      (10_140_000, "USB"), (14_233_000, "USB"), (28_680_000, "USB"), (50_300_000, "USB")):
            self.assertEqual(self.side(hz), s, hz)

    def test_lsb_vers_usb(self):
        r = FakeRig("LSB")
        r.qsy(14_233_000, self.side(14_233_000))
        self.assertEqual((r.f, r.m), (14_233_000, "USB"))

    def test_usb_vers_lsb(self):
        r = FakeRig("USB")
        r.f = 14_233_000
        r.qsy(7_058_000, self.side(7_058_000))
        self.assertEqual((r.f, r.m), (7_058_000, "LSB"))

    def test_data_garde(self):
        r = FakeRig("LSB-DATA")
        r.qsy(14_233_000, "USB")
        self.assertEqual(r.m, "USB-DATA")

    def test_deja_bon(self):
        r = FakeRig("LSB")
        r.qsy(3_735_000, "LSB")
        self.assertEqual(r.m, "LSB")


if __name__ == "__main__":
    unittest.main()
