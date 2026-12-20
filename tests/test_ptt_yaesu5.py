"""TxPix 0.49.13 : FT-897D resté en émission avec les commandes CAT personnalisées (rapport de G8IC).
Anciens Yaesu (commandes de 5 octets) : 2 bits de stop, octet par octet, « PTT arrêt » répété."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import radio  # noqa: E402


class FakeSer:
    def __init__(self):
        self.writes = []

    def write(self, data):
        self.writes.append(bytes(data))

    def flush(self):
        pass

    def close(self):
        pass


class TestPttYaesu5(unittest.TestCase):
    def make(self, **kw):
        cfg = {"port": "COM5", "cmd_delay": 200, "cmd_when": "tx"}
        cfg.update(kw)
        seen = {}
        ser = FakeSer()

        def fake_open(c, port=None):
            seen.update(c)
            return ser
        with mock.patch.object(radio, "open_port", fake_open):
            rig = radio.CustomRig(cfg)
        return rig, ser, seen

    def setUp(self):
        p = mock.patch.object(radio.time, "sleep", lambda s: None)
        p.start()
        self.addCleanup(p.stop)

    def test_ft897(self):
        rig, ser, seen = self.make(cmd_ptt_on="00 00 00 00 08", cmd_ptt_off="00 00 00 00 88")
        self.assertEqual(seen["stop_bits"], "2")
        rig.ptt(True)
        self.assertEqual(ser.writes, [b"\x00"] * 4 + [b"\x08"])          # octet par octet
        ser.writes.clear()
        rig.ptt(False)
        self.assertEqual(b"".join(ser.writes), b"\x00\x00\x00\x00\x88" * 2)  # arrêt répété

    def test_stop_bits_choisis_par_om(self):
        rig, ser, seen = self.make(cmd_ptt_on="0000000008", cmd_ptt_off="0000000088", stop_bits="1")
        self.assertEqual(seen["stop_bits"], "1")

    def test_icom_et_kenwood_inchanges(self):
        rig, ser, seen = self.make(cmd_ptt_on="FEFE94E01C0001FD", cmd_ptt_off="FEFE94E01C0000FD")
        self.assertNotIn("stop_bits", seen)
        rig.ptt(True)
        self.assertEqual(ser.writes, [bytes.fromhex("FEFE94E01C0001FD")])
        rig, ser, seen = self.make(cmd_ptt_on="TX1;", cmd_ptt_off="RX;")
        self.assertNotIn("stop_bits", seen)
        self.assertFalse(radio.is_yaesu5(b"TX01;"))
        rig.ptt(False)
        self.assertEqual(ser.writes, [b"RX;", b"RX;"])


if __name__ == "__main__":
    unittest.main()
