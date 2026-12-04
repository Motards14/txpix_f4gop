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


class TestCombinaison(unittest.TestCase):
    """TxPix 0.45.1 : annonce 3× à -7 dB : aucune copie seule ne passe, les copies additionnées oui."""

    def test_trois_copies(self):
        import numpy as np
        import modem as M
        import hframe
        pl = hframe.encode("M7WUV", 123456, 0x1234ABCD, "https://x.org/t/", 1764680000, "jpg", "IO92")
        tx = M.TxStream(M.transmission_bits([pl] * 3, M.BAUD), M.BAUD, 1500.0, fs=M.FS, amplitude=0.3)
        sig = np.asarray(tx.read(tx.remaining())).ravel()
        sigma = np.sqrt(np.mean(sig ** 2) / 10 ** (-7.5 / 10) * (M.FS / 2) / 2500)
        x = np.concatenate([np.zeros(M.FS), sig, np.zeros(2 * M.FS)])
        x = x + np.random.default_rng(7).normal(0, sigma, len(x))
        c0 = M.PROF.get("n_combinées", 0)
        d = M.StreamDemod(M.BAUD, 1500.0)
        out = []
        for i in range(0, len(x), M.FS // 10):
            out += d.feed(x[i:i + M.FS // 10])
        self.assertTrue(any(o["payload"] == pl for o in out))
        self.assertGreater(M.PROF.get("n_combinées", 0), c0)


class TestEssaisDansLeBruit(unittest.TestCase):
    """TxPix 0.44.7 : dans le bruit seul, presque aucun décodage complet (mot de synchro vérifié
    avant), et une trame à -4 dB toujours décodée."""

    def test_peu_d_essais(self):
        import numpy as np
        import modem as M
        import hframe
        n0 = M.PROF["n_essais"]
        d = M.StreamDemod(M.BAUD, 1500.0)
        x = np.random.default_rng(9).normal(0, 0.05, 20 * M.FS)
        for i in range(0, len(x), M.FS // 10):
            d.feed(x[i:i + M.FS // 10])
        self.assertLess(M.PROF["n_essais"] - n0, 200)      # avant 0.44.7 : environ 1000 (ici ~80)

    def test_trame_faible(self):
        import numpy as np
        import modem as M
        import hframe
        pl = hframe.encode("M7WUV", 123456, 0x1234ABCD, "https://x.org/t/", 1764680000, "jpg", "IO92")
        tx = M.TxStream(M.transmission_bits([pl], M.BAUD), M.BAUD, 1500.0, fs=M.FS, amplitude=0.3)
        sig = np.asarray(tx.read(tx.remaining())).ravel()
        sigma = np.sqrt(np.mean(sig ** 2) / 10 ** (-4 / 10) * (M.FS / 2) / 2500)
        x = np.concatenate([np.zeros(2 * M.FS), sig, np.zeros(2 * M.FS)])
        x = x + np.random.default_rng(100).normal(0, sigma, len(x))
        d = M.StreamDemod(M.BAUD, 1500.0)
        out = []
        for i in range(0, len(x), M.FS // 10):
            out += d.feed(x[i:i + M.FS // 10])
        self.assertTrue(any(o["payload"] == pl for o in out))
