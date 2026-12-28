"""0.49.20 (F4EEH) : bouton « Afficher » / « Masquer » à côté du mot de passe FTP (Serveur hybride,
Site web et assistant de réglage)."""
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
class AfficherMotDePasse(unittest.TestCase):
    def setUp(self):
        import customtkinter as ctk
        import hybrid
        self.root = ctk.CTk()
        self.root.conf = {"hyb": {"pass": hybrid.protect("Secret1")}, "web_own": True,
                          "web_pass": hybrid.protect("Secret2")}

    def tearDown(self):
        for j in self.root.tk.splitlist(self.root.tk.call("after", "info")):
            self.root.tk.call("after", "cancel", j)
        self.root.destroy()

    def verifier(self, champ, bouton, secret):
        def etat():
            return champ.cget("show"), bouton.cget("text")
        self.assertEqual(champ.get(), secret)
        self.assertEqual(etat(), ("•", "Afficher"))          # caché à l'ouverture
        bouton.invoke()
        self.assertEqual(etat(), ("", "Masquer"))
        bouton.invoke()
        self.assertEqual(etat(), ("•", "Afficher"))
        self.assertEqual(champ.get(), secret)

    def test_serveur_hybride(self):
        import txpix
        d = txpix.ServerDialog(self.root)
        self.verifier(d.en_pass, d.bt_pass, "Secret1")

    def test_site_web(self):
        import txpix
        r = self.root
        r._style_ttk = r.save_conf = r._web_label = lambda *a: None
        r._web_cfg = lambda: {"url": "", "dir": "", "host": ""}
        txpix.App.web_dialog(r)
        todo, champs, boutons = [r._web_win], [], []
        while todo:
            w = todo.pop()
            todo += w.winfo_children()
            if w.winfo_class() == "TEntry" and str(w.cget("show")):
                champs.append(w)
            elif w.winfo_class() == "TButton" and w.cget("text") == "Afficher":
                boutons.append(w)
        (champ,), (bouton,) = champs, boutons
        self.verifier(champ, bouton, "Secret2")

    def test_assistant(self):
        import customtkinter as ctk
        import wizard
        r = self.root
        r.app, r.body, r.open_manual, r.test_server = r, ctk.CTkFrame(r), None, None
        for nom in ("_row", "_note"):
            setattr(r, nom, getattr(wizard.SetupWizard, nom).__get__(r))
        wizard.SetupWizard.page_server(r)
        self.verifier(r.en_pass, r.bt_pass, "Secret1")


class Traductions(unittest.TestCase):
    def test_sept_langues(self):
        import i18n_txpix
        for mot in ("Afficher", "Masquer"):
            lignes = [row for row in i18n_txpix.ROWS if row[0] == mot]
            self.assertEqual(len(lignes), 1)
            self.assertEqual((len(lignes[0]), all(lignes[0])), (7, True))


if __name__ == "__main__":
    unittest.main()
