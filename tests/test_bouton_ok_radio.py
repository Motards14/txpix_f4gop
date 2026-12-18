"""0.49.10 (G8IC) : fenêtre « Poste radio » avec « Commandes CAT personnalisées » : le bouton OK
sortait de l'écran (tout en bas). Il est maintenant sous « Tester le CAT », la fenêtre se redimensionne
et, si elle est plus haute que l'écran, une barre de défilement apparaît."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import tkinter as tk  # noqa: E402

try:
    _r = tk.Tk()
    _r.destroy()
    ECRAN = True
except tk.TclError:
    ECRAN = False


@unittest.skipUnless(ECRAN, "pas d'écran (Tk)")
class BoutonOK(unittest.TestCase):
    def setUp(self):
        import radio
        import radiodlg
        self.radio, self.radiodlg = radio, radiodlg
        root = tk.Tk()
        root.radio_cfg = dict(radio.DEFAULTS)
        root.rig_presets = lambda: {}
        root.conf = {}
        root._translate_ui = lambda w=None: None
        self.root = root

    def tearDown(self):
        self.root.destroy()

    def ouvrir(self):
        custom = next(k for k in self.radio.rig_keys() if self.radio.rig_entry(k)["kind"] == "custom")
        w = self.radiodlg.RadioDialog(self.root, cfg=dict(self.radio.DEFAULTS, rig=custom))
        w.grab_release()
        w.update_idletasks()
        w.update()
        return w

    def test_ok_sous_tester_le_cat(self):
        w = self.ouvrir()
        cat, ok = w.bt_cat, w.bt_ok
        self.assertEqual(ok.master.master, cat.master.master)          # même colonne (droite)
        self.assertGreater(ok.winfo_rooty(), cat.winfo_rooty())         # juste dessous
        self.assertLess(ok.winfo_rooty() - cat.winfo_rooty(), 200)
        # visible : dans la fenêtre, et dans l'écran d'un portable (768 - barre des tâches)
        bas_ok = ok.winfo_rooty() + ok.winfo_height()
        self.assertLessEqual(bas_ok, w.winfo_rooty() + w.winfo_height())
        self.assertLess(bas_ok - w.winfo_rooty(), 768 - 120)

    def test_fenetre_redimensionnable(self):
        w = self.ouvrir()
        self.assertEqual(tuple(bool(int(x)) for x in w.resizable()), (True, True))

    def test_ecran_de_portable_barre_de_defilement(self):
        w = self.ouvrir()
        w.winfo_screenheight = lambda: 768          # portable 1366 x 768
        w._fit()
        w.update()
        self.assertTrue(w._sb.winfo_ismapped())
        self.assertLessEqual(int(w._cv.cget("height")), 768 - 120)
        w.winfo_screenheight = lambda: 2000         # grand écran : pas de barre
        w._fit()
        w.update()
        self.assertFalse(w._sb.winfo_ismapped())

    def test_touches_entree_et_echap(self):
        w = self.ouvrir()
        for k in ("<Return>", "<KP_Enter>", "<Escape>"):
            self.assertTrue(w.bind(k), k)


if __name__ == "__main__":
    unittest.main()
