"""0.49.12 (F4GOP) : stations restées au rouge (« * », en émission) plusieurs minutes.
TxPix se disait « en émission » dès le clic sur ÉMISSION (dépôt, vérification, attente de fréquence
libre jusqu'à 5 min) : les stations en attente se voyaient en rouge entre elles et s'attendaient.
Maintenant : « TX » seulement PTT appuyé, et un « TX » de plus de 2 min (ancienne version) est ignoré."""
import inspect
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


class Var:
    def __init__(self, v):
        self.v = v

    def get(self):
        return self.v


class Faux:
    """Juste ce que _net_info, _net_station, _tx_live et _freq_busy regardent."""
    def __init__(self, App):
        self.App = App
        self.TX_MAX_S = App.TX_MAX_S
        self.online, self.opnames, self.logs = {}, {}, []
        self.tx_busy, self.on_air = False, False
        self.in_stream, self.rig_freq = None, 7058000
        self.v_fc, self.v_opname, self.v_dial = Var(1500), Var("Denis"), Var("7,058")

    def __getattr__(self, name):              # méthodes de l'application, appliquées au faux
        fn = getattr(self.App, name)
        if not isinstance(inspect.getattr_static(self.App, name), type(lambda: 0)):
            return fn                             # méthode de classe (band_of…)
        return lambda *a, **k: fn(self, *a, **k)

    def my_loc(self):
        return "IN98QR"

    def _my_site(self):
        return ""

    def callsign(self):
        return "F4GOP"

    def dial_hz(self):
        return self.rig_freq

    def log(self, m):
        self.logs.append(m)

    def _note_loc(self, call, loc):
        pass

    def _fill_stations(self):
        pass

    def _net_label(self):
        pass

    def after_idle(self, fn):
        pass


class RougeEmission(unittest.TestCase):
    def setUp(self):
        import txpix
        self.f = Faux(txpix.App)

    def test_pas_en_emission_pendant_l_attente(self):
        f = self.f
        f.tx_busy = True                          # dépôt / attente de fréquence libre, PTT relâché
        self.assertEqual(f._net_info()["state"], "RX")
        f.on_air = True                           # PTT appuyé
        self.assertEqual(f._net_info()["state"], "TX")

    def test_rouge_recent_seulement(self):
        f, now = self.f, time.time()
        self.assertTrue(f._tx_live({"state": "TX", "tx_since": now - 10}, now))
        self.assertFalse(f._tx_live({"state": "TX", "tx_since": now - 130}, now))
        self.assertFalse(f._tx_live({"state": "RX", "tx_since": now - 10}, now))

    def test_debut_d_emission_garde(self):
        f = self.f
        f._net_station("M9KBX", {"call": "M9KBX", "state": "TX", "freq": 7058000})
        t0 = f.online["M9KBX"]["tx_since"]
        f.online["M9KBX"]["tx_since"] = t0 - 200  # 200 s plus tard : il republie toujours « TX »
        f._net_station("M9KBX", {"call": "M9KBX", "state": "TX", "freq": 7058000})
        self.assertEqual(f.online["M9KBX"]["tx_since"], t0 - 200)
        self.assertFalse(f._tx_live(f.online["M9KBX"]))
        f._net_station("M9KBX", {"call": "M9KBX", "state": "RX", "freq": 7058000})
        f._net_station("M9KBX", {"call": "M9KBX", "state": "TX", "freq": 7058000})   # nouvelle émission
        self.assertTrue(f._tx_live(f.online["M9KBX"]))

    def test_frequence_libre_si_rouge_trop_long(self):
        f = self.f
        f._net_station("OE5RPP", {"call": "OE5RPP", "state": "TX", "freq": 7058000})
        self.assertIsNotNone(f._freq_busy())      # vraie émission : on attend
        f.online["OE5RPP"]["tx_since"] -= 200     # rouge depuis plus de 2 min : ne bloque plus
        self.assertIsNone(f._freq_busy())


if __name__ == "__main__":
    unittest.main()
