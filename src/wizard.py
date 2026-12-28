"""TxPix F4GOP 0.45 : assistant de réglage (premier lancement, et ⚙ → Assistant de réglage…).

Cinq étapes, chacune avec « Passer » : votre station, la carte son, le poste, le serveur d'images,
puis un résumé avec une image d'essai. Il règle les mêmes valeurs que l'onglet Réglages.
"""
import math
import os
import sys
import threading
import tkinter as tk

import customtkinter as ctk

import hframe
import hybrid
import radio
import rxokmap
import lang
import passbtn
from lang import tr

STEPS = ("Votre station", "La carte son", "Le poste", "Le serveur d'images", "C'est prêt")


def ftp_error_text(e):
    """Message d'erreur du test du serveur, en clair."""
    s = str(e)
    low = s.lower()
    if "530" in s or "login" in low and "incorrect" in low:
        return tr("identifiant ou mot de passe refusé par le serveur FTP")
    if "550" in s:
        return tr("le dossier n'existe pas sur le serveur, ou l'écriture y est interdite")
    if "getaddrinfo" in low or "name or service" in low or "nodename" in low:
        return tr("nom du serveur FTP introuvable (vérifiez l'adresse)")
    if "timed out" in low or "timeout" in low:
        return tr("le serveur FTP ne répond pas (adresse, port ou pare-feu)")
    if "refused" in low:
        return tr("connexion refusée (port ou TLS ?)")
    if "404" in s or "http" in low and "not found" in low:
        return tr("le fichier déposé n'est pas visible au lien public : vérifiez le « Lien public du dossier »")
    return s


