"""0.49.16 (M0KLL) : Icom IC-7110, adresse CI-V BAh, pas encore dans Hamlib -> piloté comme l'IC-7100."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import radio  # noqa: E402
import riglist  # noqa: E402


class IC7110(unittest.TestCase):
    def test_dans_la_liste(self):
        self.assertIn("hamlib:93110", radio.rig_keys())
        self.assertEqual(radio.rig_label("hamlib:93110"), "Icom IC-7110")
        self.assertEqual(radio.rig_entry("hamlib:93110")["kind"], "hamlib")
        self.assertIn("BAh", radio.icom_hint("Icom IC-7110"))
        self.assertNotIn(93110, {n for n, *_ in riglist.RIGS})

    def start(self, cfg):
        runs = []

        class Proc:
            def __init__(self, args, **kw):
                runs.append(args)
                self.args, self.pid, self.returncode = args, 1, None

            def poll(self):
                return self.returncode

            def kill(self):
                self.returncode = -9

            terminate = kill

            def wait(self, timeout=None):
                return self.returncode

        def fake_init(self, cfg, host, port, label):
            self.sock = None
        c = dict(radio.DEFAULTS)
        c.update(cfg)
        with mock.patch.object(radio, "find_rigctld", lambda: "/usr/bin/rigctld"), \
                mock.patch.object(radio.subprocess, "Popen", Proc), \
                mock.patch.object(radio.RigctlRig, "__init__", fake_init), \
                mock.patch.object(radio.RigctlRig, "freq", lambda self: 7100000), \
                mock.patch.object(radio.time, "sleep", lambda s: None), \
                mock.patch.object(radio, "_kill_with_us", lambda p: None, create=True), \
                mock.patch("builtins.open", mock.mock_open()):
            r = radio.HamlibRig(c, 93110, radio.rig_label("hamlib:93110"))
        return r, runs

    def test_pilote_comme_ic7100_a_ba(self):
        r, runs = self.start({"port": "COM4"})
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0][2], "3070")
        self.assertEqual(runs[0][runs[0].index("-c") + 1], "0xBA")
        self.assertIn("IC-7100", r.note)

    def test_adresse_reglee(self):
        _, runs = self.start({"port": "COM4", "civ": "88"})
        self.assertEqual(runs[0][runs[0].index("-c") + 1], "0x88")


if __name__ == "__main__":
    unittest.main()
