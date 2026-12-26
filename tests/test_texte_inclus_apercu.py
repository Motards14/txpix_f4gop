"""0.49.19 (M0GRY) : « Txt inclus » allumé, l'image TX se met à jour toute seule à la fermeture
d'« Envoi Texte » (avant, l'ancien texte restait affiché)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


class Var:
    def __init__(self, v):
        self.v = v

    def get(self):
        return self.v


class Fenetre:
    visible = True

    def geometry(self):
        return "760x500+10+20"

    def withdraw(self):
        self.visible = False


class Faux:
    """Juste ce que _text_closed regarde."""
    def __init__(self, inclus):
        self.v_txtinc = Var(inclus)
        self.conf, self.appels = {"msg": "FTDX-10"}, []

    def save_conf(self):
        self.appels.append("enregistre")

    def _update_preview(self):
        self.appels.append("apercu")


class TexteInclusApercu(unittest.TestCase):
    def fermer(self, inclus):
        import txpix
        f, w = Faux(inclus), Fenetre()
        txpix.App._text_closed(f, w)
        self.assertFalse(w.visible)
        self.assertEqual(f.conf["txt_geom"], "760x500+10+20")
        return f.appels

    def test_txt_inclus_allume_image_refaite(self):
        self.assertEqual(self.fermer(True), ["enregistre", "apercu"])

    def test_txt_inclus_eteint_image_inchangee(self):
        self.assertEqual(self.fermer(False), ["enregistre"])


if __name__ == "__main__":
    unittest.main()
