"""TxPix F4GOP 0.46.3 : fenêtre « Message reçu », reprise d'HFImage F4GOP (msgwin.py).

S'ouvre quand un correspondant envoie un message : indicatif, heure locale et UTC, S/N, le message
en entier (et sa traduction), les messages de la session (◀ ▶), Répondre… / Copier / Fermer.
"""
import sys
import time
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from lang import tr

C_BG = ("#eef1f5", "#14171c")
C_CARD = ("#ffffff", "#1c2028")
C_CARD2 = ("#f4f6fa", "#232833")
C_TEXT = ("#1a1d23", "#e6e9ef")
C_MUTED = ("#5c6573", "#8b95a5")
C_BORDER = ("#d5dae3", "#323a48")


def set_colors(**kw):
    """Couleurs du thème en cours de TxPix (ambiances)."""
    globals().update({k: v for k, v in kw.items() if k in ("C_BG", "C_CARD", "C_CARD2", "C_TEXT", "C_MUTED",
                                                         "C_BORDER")})


def flash_taskbar(win):
    """Fait clignoter le bouton de la barre des tâches (Windows), sans voler le clavier."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        from ctypes import wintypes

        class FLASHWINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("hwnd", wintypes.HWND), ("dwFlags", wintypes.DWORD),
                        ("uCount", wintypes.UINT), ("dwTimeout", wintypes.DWORD)]
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        fi = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, 3 | 12, 0, 0)   # FLASHW_ALL | FLASHW_TIMERNOFG
        ctypes.windll.user32.FlashWindowEx(ctypes.byref(fi))
    except Exception:
        pass


class MessageWindow(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app, fg_color=C_BG)
        self.app = app
        self.items = []                 # dicts : call, text, t, snr, trans, pair
        self.pos = 0
        self.title("TxPix — " + tr("Message reçu"))
        self.transient(app)                       # 0.46.12 : toujours devant TxPix
        self.geometry("620x380")
        self.minsize(460, 280)
        self.protocol("WM_DELETE_WINDOW", self.withdraw)
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(10, 0))
        self.lb_call = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=17, weight="bold"), text_color=C_TEXT)
        self.lb_call.pack(side="left")
        nav = ctk.CTkFrame(top, fg_color="transparent")
        nav.pack(side="right")
        self.bt_prev = ctk.CTkButton(nav, text="◀", width=34, fg_color=C_CARD2, text_color=C_TEXT,
                                     hover_color=C_BORDER, command=lambda: self.go(1))
        self.bt_prev.pack(side="left")
        self.lb_nav = ctk.CTkLabel(nav, text="", width=70, text_color=C_TEXT)
        self.lb_nav.pack(side="left")
        self.bt_next = ctk.CTkButton(nav, text="▶", width=34, fg_color=C_CARD2, text_color=C_TEXT,
                                     hover_color=C_BORDER, command=lambda: self.go(-1))
        self.bt_next.pack(side="left")
        self.lb_info = ctk.CTkLabel(self, text="", text_color=C_MUTED, anchor="w")
        self.lb_info.pack(fill="x", padx=14)
        # deux rangées en bas, placées avant le texte : les boutons ne sortent jamais de la fenêtre
        bot = ctk.CTkFrame(self, fg_color="transparent")
        bot.pack(side="bottom", fill="x", padx=14, pady=(4, 12))
        opts = ctk.CTkFrame(self, fg_color="transparent")
        opts.pack(side="bottom", fill="x", padx=14, pady=(2, 0))
        self.v_auto = tk.BooleanVar(value=app.conf.get("msg_popup", True))
        self.v_bell = tk.BooleanVar(value=app.conf.get("msg_bell", True))
        self.v_trad = tk.BooleanVar(value=app.conf.get("msg_translate", True))
        for txt, var, px in (("Ouvrir à chaque message reçu", self.v_auto, 0), ("Bip", self.v_bell, 14),
                             ("Traduire", self.v_trad, 14)):
            ctk.CTkCheckBox(opts, text=txt, variable=var, command=self._store, text_color=C_TEXT).pack(
                side="left", padx=(px, 0))
        ctk.CTkButton(bot, text="Répondre…", width=120, command=self.reply).pack(side="left")
        ctk.CTkButton(bot, text="Fermer", width=100, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      command=self.withdraw).pack(side="right")
        ctk.CTkButton(bot, text="Copier", width=100, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      command=self.copy).pack(side="right", padx=6)
        self.txt = ctk.CTkTextbox(self, wrap="word", font=ctk.CTkFont(size=15), fg_color=C_CARD2,
                                  text_color=C_TEXT, border_width=1, border_color=C_BORDER)
        self.txt.pack(fill="both", expand=True, padx=14, pady=6)
        # lecture seule, mais on peut sélectionner et copier (Ctrl+C / Ctrl+A)
        self.txt.bind("<Key>", lambda e: None if (e.state & 4 and e.keysym.lower() in ("c", "a")) else "break")
        try:
            self.txt.tag_config("orig_t", foreground="#8b95a5")
            self.txt.tag_config("orig", foreground="#8b95a5")
        except Exception:
            pass
        self.withdraw()

    def _store(self):
        self.app.conf["msg_popup"] = bool(self.v_auto.get())
        self.app.conf["msg_bell"] = bool(self.v_bell.get())
        self.app.conf["msg_translate"] = bool(self.v_trad.get())
        v = getattr(self.app, "v_mtr", None)          # même réglage que « Traduire les messages reçus »
        if v is not None:
            try:
                v.set(bool(self.v_trad.get()))
            except tk.TclError:
                pass
        self.app.save_conf()

    # ------------------------------------------------------------------ données
    def add(self, call, text, snr=None):
        for it in self.items[:3]:         # même message reçu une seconde fois (répétition) : pas en double
            if it["call"] == call and it["text"] == text and time.time() - it["t"] < 60:
                return
        self.items.insert(0, dict(call=call, text=text, snr=snr, t=time.time()))
        del self.items[100:]
        self.pos = 0
        self.show()
        if self.app.conf.get("msg_popup", True):
            self.present()

    def set_translation(self, text, out, pair):
        for it in self.items:
            if it["text"] == text and not it.get("trans"):
                it["trans"], it["pair"] = out, pair
                break
        self.show()

    # ------------------------------------------------------------------ affichage
    def present(self):
        was_hidden = self.state() == "withdrawn"
        self.deiconify()
        if was_hidden:
            try:                          # près de la fenêtre principale
                x = self.app.winfo_rootx() + max(0, (self.app.winfo_width() - 620) // 2)
                y = self.app.winfo_rooty() + 120
                self.geometry(f"+{x}+{y}")
            except tk.TclError:
                pass
        self.lift()
        self.attributes("-topmost", True)
        self.after(1500, lambda: self.winfo_exists() and self.attributes("-topmost", False))
        if self.app.conf.get("msg_bell", True):
            self.bell()
        flash_taskbar(self)
        flash_taskbar(self.app)                   # TxPix réduit : c'est son bouton qui clignote

    def go(self, d):
        self.pos = max(0, min(len(self.items) - 1, self.pos + d))
        self.show()

    def show(self):
        n = len(self.items)
        self.txt.delete("1.0", "end")
        if not n:
            self.lb_call.configure(text=tr("Aucun message reçu pour l'instant."))
            self.lb_info.configure(text="")
            self.lb_nav.configure(text="")
            return
        it = self.items[self.pos]
        self.lb_call.configure(text=tr("Message de") + " " + it["call"])
        info = ["%s  (%s UTC)" % (time.strftime("%H:%M", time.localtime(it["t"])),
                                  time.strftime("%H:%M", time.gmtime(it["t"]))), "GMSK"]
        if it.get("snr") is not None:
            info.append("%+.0f dB" % it["snr"])
        self.lb_info.configure(text="   •   ".join(info))
        if it.get("trans") and self.app.conf.get("msg_translate", True):
            self.txt.insert("end", it["trans"])
            self.txt.insert("end", "\n\n" + tr("Original") + " (%s) :\n" % it.get("pair", ""), "orig_t")
            self.txt.insert("end", it["text"], "orig")
        else:
            self.txt.insert("1.0", it["text"])
        self.lb_nav.configure(text="%d / %d" % (n - self.pos, n))
        self.bt_prev.configure(state="normal" if self.pos < n - 1 else "disabled")
        self.bt_next.configure(state="normal" if self.pos > 0 else "disabled")

    # ------------------------------------------------------------------ actions
    def copy(self):
        if self.items:
            self.clipboard_clear()
            self.clipboard_append(self.items[self.pos]["text"])

    def reply(self):
        it = self.items[self.pos] if self.items else {}
        self.app.reply_to(it.get("call") or "", parent=self)


def reply_head(call, me):
    """Début de la réponse : « F4EKQ de F4GOP : » (comme HFImage)."""
    return (f"{call} de {me} : " if call and me else f"de {me} : " if me else f"{call} : " if call else "")


def start_reply(app, call, parent=None):
    """Ouvre la fenêtre Envoi texte avec « F4EKQ de F4GOP : » et le curseur à la suite. Un message en
    cours d'écriture (pas encore envoyé) : on demande avant de le remplacer."""
    head = reply_head(call, app.callsign())
    app.text_dialog()
    box = getattr(app, "_txt_box", None)
    if box is None:
        return
    cur = box.get("1.0", "end").strip()
    sent = (getattr(app, "_last_sent_text", "") or "").strip()
    if cur and cur != sent and cur != head.strip():
        if not messagebox.askyesno("TxPix", tr("Remplacer le message en cours d'écriture par la "
                                               "réponse à {0} ?").replace("{0}", call or "?"),
                                   parent=getattr(app, "_txt_win", None) or parent):
            box.focus_set()
            return
    box.delete("1.0", "end")
    box.insert("1.0", head)
    box.mark_set("insert", "end-1c")
    cnt = getattr(app, "_txt_count", None)        # compteur d'octets, trames et durée à jour
    if cnt:
        cnt()
    box.focus_set()
