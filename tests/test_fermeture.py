"""0.49.9 (W0TTP) : à la fermeture (relance après mise à jour), plus d'« Erreur : can't invoke
"winfo" command: application has been destroyed » dans le Journal ni dans TxPix_plantage.txt."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


class Faux:
    """Juste ce que _poll et _tk_error regardent."""
    def __init__(self, closing):
        self._closing = closing
        self.logs, self.afters = [], []

    def log(self, m):
        self.logs.append(m)

    def after(self, ms, fn):
        self.afters.append(ms)


def erreur_tk():
    import tkinter
    try:
        raise tkinter.TclError('can\'t invoke "winfo" command: application has been destroyed')
    except tkinter.TclError:
        return sys.exc_info()


class Fermeture(unittest.TestCase):
    def setUp(self):
        import txpix
        self.App, self.diag = txpix.App, txpix.diag

    def test_poll_s_arrete_a_la_fermeture(self):
        f = Faux(True)
        self.App._poll(f)                         # ne touche plus à la fenêtre détruite
        self.assertEqual(f.afters, [])

    def test_fenetre_detruite_pas_d_erreur(self):
        for closing in (True, False):
            f = Faux(closing)
            with mock.patch.object(self.diag, "crash_text") as ct:
                self.App._tk_error(f, *erreur_tk())
            self.assertEqual(f.logs, [])
            ct.assert_not_called()

    def test_vraie_erreur_toujours_notee(self):
        f = Faux(False)
        try:
            raise ValueError("vraie erreur")
        except ValueError:
            info = sys.exc_info()
        with mock.patch.object(self.diag, "crash_text") as ct, mock.patch.object(sys, "stderr", None):
            self.App._tk_error(f, *info)
        ct.assert_called_once()
        self.assertEqual(f.logs, ["Erreur : vraie erreur"])


if __name__ == "__main__":
    unittest.main()
