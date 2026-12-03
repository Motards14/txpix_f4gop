"""0.42 : la VRAIE chaîne de réception, comme avec la carte son : son à 48 kHz par paquets de
0,1 s -> décimation -> coupe-QRM (coché ou non) -> décodeur. En 0.37 à 0.41, le coupe-QRM donnait
parfois un paquet vide au décodeur, qui se déréglait : plus aucune trame décodée."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np  # noqa: E402

import dsp  # noqa: E402
import hframe  # noqa: E402
import modem  # noqa: E402
import qrmfilter  # noqa: E402

FS_CARD = 48000


class Decim:
    """Même décimation que la boucle de réception de TxPix (Decim48to12)."""
    RATIO = 4

    def __init__(self):
        self.fir = dsp.Fir(dsp.firwin(63, 4500, FS_CARD))
        self.ph = 0

    def process(self, x):
        start = (-self.ph) % self.RATIO
        self.ph = (self.ph + len(x)) % self.RATIO
        return self.fir.process(x, self.RATIO, start)


def chaine(x, qrm):
    dec, demod = Decim(), modem.StreamDemod(modem.BAUD, 1500)
    qf = qrmfilter.QrmFilter(1500) if qrm else None
    got = []
    for k in range(0, len(x), 4800):
        a = dec.process(x[k:k + 4800])
        y = qf.process(a) if qf is not None else a
        got += demod.feed(y)                      # même un morceau vide : le décodeur doit tenir
    return [r["payload"] for r in got]


class TestChaineRx(unittest.TestCase):
    def setUp(self):
        self.pl = hframe.encode("F4GOP", 123456, 0x1234ABCD, "https://www.qsl.net/f4gop/txpix/", 1764680000,
                                "jpg", "IN98QR")
        tx = modem.TxStream(modem.transmission_bits([self.pl] * 2, modem.BAUD), modem.BAUD, 1500.0, fs=FS_CARD,
                            amplitude=0.3)
        sig = np.asarray(tx.read(tx.remaining())).ravel()
        ps = np.mean(sig[np.abs(sig) > 1e-6] ** 2)
        sigma = np.sqrt(ps / 10 ** (3 / 10) * (FS_CARD / 2) / 2500)          # S/N +3 dB dans 2500 Hz
        x = np.concatenate([np.zeros(FS_CARD), sig, np.zeros(3 * FS_CARD)])
        self.x = x + np.random.default_rng(7).normal(0, sigma, len(x))

    def test_sans_coupe_qrm(self):
        self.assertEqual(chaine(self.x, False).count(self.pl), 2)

    def test_avec_coupe_qrm(self):
        self.assertEqual(chaine(self.x, True).count(self.pl), 2)

    def test_fir_morceaux_vides(self):
        rng = np.random.default_rng(1)
        x = rng.normal(size=5000)
        taps = dsp.firwin(97, 150, 3000)
        ref = dsp.Fir(taps).process(x)
        f = dsp.Fir(taps)
        out = []
        for k in range(0, len(x), 700):
            out.append(f.process(x[k:k + 700]))
            out.append(f.process(np.zeros(0)))
        self.assertTrue(np.allclose(np.concatenate(out), ref))


if __name__ == "__main__":
    unittest.main()
