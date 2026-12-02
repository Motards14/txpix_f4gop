"""Modem GMSK et trames TxPix : une annonce, un Rx OK et un message passent dans un canal bruité."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np  # noqa: E402

import channel  # noqa: E402
import hframe  # noqa: E402
import modem  # noqa: E402


class TestModem(unittest.TestCase):
    def roundtrip(self, payload, snr=8, chan="AWGN"):
        a = modem.modulate([payload], 250)
        y = channel.apply_channel(a, snr, chan, freq_offset=-55.0, clock_ppm=40, seed=11)
        return [r["payload"] for r in modem.demodulate(np.asarray(y), 250)]

    def test_image(self):
        pl = hframe.encode("F4GOP", 98765, 0x12345678, "https://example.org/dsstv/", 1764680000, "jpg", "IN98QR")
        self.assertIn(pl, self.roundtrip(pl))
        d = hframe.decode(pl)
        self.assertEqual(d["size"], 98765)
        self.assertEqual(d["crc"], 0x12345678)

    def test_rxok(self):
        pl = hframe.encode_rxok("W3WVG", "F4GOP", 0xCAFEBABE, -7, "FN20")
        self.assertIn(pl, self.roundtrip(pl))
        d = hframe.decode(pl)
        self.assertEqual((d["from"], d["to"], d["snr"]), ("W3WVG", "F4GOP", -7))

    def test_text(self):
        pl = hframe.encode_text("F4GOP", "Bonjour de Flers, 73")
        self.assertIn(pl, self.roundtrip(pl))
        self.assertEqual(hframe.decode(pl)["text"], "Bonjour de Flers, 73")

    def test_noise_only(self):
        rng = np.random.default_rng(3)
        self.assertEqual(modem.demodulate(rng.normal(0, 0.1, modem.FS * 8), 250), [])


if __name__ == "__main__":
    unittest.main()
