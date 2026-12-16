"""0.49.6 (W0TTP) : le Journal dit toujours ce qui s'est passé à la réception :
annonce entendue mais pas décodée (deux stations en même temps), même image déjà reçue."""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np  # noqa: E402

import hframe  # noqa: E402
import modem  # noqa: E402

PA = hframe.encode("N9LV", 162000, 0x11112222, "http://www.qsl.net/n9lv/", 1796000000, "jpg", "EN61QF")
PB = hframe.encode("KT4JW", 45000, 0x33334444, "http://www.qsl.net/kt4jw/", 1796000001, "jpg", "EM63DX")


def run(y):
    d, out = modem.StreamDemod(250), []
    for i in range(0, len(y), 6000):
        out += d.feed(y[i:i + 6000])
    return d, out + d.flush()


class Manque(unittest.TestCase):
    def test_deux_stations_en_meme_temps(self):
        a, b = modem.modulate([PA], 250), modem.modulate([PB], 250, fc=1530)
        n = modem.FS                              # la 2e annonce part 1 s après la 1re
        y = np.zeros(len(b) + n + modem.FS)
        y[:len(a)] += a
        y[n:n + len(b)] += 0.8 * b
        y += np.random.default_rng(1).normal(0, 0.02, len(y))
        d, out = run(y)
        self.assertEqual(out, [])
        self.assertGreaterEqual(len(d.missed), 1)

    def test_bruit_seul_pas_de_fausse_alerte(self):
        d, _ = run(np.random.default_rng(7).normal(0, 0.1, modem.FS * 60))
        self.assertEqual(d.missed, [])

    def test_annonce_decodee_pas_d_alerte(self):
        d, out = run(np.concatenate([modem.modulate([PA], 250), np.zeros(modem.FS)]))
        self.assertEqual(len(out), 1)
        self.assertEqual(d.missed, [])


class Journal(unittest.TestCase):
    """_check_missed et le message « même image » de TxPix, sans fenêtre."""

    def setUp(self):
        import txpix
        self.txpix = txpix
        app = txpix.App.__new__(txpix.App)
        app.logs = []

        class Q:
            def put(q, item):
                app.logs.append(item[1])
        app.q = Q()
        app.ui = lambda f, *a: f(*a)
        app.log = lambda t: app.logs.append(t)
        for name in ("_note_loc", "_add_station", "_frame_seen", "_rx_meta", "set_status"):
            setattr(app, name, lambda *a, **k: None)
        app.seen, app.seen_from = {}, {}
        app._miss_logged, app._last_frame_t = 0.0, 0.0
        app._rx_frames, app.rx_demod = [], None
        app._save_miss_wav = lambda *a: ""           # 0.49.8 : le son est vérifié dans SonRate
        self.app = app

    class D:
        def __init__(self, missed):
            self.missed = missed

    def test_alerte_une_fois(self):
        app = self.app
        d = self.D([(time.time() - 25, 100.0)])
        app._check_missed(d)
        self.assertEqual(len(app.logs), 1)
        self.assertIn("pas décodée", app.logs[0])
        d.missed = [(time.time() - 25, 130.0)]     # moins de 30 s après : pas de 2e ligne
        app._check_missed(d)
        self.assertEqual(len(app.logs), 1)

    def test_pas_d_alerte_si_repetition_decodee(self):
        app = self.app
        d = self.D([(time.time() - 25, 100.0)])
        app._rx_frames = [(id(d), 105.96, 5.96)]   # la copie suivante (2×) décodée
        app._check_missed(d)
        self.assertEqual(app.logs, [])
        d.missed = [(time.time() - 25, 211.92)]    # 3e copie ratée, la 1re décodée (deux trames avant)
        app._rx_frames = [(id(d), 200.0, 5.96)]
        app._check_missed(d)
        self.assertEqual(app.logs, [])

    def test_alerte_meme_si_l_autre_station_est_decodee(self):
        """W0TTP : deux stations en même temps, l'une décodée, l'autre perdue : on le dit quand même,
        que l'autre parte avant ou après, et même si un Rx OK ou un texte arrive ensuite."""
        app = self.app
        for autre in (99.0, 101.0, 104.0):
            app.logs.clear()
            app._miss_logged = 0
            d = self.D([(time.time() - 25, 100.0)])
            app._rx_frames = [(id(d), autre, 5.96)]
            app._last_frame_t = time.time() - 10
            app._check_missed(d)
            self.assertEqual(len(app.logs), 1, autre)

    def test_autre_demodulateur_ignore(self):
        app = self.app
        d = self.D([(time.time() - 25, 100.0)])
        app._rx_frames = [(id(d) + 1, 105.96, 5.96)]   # ancien démodulateur (changement de vitesse)
        app._check_missed(d)
        self.assertEqual(len(app.logs), 1)

    def test_meme_image(self):
        app = self.app
        ann = hframe.decode(PB)
        fr = {"payload": PB, "freq_offset": 0.0}
        key = (ann["crc"], ann["size"])
        app.seen[key] = time.time() - 60
        app.seen_from[key] = ("KT4JW", time.time() - 60, time.time() - 60)
        app._on_frame(fr, None, 20.0)
        self.assertTrue(any("pas retéléchargée" in t for t in app.logs), app.logs)
        app.logs.clear()
        app.seen_from[key] = ("KT4JW", time.time() - 10, time.time() - 10)   # répétition 2× : rien
        app._on_frame(fr, None, 20.0)
        self.assertFalse(any("pas retéléchargée" in t for t in app.logs))

    def test_meme_image_une_ligne_par_renvoi(self):
        """KT4JW renvoie la même image en 3× cinq minutes plus tard : une seule ligne, pas trois."""
        app = self.app
        ann = hframe.decode(PB)
        fr = {"payload": PB, "freq_offset": 0.0}
        key = (ann["crc"], ann["size"])
        app.seen[key] = time.time() - 300
        app.seen_from[key] = ("KT4JW", time.time() - 300, time.time() - 300)
        for _ in range(3):
            app._on_frame(fr, None, 20.0)
        self.assertEqual(sum("pas retéléchargée" in t for t in app.logs), 1, app.logs)


class SonRate(unittest.TestCase):
    """0.49.8 (W0TTP) : le son d'une annonce ratée est gardé en WAV (5 au plus) et mis dans le rapport."""

    def test_wav_garde_et_rapport(self):
        import collections
        import tempfile
        import wave

        import diag
        import report
        import txpix
        d = tempfile.mkdtemp()
        old = diag.DIR
        diag.DIR = d
        try:
            app = txpix.App.__new__(txpix.App)
            logs = []

            class Q:
                def put(q, item):
                    logs.append(item[1])
            app.q = Q()
            app.rx_hist = collections.deque(np.full(1200, 0.1, np.float32) for _ in range(400))   # 40 s
            now = time.time()
            for k in range(7):
                name = app._save_miss_wav(now, now - 31 + k)
                self.assertTrue(name.startswith("TxPix_annonce_ratee_"), logs)
            with wave.open(os.path.join(d, name)) as w:
                self.assertEqual(w.getframerate(), modem.FS)
                self.assertEqual(w.getnframes(), 15 * modem.FS)
            wavs = [f for f in os.listdir(d) if f.endswith(".wav")]
            self.assertEqual(len(wavs), 5)
            path, put = report.build({"call": "W0TTP"}, {}, d, d)
            self.assertEqual(len([f for f in put if f.endswith(".wav")]), 5)
        finally:
            diag.DIR = old


if __name__ == "__main__":
    unittest.main()
