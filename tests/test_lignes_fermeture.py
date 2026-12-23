"""TxPix 0.49.18 : poste resté en émission après « Tester le CAT » (rapport de G8IC, interface
ZLP DigiMaster Pro3 : le port choisi met le poste en émission par RTS). Avant de fermer le port du
poste, TxPix baisse RTS et DTR, sauf si l'OM les a forcés sur « Haut »."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import radio  # noqa: E402


class FakeSer:
    def __init__(self):
        self.rts = self.dtr = True
        self.closed = False
        self.at_close = None

    def write(self, data):
        pass

    def flush(self):
        pass

    def close(self):
        self.at_close = (self.rts, self.dtr)
        self.closed = True


class TestLignesFermeture(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(radio.time, "sleep", lambda s: None)
        p.start()
        self.addCleanup(p.stop)

    def custom(self, **kw):
        ser = FakeSer()
        cfg = {"port": "COM5", "cmd_ptt_on": "0000000008", "cmd_ptt_off": "0000000188"}
        cfg.update(kw)
        with mock.patch.object(radio, "open_port", lambda c, port=None: ser):
            rig = radio.CustomRig(cfg)
        return rig, ser

    def test_g8ic_test_cat(self):
        rig, ser = self.custom()
        rig.before_tx()
        rig.after_tx()
        rig.close()
        self.assertTrue(ser.closed)
        self.assertEqual(ser.at_close, (False, False))          # RTS et DTR baissés avant fermeture

    def test_ligne_forcee_haut_respectee(self):
        rig, ser = self.custom(dtr="high")
        rig.close()
        self.assertEqual(ser.at_close, (False, True))            # DTR « Haut » : laissé (alimentation)

    def test_close_port_sans_erreur(self):
        radio.close_port(None)

        class Bad(FakeSer):
            def __setattr__(self, k, v):
                if k in ("rts", "dtr") and hasattr(self, "closed"):
                    raise OSError("pilote")
                object.__setattr__(self, k, v)
        b = Bad()
        radio.close_port(b, {})
        self.assertTrue(b.closed)


if __name__ == "__main__":
    unittest.main()