class SetupWizard(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app, fg_color=("#eef1f5", "#14171c"))
        self.app = app
        self.title("TxPix — " + tr("Assistant de réglage"))
        self.geometry("720x560")
        self.minsize(640, 520)
        self.transient(app)
        self.step = 0
        self.status = {}                         # étape -> (ok, texte) pour le résumé
        self.server_ok = None
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(14, 4))
        self.lb_step = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=13), text_color="gray60")
        self.lb_step.pack(anchor="w")
        self.lb_title = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=22, weight="bold"))
        self.lb_title.pack(anchor="w")
        self.body = ctk.CTkFrame(self, corner_radius=12)
        self.body.pack(fill="both", expand=True, padx=18, pady=8)
        nav = ctk.CTkFrame(self, fg_color="transparent")
        nav.pack(fill="x", padx=18, pady=(4, 14))
        self.bt_prev = ctk.CTkButton(nav, text="◀  " + tr("Précédent"), width=130, command=self.prev)
        self.bt_prev.pack(side="left")
        self.bt_next = ctk.CTkButton(nav, text=tr("Suivant") + "  ▶", width=150, command=self.next)
        self.bt_next.pack(side="right")
        self.bt_skip = ctk.CTkButton(nav, text=tr("Passer"), width=100, fg_color="gray30", command=self.skip)
        self.bt_skip.pack(side="right", padx=8)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._vu_job = None
        self.show()
        self.after(200, lambda: (self.lift(), self.focus_force()))

    # ------------------------------------------------------------------ navigation
    def show(self):
        if getattr(self, "_loc_trace", None):
            try:
                self.app.v_loc.trace_remove("write", self._loc_trace)
            except tk.TclError:
                pass
            self._loc_trace = None
        for w in self.body.winfo_children():
            w.destroy()
        if self._vu_job:
            self.after_cancel(self._vu_job)
            self._vu_job = None
        self.lb_step.configure(text=tr("Étape {0} sur {1}").format(self.step + 1, len(STEPS)))
        self.lb_title.configure(text=tr(STEPS[self.step]))
        self.bt_prev.configure(state="normal" if self.step else "disabled")
        last = self.step == len(STEPS) - 1
        self.bt_next.configure(text=tr("Terminer") if last else tr("Suivant") + "  ▶")
        self.bt_skip.configure(state="disabled" if last else "normal")
        (self.page_station, self.page_audio, self.page_rig, self.page_server, self.page_done)[self.step]()

    def _store(self):
        fn = getattr(self, "_store_%d" % self.step, None)
        if fn:
            fn()
        self.app.save_conf()

    def next(self):
        self._store()
        if self.step == len(STEPS) - 1:
            self.close()
            return
        self.step += 1
        self.show()

    def skip(self):
        self.step = min(self.step + 1, len(STEPS) - 1)
        self.show()

    def prev(self):
        self._store()
        self.step = max(0, self.step - 1)
        self.show()

    def close(self):
        self.step = -1
        self.show_cleanup()
        self.app.conf["wizard_done"] = True
        self.app.save_conf()
        self.destroy()

    def show_cleanup(self):
        if getattr(self, "_loc_trace", None):
            try:
                self.app.v_loc.trace_remove("write", self._loc_trace)
            except tk.TclError:
                pass
            self._loc_trace = None
        if self._vu_job:
            self.after_cancel(self._vu_job)
            self._vu_job = None

    # ------------------------------------------------------------------ outils
    def _row(self, parent, r, label, var, width=200, show=""):
        ctk.CTkLabel(parent, text=tr(label), anchor="w").grid(row=r, column=0, sticky="w", padx=(16, 10), pady=6)
        e = ctk.CTkEntry(parent, textvariable=var, width=width, show=show)
        e.grid(row=r, column=1, sticky="w", pady=6)
        return e

    def _note(self, parent, text, row=None, **kw):
        lb = ctk.CTkLabel(parent, text=tr(text), justify="left", anchor="w", text_color="gray60",
                          wraplength=640)
        if row is None:
            lb.pack(anchor="w", padx=16, pady=(4, 4), **kw)
        else:
            lb.grid(row=row, column=0, columnspan=3, sticky="w", padx=16, pady=(4, 4))
        return lb

    # ------------------------------------------------------------------ 1. station
    def page_station(self):
        g = ctk.CTkFrame(self.body, fg_color="transparent")
        g.pack(fill="x", pady=(14, 0))
        self._row(g, 0, "Indicatif", self.app.v_call, 160)
        self._row(g, 1, "Prénom", self.app.v_opname, 160)
        self._row(g, 2, "Locator", self.app.v_loc, 110)
        self.lb_loc = ctk.CTkLabel(g, text="", anchor="w")
        self.lb_loc.grid(row=2, column=2, sticky="w", padx=10)
        self.cv = tk.Canvas(self.body, width=460, height=220, bg=rxokmap.OCEAN, highlightthickness=0)
        self.cv.pack(padx=16, pady=12, anchor="w")
        self._note(self.body, "L'indicatif et le locator partent dans chaque annonce ; le prénom "
                                      "apparaît dans la liste des stations en ligne.")
        self._loc_trace = self.app.v_loc.trace_add("write", lambda *a: self._loc_changed())
        self._loc_changed()

    def _loc_changed(self):
        if not self.winfo_exists() or self.step != 0:
            return
        loc = hframe.valid_locator(self.app.v_loc.get())
        try:
            self.cv.delete("all")
        except tk.TclError:
            return
        if not loc:
            self.lb_loc.configure(text="⚠ " + tr("locator à 4 ou 6 caractères (ex. IN98QR)"), text_color="#e0a030")
            return
        lat, lon = hframe.locator_latlon(loc)
        self.lb_loc.configure(text="✓ %.2f° %s, %.2f° %s" % (abs(lat), "N" if lat >= 0 else "S",
                                                            abs(lon), "E" if lon >= 0 else ("O" if lang.i18n.get_lang() == "fr" else "W")),
                              text_color="#2fbf71")
        self.draw_mini(self.cv, lat, lon)

    @staticmethod
    def draw_mini(cv, lat, lon, w=460, h=220):
        """Petite carte (fond Natural Earth de la carte des Rx OK) centrée sur la station."""
        v = rxokmap.View(lon, rxokmap._merc(lat), w / 28.0, w, h)
        lo0, la0, lo1, la1 = v.bbox()
        for c in rxokmap.load_map()["countries"]:
            for ring, (x0, y0, x1, y1) in c["rings"]:
                if x1 < lo0 or x0 > lo1 or y1 < la0 or y0 > la1:
                    continue
                cv.create_polygon([q for lo, la in ring for q in v.xy(lo, la)], fill=rxokmap.LAND,
                                  outline=rxokmap.EDGE)
        x, y = v.xy(lon, lat)
        for r, col in ((16, "#1f6f4a"), (8, "#2fbf71")):
            cv.create_oval(x - r, y - r, x + r, y + r, fill=col, outline="")

    def _store_0(self):
        self.app.conf["callsign"] = self.app.callsign()
        self.app.conf["opname"] = self.app.v_opname.get().strip()[:16]
        loc = hframe.valid_locator(self.app.v_loc.get())
        if loc:
            self.app.conf["locator"] = loc
            self.app.v_loc.set(loc)
        self.status[0] = (bool(self.app.callsign()) and bool(loc),
                          "%s  %s  %s" % (self.app.callsign() or "?", self.app.v_opname.get().strip(), loc or "?"))

    # ------------------------------------------------------------------ 2. carte son
    def page_audio(self):
        self._dev0 = (self.app.v_out.get(), self.app.v_in.get())
        outs, ins = getattr(self.app, "_dev_lists", ([], []))
        g = ctk.CTkFrame(self.body, fg_color="transparent")
        g.pack(fill="x", pady=(14, 0))
        ctk.CTkLabel(g, text=tr("Sortie (vers le poste)"), anchor="w").grid(row=0, column=0, sticky="w", padx=16, pady=6)
        ctk.CTkOptionMenu(g, variable=self.app.v_out, values=outs or ["(aucune)"], width=420,
                          dynamic_resizing=False).grid(row=0, column=1, sticky="w", pady=6)
        ctk.CTkLabel(g, text=tr("Entrée (depuis le poste)"), anchor="w").grid(row=1, column=0, sticky="w", padx=16, pady=6)
        ctk.CTkOptionMenu(g, variable=self.app.v_in, values=ins or ["(aucune)"], width=420,
                          dynamic_resizing=False).grid(row=1, column=1, sticky="w", pady=6)
        b = ctk.CTkFrame(self.body, fg_color="transparent")
        b.pack(fill="x", padx=16, pady=8)
        ctk.CTkButton(b, text=tr("Tester la sortie (1 kHz)"), command=self.app.test_audio).pack(side="left")
        ctk.CTkButton(b, text=tr("Actualiser la liste"), fg_color="gray30",
                      command=lambda: (self.app.rescan_audio(), self.show())).pack(side="left", padx=8)
        ctk.CTkLabel(self.body, text=tr("Son reçu du poste"), anchor="w").pack(anchor="w", padx=16, pady=(10, 0))
        self.vu = ctk.CTkProgressBar(self.body, width=420)
        self.vu.pack(anchor="w", padx=16, pady=4)
        self.vu.set(0)
        self.lb_vu = ctk.CTkLabel(self.body, text="", anchor="w")
        self.lb_vu.pack(anchor="w", padx=16)
        self._note(self.body, "Choisissez la carte son du poste (souvent « USB Audio CODEC »). La barre doit bouger "
                              "avec le bruit de la bande ; « Tester la sortie » doit s'entendre dans le moniteur du poste.")
        self._vu()

    def _vu(self):
        if not self.winfo_exists() or self.step != 1:
            return
        db = getattr(self.app, "rx_dbfs", None)
        if self.app.in_stream is not None and db is not None:
            self.vu.set(max(0.0, min(1.0, (db + 80) / 80)))
            self.lb_vu.configure(text="%.0f dBFS" % db)
        else:
            self.vu.set(0)
            self.lb_vu.configure(text=tr("écoute arrêtée"))
        self._vu_job = self.after(200, self._vu)

    def _store_1(self):
        self.app.conf["out_dev"] = self.app.v_out.get()
        self.app.conf["in_dev"] = self.app.v_in.get()
        ok = bool(self.app.v_out.get()) and bool(self.app.v_in.get())
        self.status[1] = (ok, "%s / %s" % (self.app.v_out.get() or "?", self.app.v_in.get() or "?"))
        if (self.app.v_out.get(), self.app.v_in.get()) != getattr(self, "_dev0", None):
            self.app._restart_rx()

    # ------------------------------------------------------------------ 3. poste
    def page_rig(self):
        self.lb_rig = ctk.CTkLabel(self.body, text="", anchor="w", font=ctk.CTkFont(size=15, weight="bold"))
        self.lb_rig.pack(anchor="w", padx=16, pady=(16, 6))
        b = ctk.CTkFrame(self.body, fg_color="transparent")
        b.pack(fill="x", padx=16, pady=6)
        ctk.CTkButton(b, text=tr("Choisir le poste et le port…"), command=self._rig_dialog).pack(side="left")
        ctk.CTkButton(b, text=tr("Tester le CAT"), command=self.test_cat).pack(side="left", padx=8)
        self.lb_cat = ctk.CTkLabel(self.body, text="", anchor="w", justify="left", wraplength=640)
        self.lb_cat.pack(anchor="w", padx=16, pady=8)
        self._note(self.body, "Kenwood, Icom, Yaesu… en direct ou par Hamlib, OmniRig, FLRig, TCI. "
                              "HFImage déjà ouvert sur le poste ? Dans la fenêtre du poste, « Utiliser le poste "
                              "d'HFImage ». Sans liaison CAT, TxPix émet quand même (PTT par VOX).")
        self._rig_label()

    def _rig_label(self):
        try:
            self.lb_rig.configure(text=radio.describe(self.app.radio_cfg))
        except Exception:
            self.lb_rig.configure(text=str(self.app.radio_cfg.get("rig")))

    def _rig_dialog(self):
        self.app.radio_dialog()
        w = getattr(self.app, "_radio_win", None)
        if w is not None:
            w.transient(self)
            self.wait_window(w)
        self._rig_label()

    def test_cat(self):
        if radio.rig_entry(self.app.radio_cfg["rig"])["kind"] == "none":
            self.lb_cat.configure(text="⚠ " + tr("Aucun poste choisi : PTT par VOX, fréquence non lue."))
            self.status[2] = (False, tr("pas de CAT (VOX)"))
            return
        self.lb_cat.configure(text=tr("Test en cours…"))

        def run():
            try:
                with self.app.rig_lock:
                    r = self.app._rig_open()
                    if r is None:
                        raise RuntimeError(tr("liaison impossible (port ou vitesse ?)"))
                    f = r.freq()
                    try:
                        sm = r.smeter()
                    except Exception:
                        sm = None
                txt = "✓ %s : %s%s" % (getattr(r, "model", "") or "?",
                                       ("%.3f MHz" % (f / 1e6)).replace(".", ",") if f else "?",
                                       "  ·  S-mètre %s" % radio.s_text(sm) if sm is not None else "")
                ok = bool(f)
            except Exception as e:
                txt, ok = "⚠ " + tr("le poste ne répond pas : {0}").format(e), False
            self.status[2] = (ok, txt.lstrip("✓⚠ "))
            self.app.ui(lambda: self.winfo_exists() and self.step == 2 and self.lb_cat.configure(text=txt))
        threading.Thread(target=run, daemon=True).start()

    def _store_2(self):
        if 2 not in self.status:
            kind = radio.rig_entry(self.app.radio_cfg["rig"])["kind"]
            self.status[2] = (kind != "none", radio.describe(self.app.radio_cfg) if kind != "none"
                              else tr("pas de CAT (VOX)"))

    # ------------------------------------------------------------------ 4. serveur
    def page_server(self):
        h = self.app.conf.get("hyb", {})
        self.sv = {k: tk.StringVar(value=str(h.get(k, d))) for k, d in
                   (("host", ""), ("port", 21), ("user", ""), ("dir", "txpix"), ("url", ""))}
        self.sv["pass"] = tk.StringVar(value=hybrid.unprotect(h.get("pass", "")))
        self.sv_tls = tk.BooleanVar(value=bool(h.get("tls")))
        import hosts                              # 0.48.11 : fiches d'hébergeurs
        hosts.picker(self.body, self.sv, width=300).pack(fill="x", padx=16, pady=(10, 0))
        g = ctk.CTkFrame(self.body, fg_color="transparent")
        g.pack(fill="x", pady=(2, 0))
        for r, (lab, k, w) in enumerate((("Serveur FTP", "host", 280), ("Port", "port", 70),
                                         ("Identifiant", "user", 200), ("Mot de passe", "pass", 200),
                                         ("Dossier sur le serveur", "dir", 200),
                                         ("Lien public du dossier", "url", 380))):
            if k == "pass":                       # 0.49.20 (F4EEH) : bouton Afficher / Masquer
                ctk.CTkLabel(g, text=tr(lab), anchor="w").grid(row=r, column=0, sticky="w", padx=(16, 10), pady=6)
                pf = ctk.CTkFrame(g, fg_color="transparent")
                pf.grid(row=r, column=1, sticky="w", pady=6)
                self.en_pass = ctk.CTkEntry(pf, textvariable=self.sv[k], width=w)
                self.en_pass.pack(side="left")
                self.bt_pass = ctk.CTkButton(pf, width=90, fg_color="gray30")
                self.bt_pass.pack(side="left", padx=(8, 0))
                passbtn.link(self.en_pass, self.bt_pass)
                continue
            self._row(g, r, lab, self.sv[k], w)
        ctk.CTkCheckBox(g, text=tr("FTP sécurisé (TLS)"), variable=self.sv_tls).grid(row=6, column=1, sticky="w", pady=4)
        b = ctk.CTkFrame(self.body, fg_color="transparent")
        b.pack(fill="x", padx=16, pady=6)
        ctk.CTkButton(b, text=tr("Tester le serveur"), command=self.test_server).pack(side="left")
        ctk.CTkButton(b, text=tr("Quel hébergement choisir ?"), fg_color="gray30",
                      command=self.app.open_manual).pack(side="left", padx=8)
        self.lb_srv = ctk.CTkLabel(self.body, text="", anchor="w", justify="left", wraplength=640)
        self.lb_srv.pack(anchor="w", padx=16, pady=4)
        self._note(self.body, "C'est là que partent vos images : la radio n'émet que leur annonce. Le lien public "
                              "est l'adresse web du même dossier (ex. https://www.qsl.net/f4gop/txpix/).")

    def _hyb_values(self):
        h = dict(self.app.conf.get("hyb", {}))
        h.update({k: v.get().strip() for k, v in self.sv.items() if k != "pass"})
        try:
            h["port"] = int(h["port"] or 21)
        except ValueError:
            h["port"] = 21
        h["pass"] = hybrid.protect(self.sv["pass"].get())
        h["tls"] = bool(self.sv_tls.get())
        h.setdefault("keep", 10)
        return h

    def test_server(self):
        old = self.app.conf.get("hyb", {})
        self.app.conf["hyb"] = self._hyb_values()
        cfg = self.app.hyb_cfg()
        self.app.conf["hyb"] = old
        if not cfg["host"] or not cfg["url"]:
            self.lb_srv.configure(text="⚠ " + tr("Il faut au moins le serveur FTP et le lien public du dossier."))
            return
        if not hframe.url_fits(cfg["url"]):
            self.lb_srv.configure(text="⚠ " + tr("Lien public trop long pour la trame radio (environ 50 caractères au plus)."))
            return
        self.lb_srv.configure(text=tr("Test en cours : dépôt d'un petit fichier, puis relecture par le lien public…"))

        def run():
            try:
                url, base = hybrid.test_server(cfg)
                txt, ok = "✓ " + tr("Serveur OK : dépôt FTP et lien public vérifiés ({0})").format(base), True
            except Exception as e:
                txt, ok = "⚠ " + ftp_error_text(e), False
            self.server_ok = ok
            self.app.ui(self.app.log, tr("Test du serveur : ") + txt.lstrip("✓⚠ "))
            self.app.ui(lambda: self.winfo_exists() and self.step == 3 and self.lb_srv.configure(text=txt))
        threading.Thread(target=run, daemon=True).start()

    def _store_3(self):
        h = self._hyb_values()
        self.app.conf["hyb"] = h
        if self.server_ok is None:
            self.status[3] = (None, h.get("host") or tr("pas de serveur"))
        else:
            self.status[3] = (self.server_ok, h.get("host") or "?")
        try:
            self.app._update_pills()
        except Exception:
            pass

    # ------------------------------------------------------------------ 5. résumé
    def page_done(self):
        for i in range(4):
            if i not in self.status:
                fn = getattr(self, "_store_%d" % i, None)
                if fn and i != 3:
                    fn()
        if 3 not in self.status:
            h = self.app.conf.get("hyb", {})
            self.status[3] = (None, h.get("host") or tr("pas de serveur"))
        g = ctk.CTkFrame(self.body, fg_color="transparent")
        g.pack(fill="x", pady=(14, 6))
        for i in range(4):
            ok, txt = self.status.get(i, (False, ""))
            mark, col = ("✓", "#2fbf71") if ok else ("?", "#e0a030") if ok is None else ("⚠", "#e0a030")
            ctk.CTkLabel(g, text=mark, text_color=col, font=ctk.CTkFont(size=20, weight="bold"), width=30).grid(
                row=i, column=0, padx=(16, 6), pady=5)
            ctk.CTkLabel(g, text=tr(STEPS[i]), anchor="w", width=170).grid(row=i, column=1, sticky="w")
            ctk.CTkLabel(g, text=txt, anchor="w", text_color="gray70").grid(row=i, column=2, sticky="w")
        self._note(self.body, "✓ réglé et vérifié   ? réglé, pas encore testé   ⚠ à revoir (onglet Réglages). "
                              "Vous pouvez relancer cet assistant à tout moment : ⚙ → Assistant de réglage…")
        ctk.CTkButton(self.body, text=tr("Envoyer une image d'essai (logo TxPix)"),
                      command=self.send_test).pack(anchor="w", padx=16, pady=12)

    def send_test(self):
        here = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        p = os.path.join(here, "essai_txpix.jpg")
        if not os.path.exists(p):
            return
        self.app.load_image(p)
        self.close()
        self.app.after(300, self.app.send)
