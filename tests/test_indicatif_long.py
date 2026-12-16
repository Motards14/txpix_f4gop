"""0.49.8 (N9RYT/WAYNE) : un indicatif de plus de 10 caractères : le fichier déposé porte le nom
que les autres stations déduisent de l'annonce (sinon erreur 404)."""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import hframe  # noqa: E402
import hybrid  # noqa: E402


class IndicatifLong(unittest.TestCase):
    def check(self, call):
        name = hybrid.remote_name(call, "jpg")
        stamp = int(time.mktime(time.strptime(name.rsplit(".", 1)[0][-15:], "%Y%m%d_%H%M%S")) - time.timezone)
        p = hframe.encode(call, 50000, 1, "http://www.qsl.net/n9ryt/", stamp, "jpg", "EN50MD")
        self.assertEqual(hframe.decode(p)["name"], name)

    def test_long(self):
        self.check("N9RYT/WAYNE")
        self.check("KT4JW/TIMOTHY")

    def test_courts_inchanges(self):
        self.check("KT4JW/TIM")
        self.check("F4GOP")
        self.assertTrue(hybrid.remote_name("F4GOP", "jpg").startswith("F4GOP_"))
        self.assertTrue(hybrid.remote_name("KT4JW/TIM", "jpg").startswith("KT4JWTIM_"))


if __name__ == "__main__":
    unittest.main()
