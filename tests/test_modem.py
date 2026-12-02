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



class TestCoupeQrm(unittest.TestCase):
    """0.37 : le coupe-QRM enlève une porteuse forte dans la bande et ne gêne pas sans QRM."""

    def _run(self, carrier_db, filt):
        import qrmfilter
        pl = hframe.encode("F4GOP", 4242, 0x0BADCAFE, "https://example.org/x/", 1764680000, "jpg", "IN98QR")
        a = np.concatenate([np.zeros(modem.FS), modem.modulate([pl], 250), np.zeros(modem.FS)])
        y = channel.apply_channel(a, 3, "AWGN", freq_offset=-40.0, seed=21)
        if carrier_db is not None:
            ps = np.mean(a[np.abs(a) > 1e-6] ** 2)
            t = np.arange(len(y)) / modem.FS
            y = y + np.sqrt(2 * ps * 10 ** (carrier_db / 10)) * np.cos(2 * np.pi * 1537 * t)
        if filt:
            q = qrmfilter.QrmFilter(modem.FC)
            y = np.concatenate([q.process(y), q.flush()])
        return pl in [r["payload"] for r in modem.demodulate(y, 250)]

    def test_carrier(self):
        self.assertFalse(self._run(10, False))
        self.assertTrue(self._run(10, True))

    def test_no_qrm(self):
        self.assertTrue(self._run(None, True))


if __name__ == "__main__":
    unittest.main()
