"""TxPix 0.48.7 : fenêtre « Nouveautés » montrée au premier lancement après une mise à jour
(comme HFImage) : toutes les versions entre l'ancienne et la nouvelle, lues dans CHANGELOG.md
(embarqué dans le programme). Dans les autres langues, traduction automatique (en ligne).
"""
import os
import re
import sys

import customtkinter as ctk

from lang import tr

C_BG = ("#eef1f5", "#14171c")
C_CARD = ("#ffffff", "#1d2128")
C_CARD2 = ("#f4f6f9", "#232830")
C_BORDER = ("#d9dee6", "#2c323c")
C_MUTED = ("#6b7684", "#8f9aa7")
C_TEXT = ("#1c2430", "#e4e8ee")
C_ACCENT = ("#2f7de1", "#3b8ef0")

MAX_SECTIONS = 2                 # F4GOP : la mise à jour en cours et celle d'avant, c'est tout


def _vt(v):
    out = []
    for p in re.findall(r"\d+", v):
        out.append(int(p))
    return tuple(out)


def changelog_path():
    for d in (getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.abspath(__file__)),
              os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")):
        p = os.path.join(d, "CHANGELOG.md")
        if d and os.path.exists(p):
            return p
    return None


def sections(text):
    """CHANGELOG.md -> [(version, titre, [puces])] dans l'ordre du fichier (récente d'abord)."""
    out = []
    cur = None
    for line in text.splitlines():
        m = re.match(r"^##\s+Version\s+([0-9][0-9.]*)\s*(?:[—–-]\s*(.*))?$", line.strip())
        if m:
            cur = (m.group(1), (m.group(2) or "").strip(), [])
            out.append(cur)
            continue
        if cur is None:
            continue
        s = line.rstrip()
        if s.lstrip().startswith("- "):
            cur[2].append(s.lstrip()[2:].strip())
        elif s.strip() and cur[2]:
            cur[2][-1] += " " + s.strip()          # suite de la puce sur la ligne suivante
    return out


def between(secs, old, new):
    """Versions plus récentes que old et jusqu'à new comprise."""
    o, n = _vt(old or "0"), _vt(new)
    return [s for s in secs if o < _vt(s[0]) <= n][:MAX_SECTIONS]


class NewsWindow(ctk.CTkToplevel):
    def __init__(self, app, old, new, lang_code="fr", last_only=False, text=None, on_update=None):
        """text : CHANGELOG à montrer (sinon celui du programme) ; on_update : fenêtre AVANT la
        mise à jour (boutons « Mettre à jour » / « Plus tard »), comme HFImage."""
        super().__init__(app, fg_color=C_BG)
        self.app = app
        self.transient(app)
        self.title(tr("Nouveautés de TxPix {0}").format(new))
        self.geometry("720x560")
        p = changelog_path()
        # F4GOP : la mise à jour en cours et celle d'avant, c'est tout
        try:
            if text is None:
                with open(p, encoding="utf-8") as f:
                    text = f.read() if p else ""
            allsecs = sections(text)
        except (OSError, TypeError):
            allsecs = []
        self.on_update = on_update
        i = next((k for k, sec in enumerate(allsecs) if _vt(sec[0]) <= _vt(new)), 0)
        secs = allsecs[i:i + MAX_SECTIONS]
        self.secs = secs

        head = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=12)
        head.pack(fill="x", padx=14, pady=(14, 6))
        try:
            from PIL import Image
            here = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
            im = Image.open(os.path.join(here, "logo_txpix.png"))
            h = 44
            w = int(im.width * h / im.height)
            self._logo = ctk.CTkImage(im, im, size=(w, h))
            ctk.CTkLabel(head, text="", image=self._logo).pack(side="left", padx=(14, 10), pady=10)
        except Exception:
            pass
        t = ctk.CTkFrame(head, fg_color="transparent")
        t.pack(side="left", fill="x", expand=True, pady=10)
        ctk.CTkLabel(t, text=tr("Nouvelle version de TxPix") if on_update else tr("TxPix a été mis à jour"),
                     font=ctk.CTkFont(size=18, weight="bold"),
                     text_color=C_TEXT, anchor="w").pack(fill="x")
        sub = new
        ctk.CTkLabel(t, text=tr("Version {0}").format(sub), text_color=C_ACCENT, anchor="w",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(fill="x")

        self.box = ctk.CTkTextbox(self, wrap="word", fg_color=C_CARD, corner_radius=12,
                                  font=ctk.CTkFont(size=13))
        self.box.pack(fill="both", expand=True, padx=14, pady=6)
        tb = self.box._textbox
        tb.tag_configure("v", font=("Segoe UI", 13, "bold"), foreground=self._c(C_ACCENT),
                         spacing1=10, spacing3=4)
        tb.tag_configure("p", lmargin1=14, lmargin2=30, spacing3=3)
        tb.tag_configure("note", foreground=self._c(C_MUTED), font=("Segoe UI", 10, "italic"))
        self._fill(secs)

        b = ctk.CTkFrame(self, fg_color="transparent")
        b.pack(fill="x", padx=14, pady=(4, 14))
        if on_update:                              # 0.48.8 : avant la mise à jour
            ctk.CTkButton(b, text="⬇  " + tr("Mettre à jour"), width=170,
                          font=ctk.CTkFont(size=13, weight="bold"), command=self._ok).pack(side="right")
            ctk.CTkButton(b, text=tr("Plus tard"), width=110, fg_color=C_CARD2, text_color=C_TEXT,
                          hover_color=C_BORDER, command=self.destroy).pack(side="right", padx=8)
        else:
            ctk.CTkButton(b, text=tr("Fermer"), width=120, command=self.destroy).pack(side="right")
        ctk.CTkButton(b, text=tr("Page GitHub"), width=130, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self._github).pack(side="left")
        if lang_code != "fr" and secs:
            self._translate(lang_code)
        self.after(150, self.lift)

    def _ok(self):
        cb = self.on_update
        self.destroy()
        if cb:
            cb()

    def _c(self, c):
        return c[1] if ctk.get_appearance_mode() == "Dark" else c[0]

    def _fill(self, secs, note=""):
        tb = self.box._textbox
        self.box.configure(state="normal")
        tb.delete("1.0", "end")
        if note:
            tb.insert("end", note + "\n", "note")
        for v, title, items in secs:
            tb.insert("end", ("Version %s" % v) + (("  —  " + title) if title else "") + "\n", "v")
            for it in items:
                tb.insert("end", "•  " + it + "\n", "p")
        self.box.configure(state="disabled")

    def _github(self):
        import webbrowser
        try:
            import updater
            webbrowser.open(updater.PAGE_URL)
        except Exception:
            pass

    def _translate(self, code):
        """Traduction automatique, section par section (le français s'affiche en attendant)."""
        import threading
        import translate

        def work():
            out = []
            for v, title, items in self.secs:
                t2 = title
                if title:
                    r = translate.translate(title, code)
                    t2 = r[0] if r else title
                tr_items = []
                for it in items:
                    r = translate.translate(it, code)
                    tr_items.append(r[0] if r else it)
                out.append((v, t2, tr_items))
            try:
                self.after(0, lambda: self.winfo_exists() and
                           self._fill(out, tr("(traduction automatique du français)")))
            except Exception:
                pass
        threading.Thread(target=work, daemon=True, name="nouveautés").start()


def show(app, old, new, lang_code="fr", last_only=False, text=None, on_update=None):
    return NewsWindow(app, old, new, lang_code, last_only, text, on_update)
