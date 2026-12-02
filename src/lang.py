"""TxPix F4GOP - Langues de l'interface.

Le programme est écrit en français ; les textes sont traduits au moment où ils s'affichent :
boutons, étiquettes, cases, menus, titres de fenêtres, boîtes de message, textes dessinés dans
les cascades et la carte. Les traductions viennent d'HFImage F4GOP (i18n.py, i18n_zh.py, i18n_ru.py)
et, pour les textes propres à TxPix, de i18n_txpix.py.
Un changement de langue s'applique au prochain lancement (TxPix se relance tout seul).
"""
import re
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import customtkinter as ctk

import i18n

LANGS = i18n.LANGS
_done = False


def _pct_to_braces(s):
    """« Image de %s (%d octets) » -> « Image de {0} ({1} octets) » (gabarit d'i18n)."""
    k = [0]

    def sub(m):
        if m.group(0) == "%%":
            return "%"
        v = "{%d}" % k[0]
        k[0] += 1
        return v
    return re.sub(r"%%|%[-+ #0]*\d*(?:\.\d+)?[sdfiexg]", sub, s)


def load_table():
    """Ajoute les traductions propres à TxPix au dictionnaire d'HFImage."""
    import i18n_txpix
    try:
        from i18n_zh import ZH
    except ImportError:
        ZH = {}
    try:
        from i18n_ru import RU
    except ImportError:
        RU = {}
    for row in i18n_txpix.ROWS:
        row = [_pct_to_braces(x) if "%" in row[0] else x for x in row]
        fr, en, de, es, it, zh, ru = row
        i18n.T.append((fr, en, de, es, it))
        if zh:
            ZH[fr] = zh
        if ru:
            RU[fr] = ru
    i18n._build()
    # libellés courts (colonne de gauche étroite)
    for code, d in i18n_txpix.SHORT.items():
        i18n.SHORT.setdefault(code, {}).update(d)


def tr(s):
    return i18n.tr(s) if isinstance(s, str) else s


def back(s, choices):
    """Texte affiché (traduit) -> valeur d'origine (française) parmi `choices`."""
    for c in choices:
        if tr(c) == s or c == s:
            return c
    return s


def _wrap_init(cls, keys=("text",)):
    orig = cls.__init__

    def init(self, *a, **kw):
        for k in keys:
            if k in kw:
                kw[k] = tr(kw[k])
        orig(self, *a, **kw)
    cls.__init__ = init


def _wrap_conf(cls, keys=("text",)):
    for name in ("configure", "config"):
        orig = getattr(cls, name, None)
        if orig is None:
            continue

        def make(orig):
            def conf(self, *a, **kw):
                for k in keys:
                    if k in kw:
                        kw[k] = tr(kw[k])
                return orig(self, *a, **kw)
            return conf
        setattr(cls, name, make(orig))


def install(code):
    """Choisit la langue et branche la traduction à l'affichage (une seule fois, avant la fenêtre)."""
    global _done
    i18n.set_lang(code)
    if _done or i18n.get_lang() == "fr":
        return
    _done = True
    load_table()
    for cls in (ctk.CTkLabel, ctk.CTkButton, ctk.CTkCheckBox, ctk.CTkSwitch, ctk.CTkRadioButton):
        _wrap_init(cls)
        _wrap_conf(cls)
    for cls in (ttk.Label, ttk.Button, ttk.Checkbutton, ttk.Radiobutton, ttk.LabelFrame, ttk.Menubutton,
                tk.Label, tk.Button, tk.Checkbutton, tk.Radiobutton, tk.LabelFrame):
        _wrap_init(cls)
        _wrap_conf(cls)
    # menus
    for name in ("add_command", "add_cascade", "add_checkbutton", "add_radiobutton"):
        orig = getattr(tk.Menu, name)

        def make(orig):
            def add(self, cnf=None, **kw):
                if "label" in kw:
                    kw["label"] = tr(kw["label"])
                return orig(self, cnf or {}, **kw)
            return add
        setattr(tk.Menu, name, make(orig))
    # titres de fenêtres
    orig_title = tk.Wm.wm_title

    def title(self, string=None):
        return orig_title(self, tr(string) if string is not None else None)
    tk.Wm.wm_title = tk.Wm.title = title
    # textes dessinés (cascade, carte)
    orig_text = tk.Canvas.create_text

    def create_text(self, *a, **kw):
        if "text" in kw:
            kw["text"] = tr(kw["text"])
        return orig_text(self, *a, **kw)
    tk.Canvas.create_text = create_text
    # onglets : les boutons des onglets (CTkSegmentedButton) sont des CTkButton : déjà traduits ;
    # le programme garde les noms français des onglets
    # boîtes de message
    for name in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel", "askyesnocancel",
                 "askquestion", "askretrycancel"):
        orig = getattr(messagebox, name)

        def make(orig):
            def box(title=None, message=None, **kw):
                return orig(tr(title), tr(message), **kw)
            return box
        setattr(messagebox, name, make(orig))
    orig_ask = simpledialog.askstring

    def askstring(title, prompt, **kw):
        return orig_ask(tr(title), tr(prompt), **kw)
    simpledialog.askstring = askstring
    for name in ("askopenfilename", "askopenfilenames", "asksaveasfilename", "askdirectory"):
        orig = getattr(filedialog, name)

        def make(orig):
            def dlg(**kw):
                if "title" in kw:
                    kw["title"] = tr(kw["title"])
                return orig(**kw)
            return dlg
        setattr(filedialog, name, make(orig))
