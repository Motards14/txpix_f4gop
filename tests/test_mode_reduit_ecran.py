"""0.49.14 (M0GRY) : en mode réduit, la fenêtre TxPix tient toujours dans l'écran, même avec
l'échelle Windows à 125 % ou 150 % ou une taille enregistrée trop grande."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


class ModeReduitEcran(unittest.TestCase):
    def setUp(self):
        import txpix
        self.fit, self.txpix = txpix.fit_cmp_geom, txpix

    def taille(self, geom):
        w, h = geom.split("+")[0].split("-")[0].split("x")
        return int(w), int(h)

    def test_deja_dans_l_ecran_inchange(self):
        self.assertEqual(self.fit("683x728+100+50", 1.0, (0, 0, 1280, 984)), "683x728+100+50")
        self.assertEqual(self.fit("683x728", 1.0, (0, 0, 1280, 984)), "683x728")

    def test_ecran_19_pouces_echelle_150(self):
        # 1280 x 1024, barre des tâches de 40 : 728 x 1,5 = 1092 points ne tenait pas
        g = self.fit("683x728+300+200", 1.5, (0, 0, 1280, 984))
        w, h = self.taille(g)
        self.assertLessEqual(round(h * 1.5) + 60, 984)
        self.assertEqual(w, 683)
        y = int(g.split("+")[2])
        self.assertGreaterEqual(y, 0)
        self.assertLessEqual(y + round(h * 1.5) + 60, 984)

    def test_ecran_1440x900_echelle_125(self):
        g = self.fit("683x728", 1.25, (0, 0, 1440, 860))
        w, h = self.taille(g)
        self.assertLessEqual(round(h * 1.25) + 50, 860)

    def test_taille_enregistree_trop_grande_et_trop_bas(self):
        g = self.fit("900x1200+50+600", 1.0, (0, 0, 1280, 984))
        w, h = self.taille(g)
        self.assertLessEqual(h + 40, 984)
        self.assertEqual(w, 900)
        self.assertEqual(int(g.split("+")[2]), 0)        # remontée en haut de l'écran

    def test_second_ecran_a_gauche(self):
        g = self.fit("683x728-1500+100", 1.0, (-1920, 0, 0, 1040))
        self.assertTrue(g.startswith("683x728-1500+"), g)

    def test_geometrie_inconnue_ou_ecran_absent(self):
        self.assertEqual(self.fit("", 1.0, (0, 0, 1280, 984)), "")
        self.assertEqual(self.fit("683x728", 1.0, None), "683x728")

    def test_minimum_plus_petit(self):
        # 150 % : le minimum ne doit plus dépasser un écran de 1024 points de haut
        self.assertLessEqual(self.txpix.CMP_MIN[1] * 1.5 + 60, 984)


if __name__ == "__main__":
    unittest.main()
