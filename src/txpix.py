"""TxPix F4GOP - images en mode hybride, annoncées par une trame GMSK sur la HF.

Émission : l'image est déposée par FTP sur le site de l'opérateur, vérifiée par son
lien public, puis une courte trame GMSK (indicatif, taille, CRC32, date, dossier)
part sur l'air. Réception : la trame est décodée, l'image téléchargée, vérifiée
(taille + CRC32) et affichée. Poste radio (CAT / PTT) et FTP : modules d'HFImage.

Interface : CustomTkinter (thème sombre ou clair), fenêtres TX et RX côte à côte.
"""
import sys as _sys
if len(_sys.argv) > 2 and _sys.argv[1] == "--pa-probe":   # 0.47.6 : essai d'un PortAudio (processus à part)
    import pavariant as _pv
    _pv.probe_main(_sys.argv[2])
if len(_sys.argv) > 4 and _sys.argv[1] == "--dev-probe":  # 0.48.13 : essai d'une carte son (processus à part)
    import pavariant as _pv
    _pv.dev_probe_main(_sys.argv[2], _sys.argv[3], _sys.argv[4])
import time as _time
_T0 = _time.time()                # 0.34 : temps d'ouverture affiché dans le Journal
import diag                       # 0.47.2 : TxPix_demarrage / _plantage / _journal.txt dans Documents
diag.start()
diag.step("chargement des bibliothèques")
import contextlib
import io
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
import traceback
import random
import zlib
import shutil
import wave
from tkinter import ttk, filedialog, messagebox

# 0.44.4 : NumPy sur un seul fil. Sur un PC à beaucoup de cœurs, chaque petit calcul du décodeur
# (paquets de 0,1 s) était réparti sur tous les cœurs : l'organisation coûtait plus que le calcul,
# et l'affichage attendait (mesure de F4GOP : décodeur 25 %, clics jusqu'à 143 ms de retard).
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
           "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")
import customtkinter as ctk
diag.step("interface (customtkinter) chargée")
try:                              # 0.48.4 : bord du bas des onglets coupé avec le zoom de Windows :
    _tv_draw0 = ctk.CTkTabview._draw  # le cadre est dessiné à la taille réelle de son dessin (canvas)

    def _tv_draw(self, no_color_updates=False):
        eng = self._draw_engine
        f = eng.draw_rounded_rect_with_border

        def clamp(w, h, *a, **k):
            try:
                ch, cw = self._canvas.winfo_height(), self._canvas.winfo_width()
                if ch > 20:
                    h = min(h, ch)
                if cw > 20:
                    w = min(w, cw)
            except Exception:
                pass
            return f(w, h, *a, **k)
        eng.draw_rounded_rect_with_border = clamp
        try:
            return _tv_draw0(self, no_color_updates)
        finally:
            try:
                del eng.draw_rounded_rect_with_border
            except AttributeError:
                pass
    ctk.CTkTabview._draw = _tv_draw
except Exception:
    pass
try:                              # 0.47.4 : molette au-dessus d'une liste déroulante (widget Tcl sans objet
    from customtkinter.windows.widgets import ctk_scrollable_frame as _csf     # Python) : erreur en rafale
    _csf_check = _csf.CTkScrollableFrame._check_if_valid_scroll

    def _csf_safe(self, widget):
        if isinstance(widget, str):
            try:
                widget = self.nametowidget(widget)
            except Exception:
                return False
        try:
            return _csf_check(self, widget)
        except AttributeError:
            return False
    _csf.CTkScrollableFrame._check_if_valid_scroll = _csf_safe
except Exception:
    pass
import numpy as np
import dsp                 # 0.34 : filtres en numpy seul (scipy retiré : ouverture plus rapide)

import modem
import channel
import hframe
import math
import socket
import prefixes
import hybrid
import qsldlg
import radio
import radiodlg
import websync
import look
import subprocess
import rxokmap
import decodlg
import wftdlg
import imageview
import i18n
import lang
import passbtn
import translate
import webbrowser
import datadir
import presence
import trafic
import clocktz
import sites
import qrmfilter
import updater
from lang import tr
import imgfmt
import txedit
import bubbles
import audio

import pavariant
_WINF = sys.platform.startswith("win") and getattr(sys, "frozen", False)
_pa = pavariant.read_choice() if _WINF else "A"
if diag.audio_crashed:       # 0.47.3 : un pilote audio a fait planter le lancement précédent
    # 0.47.6 : on cherche une version de PortAudio qui supporte les pilotes de ce PC
    _pa = pavariant.search(diag.step) if _WINF else None
if _pa is None:
    sd = None
    diag.step("carte son : chargement sauté (plantage au lancement précédent)")
else:
    import ctypes.util as _cu
    _fl = _cu.find_library
    if _WINF:
        # 0.47.4 : sounddevice prend d'abord un « portaudio.dll » trouvé dans le PATH de Windows
        # (laissé là par un autre programme radio) au lieu du PortAudio de TxPix : on l'en empêche.
        try:
            _other = _fl("portaudio")
        except Exception:
            _other = None
        if _other:
            diag.step("autre PortAudio dans le PATH, ignoré : %s" % _other)
        _mine = None if _pa == "A" else pavariant.path_of(_pa)      # 0.47.6 : version B ou C
        _cu.find_library = lambda name: _mine if "portaudio" in str(name).lower() else _fl(name)
    diag.step("ouverture de la carte son (PortAudio %s : liste des pilotes audio)…" % _pa)
    try:
        import sounddevice as sd
    except Exception:            # PortAudio absent
        sd = None
    finally:
        _cu.find_library = _fl
    diag.step("carte son : %s" % ("PortAudio prêt (%s)" % getattr(sd, "_libname", "?") if sd is not None
                                  else "PortAudio absent"))
from PIL import Image, ImageDraw, ImageOps

VERSION = "0.49.20"
FS_CARD = 48000
RATIO = FS_CARD // modem.FS
WF_W, WF_H = 512, 400         # résolution interne de la cascade (affichée à la taille de sa fenêtre)
AUDIO_CRASH_MSG = ("Un pilote audio a fait planter TxPix au lancement précédent : TxPix démarre cette fois "
                   "sans carte son. Fermez le programme audio en cause (par exemple FlexRadio DAX), puis "
                   "relancez TxPix. Le fichier TxPix_demarrage.txt (dossier Documents\\TxPix\\Diagnostic) le montre.")
CMP_GEOM, CMP_MIN = "683x728", (600, 500)       # 0.47 : mode réduit (moitié d'un écran 1366 x 768)
# 0.49.14 (M0GRY) : minimum abaissé (était 640 x 640) : avec l'échelle Windows à 150 %, 640 donnait 960 points


def fit_cmp_geom(geom, scale, work):
    """0.49.14 (M0GRY) : taille du mode réduit ramenée dans l'écran.
    geom : « LxH » ou « LxH+x+y » (L et H en points TxPix, x et y en vrais pixels, comme CustomTkinter) ;
    scale : échelle Windows (1.25 = 125 %) ; work : zone utile de l'écran (gauche, haut, droite, bas) en
    vrais pixels, barre des tâches exclue. Rend la géométrie corrigée (inchangée si elle tient déjà)."""
    import re
    m = re.match(r"(\d+)x(\d+)(?:([+-]-?\d+)([+-]-?\d+))?$", geom or "")
    if not m:
        return geom
    try:
        scale = max(0.5, float(scale or 1.0))
        left, top, right, bottom = (int(v) for v in work)
    except (TypeError, ValueError):
        return geom
    if right - left < 200 or bottom - top < 200:
        return geom
    w, h = int(m.group(1)), int(m.group(2))
    bw, bh = int(round(16 * scale)), int(round(40 * scale))      # bords et barre de titre de Windows
    w = max(1, min(w, int((right - left - bw) / scale)))
    h = max(1, min(h, int((bottom - top - bh) / scale)))
    if m.group(3) is None:
        return "%dx%d" % (w, h)
    x, y = int(m.group(3).replace("+-", "-")), int(m.group(4).replace("+-", "-"))
    rw, rh = int(round(w * scale)) + bw, int(round(h * scale)) + bh
    x = max(left, min(x, right - rw))
    y = max(top, min(y, bottom - rh))
    return "%dx%d%s%d%s%d" % (w, h, "+" if x >= 0 else "", x, "+" if y >= 0 else "", y)
UI_S = 1.0                         # 0.48.12 : taille de l'affichage (les séparateurs suivent)


def S(px):
    return int(round(px * UI_S))


LAYOUT0 = {"main": 380, "stations": 250, "lists": 0.53}   # « lists » : part des stations   # disposition d'origine : colonne de gauche, hauteur des listes
THB_W, THB_H = 114, 84        # vignette de la dernière image (comme HFImage)
WF_RANGE = {"Faible": 40.0, "Normal": 30.0, "Fort": 20.0}   # écart minimal des couleurs (dB)
SILENT_DBFS = -90.0           # en dessous : entrée muette (poste éteint, câble débranché)
SPEC_H = 38                   # hauteur de la courbe du spectre au-dessus de la cascade
WF_TOP = SPEC_H + 20          # spectre + échelle + trait de la bande
WF_FMAX = 3000.0
NFFT = 1024
PIC_W, PIC_H = 760, 520
THUMB_W, THUMB_H = 168, 126
HOME = os.path.expanduser("~")
CONF_PATH = os.path.join(HOME, ".txpix.json")
HFIMAGE_CONF = os.path.join(HOME, ".hfimage.json")
DATA_DIR = RX_DIR = TX_DIR = WAV_DIR = LOG_CSV = MAP_DIR = BAK_DIR = ""


def set_data_dir(d):
    """0.33 : dossier de travail (Documents\\TxPix par défaut, ou au choix)."""
    global DATA_DIR, RX_DIR, TX_DIR, WAV_DIR, LOG_CSV, MAP_DIR, BAK_DIR
    DATA_DIR = d
    MAP_DIR = os.path.join(d, "Cartes Rx OK")            # 0.44.11 : GIF de la carte (« Coller en TX »)
    BAK_DIR = os.path.join(d, "Sauvegardes du log")      # 0.44.11 : copies faites par « Effacer le log »
    RX_DIR = os.path.join(d, "Images reçues")
    TX_DIR = os.path.join(d, "Images envoyées")
    WAV_DIR = os.path.join(d, "WAV")
    LOG_CSV = os.path.join(d, "stations.csv")


set_data_dir(datadir.OLD_DIR)      # jusqu'au choix (App) : emplacement d'avant la 0.33


def migrate_from_gmskpix():
    """0.27 : GMSKPix devient TxPix. Le dossier, les réglages et l'état du site web de GMSKPix
    sont repris tels quels (renommés), une seule fois."""
    moves = ((os.path.join(HOME, "GMSKPix"), os.path.join(HOME, "TxPix")),
             (os.path.join(HOME, ".gmskpix.json"), CONF_PATH),
             (os.path.join(HOME, ".gmskpix_web.json"), os.path.join(HOME, ".txpix_web.json")))
    done = []
    for old, new in moves:
        if os.path.exists(old) and not os.path.exists(new):
            try:
                os.replace(old, new)
                done.append(os.path.basename(new))
            except OSError:
                if os.path.isfile(old):
                    try:
                        shutil.copy2(old, new)
                        done.append(os.path.basename(new))
                    except OSError:
                        pass
    return done


MIGRATED = migrate_from_gmskpix()
DIALS = ["7,058", "7,110", "14,233"]
SUBDIR = "txpix"            # dossier par défaut ; sous-dossier seulement dans celui d'HFImage


def hfimage_wav_dirs():
    """Dossiers WAV possibles d'HFImage (Documents, Documents dans OneDrive)."""
    home = os.path.expanduser("~")
    roots = [os.path.join(home, "Documents")]
    for env in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        if os.environ.get(env):
            roots.append(os.path.join(os.environ[env], "Documents"))
    roots.append(os.path.join(home, "OneDrive", "Documents"))
    return [os.path.join(r, "HFImage", "wav") for r in roots]


def setup_wav_dir(conf):
    """0.26 : noms d'HFImage (begin.wav / end.wav) ; fichiers WAV d'HFImage recopiés une fois."""
    try:
        os.makedirs(WAV_DIR, exist_ok=True)
        for old, new in (("debut.wav", "begin.wav"), ("fin.wav", "end.wav")):
            po, pn = os.path.join(WAV_DIR, old), os.path.join(WAV_DIR, new)
            if os.path.exists(po) and not os.path.exists(pn):
                os.replace(po, pn)
        if conf.get("wav_import_done"):
            return None
        conf["wav_import_done"] = True
        n = 0
        for d in hfimage_wav_dirs():
            if not os.path.isdir(d):
                continue
            for f in os.listdir(d):
                if f.lower().endswith(".wav") and not os.path.exists(os.path.join(WAV_DIR, f)):
                    shutil.copy2(os.path.join(d, f), os.path.join(WAV_DIR, f))
                    n += 1
            break
        return ("Fichiers WAV repris d'HFImage : %d" % n) if n else None
    except OSError:
        return None


def hfimage_dir():
    """Dossier hybride d'HFImage sur le serveur (s'il est installé), sinon None."""
    try:
        with open(HFIMAGE_CONF, encoding="utf-8") as f:
            d = (json.load(f).get("hyb_dir") or "").strip().strip("/")
        return d or None
    except Exception:
        return None


def same_dir(a, b):
    return (a or "").strip().strip("/").lower() == (b or "").strip().strip("/").lower()
SIZES = ["Originale", "1920 px", "1600 px", "1280 px", "1024 px", "800 px", "640 px"]
QUALITIES = ["95", "90", "85", "80", "70", "60", "50"]

# couleurs (clair, sombre)
C_BG = ("#eef1f5", "#14171c")
C_CARD = ("#ffffff", "#1d2128")
C_CARD2 = ("#f4f6f9", "#232830")
C_BORDER = ("#d9dee6", "#2c323c")
C_MUTED = ("#6b7684", "#8f9aa7")
C_TEXT = ("#1c2430", "#e4e8ee")
C_ACCENT = ("#2f7de1", "#3b8ef0")
C_ACCENT_H = ("#2569c2", "#2f7de1")
C_TX = ("#e0563b", "#ff6b4a")
C_TX_H = ("#c4462e", "#e0563b")
C_OK = ("#1f9e5a", "#2fbf71")
C_OFF = ("#8a94a1", "#5d6773")
C_WARN = ("#d08a00", "#e8a317")
C_LOW = ("#2f7de1", "#3b8ef0")             # 0.48.22 : niveau RX trop faible (bleu)
C_PIC = ("#e6e9ee", "#0f1216")
C_FREQ = ("#d0790a", "#ffb347")
# 0.49.5 : couleurs du bouton ÉMISSION pendant l'envoi : préparation, attente, émission (rouge)
TX_PHASE = {"upload": ("#d08a00", "#e8a317"), "wait": ("#6d4c9f", "#8e6cc4"), "air": ("#c62828", "#e53935")}
C_ON_ACCENT = ("#ffffff", "#ffffff")       # texte sur la couleur d'accent
SASH_COL = C_BORDER


# --------------------------------------------- apparence (ambiance, police), comme HFImage
LOOK = {"family": None, "delta": 0, "bold": False}
_CTkFontBase = ctk.CTkFont


class LookFont(_CTkFontBase):
    """Police réglée dans « Apparence » : famille, taille (+/-), gras."""

    def __init__(self, family=None, size=None, weight=None, **kw):
        if size is not None:
            size = max(6, int(size) + LOOK["delta"])
        if LOOK["bold"]:
            weight = "bold"
        if family is None and LOOK["family"]:
            family = LOOK["family"]
        super().__init__(family=family, size=size, weight=weight, **kw)


def apply_look(conf):
    """Avant de construire la fenêtre : couleurs de l'ambiance, police, couleur du texte."""
    g = globals()
    name, P = look.palette(conf)
    if P:
        two = lambda c: (c, c)
        g.update(C_BG=two(P["bg"]), C_CARD=two(P["panel"]), C_CARD2=two(P["button"]),
                 C_BORDER=two(P["border"]), C_MUTED=two(P["muted"]), C_TEXT=two(P["button_fg"]),
                 C_ACCENT=two(P["accent"]), C_ACCENT_H=two(look.shade(P["accent"], -0.18)),
                 C_PIC=two(P["field"]), C_ON_ACCENT=two(P["accent_fg"]),
                 C_OFF=two(look.shade(P["muted"], -0.35 if P["dark"] else 0.35)),
                 SASH_COL=two(look.shade(P["border"], -0.55 if P["dark"] else 0.4)))
        mode = "dark" if P["dark"] else "light"
    else:
        mode = "dark" if conf.get("appearance", "Sombre") == "Sombre" else "light"
    tc = conf.get("text_color")
    if tc:
        g["C_TEXT"] = (tc, tc)
    ctk.set_appearance_mode(mode)
    ctk.set_default_color_theme("blue")
    T = ctk.ThemeManager.theme
    fam = conf.get("font_family")
    LOOK.update(family=None if not fam or fam.startswith("(") else fam, delta=look.font_delta(conf),
                bold=bool(conf.get("font_bold")))
    T["CTkFont"]["size"] = 13 + LOOK["delta"]
    try:                                          # 0.48.12 : « Taille de l'affichage » (grands caractères)
        sc = float(conf.get("ui_scale") or 1.0)
    except (TypeError, ValueError):
        sc = 1.0
    sc = max(0.8, min(1.6, sc))
    g["UI_S"] = sc
    if sc != 1.0:
        ctk.set_widget_scaling(sc)
    if LOOK["family"]:
        T["CTkFont"]["family"] = LOOK["family"]
    if LOOK["bold"]:
        T["CTkFont"]["weight"] = "bold"
    ctk.CTkFont = LookFont
    if P or tc:
        fg = C_TEXT
        T["CTkLabel"]["text_color"] = fg
        T["CTkCheckBox"]["text_color"] = fg
        T["CTkSwitch"]["text_color"] = fg
        T["CTkRadioButton"]["text_color"] = fg
    if P:
        acc, acc_h, on, bd, field, btn = C_ACCENT, C_ACCENT_H, C_ON_ACCENT, C_BORDER, C_PIC, C_CARD2
        fg, muted, panel, bg = C_TEXT, C_MUTED, C_CARD, C_BG
        T["CTk"]["fg_color"] = T["CTkToplevel"]["fg_color"] = bg
        T["CTkFrame"].update(fg_color=panel, top_fg_color=btn, border_color=bd)
        T["CTkButton"].update(fg_color=acc, hover_color=acc_h, text_color=on, border_color=bd)
        T["CTkCheckBox"].update(fg_color=acc, hover_color=acc_h, border_color=muted, checkmark_color=on)
        T["CTkSwitch"].update(fg_color=bd, progress_color=acc, button_color=fg, button_hover_color=muted)
        T["CTkRadioButton"].update(fg_color=acc, hover_color=acc_h, border_color=muted)
        T["CTkSlider"].update(fg_color=bd, progress_color=acc, button_color=acc, button_hover_color=acc_h)
        T["CTkProgressBar"].update(fg_color=bd, progress_color=acc, border_color=bd)
        T["CTkEntry"].update(fg_color=field, border_color=bd, text_color=fg, placeholder_text_color=muted)
        T["CTkTextbox"].update(fg_color=field, border_color=bd, text_color=fg,
                               scrollbar_button_color=SASH_COL, scrollbar_button_hover_color=muted)
        T["CTkScrollbar"].update(button_color=SASH_COL, button_hover_color=muted)
        T["CTkOptionMenu"].update(fg_color=btn, button_color=bd, button_hover_color=muted, text_color=fg)
        T["CTkComboBox"].update(fg_color=field, border_color=bd, button_color=bd, button_hover_color=muted,
                                text_color=fg)
        T["CTkSegmentedButton"].update(fg_color=bd, selected_color=acc, selected_hover_color=acc_h,
                                       unselected_color=btn, unselected_hover_color=bd, text_color=fg)
        T["DropdownMenu"].update(fg_color=panel, hover_color=bd, text_color=fg)
        T["CTkScrollableFrame"]["label_fg_color"] = btn
    return name

DEFAULT_CONF = {
    "callsign": "", "fc": 1500, "out_dev": "", "in_dev": "", "level": 0.3,
    "repeats": 1, "size": "1280 px", "quality": 80, "auto_rx": True, "appearance": "Sombre",
    "qrm_filter": True,                                                 # 0.37 : coupe-QRM
    "net_on": True, "net_host": presence.DEFAULT_HOST, "net_port": presence.DEFAULT_PORT,   # 0.35
    "dials": DIALS, "dial": "7,058", "auto_rxok": False, "txt_inclus": False, "wait_free": True,
    "msg": "", "locator": "", "wf_contrast": "Normal",
    "radio": dict(radio.DEFAULTS), "rig_presets": {}, "rig_preset": "",
    "hyb": {"host": "", "port": 21, "user": "", "pass": "", "dir": SUBDIR, "tls": False,
            "url": "", "keep": 10},
    "preup": True,                        # 0.48.9 : image déposée à l'avance (liaisons lentes)
}


def fmt_size(n):
    return "%.0f ko" % (n / 1024) if n < 1024 * 1024 else "%.2f Mo" % (n / 1048576)


def colormap(v):
    stops = np.array([[2, 6, 24], [0, 40, 140], [0, 170, 220],
                      [250, 220, 0], [255, 255, 255]], dtype=np.float64)
    x = np.clip(v, 0, 1) * (len(stops) - 1)
    i = np.minimum(x.astype(int), len(stops) - 2)
    f = (x - i)[..., None]
    return (stops[i] * (1 - f) + stops[i + 1] * f).astype(np.uint8)


def draw_logo(size, color, bg=None):
    """Logo TxPix dessiné (point et ondes radio) : le caractère « ◉ » s'affichait mal sous Windows."""
    k = 8
    S = size * k
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    c = S / 2
    if bg:
        d.ellipse([S * 0.02, S * 0.02, S * 0.98, S * 0.98],
                  fill=tuple(int(bg[i:i + 2], 16) for i in (1, 3, 5)) + (255,))
    r = S * 0.13
    d.ellipse([c - r, c - r, c + r, c + r], fill=col + (255,))
    for rr, a in ((0.30, 255), (0.46, 170)):
        R, w = S * rr, int(S * 0.075)
        for start, end in ((-50, 50), (130, 230)):
            d.arc([c - R, c - R, c + R, c + R], start=start, end=end, fill=col + (a,), width=w)
    return im.resize((size, size), Image.LANCZOS)


WF_LUT = colormap(np.arange(256) / 255.0)          # 0.23 : couleurs de la cascade par table (rapide)


DONATE_URL = "https://www.paypal.com/paypalme/F4GOP"     # 0.43.3 : ⚙ → Soutenir TxPix (don), comme HFImage
DEDICATION = ("TxPix est dédié à Richard B. Come, W3WVG (Dick), d'Erie, Pennsylvanie, USA, auteur "
              "d'EZ Pix et de Digi-Sites, en remerciement pour son travail au service des radioamateurs "
              "qui échangent des images.")


def draw_us_flag(w=30, h=16):
    """Petit drapeau américain dessiné (pas de fichier image)."""
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(im)
    sh = H / 13
    for i in range(0, 13, 2):
        d.rectangle([0, i * sh, W, (i + 1) * sh], fill=(178, 34, 52))
    cw, ch = W * 0.4, sh * 7
    d.rectangle([0, 0, cw, ch], fill=(60, 59, 110))
    for r in range(5):
        for c in range(6 if r % 2 == 0 else 5):
            x = cw * (c + (0.5 if r % 2 == 0 else 1.0)) / 6.5
            y = ch * (r + 0.6) / 5.3
            d.ellipse([x - k * 0.9, y - k * 0.9, x + k * 0.9, y + k * 0.9], fill=(255, 255, 255))
    return im.resize((w, h), Image.LANCZOS)


def fit(img, w, h):
    s = min(w / img.width, h / img.height)
    return max(1, int(img.width * s)), max(1, int(img.height * s))


def load_font(size, bold=False):
    from PIL import ImageFont
    names = (["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold else
             ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"])
    for n in names:
        for d in ("", "C:/Windows/Fonts/", "/usr/share/fonts/truetype/dejavu/"):
            try:
                return ImageFont.truetype(d + n, size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def placeholder(w, h, text, dark=True):
    im = Image.new("RGB", (w, h), (15, 18, 22) if dark else (230, 233, 238))
    d = ImageDraw.Draw(im)
    try:
        d.text((w // 2, h // 2), text, fill=(110, 120, 132), anchor="mm", font_size=16)
    except TypeError:
        d.text((w // 2 - 60, h // 2 - 8), text, fill=(110, 120, 132))
    return im


# ----------------------------------------------------------------- réglages

def _import_qsl(conf):
    """Style et modèles de carte QSL d'HFImage, repris une fois s'ils existent."""
    if "qsl_style" in conf or not os.path.exists(HFIMAGE_CONF):
        return
    try:
        with open(HFIMAGE_CONF, encoding="utf-8") as f:
            hc = json.load(f)
    except Exception:
        return
    if hc.get("qsl_style"):
        conf["qsl_style"] = hc["qsl_style"]
    if hc.get("qsl_models") and not conf.get("qsl_models"):
        conf["qsl_models"] = hc["qsl_models"]
    if not conf.get("locator") and hc.get("locator"):
        conf["locator"] = hc["locator"]


WEB_KEYS = ("web_on", "web_tx", "web_dir", "web_url", "web_count", "web_block", "web_own",
            "web_host", "web_port", "web_user", "web_pass", "web_tls")


def _import_deco(conf):
    """Image du correspondant, logo, bulles : réglages d'HFImage repris une fois."""
    if conf.get("deco_done") or not os.path.exists(HFIMAGE_CONF):
        conf["deco_done"] = True
        return
    try:
        with open(HFIMAGE_CONF, encoding="utf-8") as f:
            decodlg.import_hfimage(conf, json.load(f))
    except Exception:
        conf["deco_done"] = True


def _import_wft(conf):
    """Texte waterfall : réglages d'HFImage repris une fois."""
    if conf.get("wft_done") or not os.path.exists(HFIMAGE_CONF):
        conf["wft_done"] = True
        return
    try:
        with open(HFIMAGE_CONF, encoding="utf-8") as f:
            wftdlg.import_hfimage(conf, json.load(f))
    except Exception:
        conf["wft_done"] = True


def _import_data(conf):
    """DATA auto : réglage d'HFImage repris une fois (allumé / éteint)."""
    if "data_policy" in conf:
        return
    conf["data_policy"] = "none"
    try:
        with open(HFIMAGE_CONF, encoding="utf-8") as f:
            hc = json.load(f)
    except Exception:
        return
    if hc.get("opname") and not conf.get("opname"):             # 0.36 : prénom (listes Rx OK)
        conf["opname"] = str(hc["opname"]).strip()[:16]
    if "msg_translate" in hc and "msg_translate" not in conf:     # 0.32 : traduction des messages
        conf["msg_translate"] = bool(hc["msg_translate"])
    p = hc.get("data_policy")
    if p not in ("auto", "none"):                 # anciennes versions d'HFImage
        p = "auto" if hc.get("data_auto") or (hc.get("radio") or {}).get("set_mode") == "data" else "none"
    conf["data_policy"] = p


def _import_look(conf):
    """Réglages d'apparence d'HFImage (police, ambiance…), repris une fois s'ils existent."""
    if "look_done" in conf:
        return
    conf["look_done"] = True
    if not os.path.exists(HFIMAGE_CONF):
        return
    try:
        with open(HFIMAGE_CONF, encoding="utf-8") as f:
            conf.update(look.from_hfimage(json.load(f)))
    except Exception:
        pass


def _import_web(conf):
    """Réglages « Site web / Digi-Sites » d'HFImage, repris une fois s'ils existent."""
    if "web_dir" in conf or not os.path.exists(HFIMAGE_CONF):
        return
    try:
        with open(HFIMAGE_CONF, encoding="utf-8") as f:
            hc = json.load(f)
    except Exception:
        return
    for k in WEB_KEYS:
        if k in hc:
            conf[k] = hc[k]


def load_conf():
    conf = json.loads(json.dumps(DEFAULT_CONF))
    if os.path.exists(CONF_PATH):
        try:
            with open(CONF_PATH, encoding="utf-8") as f:
                saved = json.load(f)
            hyb = dict(conf["hyb"], **saved.get("hyb", {}))
            conf.update(saved)
            conf["hyb"] = hyb
            conf["radio"] = dict(radio.DEFAULTS, **(saved.get("radio") or {}))
        except Exception:
            pass
        _import_qsl(conf)
        _import_web(conf)
        _import_look(conf)
        _import_deco(conf)
        _import_wft(conf)
        _import_data(conf)
        if conf.get("ambiance") == "GMSKPix":     # 0.27 : ambiance d'origine renommée
            conf["ambiance"] = look.TXPIX
        if MIGRATED:
            return conf, "GMSKPix devient TxPix : réglages, images et fichiers WAV repris."
        return conf, None
    if os.path.exists(HFIMAGE_CONF):          # premier lancement : réglages d'HFImage
        try:
            with open(HFIMAGE_CONF, encoding="utf-8") as f:
                hc = json.load(f)
            conf["callsign"] = hc.get("callsign", "") or ""
            conf["radio"] = radio.from_conf(hc)
            conf["rig_presets"] = hc.get("rig_presets") or {}
            conf["rig_preset"] = hc.get("rig_preset", "") or ""
            hdir = (hc.get("hyb_dir") or "hfimage").strip().strip("/")
            hurl = (hc.get("hyb_url") or "").strip()
            conf["hyb"].update(host=hc.get("hyb_host", ""), port=int(hc.get("hyb_port", 21) or 21),
                               user=hc.get("hyb_user", ""), **{"pass": hc.get("hyb_pass", "")},
                               tls=bool(hc.get("hyb_tls")))
            # dossier « txpix » à côté de celui d'HFImage : …/hfimage/ -> …/txpix/
            last = hdir.rsplit("/", 1)[-1]
            if hurl.rstrip("/").lower().endswith("/" + last.lower()):
                parent_dir = hdir.rsplit("/", 1)[0] + "/" if "/" in hdir else ""
                conf["hyb"]["dir"] = parent_dir + SUBDIR
                conf["hyb"]["url"] = hurl.rstrip("/")[: -len(last)] + SUBDIR + "/"
            else:                              # lien inhabituel : dossier d'HFImage (+ sous-dossier)
                conf["hyb"]["dir"], conf["hyb"]["url"] = hdir, hurl
            _import_qsl(conf)
            _import_web(conf)
            _import_look(conf)
            _import_deco(conf)
            _import_wft(conf)
            _import_data(conf)
            return conf, ("Réglages repris d'HFImage (indicatif, poste radio, serveur hybride, carte QSL, "
                          "site web, apparence).")
        except Exception as e:
            return conf, "Réglages d'HFImage illisibles (%s)" % e
    return conf, None


# ------------------------------------------------------- chaîne de réception

class Waterfall:
    def __init__(self):
        self.rest = np.zeros(0)
        self.win = np.hanning(NFFT)
        self.freqs = np.fft.rfftfreq(NFFT, 1 / modem.FS)
        self.cols = np.interp(np.linspace(0, WF_FMAX, WF_W), self.freqs,
                              np.arange(len(self.freqs))).astype(int)
        self.hist = []            # puissances (linéaires) des dernières secondes, pour le S/N
        self.band = (self.freqs > 300) & (self.freqs < 2700)
        self.bandp = []           # 0.44.7 : puissance 300-2700 Hz, une valeur par ligne, sur 60 s

    def rows(self, audio):
        x = np.concatenate([self.rest, audio])
        n = len(x) // NFFT
        self.rest = x[n * NFFT:]
        if n == 0:
            return None
        seg = x[: n * NFFT].reshape(n, NFFT) * self.win
        p = np.abs(np.fft.rfft(seg, axis=1)) ** 2
        self.hist.extend(p)
        self.hist = self.hist[-int(12 * modem.FS / NFFT):]
        self.bandp.extend(p[:, self.band].mean(axis=1))
        self.bandp = self.bandp[-int(60 * modem.FS / NFFT):]
        return 10 * np.log10(p + 1e-12)[:, self.cols]

    def level_rise(self, seconds=1.0):
        """0.44.7 : dB entre le son des dernières secondes (300-2700 Hz) et le calme de la dernière
        minute (10 % les plus calmes) : une voix, HFImage, du RTTY font monter ce chiffre."""
        k = max(2, int(seconds * modem.FS / NFFT))
        if len(self.bandp) < 4 * k:
            return None
        floor = np.percentile(self.bandp, 10)
        now = np.mean(self.bandp[-k:])
        return float(10 * np.log10((now + 1e-15) / (floor + 1e-15)))

    def snr(self, f_sig, seconds):
        """S/N (dB dans 2500 Hz) du signal centré sur f_sig, sur les dernières secondes."""
        k = max(4, int(seconds * modem.FS / NFFT))
        if len(self.hist) < k:
            return None
        sp = np.mean(self.hist[-k:], axis=0)
        f = self.freqs
        df = f[1] - f[0]
        band = np.abs(f - f_sig) <= 0.65 * modem.BAUD
        quiet = (f > 300) & (f < 2700) & (np.abs(f - f_sig) > 1.2 * modem.BAUD)
        if not quiet.any():
            return None
        noise = np.median(sp[quiet])
        sig = np.sum(sp[band] - noise)
        if sig <= 0:
            return -30.0
        # 0.46.9 : +1 dB d'étalonnage (la fenêtre de mesure prend aussi un peu de bruit après la fin de
        # la trame) : banc, AWGN de +10 à -6 dB, S/N affiché = S/N réglé à 1 dB près (avant : 1 dB de moins)
        v = float(10 * np.log10(sig / (noise * 2500.0 / df))) + SNR_CAL_DB
        return 0.0 if abs(v) < 0.5 else v             # « +0 dB » et non « -0 dB »


SNR_CAL_DB = 1.0


class Decim48to12:
    def __init__(self):
        # 0.34 : FIR d'anti-repliement (avant : Butterworth d'ordre 8 à 5 kHz, de scipy)
        self.fir = dsp.Fir(dsp.firwin(63, 4500, FS_CARD))
        self.ph = 0

    def process(self, x):
        start = (-self.ph) % RATIO
        self.ph = (self.ph + len(x)) % RATIO
        return self.fir.process(x, RATIO, start)


# ------------------------------------------------------------- petits widgets

def card(master, title=None, accent=None):
    f = ctk.CTkFrame(master, fg_color=C_CARD, corner_radius=14, border_width=1, border_color=C_BORDER)
    if title:
        h = ctk.CTkFrame(f, fg_color="transparent")
        h.pack(fill="x", padx=14, pady=(12, 4))
        if accent:
            ctk.CTkFrame(h, width=10, height=10, corner_radius=5, fg_color=accent).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(h, text=title, font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=C_TEXT).pack(side="left")
        f.header = h
    return f


class _SMeter(tk.Canvas):
    """S-mètre gradué (1 3 5 7 9 +20 +60), comme celui d'HFImage."""
    MARKS = [("1", 1), ("3", 3), ("5", 5), ("7", 7), ("9", 9), ("+20", 9 + 20 / 6), ("+60", 9 + 60 / 6)]

    def __init__(self, master, app):
        super().__init__(master, width=180, height=24, highlightthickness=0, bd=0)
        self.app = app
        self.frac = 0.0
        self.bind("<Configure>", lambda e: self.draw())

    def set(self, frac):
        frac = float(min(1, max(0, frac)))
        if abs(frac - self.frac) > 0.003:
            self.frac = frac
            self.draw()

    def draw(self):
        dark = ctk.get_appearance_mode() == "Dark"
        i = 1 if dark else 0
        self.configure(bg=C_CARD[i])
        self.delete("all")
        w = max(50, self.winfo_width())
        top = 4
        self.create_rectangle(0, top, w, top + 6, fill=C_CARD2[i], width=0)
        self.create_rectangle(0, top, w * self.frac, top + 6, fill=C_ACCENT[i], width=0)
        span = 9 + 60 / 6
        for lab, su in self.MARKS:
            x = su / span * (w - 1)
            self.create_line(x, top + 6, x, top + 9, fill=C_MUTED[i])
            self.create_text(min(max(x, 5), w - 9), top + 15, text=lab, fill=C_TX[i] if "+" in lab else C_MUTED[i],
                             font=("Segoe UI", 6))


class Pill(ctk.CTkLabel):
    def __init__(self, master, text="", color=C_OFF):
        super().__init__(master, text=text, corner_radius=12, fg_color=C_CARD2, text_color=C_TEXT,
                         font=ctk.CTkFont(size=12), height=26, padx=12)
        self.set(text, color)

    compact = False                                     # 0.47 : mode réduit -> texte court

    def set(self, text, color, short=None):
        self._full = (text, color, short)
        if Pill.compact and short:
            text = short
        state = (text, str(color))
        if state == getattr(self, "_state", None):       # 0.46.6 : rien n'a changé, pas de redessin
            return
        self._state = state
        if color in (C_WARN, C_TX):                      # 0.49 : un problème ressort (fond plein)
            self.configure(text="⚠  " + tr(text), text_color="#1a1205", fg_color=color,
                           font=ctk.CTkFont(size=12, weight="bold"))
        else:                                            # ce qui va bien reste discret
            self.configure(text="●  " + tr(text), text_color=color, fg_color="transparent",
                           font=ctk.CTkFont(size=12))

    def refresh(self):
        if getattr(self, "_full", None):
            self.set(*self._full)


# --------------------------------------------------------------- interface

class EditBridge:
    """Pont entre l'éditeur à la souris d'HFImage (txedit.py) et TxPix : mêmes noms de fonctions
    qu'HFImage, branchés sur les incrustations et les bulles de TxPix (decodlg.Deco)."""
    PIP_MAX_N = decodlg.PIP_MAX_N

    def __init__(self, app):
        self.__dict__["_app"] = app
        self.__dict__["_cmp_edit_click"] = False
        self.__dict__["_pip_cache"] = None

    def __getattr__(self, name):                # le reste (conf, src_img, tx_busy, log…) : l'application
        return getattr(self._app, name)

    def __setattr__(self, name, value):
        self.__dict__[name] = value

    @property
    def bubbles(self):
        return self._app.deco.bubbles

    @property
    def pips(self):
        return self._app.deco.pips

    def _pip_thumb(self, path):
        return self._app.deco.thumb(path)

    def _pip_caption(self, p):
        return self._app.deco.caption(p)

    def _pip_visible(self, p):
        return self._app.deco.visible(p)

    def _pip_mine(self, p):
        return self._app.deco.mine(p)

    def _pip_new(self, cand):
        return self._app.deco.new_pip(cand)

    def _pip_save_layouts(self):
        self._app.deco.save_layouts()

    def _save_conf_file(self):
        self._app.deco.save()

    def _pip_remember_local(self, path):
        self._app.deco.remember_local(path)

    def _pip_candidates(self):
        return self._app.deco.candidates(RX_DIR)

    def _banner_cy(self):
        return self._app.deco.banner_cy()

    def _saved_bubbles(self):
        return self._app.deco.saved_bubbles()

    def _saved_bubble_new(self, d):
        return self._app.deco.saved_bubble_new(d)

    def _saved_bubble_label(self, d):
        return self._app.deco.saved_bubble_label(d)

    def _save_bubble(self, b):
        return self._app.deco.save_bubble(b)

    def pip_dialog(self):
        self._app.deco.pip_dialog(RX_DIR)

    def bubble_dialog(self):
        self._app.deco.bubble_dialog()

    def prepare(self):
        self._app._update_preview()

    def open_image(self):
        self._app.choose_image()

    @staticmethod
    def _tr(s):
        return s

    def _edit_preview(self, size):
        return self._app._edit_preview(size)

    def _edit_info(self, msg):
        messagebox.showinfo("TxPix", msg)

    def _edit_error(self, msg):
        messagebox.showerror("TxPix", msg)

    def _edit_ask_file(self):
        return filedialog.askopenfilename(parent=self._app, title="Image à incruster", filetypes=[
            ("Images", " ".join("*" + e for e in decodlg.PIP_LOCAL_TYPES)), ("Tous les fichiers", "*.*")])

    def _edit_ask_text(self, initial, title="Texte", single=False):
        """Petite fenêtre de saisie (plusieurs lignes possibles) -> texte, ou None si Annuler."""
        app = self._app
        app._style_ttk()
        w = tk.Toplevel(app)
        w.title(title)
        w.transient(app)
        f = ttk.Frame(w, padding=10)
        f.pack(fill="both", expand=True)
        res = [None]
        if single:
            v = tk.StringVar(value=initial)
            e = ttk.Entry(f, textvariable=v, width=40)
            e.pack(fill="x")
            e.focus_set()
            get = v.get
        else:
            t = tk.Text(f, width=40, height=4, wrap="word", font=("TkDefaultFont", 11))
            t.pack(fill="both", expand=True)
            t.insert("1.0", initial)
            t.focus_set()
            get = lambda: t.get("1.0", "end").rstrip("\n")
        b = ttk.Frame(f)
        b.pack(fill="x", pady=(8, 0))
        ttk.Button(b, text="OK", command=lambda: (res.__setitem__(0, get()), w.destroy())).pack(side="right")
        ttk.Button(b, text="Annuler", command=w.destroy).pack(side="right", padx=6)
        w.bind("<Escape>", lambda e: w.destroy())
        w.grab_set()
        w.wait_window()
        return res[0]

    def paste_image(self):
        self._app.paste_image()

    def save_tx_image(self):
        self._app.save_tx_image()

    def copy_tx_image(self):
        self._app.copy_tx_image()



class _TxStopped(Exception):
    """0.44.7 : « ■ ARRÊTER » pendant le dépôt de l'image."""


class _SkipDecode(Exception):
    """0.44.5 : décodage sauté (mesure de la vitesse, décodeur en pause)."""


def _timed(label):
    """0.44.3 : note le temps d'ouverture d'une fenêtre (« Mesurer la vitesse »)."""
    def deco(f):
        def w(self, *a, **k):
            t = time.perf_counter()
            try:
                return f(self, *a, **k)
            finally:
                try:
                    ms = (time.perf_counter() - t) * 1000
                    first = self._open_ms.get(label, (ms, ms))[0]
                    self._open_ms[label] = (first, ms)
                except AttributeError:
                    pass
        w.__name__, w.__doc__ = f.__name__, f.__doc__
        return w
    return deco

class App(ctk.CTk):
    def __init__(self):
        diag.step("TxPix %s : lecture des réglages" % VERSION)
        self.conf, first_msg = load_conf()
        lay = self.conf.get("layout")                # 0.49 : colonne de gauche un peu plus large, une fois
        if not self.conf.get("layout_049"):
            self.conf["layout_049"] = True
            if isinstance(lay, dict) and int(lay.get("main", 0) or 0) < LAYOUT0["main"]:
                lay["main"] = LAYOUT0["main"]
        self._listen_guard = bool(diag.listen_crashed)   # 0.48.13 : plantage à l'ouverture de la carte son
        if self._listen_guard:
            self._guard_old = (self.conf.get("in_dev"), self.conf.get("out_dev"),
                               bool(self.conf.get("audio_all_apis")))
            self.conf["audio_all_apis"] = False   # retour aux cartes MME (les plus sûres)
        if not self.conf.get("lang"):             # 0.31 : langue d'HFImage, sinon celle de Windows
            try:
                with open(HFIMAGE_CONF, encoding="utf-8") as f:
                    self.conf["lang"] = json.load(f).get("lang") or ""
            except Exception:
                pass
            self.conf["lang"] = self.conf.get("lang") or lang.i18n.detect_lang()
        lang.install(self.conf["lang"])
        self.look_name = apply_look(self.conf)
        diag.step("création de la fenêtre")
        super().__init__(fg_color=C_BG)
        self.report_callback_exception = self._tk_error      # 0.47.2 : erreurs aussi dans TxPix_plantage.txt
        self.bind("<Control-v>", lambda e: self._ctrl_v(e))   # 0.47.5
        self.bind("<Control-V>", lambda e: self._ctrl_v(e))
        self.bind("<Control-c>", lambda e: self._ctrl_c(e))   # 0.47.8 : copier l'image RX / TX
        self.bind("<Control-C>", lambda e: self._ctrl_c(e))
        self.title("TxPix F4GOP  v%s" % VERSION)
        self._set_icon()
        diag.step("dossier de travail")
        dmsg = self._setup_data_dir()             # 0.33 : Documents\TxPix ou dossier au choix
        diag.step("dossier : %s" % DATA_DIR)
        if self.conf.get("compact"):              # 0.47 : mode réduit retrouvé
            self._cmp_geometry()                  # 0.49.14 : ramenée dans l'écran (M0GRY)
        else:
            self.geometry(self._visible_geom(self.conf.get("win_geom") or "1330x1010"))
            self.minsize(1100, 800)               # 0.46.10 : avant 1260 x 940
        self.radio_cfg = self.conf["radio"]
        self.q = queue.Queue()
        self.tx_busy = False
        self.on_air = False                       # 0.49.12 : PTT appuyé (le poste émet vraiment)
        self.stop_tx_flag = threading.Event()
        self.rx_stop = threading.Event()
        self.in_stream = None
        self.rx_pause = False
        self.rig = None
        self.rig_lock = threading.RLock()
        self._radio_win = None
        self.src_img = None
        self.src_path = None
        self.src_bytes = None
        self.deco = decodlg.Deco(self)    # image du correspondant, logo, bulles (comme HFImage)
        self._prep_cache = {}
        self._gif_job = None
        self.last_upload = None
        # 0.48.9 (idée de N9LV) : dépôt de l'image à l'avance, l'émission part tout de suite
        self._preup = None                # dernier dépôt d'avance réussi : dict
        self._preup_busy = None           # clé (crc, taille) du dépôt d'avance en cours
        self._preup_frac = 0.0
        self._preup_next = None           # (data, ext) en attente pendant un dépôt
        self._preup_after = None
        self.seen = {}
        self.snr_of = {}                  # nom de fichier -> S/N de l'annonce
        self.sent = {}                    # CRC -> nom des images que j'ai envoyées
        self.rxok = []                    # confirmations reçues : dict(call, snr, time, name)
        self.pending_ok = None            # Rx OK à envoyer : (indicatif, crc, snr)
        self.online = {}                  # 0.35 : stations en ligne (Internet) : clé -> présence
        self.opnames = {}                 # 0.36 : prénoms reçus avec la présence : indicatif -> prénom
        self.net = None
        self.rx_wf = None                 # cascade de l'écoute (fréquence libre ?)
        import collections
        self.rx_hist = collections.deque(maxlen=int(15 * 60 * 10))   # 15 min de réception (blocs de 0,1 s)
        self.seen_txt = {}
        self.txt_parts = {}       # 0.46.4 : morceaux des longs messages (indicatif, numéro) -> état
        # 0.44 : messages envoyés et leurs accusés (comme HFImage) : id -> {text, t, acks {call: [snr, t]}}
        self.sent_msgs = {}
        for m in (self.conf.get("sent_msgs") or [])[-50:]:
            try:
                self.sent_msgs[int(m["id"])] = dict(text=str(m["text"]), t=float(m["t"]), acks=dict(m.get("acks") or {}))
            except (KeyError, TypeError, ValueError):
                pass
        self.rig_freq = None
        self.rig_err = None
        self.current = None
        self.locs = dict(self.conf.get("locs") or {})   # indicatif -> locator (lu dans les trames)
        self._map_win = None
        self.web = websync.WebSync(os.path.join(HOME, ".txpix_web.json"),
                                   log=lambda m: self.ui(self.log, m))
        self.wf_data = np.full((WF_H, WF_W), -60.0)
        # 0.21 : couleurs fixées à l'arrivée de chaque ligne (comme HFImage) : bas / haut de l'échelle
        # par ligne, et lignes d'émission repérées (trait rouge « TX »)
        self.wf_lo = np.full(WF_H, -60.0)
        self.wf_hi = np.full(WF_H, -30.0)
        self.wf_tx = np.zeros(WF_H, bool)
        self.wf_floor = None
        self.wf_peak = None
        self.tx_mon = None                # son de l'émission en cours (montré dans la cascade)
        self.rec_wav = None               # ● Enregistrer RX (fenêtre WAVE)
        self.rec_path = None
        self.rec_lock = threading.Lock()
        self.rx_hold = 0.0                # poste encore muet juste après l'émission
        self.rx_busy, self.rx_chunks = 0.0, 0     # 0.44.3 : temps passé à décoder (Mesurer la vitesse)
        self.rx_prof = {}                 # 0.44.5 : temps par partie de la réception
        self.last_sent_crc = None         # 0.44.7 : image dont la liste Rx OK et la carte montrent les Rx OK
        self._prev_crc = None
        self.rx_dec_pause = False         # 0.44.5 : décodeur en pause (2e moitié de la mesure)
        self._open_ms = {}                # 0.44.3 : temps de construction des fenêtres (Mesurer la vitesse)
        self._bg_cost = {}                # 0.44.10 : temps des fenêtres ouvertes (carte, sites)
        # 0.43.2 : ligne « En écoute depuis… » (on voit que la réception vit)
        self._listen_t = time.time()      # début d'écoute (lancement, ou fin de la dernière émission)
        self._meta_t = 0.0                # heure de la dernière annonce / du dernier message affiché
        self._last_img = None             # (indicatif, heure) de la dernière image reçue
        self._sig_t = 0.0                 # dernière énergie vue sur la fréquence centrale
        self._listen_txt = None
        self.wf_rows = 0
        self.wf_dirty = False
        self.rx_peak = 0.0
        self.rx_dbfs = None
        self.rx_demod = None
        # 0.49.6 : (crc, taille) -> (indicatif, heure de la 1re annonce, heure du dernier « même image »)
        self.seen_from = {}
        self._rx_frames = []              # 0.49.6 : trames décodées (démodulateur, position, durée)
        self._miss_logged = 0.0           # 0.49.6 : dernière ligne « annonce entendue mais pas décodée »
        self.rig_smeter = None
        self.last_snr = None
        self._imgs = {}
        os.makedirs(RX_DIR, exist_ok=True)
        self._style_ttk()
        diag.step("réglages de la fenêtre")
        self._init_vars()
        diag.step("construction de la fenêtre (liste des cartes son…)")
        self._build()
        diag.step("images reçues et log")
        self._load_gallery()
        self._load_log()
        diag.step("aperçu TX")
        self._update_preview()
        self._update_pills()
        diag.step("lancement des tâches (poste radio, affichage)")
        self.protocol("WM_DELETE_WINDOW", self._close_request)     # 0.34 : « Fermer TxPix ? »
        threading.Thread(target=self._rig_poll, daemon=True).start()
        self.after(100, self._poll)
        self.after(400, self._restore_layout)
        self.after(1500, self._rx_fit)            # 0.48.12 : Réception jamais coupée (grands caractères)
        if self.conf.get("compact"):
            self.after(450, lambda: self.set_compact(True, start=True))
        elif self.conf.get("win_zoomed"):         # 0.46.10 : plein écran retrouvé
            self.after(300, self._zoom)
        self.after(2500, self._watch_geom)        # après la mise en place (pas d'enregistrement au lancement)
        self._shape_buttons(self)
        if first_msg:
            self.log(first_msg)
        if dmsg:
            self.log(dmsg)
        self.after_idle(lambda: setattr(self, "_ready_s", _time.time() - _T0))     # 0.44.3
        self.after_idle(diag.started)
        self.after(2500, self._news_after_update)    # 0.48.7 : « Nouveautés » après une mise à jour
        self.after(1500, self._tidy_root)                                          # 0.44.11
        self.after_idle(lambda: self.log(tr("TxPix prêt en {0} s").format(
            ("%.1f" % (_time.time() - _T0)).replace(".", "," if lang.i18n.get_lang() == "fr" else "."))))
        self.log("%s : %s" % (tr("Dossier de TxPix"), DATA_DIR))
        self.log("%s : %s" % (tr("Fichiers de diagnostic"), diag.path("*")))
        self.after(1200, self.net_start)          # 0.35 : stations en ligne
        for old, new in getattr(self, "_dev_note", []):
            self.log(tr("Carte son : {0} remplacée par {1} (même carte, sans doublons)").format(old, new))
        self._dev_note = []
        if getattr(self, "_fc_reset_from", None):
            self.log(tr("Fréquence centrale remise à 1500 Hz (elle était à {0} Hz)").format(self._fc_reset_from))
        ures = updater.cleanup()
        if ures == "ok":
            self.log(tr("Mise à jour installée : TxPix {0}").format(VERSION))
        elif ures == "echec":
            self.log(tr("Mise à jour incomplète : téléchargez TxPix depuis GitHub ({0})").format(updater.PAGE_URL))
        if self.conf.get("update_check", True):
            self.after(6000, lambda: self.check_update(quiet=True))
        wmsg = setup_wav_dir(self.conf)
        if wmsg:
            self.log(wmsg)
            self.save_conf()
        if not self.conf.get("callsign"):
            self.log("Indiquez votre indicatif (Réglages).")
        if diag.audio_crashed and sd is None:    # 0.47.3
            self.log(AUDIO_CRASH_MSG)
            self.after(1500, lambda: messagebox.showwarning("TxPix", tr(AUDIO_CRASH_MSG), parent=self))
        elif diag.audio_crashed:                  # 0.47.6 : une version de PortAudio de secours marche
            self.log(tr("Carte son : un pilote audio faisait planter PortAudio ; TxPix utilise maintenant "
                        "la version « {0} » ({1}).").format(_pa, pavariant.LABEL.get(_pa, "")))
        if self._listen_guard:                    # 0.48.13 : pas d'écoute tant que l'OM n'a pas vérifié
            old_in, old_out, was_all = self._guard_old
            st = diag.listen_crashed
            what = (tr("la relecture de la liste des cartes son") if "nouvelle liste" in st else
                    tr("l'ouverture de la sortie audio") if "sortie audio" in st else tr("l'écoute"))
            import re
            m = re.search(r"«\s*(.+?)\s*»", st)
            if m:
                what += " (%s)" % m.group(1)
            msg = tr("TxPix s'est fermé brutalement la dernière fois pendant : « {0} ».\n\n"
                     "Un pilote audio (FlexRadio DAX, carte virtuelle…) a sans doute planté. Par sécurité :\n"
                     "• « Afficher tous les pilotes » est décoché (cartes MME seulement) ;\n"
                     "• l'écoute n'a pas démarré toute seule.\n\n"
                     "Entrée : {1}\nSortie : {2}\n\n"
                     "Vérifiez les cartes son dans Réglages, puis lancez l'écoute. Si cela recommence : "
                     "⚙ → Préparer un rapport pour F4GOP.").format(
                what, self.v_in.get() or "—", self.v_out.get() or "—")
            self.log(msg.replace("\n\n", " ").replace("\n", " "))
            self.after(1500, lambda: messagebox.showwarning("TxPix", msg, parent=self))
            self.save_conf()
        elif self.conf.get("auto_rx") and sd is not None and self.conf.get("in_dev"):
            self.after(800, self.toggle_rx)

    def _tk_error(self, exc, val, tb):
        """0.47.2 : erreur dans un clic ou un rafraîchissement : notée dans TxPix_plantage.txt."""
        txt = "".join(traceback.format_exception(exc, val, tb))
        # 0.49.9 (W0TTP) : pendant la fermeture (relance après mise à jour), un rafraîchissement en
        # retard trouve la fenêtre déjà détruite : sans danger, pas d'« Erreur » dans le Journal.
        if getattr(self, "_closing", False) or "application has been destroyed" in str(val):
            return
        diag.crash_text("Erreur dans l'interface", txt)
        try:
            self.log("Erreur : %s" % val)
        except Exception:
            pass
        sys.stderr and sys.stderr.write(txt)

    # ---------------------------------------------------- fonctions pour radiodlg
    def log_exc(self, where, e):
        self.log("%s : %s" % (where, e))

    def _translate_ui(self, root=None):
        pass

    def rig_presets(self):
        p = self.conf.get("rig_presets")
        return p if isinstance(p, dict) else {}

    def save_rig_preset(self, name, cfg):
        p = dict(self.rig_presets())
        p[name] = {"radio": dict(cfg), "out_dev": self.v_out.get(), "in_dev": self.v_in.get(),
                   "level": float(self.v_lvl.get())}
        self.conf["rig_presets"] = p
        self.conf["rig_preset"] = name
        self.save_conf()
        self.log("Préréglage enregistré : %s" % name)

    def delete_rig_preset(self, name):
        p = dict(self.rig_presets())
        p.pop(name, None)
        self.conf["rig_presets"] = p
        if self.conf.get("rig_preset") == name:
            self.conf["rig_preset"] = ""
        self.save_conf()

    def use_rig_preset(self, name):
        p = self.rig_presets().get(name) or {}
        self.conf["rig_preset"] = name
        if p.get("out_dev"):
            self.v_out.set(p["out_dev"])
        if p.get("in_dev") and p["in_dev"] != self.v_in.get():
            self.v_in.set(p["in_dev"])
            self._restart_rx()
        if p.get("level"):
            try:
                self.v_lvl.set(float(p["level"]))
            except (TypeError, ValueError):
                pass
        self.log("Préréglage : %s" % name)
        self.save_conf()

    def set_radio(self, cfg):
        old = self.radio_cfg
        self.radio_cfg = dict(cfg)
        self.conf["radio"] = self.radio_cfg
        self.save_conf()
        self.log(tr("Poste radio") + " : " + radio.describe(self.radio_cfg))
        if radio.cat_signature(old) != radio.cat_signature(cfg):
            self._rig_close()
        self._update_pills()

    @contextlib.contextmanager
    def rig_hold(self):
        with self.rig_lock:
            self._rig_close()
            yield

    def _rig_open(self):
        with self.rig_lock:
            cfg = self.radio_cfg
            if self.rig is not None and getattr(self.rig, "_sig", None) == radio.cat_signature(cfg):
                return self.rig
            self._rig_close()
            if radio.rig_entry(cfg["rig"])["kind"] == "none":
                return None
            try:
                diag.step("poste radio : ouverture %s %s…" % (cfg.get("rig"), cfg.get("port") or cfg.get("host") or ""))
                r = radio.make_rig(cfg)
                diag.step("poste radio : %s" % getattr(r, "model", "ouvert"))
            except Exception as e:
                diag.step("poste radio : %s" % e)
                r = self._shared_rig(cfg, e)        # 0.43.1 : port COM pris par HFImage ?
                if r is None:
                    raise
            r._sig = radio.cat_signature(cfg)
            self.rig = r
            return r

    HF_SHARE = ("127.0.0.1", 4532)                # rigctld d'HFImage (« Partager le poste »)

    def _shared_rig(self, cfg, err):
        """0.43.1 : le port COM est déjà ouvert (HFImage) : si HFImage partage le poste, on passe par lui."""
        if radio.effective(cfg)["kind"] in ("netrigctl", "flrig", "tci", "omnirig", "none"):
            return None
        try:
            socket.create_connection(self.HF_SHARE, timeout=0.6).close()
        except OSError:
            return None
        try:
            r = radio.RigctlRig(cfg, *self.HF_SHARE, label="HFImage (poste partagé)")
            r.freq()
        except Exception:
            return None
        r.shared_hf = True
        if not getattr(self, "_hf_shared_said", False):
            self._hf_shared_said = True
            self.ui(self.log, "%s (127.0.0.1:%d)" % (tr("Poste partagé avec HFImage"), self.HF_SHARE[1]))
        return r

    def _ptt_cfg(self, rig):
        """PTT DTR / RTS sur le port COM d'HFImage : impossible d'ouvrir ce port -> PTT par CAT."""
        c = self.radio_cfg
        if getattr(rig, "shared_hf", False) and c.get("ptt") in ("DTR", "RTS") and \
                (not c.get("ptt_port") or c.get("ptt_port") == c.get("port")):
            return dict(c, ptt="CAT")
        return c

    def _wait_rig_free(self, rig, what):
        """0.43.1 : poste partagé : si un autre logiciel (HFImage…) émet déjà, on attend la fin (3 min au plus)."""
        if not isinstance(rig, radio.RigctlRig):
            return True
        said, t0 = False, time.time()
        while time.time() - t0 < 180:
            try:
                busy = rig._ptt_state()
            except Exception:
                return True
            if not busy:
                return True
            if not said:
                said = True
                self.ui(self.log, tr("Le poste émet déjà (HFImage ?) : TxPix attend la fin pour émettre."))
                self.ui(self.set_status, tr("Le poste émet déjà : attente…"))
            if self.stop_tx_flag.is_set():
                return False
            time.sleep(1)
        self.ui(self.log, tr("Le poste émet toujours depuis 3 min : émission annulée."))
        return False

    def _rig_close(self):
        with self.rig_lock:
            if self.rig is not None:
                try:
                    self.rig.close()
                except Exception:
                    pass
                self.rig = None

    @_timed("Poste radio")
    def radio_dialog(self):
        w = self._radio_win
        if w is not None and w.winfo_exists():
            w.lift()
            return
        self._style_ttk()
        self._radio_win = radiodlg.RadioDialog(self)
        # le S-mètre est toujours affiché dans TxPix : seule la case d'HFImage est cachée (0.44.12.1 : pas le
        # cadre « S-mètre » de la correction, qui contient aussi ce mot)
        self._hide_widget(self._radio_win, "Afficher le S-mètre du poste")

    def _hide_widget(self, root, text):
        for w in root.winfo_children():
            try:
                if text in str(w.cget("text")):
                    w.grid_remove() if w.winfo_manager() == "grid" else w.pack_forget()
                    continue
            except tk.TclError:
                pass
            self._hide_widget(w, text)

    def _style_ttk(self):
        """La fenêtre « Poste radio » (ttk) prend les couleurs du thème."""
        dark = ctk.get_appearance_mode() == "Dark"
        i = 1 if dark else 0
        bg, card_, fg, muted, acc, border = C_BG[i], C_CARD[i], C_TEXT[i], C_MUTED[i], C_ACCENT[i], C_BORDER[i]
        field = "#0f1216" if dark else "#ffffff"
        if self.look_name != look.TXPIX:
            field = C_PIC[i]
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        fam = LOOK["family"] or "Segoe UI"
        font = (fam, 10 + LOOK["delta"], "bold") if LOOK["bold"] else (fam, 10 + LOOK["delta"])
        st.configure(".", background=bg, foreground=fg, fieldbackground=field, bordercolor=border,
                     lightcolor=bg, darkcolor=bg, troughcolor=card_, font=font, focuscolor=acc,
                     selectbackground=acc, selectforeground="#ffffff", insertcolor=fg)
        st.configure("TLabelframe", background=bg, bordercolor=border)
        st.configure("TLabelframe.Label", background=bg, foreground=acc, font=(fam, 10 + LOOK["delta"], "bold"))
        st.configure("TButton", background=card_, foreground=fg, bordercolor=border, padding=(10, 4))
        st.map("TButton", background=[("active", acc)], foreground=[("active", "#ffffff")])
        st.map("TCombobox", fieldbackground=[("readonly", field)], foreground=[("readonly", fg)],
               background=[("readonly", card_)])
        st.map("TCheckbutton", background=[("active", bg)], foreground=[("disabled", muted)])
        st.map("TRadiobutton", background=[("active", bg)], foreground=[("disabled", muted)])
        st.configure("TEntry", fieldbackground=field, foreground=fg)
        st.configure("TSpinbox", fieldbackground=field, foreground=fg, arrowcolor=fg)
        st.configure("TNotebook", background=bg, bordercolor=border)
        st.configure("TNotebook.Tab", background=card_, foreground=muted, padding=(12, 4))
        st.map("TNotebook.Tab", background=[("selected", bg)], foreground=[("selected", fg)])
        st.configure("Horizontal.TProgressbar", background=acc, troughcolor=card_)
        st.map("TLabel", background=[("disabled", bg)], foreground=[("disabled", muted)])
        self.option_add("*Button.background", card_)
        self.option_add("*Button.foreground", fg)
        self.option_add("*Button.activeBackground", acc)
        self.option_add("*Button.activeForeground", "#ffffff")
        self.option_add("*Button.relief", "flat")
        self.option_add("*Toplevel.background", bg)
        self.option_add("*TCombobox*Listbox.background", field)
        self.option_add("*TCombobox*Listbox.foreground", fg)
        self.option_add("*TCombobox*Listbox.selectBackground", acc)
        self.option_add("*Listbox.background", field)
        self.option_add("*Listbox.foreground", fg)
        self.option_add("*Text.background", field)
        self.option_add("*Text.foreground", fg)
        # 0.44.2 : curseur (barre qui clignote) de la couleur du texte : il était noir sur fond sombre
        # (zones de texte seulement : les cases de saisie tk gardent leur fond blanc et leur curseur noir)
        self.option_add("*Text.insertBackground", fg)
        self.option_add("*Label.background", bg)
        self.option_add("*Label.foreground", fg)
        self.option_add("*Frame.background", bg)
        self.option_add("*Checkbutton.background", bg)
        self.option_add("*Checkbutton.foreground", fg)
        self.option_add("*Radiobutton.background", bg)
        self.option_add("*Radiobutton.foreground", fg)

    # ---------------------------------------------------------- construction
    def _init_vars(self):
        """0.34 : variables des onglets Réglages et Simulation, créées dès le départ (le reste du
        programme s'en sert) ; les onglets eux-mêmes ne sont dessinés qu'au premier clic."""
        outs, ins = (self._devices(True), self._devices(False)) if sd else ([], [])
        self._dev_lists = (outs, ins)
        self.v_chan = ctk.StringVar(value=tr("Bon (ITU Good)"))
        self.v_snr = tk.IntVar(value=-3)          # 0.46.9 : la trame 0.46 passe jusque vers -7 dB
        self.v_foff = tk.IntVar(value=40)
        self.v_call = ctk.StringVar(value=self.conf.get("callsign", ""))
        if "opname" not in self.conf:             # 0.36 : prénom repris d'HFImage, une seule fois
            try:
                with open(HFIMAGE_CONF, encoding="utf-8") as f:
                    self.conf["opname"] = str(json.load(f).get("opname") or "").strip()[:16]
            except Exception:
                self.conf["opname"] = ""
        self.v_opname = ctk.StringVar(value=self.conf.get("opname", ""))      # 0.36 : prénom
        fc0 = int(self.conf.get("fc", 1500))
        self._fc_reset_from = None
        if fc0 != 1500 and not self.conf.get("keep_fc", False):     # 0.41 : 1500 Hz à chaque lancement
            self._fc_reset_from, fc0 = fc0, 1500
            self.conf["fc"] = 1500
        self.v_fc = tk.IntVar(value=fc0)
        self.v_loc = ctk.StringVar(value=self.conf.get("locator", ""))
        self.v_wfc = ctk.StringVar(value=tr(self.conf.get("wf_contrast", "Normal")))
        self.v_mtr = tk.BooleanVar(value=bool(self.conf.get("msg_translate", True)))
        self.v_app = ctk.StringVar(value=tr(self.conf.get("appearance", "Sombre")))
        self.v_out = ctk.StringVar(value=self._pick_dev(outs, self.conf.get("out_dev"), True))
        self.v_in = ctk.StringVar(value=self._pick_dev(ins, self.conf.get("in_dev"), False))
        self.v_lvl = tk.DoubleVar(value=float(self.conf.get("level", 0.3)))
        self.v_auto = tk.BooleanVar(value=bool(self.conf.get("auto_rx", True)))
        self.v_autook = tk.BooleanVar(value=bool(self.conf.get("auto_rxok", False)))
        self.v_updchk = tk.BooleanVar(value=bool(self.conf.get("update_check", True)))

    def _ensure_page(self, name):
        """Dessine l'onglet Réglages ou Simulation la première fois qu'on l'ouvre (0.34)."""
        gen = self._page_gens.pop(name, None)    # 0.44.4 : préparation en cours : on la termine
        if gen is not None:
            t0 = time.perf_counter()
            while True:
                try:
                    next(gen)
                except StopIteration as e:
                    self._page_done(name, e.value, t0)
                    return
        fn = self._lazy_pages.pop(name, None)
        if fn is not None:
            t0 = time.perf_counter()
            self._page_done(name, fn(self.tabs.tab(name)), t0)

    def _page_done(self, name, frame, t0):
        frame.pack(fill="both", expand=True)
        self._shape_buttons(self.tabs.tab(name))
        self._update_pills()
        ms = (time.perf_counter() - t0) * 1000
        self._open_ms["Onglet " + name] = (ms, ms)      # 0.44.3

    def _prebuild_pages(self):
        """0.44.4 : prépare l'onglet Réglages en arrière-plan, par petits morceaux (onglet caché :
        rien n'est redessiné à l'écran), pour que le premier clic soit immédiat."""
        if "Réglages" not in self._lazy_pages or self.tabs.get() == "Réglages":
            return
        self._lazy_pages.pop("Réglages")
        gen = self._page_gens["Réglages"] = self._page_settings_steps(self.tabs.tab("Réglages"))
        t0 = time.perf_counter()

        def step():
            if self._page_gens.get("Réglages") is not gen:
                return                            # terminée entre-temps par un clic
            try:
                next(gen)
            except StopIteration as e:
                self._page_gens.pop("Réglages", None)
                self._page_done("Réglages", e.value, t0)
                self._open_ms["Onglet Réglages (préparé en arrière-plan)"] = self._open_ms.pop("Onglet Réglages")
                return
            self.after(40, step)
        step()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)       # 0.33 : rangée 1 = bandeau de mise à jour
        # --- barre du haut
        top = self._topbar = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=0, height=44)
        top.grid(row=0, column=0, columnspan=3, sticky="ew")
        try:                                      # 0.46.8 : logo TxPix (fond transparent) à la place de (●) TxPix
            here = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
            lg = Image.open(os.path.join(here, "logo_txpix.png")).convert("RGBA")
            self._imgs["logo"] = ctk.CTkImage(lg, lg, size=(int(40 * lg.width / lg.height), 40))
            ctk.CTkLabel(top, text="", image=self._imgs["logo"]).pack(side="left", padx=(10, 4), pady=2)
        except Exception:
            self._imgs["logo"] = ctk.CTkImage(draw_logo(56, C_ACCENT[0]), draw_logo(56, C_ACCENT[1]), size=(28, 28))
            ctk.CTkLabel(top, text="  TxPix", image=self._imgs["logo"], compound="left",
                         font=ctk.CTkFont(size=20, weight="bold"),
                         text_color=C_ACCENT).pack(side="left", padx=(14, 8), pady=6)
        self.lb_call = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=14), text_color=C_MUTED)
        self.lb_call.pack(side="left", padx=6)
        # --- afficheur de fréquence (comme un transceiver)
        self.fbox = ctk.CTkFrame(top, fg_color=C_BG, corner_radius=10, border_width=2, border_color=C_TX)
        self.fbox.pack(side="left", padx=(14, 8), pady=4)
        self.lb_freq = ctk.CTkLabel(self.fbox, text="", font=ctk.CTkFont(family="Consolas", size=24, weight="bold"),
                                    text_color=C_FREQ, height=30)
        self.lb_freq.pack(side="left", padx=(12, 4), pady=4)     # 0.23 : ne pas couvrir le liseré
        self.lb_mhz = ctk.CTkLabel(self.fbox, text="MHz", font=ctk.CTkFont(size=12), text_color=C_FREQ, height=30)
        self.lb_mhz.pack(side="left", padx=(0, 6), pady=4)
        self.lb_mode = ctk.CTkLabel(self.fbox, text="", font=ctk.CTkFont(size=11), text_color=C_TEXT,
                                    fg_color=C_CARD2, corner_radius=6, height=20, width=10)
        self.lb_mode.pack(side="left", padx=(0, 6), pady=4)
        # 0.30 : « DATA auto » (comme HFImage) : LSB -> LSB-DATA pour émettre, puis retour en LSB
        self.btn_dauto = ctk.CTkButton(self.fbox, text="DATA auto", width=64, height=20, corner_radius=6,
                                       font=ctk.CTkFont(size=10, weight="bold"), command=self._data_auto_toggle)
        self.btn_dauto.pack(side="left", padx=(0, 10), pady=4)
        self._data_auto_paint()
        sigf = ctk.CTkFrame(top, fg_color="transparent")
        sigf.pack(side="left", padx=4)
        ctk.CTkLabel(sigf, text="Signal TxPix", font=ctk.CTkFont(size=10), text_color=C_MUTED,
                     height=12).pack(anchor="w")
        self.lb_sigf = ctk.CTkLabel(sigf, text="", font=ctk.CTkFont(family="Consolas", size=14),
                                    text_color=C_OK, height=18)
        self.lb_sigf.pack(anchor="w")
        for w in (self.fbox, self.lb_freq, self.lb_mhz, self.lb_mode):
            w.bind("<Button-1>", lambda e: self.freq_menu(self.fbox))
            w.configure(cursor="hand2")
        self.rig_mode = None
        self._sigf = sigf
        # 0.47 : mode réduit (deux programmes côte à côte sur un petit écran)
        self.btn_compact = ctk.CTkButton(top, text="Mode réduit", width=96, height=26, corner_radius=12,
                                         fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                                         font=ctk.CTkFont(size=12), command=lambda: self.set_compact(True))
        self.btn_compact.pack(side="right", padx=(6, 12))
        self.pill_srv = Pill(top)
        self.pill_srv.pack(side="right", padx=(6, 16))
        self.pill_rig = Pill(top)
        self.pill_rig.pack(side="right", padx=6)
        self.pill_rx = Pill(top)
        self.pill_rx.pack(side="right", padx=6)
        self.pill_net = Pill(top)                 # 0.35 : « 🌐 12 en ligne »
        self.pill_net.pack(side="right", padx=6)
        self.pill_net.bind("<Button-1>", lambda e: self.tabs.set("Réglages"))
        # 0.28 : dédicace à W3WVG (comme l'hommage à VK4AES dans HFImage)
        self._imgs["us"] = ctk.CTkImage(draw_us_flag(), draw_us_flag(), size=(22, 12))
        ded = ctk.CTkLabel(top, text=" Dédié à W3WVG", image=self._imgs["us"], compound="left",
                           text_color=C_MUTED, font=ctk.CTkFont(size=11), cursor="hand2")
        ded.pack(side="right", padx=(6, 10))
        ded.bind("<Button-1>", lambda e: self.dedication())
        self._ded = ded

        # --- séparateurs réglables à la souris (comme HFImage), positions gardées
        pw = dict(sashwidth=7, sashrelief="flat", bd=0, opaqueresize=True, sashcursor="sb_h_double_arrow")
        self.pmain = tk.PanedWindow(self, orient="horizontal", **pw)
        self.pmain.grid(row=2, column=0, columnspan=3, sticky="nsew", padx=(8, 8), pady=(4, 2))
        # --- colonne de gauche : RX, boutons, puis cascade ↕ stations
        left = ctk.CTkFrame(self.pmain, fg_color=C_BG, corner_radius=0)
        self.pmain.add(left, minsize=S(300), width=S(LAYOUT0["main"]), stretch="never")
        pw["sashcursor"] = "sb_v_double_arrow"
        # 0.35 : fenêtre Réception réglable en hauteur (barre en dessous, comme cascade ↕ stations)
        self.ptop = tk.PanedWindow(left, orient="vertical", **pw)
        self.ptop.pack(fill="both", expand=True)
        rxp = ctk.CTkFrame(self.ptop, fg_color=C_BG, corner_radius=0)
        self._left_rx(rxp)
        rxp.update_idletasks()
        self.rx_h0 = rxp.winfo_reqheight()          # hauteur d'origine (la plus petite)
        self._rxp = rxp
        self.ptop.add(rxp, minsize=self.rx_h0, height=self.rx_h0, stretch="never")
        rest = ctk.CTkFrame(self.ptop, fg_color=C_BG, corner_radius=0)
        self.ptop.add(rest, minsize=260, stretch="always")
        left = rest
        self._left_tx(left)
        self.pleft = tk.PanedWindow(left, orient="vertical", **pw)
        self.pleft.pack(fill="both", expand=True)
        wfp = ctk.CTkFrame(self.pleft, fg_color=C_BG, corner_radius=0)
        self.pleft.add(wfp, minsize=110, stretch="always")
        self._left_wf(wfp)
        # 0.47 : enfant de la fenêtre (et non du séparateur) pour pouvoir passer à droite en mode réduit
        stp = self._stp = ctk.CTkFrame(self, fg_color=C_BG, corner_radius=0)
        self.pleft.add(stp, minsize=S(110), height=S(LAYOUT0["stations"]), stretch="never")
        self._left_stations(stp)
        self._style_panes()

        # --- à droite : grande image et onglets
        right = self._right = ctk.CTkFrame(self.pmain, fg_color=C_BG, corner_radius=0)
        self.pmain.add(right, minsize=520, stretch="always")
        self.cmp = None                           # 0.47 : partie droite du mode réduit (faite au 1er usage)
        self.tabs = ctk.CTkTabview(right, fg_color=C_CARD, corner_radius=14, border_width=1,
                                   border_color=C_BORDER, segmented_button_selected_color=C_ACCENT,
                                   command=self._tab_changed)
        self.tabs.pack(fill="both", expand=True, padx=(4, 0), pady=(0, 4))      # 0.48.3 : idem
        self.tabs._canvas.bind("<Configure>", lambda e: self.tabs._draw(), add="+")   # 0.48.4
        for t in ("RX", "TX", "30 dernières RX", "30 dernières TX", "Messages", "Log",
                  "Simulation", "Réglages", "Journal"):
            self.tabs.add(t)
        self.rx_pic, self.rx_line = self._picture_tab(self.tabs.tab("RX"), "En attente d'une image…")
        self.rx_pic.bind("<Double-Button-1>", lambda e: self.open_current())
        self.rx_pic.menu_cb = self._rx_menu
        self.tx_pic, self.tx_line = self._picture_tab(self.tabs.tab("TX"), "Cliquez ici pour ouvrir une image")
        # un clic (sans glisser) sur une partie vide de l'image TX ouvre le choix de l'image ;
        # sur un logo, une image incrustée ou une bulle : édition à la souris (comme HFImage)
        self.tx_pic.bind("<ButtonPress-1>", lambda e: setattr(self, "_cmp_press", (e.x, e.y)), add="+")
        self.tx_pic.bind("<ButtonRelease-1>", self._cmp_click, add="+")
        self.edit = EditBridge(self)
        self.tx_editor = txedit.TxEditor(self.edit, self.tx_pic)
        self._dnd_target(self.tx_pic)            # 0.48.5 : glisser une image sur TX (demande de N9LV)
        self.grid_rx = self._grid_tab(self.tabs.tab("30 dernières RX"), RX_DIR)
        self.grid_tx = self._grid_tab(self.tabs.tab("30 dernières TX"), TX_DIR)
        self._lazy_pages = {"Simulation": self._page_sim, "Réglages": self._page_settings}   # 0.34 : au 1er clic
        self._page_gens = {}                      # 0.44.4 : pages en cours de préparation
        self.after(5000, self._prebuild_pages)
        self.after(1500, self._first_run_wizard)          # 0.45 : assistant au premier lancement
        _set = self.tabs.set
        self.tabs.set = lambda name: (self._ensure_page(name), _set(name),
                                      name in ("RX", "TX") and self._cmp_side_set(name))
        mh = ctk.CTkFrame(self.tabs.tab("Messages"), fg_color="transparent")      # 0.46.1
        mh.pack(fill="x", padx=6)
        ctk.CTkButton(mh, text="Effacer les messages", width=160, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self.clear_messages).pack(side="right")
        self.msgbox = ctk.CTkTextbox(self.tabs.tab("Messages"), font=ctk.CTkFont(family="Consolas", size=13),
                                     fg_color=C_CARD2, text_color=C_TEXT, wrap="word")   # 0.46.2 : en entier
        self.msgbox.pack(fill="both", expand=True, padx=6, pady=6)
        self.msgbox._textbox.bind("<Button-3>", self._msgbox_menu)        # 0.46.3 : Répondre à…
        try:
            self.msgbox.tag_config("trad", foreground="#4f9dff")
        except Exception:
            pass
        for e in list(self.conf.get("msg_hist", []))[-200:]:     # 0.46.2 : messages des lancements précédents
            self._msg_render(e)
        self.msgbox.see("end")
        lt = self.tabs.tab("Log")
        lh = ctk.CTkFrame(lt, fg_color="transparent")
        lh.pack(fill="x", padx=6)
        ctk.CTkLabel(lh, text="Date       Heure Indicatif Type     S/N  Fréquence  Détail",
                     font=ctk.CTkFont(family="Consolas", size=12), text_color=C_MUTED).pack(side="left")
        ctk.CTkButton(lh, text="Exporter (CSV)…", width=130, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self.export_log).pack(side="right")
        ctk.CTkButton(lh, text="Effacer le log…", width=130, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self.clear_log).pack(side="right", padx=6)     # 0.44.8
        self.logst = ctk.CTkTextbox(lt, font=ctk.CTkFont(family="Consolas", size=12), fg_color=C_CARD2,
                                    text_color=C_TEXT)
        self.logst.pack(fill="both", expand=True, padx=6, pady=6)
        jh = ctk.CTkFrame(self.tabs.tab("Journal"), fg_color="transparent")       # 0.44.8
        jh.pack(fill="x", padx=6)
        ctk.CTkButton(jh, text="Effacer", width=100, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      command=lambda: self.logbox.delete("1.0", "end")).pack(side="right")
        self.logbox = ctk.CTkTextbox(self.tabs.tab("Journal"), font=ctk.CTkFont(family="Consolas", size=12),
                                     fg_color=C_CARD2, text_color=C_TEXT)
        self.logbox.pack(fill="both", expand=True, padx=6, pady=6)
        self.status = ctk.CTkLabel(self, text="Prêt.", text_color=C_MUTED, anchor="w",
                                   font=ctk.CTkFont(size=12))
        self.status.grid(row=3, column=0, columnspan=3, sticky="ew", padx=18, pady=(0, 4))

    def _left_rx(self, parent):
        """Réception, aux proportions d'HFImage : S-mètre gradué, RX, S/N, tableau TX/RX, grande vignette."""
        c = card(parent, "Réception  (RX)", C_OK)
        c.pack(fill="both", expand=True, pady=(0, 4))
        c.header.pack_configure(padx=8, pady=(6, 0))
        self.sw_rx = ctk.CTkSwitch(c.header, text="Écoute", command=self._switch_rx, width=36,
                                   switch_width=30, switch_height=14, progress_color=C_OK,
                                   font=ctk.CTkFont(size=11))
        self.sw_rx.pack(side="right")
        small = ctk.CTkFont(size=11)                  # 0.49 : un cran plus grand (était 10)
        bold = ctk.CTkFont(size=11, weight="bold")
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=8)
        g.grid_columnconfigure(1, weight=1)
        self.bar = {}
        ctk.CTkLabel(g, text="S-mètre", text_color=C_MUTED, font=small, width=40, anchor="w", height=26).grid(
            row=0, column=0, sticky="sw")
        self.smeter = _SMeter(g, self)
        self.smeter.grid(row=0, column=1, sticky="ew", padx=4)
        sval = ctk.CTkLabel(g, text="—", font=ctk.CTkFont(size=12, weight="bold"), text_color=C_TEXT,
                            width=52, anchor="e", height=26)
        sval.grid(row=0, column=2, sticky="se")
        self.bar["sm"] = (self.smeter, sval)
        for w in (self.smeter, sval):                 # 0.44.12 : clic -> comment le S-mètre est lu
            w.bind("<Button-1>", self._sm_click)
        for r, (key, lbl, color) in enumerate((("lvl", "RX", C_OK), ("snr", "SNR", C_WARN)), start=1):
            ctk.CTkLabel(g, text=lbl, text_color=C_MUTED, font=small, width=40, anchor="w", height=15).grid(
                row=r, column=0, sticky="w")
            pb = ctk.CTkProgressBar(g, height=6, progress_color=color, fg_color=C_CARD2)
            pb.set(0)
            pb.grid(row=r, column=1, sticky="ew", padx=4, pady=1)
            val = ctk.CTkLabel(g, text="—", font=bold, text_color=C_TEXT, width=52, anchor="e", height=15)
            val.grid(row=r, column=2, sticky="e")
            self.bar[key] = (pb, val)
            if key == "lvl":                          # 0.48.21 : clic -> le bon niveau expliqué
                for w in (pb, val):
                    w.bind("<Button-1>", self._lvl_click)
        mid = ctk.CTkFrame(c, fg_color="transparent")
        mid.pack(fill="both", expand=True, padx=8, pady=(2, 0))
        self.rx_mid = mid
        # 0.35 : bloc tableau + vignette centré (même marge à gauche, au milieu et à droite) ; les
        # colonnes suivent la police choisie (Apparence : taille, gras) au lieu d'une largeur fixe
        mid.grid_columnconfigure((0, 2, 4), weight=1, uniform="m")
        mid.grid_rowconfigure((0, 1), weight=1)
        tab = ctk.CTkFrame(mid, fg_color="transparent")
        tab.grid(row=0, column=1)
        self.rx_tab = tab
        lh = max(14, small.metrics("linespace") + 1)
        ctk.CTkLabel(tab, text="TX", text_color=C_TX, font=bold, height=lh).grid(row=0, column=1, padx=3)
        ctk.CTkLabel(tab, text="RX", text_color=C_OK, font=bold, height=lh).grid(row=0, column=2, padx=3)
        self.cell = {}
        rows = (("mode", "Mode"), ("bw", "Largeur"), ("rate", "Débit"), ("size", "Image"),
                ("off", "Écart"), ("xfer", "Transfert"))
        wl = max(bold.measure(tr(lbl)) for _, lbl in rows) + 6
        wv = max(small.measure(t) for t in ("GMSK", "260 Hz", "250 b/s", "1280 ko", "+180 Hz", "100 %")) + 8
        for r, (key, lbl) in enumerate(rows, start=1):
            ctk.CTkLabel(tab, text=lbl, text_color=C_MUTED, font=small, anchor="w", height=lh, width=wl).grid(
                row=r, column=0, sticky="w")
            for col, side in ((1, "tx"), (2, "rx")):
                lab = ctk.CTkLabel(tab, text="—", font=small, text_color=C_TEXT, width=wv, height=lh)
                lab.grid(row=r, column=col, padx=3)
                self.cell[(side, key)] = lab
        for side in ("tx", "rx"):
            self.cell[(side, "mode")].configure(text="GMSK")
            self.cell[(side, "bw")].configure(text="%.0f Hz" % (1.04 * modem.BAUD))
            self.cell[(side, "rate")].configure(text="%d b/s" % modem.BAUD)
        th = ctk.CTkFrame(mid, fg_color="transparent")
        th.grid(row=0, column=3)
        self.thumb = ctk.CTkLabel(th, text="", fg_color=C_PIC, corner_radius=6, width=THB_W, height=THB_H)
        self.thumb.pack()
        self.thumb.bind("<Button-1>", lambda e: self.tabs.set("RX"))
        fcall = ctk.CTkFont(size=13, weight="bold")       # 0.35 : indicatif bien lisible
        self.lb_from = ctk.CTkLabel(th, text="—", font=fcall, text_color=C_ACCENT,
                                    height=fcall.metrics("linespace") + 4)
        self.lb_from.pack(pady=(2, 0))
        self.thumb_box = (THB_W, THB_H)
        self._thumb_src = None
        mid.bind("<Configure>", lambda e: self._thumb_fit_later())
        leds = ctk.CTkFrame(c, fg_color="transparent")
        leds.pack(padx=8, pady=(3, 0))
        self.led = {}
        # 0.49 : frise Signal → Sync → Trame → Téléch. → Image : chaque étape s'allume en entier
        steps = (("signal", "Signal"), ("sync", "Sync"), ("trame", "Trame"), ("dl", "Téléch."), ("image", "Image"))
        for i, (key, lbl) in enumerate(steps):
            if i:
                ctk.CTkLabel(leds, text="›", font=small, text_color=C_MUTED, width=6, height=18).pack(side="left")
            pill = ctk.CTkLabel(leds, text=tr(lbl), font=small, text_color=C_MUTED, fg_color=C_CARD2,
                                corner_radius=9, height=20, padx=5)
            pill.pack(side="left", padx=1)
            self.led[key] = pill
        self.led_until = {}
        self.lb_rxmeta = ctk.CTkLabel(c, text=" ", text_color=C_MUTED, font=small, anchor="center", height=13)
        self.lb_rxmeta.pack(fill="x", padx=8)
        self.btn_ok = ctk.CTkButton(c, text="✓  Envoyer Rx OK", height=20, corner_radius=5, fg_color=C_CARD2,
                                    hover_color=C_OK, text_color=C_MUTED, text_color_disabled=C_MUTED,
                                    state="disabled", command=self.send_rxok, font=small)
        self.btn_ok.pack(fill="x", padx=8, pady=(1, 6))

    def _left_wf(self, parent):
        """Grande cascade, avec la courbe du spectre au-dessus ; elle suit la taille de sa fenêtre."""
        c = ctk.CTkFrame(parent, fg_color=C_CARD, corner_radius=14, border_width=1, border_color=C_BORDER)
        c.pack(fill="both", expand=True, pady=(0, 2))
        self.wf = tk.Canvas(c, width=320, height=WF_TOP + 120, bg="#02061a", highlightthickness=0,
                            cursor="crosshair")
        self.wf.pack(fill="both", expand=True, padx=5, pady=5)
        self.wf.bind("<Button-1>", self._wf_click)
        self.wf.bind("<Configure>", lambda e: self._draw_wf())
        self.spec = None

    def _left_stations(self, parent):
        """Stations entendues | Rx OK, séparés par une barre réglable à la souris (comme HFImage)."""
        c = ctk.CTkFrame(parent, fg_color=C_CARD, corner_radius=14, border_width=1, border_color=C_BORDER)
        c.pack(fill="both", expand=True, pady=(2, 4))      # 0.48.3 : marge en bas (bord coupé avec le zoom de Windows)
        self.plists = tk.PanedWindow(c, orient="horizontal", sashwidth=6, sashrelief="flat", bd=0,
                                     opaqueresize=True, sashcursor="sb_h_double_arrow")
        self.plists.pack(fill="both", expand=True, padx=5, pady=(5, 6))   # 0.48.3 : ne couvre plus le bord du bas
        bold = ctk.CTkFont(size=11, weight="bold")
        sp = ctk.CTkFrame(self.plists, fg_color=C_CARD, corner_radius=0)
        self.plists.add(sp, minsize=S(80), stretch="always", width=S(190))
        sh = ctk.CTkFrame(sp, fg_color="transparent")
        sh.pack(fill="x")
        # 0.47.9 : tri de la liste par nom ou par fréquence (demande de N9LV)
        self.bt_stsort = ctk.CTkButton(sh, text="", width=46, height=18, corner_radius=6, fg_color=C_CARD2,
                                       text_color=C_TEXT, hover_color=C_BORDER, font=ctk.CTkFont(size=10),
                                       command=self._toggle_st_sort)
        self.bt_stsort.pack(side="right", padx=(2, 3))
        self._st_sort_label()
        self.lb_st = ctk.CTkLabel(sh, text="Stations (0)", font=bold, text_color=C_TEXT, anchor="w", height=18)
        self.lb_st.pack(side="left", fill="x", expand=True, padx=3)
        self.st_list = ctk.CTkScrollableFrame(sp, fg_color=C_CARD2, corner_radius=6, height=120, width=80)
        self.st_list.pack(fill="both", expand=True)
        op = ctk.CTkFrame(self.plists, fg_color=C_CARD, corner_radius=0)
        self.plists.add(op, minsize=S(80), stretch="always", width=S(125))
        oh = ctk.CTkFrame(op, fg_color="transparent")
        oh.pack(fill="x")
        ctk.CTkButton(oh, text="Carte", width=44, height=16, corner_radius=4, fg_color=C_CARD2,
                      hover_color=C_BORDER, text_color=C_TEXT, font=ctk.CTkFont(size=10),
                      command=self.open_map).pack(side="left", padx=(2, 0))
        self.lb_okn = ctk.CTkLabel(oh, text="Rx OK (0)", font=bold, text_color=C_OK, anchor="e", height=18)
        self.lb_okn.pack(side="right", padx=3)
        self.ok_list = ctk.CTkScrollableFrame(op, fg_color=C_CARD2, corner_radius=6, height=120, width=60)
        self.ok_list.pack(fill="both", expand=True)
        self._st_legend = ctk.CTkLabel(c, text="* = en émission    ● en ligne  ○ entendue    IMG image · TXT message · OK Rx OK",
                                       text_color=C_MUTED, font=ctk.CTkFont(size=9), height=13, justify="left")
        self._st_legend.pack(anchor="w", padx=8, pady=(1, 4))
        self.stations = {}            # indicatif -> dict(time, snr, dial, path, kind)
        self._st_sig = None

    # ------------------------------------------------------- panneau d'état
    def flash(self, key, color, seconds):
        """Allume un voyant pendant `seconds` (None : jusqu'à nouvel ordre)."""
        self.led_until[key] = (color, time.time() + seconds if seconds else 1e18)

    def led_off(self, key):
        self.led_until.pop(key, None)

    @staticmethod
    def _fmt_hz(hz):
        hz = int(round(hz))
        return "%d.%03d.%03d" % (hz // 1000000, (hz // 1000) % 1000, hz % 1000)

    def _update_freq(self):
        f = self.rig_freq
        live = bool(f)
        if not live:
            try:
                f = int(round(float(self.v_dial.get().replace(",", ".")) * 1e6))
            except ValueError:
                f = None
        tx = self.tx_busy
        col = C_TX if tx else (C_FREQ if live else C_MUTED)
        txt = self._fmt_hz(f) if f else "—.———.———"
        if (txt, col, tx, self.rig_mode) != getattr(self, "_fdisp", None):
            self._fdisp = (txt, col, tx, self.rig_mode)
            self.lb_freq.configure(text=txt, text_color=col)
            self.lb_mhz.configure(text="MHz  TX" if tx else "MHz", text_color=col)
            self.fbox.configure(border_color=C_TX if (tx or live) else C_BORDER)
            md = (self.rig_mode or "").upper()
            self.lb_mode.configure(text=(" %s " % md) if md else "", fg_color=C_CARD2 if md else "transparent")
        if f:
            fc = int(self.v_fc.get())
            sig = f - fc if "LSB" in (self.rig_mode or "").upper() else f + fc
            self._cfg(self.lb_sigf, text="%s MHz" % self._fmt_hz(sig))
        else:
            self._cfg(self.lb_sigf, text="—")

    def _listen_line(self, now):
        """0.43.2 : après une émission, ou 2 min après la dernière annonce : « En écoute depuis 09:30 ·
        1 min 35 · dernière : M7WUV 09:28 » (l'heure avance : on voit que TxPix écoute)."""
        if self.in_stream is None or self.tx_busy or self.rx_pause:
            return
        if not (self._listen_t > self._meta_t or now - self._meta_t > 120):
            return
        el = int(now - self._listen_t)
        dur = ("%d s" % el) if el < 60 else ("%d min %02d" % (el // 60, el % 60)) if el < 3600 else \
            ("%d h %02d" % (el // 3600, (el % 3600) // 60))
        txt = "%s %s · %s" % (tr("En écoute depuis"), time.strftime("%H:%M", time.localtime(self._listen_t)), dur)
        if self._last_img:
            txt += " · %s %s %s" % (tr("dernière :"), self._last_img[0],
                                    time.strftime("%H:%M", time.localtime(self._last_img[1])))
        if txt != self._listen_txt:
            self._listen_txt = txt
            self.lb_rxmeta.configure(text=txt)

    def _rx_meta(self, text):
        """Annonce / message affiché sous les voyants (la ligne d'écoute s'efface 2 min)."""
        self._meta_t = time.time()
        self._listen_txt = None
        self.lb_rxmeta.configure(text=text)

    def _update_status(self):
        self._update_freq()
        now = time.time()
        # voyant Signal : de l'énergie autour de la fréquence centrale
        wf = self.rx_wf
        if wf is not None and self.in_stream is not None:
            lvl = wf.snr(float(self.v_fc.get()), 0.6)
            if lvl is not None and lvl > -10:
                self._sig_t = now                 # 0.43.2 : le voyant clignote tant qu'il y a du son
        if self.rx_demod is not None and now - self.rx_demod.last_sync < 3:
            self.flash("sync", C_OK, 0.3)
        for key, dot in self.led.items():
            color, until = self.led_until.get(key, (None, 0))
            on = bool(color and now < until)
            if key == "signal" and not on and now - self._sig_t < 0.8 and not self.tx_busy:
                color, on = C_OK, int(now * 3) % 2 == 0
            self._cfg(dot, fg_color=color if on else C_CARD2,
                      text_color="#0e1a12" if on else C_MUTED)       # 0.49 : étape allumée en entier
        self._listen_line(now)
        # barres (0.23 : redessinées seulement si la valeur change)
        pb, val = self.bar["lvl"]
        if self.in_stream is not None and self.rx_dbfs is not None:
            if now - getattr(self, "_lvl_t", 0) >= 0.4:  # 0.44.4 : niveau redessiné 2,5 fois/s au plus
                self._lvl_t = now
                self._pb(pb, (self.rx_dbfs + 80) / 80)
                col = self._lvl_color(self.rx_dbfs)       # 0.48.21 (KR4SO) : zone verte = bon niveau
                self._cfg(pb, progress_color=col)
                self._cfg(val, text="%.0f dBFS" % self.rx_dbfs, text_color=col if col != C_OK else C_TEXT)
        else:
            self._pb(pb, 0)
            self._cfg(val, text="—")
        pb, val = self.bar["sm"]
        smv = self._sm_value(now)
        if smv is not None:
            self._pb(pb, (smv + 54) / 6 / (9 + 60 / 6))
            self._cfg(val, text=radio.s_text(smv))
        else:
            self._pb(pb, 0)
            self._cfg(val, text="—")
        pb, val = self.bar["snr"]
        if self.last_snr is not None:
            self._pb(pb, (self.last_snr + 20) / 50)
            self._cfg(val, text="%+.0f dB" % self.last_snr)

    def _cfg(self, w, **kw):
        """configure() seulement si quelque chose change (CustomTkinter redessine à chaque appel)."""
        cache = self.__dict__.setdefault("_wcache", {})
        key = id(w)
        old = cache.get(key, {})
        diff = {k: v for k, v in kw.items() if old.get(k, object()) != v}
        if diff:
            w.configure(**diff)
            cache[key] = dict(old, **diff)

    LVL_GOOD = (-45.0, -20.0)    # 0.48.21 : bruit de bande seul entre -45 et -20 dBFS
    LVL_CLIP = -10.0             # au-dessus : la carte son sature presque

    def _lvl_color(self, db):
        """Couleur du niveau RX : bleu = trop faible, vert = bon, orange = un peu fort, rouge = saturation."""
        if db >= self.LVL_CLIP:
            return C_TX
        if self.LVL_GOOD[0] <= db <= self.LVL_GOOD[1]:
            return C_OK
        return C_LOW if db < self.LVL_GOOD[0] else C_WARN    # 0.48.22 : bleu = trop faible, orange = un peu fort

    def _lvl_click(self, _e=None):
        db = self.rx_dbfs
        now = ("%.0f dBFS" % db) if db is not None else "—"
        self.log(tr("Niveau RX (entrée de la carte son) : {0}. Bon niveau (vert) : entre -45 et -20 dBFS avec le "
                    "seul bruit de la bande. Bleu : trop faible ; orange : un peu fort ; rouge : la carte son sature "
                    "(baissez le niveau audio USB / ACC du poste). Coupez aussi le NR, le notch et le noise blanker "
                    "du poste.").format(now))

    def _pb(self, pb, v):
        v = round(min(1.0, max(0.0, v)), 2)
        cache = self.__dict__.setdefault("_wcache", {})
        if cache.get(("pb", id(pb))) != v:
            cache[("pb", id(pb))] = v
            pb.set(v)

    def _set_thumb(self, img):
        self._thumb_src = img
        w, h = self.thumb_box
        ci = ctk.CTkImage(img, img, size=fit(img, w, h))
        self._imgs["thumb"] = ci
        self.thumb.configure(image=ci)

    def _thumb_fit_later(self):
        if getattr(self, "_thumb_job", None):
            self.after_cancel(self._thumb_job)
        self._thumb_job = self.after(60, self._thumb_fit)

    def _thumb_fit(self):
        """0.35 : la vignette grandit avec la fenêtre Réception (hauteur réglable), proportions gardées.
        Fenêtre haute : la vignette passe sous le tableau, sur toute la largeur (plus grande)."""
        self._thumb_job = None
        try:
            mh, mw = self.rx_mid.winfo_height(), self.rx_mid.winfo_width()
            tw, tht = self.rx_tab.winfo_reqwidth(), self.rx_tab.winfo_reqheight()
            fh = self.lb_from.winfo_reqheight() + 4
        except tk.TclError:
            return
        r = THB_W / THB_H

        def box(wmax, hmax):
            w = max(THB_W, min(wmax, int(hmax * r)))
            return w, int(w / r)
        side = box(mw - tw - 24, mh - fh - 2)                 # à côté du tableau
        below = box(mw - 16, mh - tht - fh - 8)               # sous le tableau
        stacked = below[0] > side[0] * 1.15
        w, h = below if stacked else side
        if stacked != getattr(self, "_thumb_stacked", False):
            self._thumb_stacked = stacked
            th = self.thumb.master
            if stacked:
                self.rx_tab.grid_configure(row=0, column=1, columnspan=3)
                th.grid_configure(row=1, column=1, columnspan=3)
            else:
                self.rx_tab.grid_configure(row=0, column=1, columnspan=1)
                th.grid_configure(row=0, column=3, columnspan=1)
        if (w, h) == tuple(self.thumb_box):
            return
        self.thumb_box = (w, h)
        self.thumb.configure(width=w, height=h)
        if self._thumb_src is not None:
            self._set_thumb(self._thumb_src)

    def _left_tx(self, parent):
        c = card(parent)
        c.pack(fill="x", pady=(0, 4))
        r = ctk.CTkFrame(c, fg_color="transparent")
        r.pack(fill="x", padx=8, pady=(6, 2))
        self.lb_file = ctk.CTkLabel(r, text="aucune image", text_color=C_MUTED,
                                    font=ctk.CTkFont(size=10), anchor="w", height=18)
        self.lb_file.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(r, text="📷", width=26, height=20, corner_radius=5, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, font=ctk.CTkFont(size=12),
                      command=self.open_webcam).pack(side="right", padx=(4, 0))     # 0.48 : webcam
        self.v_size = ctk.StringVar(value=self.conf.get("size", "1280 px"))
        ctk.CTkOptionMenu(r, values=SIZES, variable=self.v_size, width=84, height=20, corner_radius=5,
                          font=ctk.CTkFont(size=10), dropdown_font=ctk.CTkFont(size=11),
                          command=lambda v: self._update_preview()).pack(side="right")
        self.v_qual = ctk.StringVar(value=str(self.conf.get("quality", 80)))
        self.v_rep = ctk.StringVar(value="%d×" % int(self.conf.get("repeats", 1)))
        self.v_txtinc = tk.BooleanVar(value=bool(self.conf.get("txt_inclus", False)))
        self.v_waitfree = tk.BooleanVar(value=bool(self.conf.get("wait_free", True)))
        # 0.24 : comme HFImage : image du correspondant, logo, bulles de texte
        r3 = ctk.CTkFrame(c, fg_color="transparent")
        r3.pack(fill="x", padx=8, pady=(0, 3))
        small = ctk.CTkFont(size=10)
        self.v_pipon = tk.BooleanVar(value=bool(self.conf.get("pip_on")))
        self.v_logoon = tk.BooleanVar(value=bool(self.conf.get("logo_on")))
        ck = dict(checkbox_width=13, checkbox_height=13, corner_radius=3, border_width=2, font=small)
        ctk.CTkCheckBox(r3, text=lang.i18n.tr_short("Image du correspondant"), variable=self.v_pipon,
                        command=self._pip_toggle,
                        width=10, **ck).pack(side="left")
        ctk.CTkButton(r3, text="…", width=22, height=18, corner_radius=4, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, font=small,
                      command=lambda: self.deco.pip_dialog(RX_DIR)).pack(side="left", padx=(3, 0))
        ctk.CTkCheckBox(r3, text="Logo", variable=self.v_logoon, command=self._logo_toggle,
                        width=10, **ck).pack(side="left", padx=(8, 0))
        ctk.CTkButton(r3, text="💬 Bulles…", width=62, height=18, corner_radius=4, fg_color=C_CARD2,
                      text_color=C_TEXT, hover_color=C_BORDER, font=small,
                      command=self.deco.bubble_dialog).pack(side="right")
        grid = ctk.CTkFrame(c, fg_color="transparent")
        grid.pack(fill="x", padx=6)
        grid.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="b")
        self.btn = {}
        # 0.49 : trois groupes nommés (Émettre, Poste, Fichiers), une ligne chacun
        groups = (("Émettre", [("tx", "ÉMISSION", self.send), ("id", "ID", self.send_cwid),
                               ("texte", "Envoi Texte", self.text_dialog), ("txtinc", "Txt inclus", self.toggle_txtinc)]),
                  ("Poste", [("accord", "Accord", self.tune), ("ecoute", "Écoute", self.toggle_rx),
                             ("wave", "WAVE", self.wave_dialog), ("log", "Log Station", lambda: self.tabs.set("Log"))]),
                  ("Fichiers", [("image", "Image…", self.choose_image), ("qsl", "IMG/QSL", self.qsl_dialog),
                                ("dossier", "Dossier", lambda: self._open_path(RX_DIR)),
                                ("reglages", "Réglages", lambda: self.tabs.set("Réglages"))]))
        # 0.49.2 : comme HFImage, plus de colonne d'étiquettes : les 4 boutons prennent toute la largeur
        self._btn_fonts = (ctk.CTkFont(size=11, weight="bold"), ctk.CTkFont(size=10, weight="bold"))
        BtnCls = self._btn_cls()                  # 0.49.4 : vrais boutons en relief si « 3D » est coché
        for row, (gname, spec) in enumerate(groups):
            for col, (key, text, cmd) in enumerate(spec):
                # 0.49.1 : boutons comme ceux d'HFImage : plus hauts, arrondis, liseré clair, texte 11 gras
                b = BtnCls(grid, text=lang.i18n.tr_short(text), width=60, height=24, corner_radius=7,
                                  command=cmd, font=self._btn_fonts[0],
                                  border_spacing=0, border_width=1)
                b.grid(row=row, column=col, padx=2, pady=2, sticky="ew")
                self.btn[key] = b
        self.btn_tx = self.btn["tx"]
        grid.bind("<Configure>", lambda e: self.after_idle(self._fit_btn_fonts), add="+")
        self._style_buttons()
        r = ctk.CTkFrame(c, fg_color="transparent")
        r.pack(fill="x", padx=8, pady=(4, 1))
        ctk.CTkCheckBox(r, text="Attendre fréquence libre", variable=self.v_waitfree, checkbox_width=14,
                        checkbox_height=14, corner_radius=3, border_width=2, font=ctk.CTkFont(size=10),
                        command=self.save_conf).pack(side="left")
        ctk.CTkButton(r, text="■", width=24, height=20, corner_radius=5, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, font=ctk.CTkFont(size=10), command=self.stop_tx).pack(side="right")
        # 0.25 : roue crantée : les fonctions plus rares, sans charger la colonne
        self.btn_gear = ctk.CTkButton(r, text="⚙", width=24, height=20, corner_radius=5, fg_color=C_CARD2,
                                      text_color=C_TEXT, hover_color=C_BORDER, font=ctk.CTkFont(size=12),
                                      command=self.gear_menu)
        self.btn_gear.pack(side="right", padx=(4, 0))
        self.v_dial = ctk.StringVar(value=self.conf.get("dial", "7,058"))
        self.btn_freq = ctk.CTkButton(r, text="", width=86, height=20, corner_radius=5, fg_color=C_CARD2,
                                      text_color=C_TEXT, hover_color=C_BORDER, font=ctk.CTkFont(size=10),
                                      command=self.freq_menu)
        self.btn_freq.pack(side="right", padx=4)
        self._freq_label()
        self.tx_bar = ctk.CTkProgressBar(c, height=5, progress_color=C_TX)
        self.tx_bar.set(0)
        self.tx_bar.pack(fill="x", padx=8, pady=(3, 6))

    def _fit_btn_fonts(self):
        """0.49.2 : police 10 pour un bouton dont le texte ne tient pas en 11 (sinon il serait coupé)."""
        import tkinter.font as tkfont
        for b in getattr(self, "btn", {}).values():
            try:
                lab = b._text_label
                w = b.winfo_width()
                if w <= 1 or lab is None:
                    continue
                f11 = tkfont.Font(root=self, font=(self._btn_fonts[0].cget("family"),
                                                   -abs(int(round(11 * b._get_widget_scaling()))), "bold"))
                need = f11.measure(b.cget("text")) + int(18 * b._get_widget_scaling())
                want = self._btn_fonts[1] if need > w else self._btn_fonts[0]
                if b.cget("font") is not want:
                    b.configure(font=want)
            except Exception:
                pass

    def _style_buttons(self):
        """Couleurs de la grille : ÉMISSION en rouge, boutons allumés en couleur d'accent."""
        on = {"ecoute": self.in_stream is not None, "txtinc": bool(self.v_txtinc.get()),
              "wave": getattr(self, "rec_wav", None) is not None}
        # 0.46.6 : redessin seulement si l'état change (avant : tous les boutons toutes les 2 s, 75 ms)
        sig = (tuple(sorted(on.items())), bool(self.conf.get("btn_3d")), tuple(self.btn), C_TX, C_ACCENT, C_CARD2)
        if sig == getattr(self, "_btn_sig", None):
            return
        self._btn_sig = sig
        lit = lambda c: tuple(look.shade(x, 0.3) for x in (c if isinstance(c, (list, tuple)) else (c, c)))
        for key, b in self.btn.items():                  # 0.49.1 : liseré clair de la couleur du bouton
            if key == "tx" and getattr(self, "tx_busy", False):
                continue                          # 0.49.5 : pendant l'envoi, couleurs de l'étape (_tx_btn_phase)
            if on.get(key):
                b.configure(fg_color=C_ACCENT, hover_color=C_ACCENT_H, text_color=C_ON_ACCENT,
                            border_color=lit(C_ACCENT), text={"ecoute": "Écoute ON"}.get(key, b.cget("text")))
            else:
                b.configure(fg_color=C_CARD2, hover_color=C_BORDER, text_color=C_TEXT, border_color=lit(C_CARD2),
                            text={"ecoute": "Écoute OFF"}.get(key, b.cget("text")))
        if self.conf.get("btn_3d"):
            self._shape_buttons(self.btn.values())

    def _btn_cls(self):
        """0.49.4 : bouton dessiné en relief (btn3d) quand « Boutons en relief (3D) » est coché."""
        if self.conf.get("btn_3d"):
            import btn3d
            return btn3d.Btn3D
        return ctk.CTkButton

    def _picture_tab(self, tab, text):
        # 0.29 : afficheur d'HFImage (GIF animés joués, zoom à la molette, édition à la souris en TX)
        fr = ctk.CTkFrame(tab, fg_color=C_PIC, corner_radius=10)
        fr.pack(fill="both", expand=True, padx=6, pady=(6, 4))
        pic = imageview.ImageView(fr, placeholder=text, width=PIC_W, height=PIC_H, bg=self._pic_bg())
        pic.pack(fill="both", expand=True, padx=8, pady=8)
        pic.default_text = text
        line = ctk.CTkLabel(tab, text=" ", anchor="w", font=ctk.CTkFont(size=13), text_color=C_TEXT,
                            fg_color=C_CARD2, corner_radius=8, height=30)
        line.pack(fill="x", padx=6, pady=(0, 6))
        return pic, line

    def _grid_tab(self, tab, folder):
        top = ctk.CTkFrame(tab, fg_color="transparent")
        top.pack(fill="x", padx=6)
        ctk.CTkButton(top, text="Ouvrir le dossier", width=130, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=lambda: self._open_path(folder)).pack(side="right")
        g = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        g.pack(fill="both", expand=True, padx=2, pady=4)
        g.folder = folder
        return g

    def _fill_grid(self, g):
        for w in g.winfo_children():
            w.destroy()
        files = self._list_images(g.folder)[:30]
        if not files:
            ctk.CTkLabel(g, text="Aucune image pour l'instant.", text_color=C_MUTED).grid(row=0, column=0, pady=30)
        cols = 4
        for i, path in enumerate(files):
            cell = ctk.CTkFrame(g, fg_color=C_CARD2, corner_radius=10)
            cell.grid(row=i // cols, column=i % cols, padx=6, pady=6)
            try:
                with Image.open(path) as src:     # 0.43.4 : fichier refermé (on peut l'effacer sous Windows)
                    src.draft("RGB", (336, 252))
                    im = src.convert("RGB")
                ci = ctk.CTkImage(im, im, size=fit(im, THUMB_W, THUMB_H))
            except Exception:
                ci = None
            bt = ctk.CTkButton(cell, text="", image=ci, width=THUMB_W + 4, height=THUMB_H + 4, fg_color="transparent",
                               hover_color=C_BORDER,
                               command=lambda q=path, f=g.folder: self._open_from_grid(q, f))
            bt.pack(padx=4, pady=(4, 0))
            if g.folder == RX_DIR:                # 0.24 : comme la galerie d'HFImage
                bt.bind("<Button-3>", lambda e, q=path: self._grid_menu(e, q))
            else:                                 # 0.39 : 30 dernières TX
                bt.bind("<Button-3>", lambda e, q=path, f=g.folder: self._grid_menu_tx(e, q, f))
            ctk.CTkLabel(cell, text="%s  ·  %s" % (os.path.basename(path).split("_")[0], time.strftime(
                "%d/%m %H:%M", time.localtime(os.path.getmtime(path)))), text_color=C_MUTED,
                font=ctk.CTkFont(size=11)).pack(pady=(0, 4))

    def _grid_menu(self, ev, path):
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Renvoyer cette image en TX", command=lambda: self.resend_image(path))   # 0.39
        m.add_separator()
        m.add_command(label="Répondre avec cette image", command=lambda: self.deco.set_pip(path))
        m.add_command(label="Ajouter cette image à mon image TX", command=lambda: self.deco.set_pip(path, add=True))
        m.add_separator()
        m.add_command(label="Afficher", command=lambda: self._open_from_grid(path, RX_DIR))
        m.add_command(label="Afficher dans l'onglet RX", command=lambda: self._show_in_rx(path))     # 0.47.8
        m.add_command(label="Copier l'image", command=lambda: self.copy_image(path))
        self._grid_menu_delete(m, path, RX_DIR)
        m.tk_popup(ev.x_root, ev.y_root)

    def _grid_menu_tx(self, ev, path, folder):
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Renvoyer cette image en TX", command=lambda: self.resend_image(path))
        m.add_separator()
        m.add_command(label="Afficher", command=lambda: self._open_from_grid(path, folder))
        m.add_command(label="Copier l'image", command=lambda: self.copy_image(path))           # 0.47.8
        self._grid_menu_delete(m, path, folder)
        m.tk_popup(ev.x_root, ev.y_root)

    # ------------------------------------------------- 0.43.4 : effacer des images des listes
    def _grid_menu_delete(self, m, path, folder):
        m.add_separator()
        m.add_command(label="Supprimer cette image", command=lambda: self.delete_image(path, folder))
        m.add_command(label="Vider la liste RX…" if folder == RX_DIR else "Vider la liste TX…",
                      command=lambda: self.delete_all_images(folder))

    def _grid_of(self, folder):
        return self.grid_rx if folder == RX_DIR else self.grid_tx

    def delete_image(self, path, folder):
        if not messagebox.askyesno("TxPix", tr("Supprimer {0} ?").format(os.path.basename(path)), parent=self):
            return
        try:
            os.remove(path)
            self.log(tr("Image supprimée : {0}").format(os.path.basename(path)))
        except OSError as e:
            self.log(tr("Impossible de supprimer {0} : {1}").format(os.path.basename(path), e))
        self._fill_grid(self._grid_of(folder))

    def delete_all_images(self, folder):
        files = self._list_images(folder)
        if not files:
            return
        q = tr("Supprimer les {0} images reçues ?") if folder == RX_DIR else tr("Supprimer les {0} images émises ?")
        if not messagebox.askyesno("TxPix", q.format(len(files)) + "\n\n" + tr("Cette action est définitive."),
                                   icon="warning", parent=self):
            return
        bad = 0
        for p in files:
            try:
                os.remove(p)
            except OSError:
                bad += 1
        self.log(tr("{0} image(s) supprimée(s)").format(len(files) - bad)
                 + ((" — " + tr("{0} impossible(s) (fichier ouvert ?)").format(bad)) if bad else ""))
        self._fill_grid(self._grid_of(folder))

    def resend_image(self, path):
        """0.39 : l'image (reçue ou déjà envoyée) devient l'image à émettre, entière et telle quelle
        (GIF animé compris) ; elle repartira sous notre indicatif."""
        if self.tx_busy:
            return
        self.load_image(path)
        self.log(tr("Image à renvoyer : {0}").format(os.path.basename(path)))

    def _open_from_grid(self, path, folder):
        """0.47.8 : un clic ouvre l'image dans une fenêtre, pour les RX comme pour les TX (F4GOP)."""
        self._open_path(path)

    def _show_in_rx(self, path):
        self._show_file(path)
        self.tabs.set("RX")

    # ------------------------------------------------- 0.47.8 : copier une image (presse-papiers)
    def copy_image(self, src):
        """src : chemin ou image PIL -> presse-papiers de Windows (à coller dans un autre programme)."""
        try:
            img = src
            if isinstance(src, str):
                with Image.open(src) as f:
                    img = f.convert("RGB")
            imgfmt.copy_to_clipboard(img)
            self.set_status(tr("Image copiée : collez-la où vous voulez (Ctrl+V)."))
        except Exception as e:
            messagebox.showerror("TxPix", tr("Copie impossible : {0}").format(e), parent=self)

    def copy_tx_image(self):
        try:
            img = self._prepare()[2]
        except Exception as e:
            messagebox.showerror("TxPix", str(e), parent=self)
            return
        self.copy_image(img.convert("RGB"))

    def _ctrl_c(self, ev):
        w = self.focus_get()
        if isinstance(w, (tk.Entry, tk.Text, ttk.Entry, ttk.Combobox, ttk.Treeview)):
            return None
        side = self._cmp_side if self.conf.get("compact") and self.cmp is not None else self.tabs.get()
        if side == "TX" and self.src_img is not None:
            self.copy_tx_image()
            return "break"
        if side == "RX" and self.current and os.path.exists(self.current):
            self.copy_image(self.current)
            return "break"
        return None

    @staticmethod
    def _list_images(folder):
        try:
            files = [os.path.join(folder, f) for f in os.listdir(folder)
                     if f.lower().endswith((".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff"))]
        except OSError:
            return []
        return sorted(files, key=os.path.getmtime, reverse=True)

    def _tab_changed(self):
        t = self.tabs.get()
        self._ensure_page(t)
        if t == "30 dernières RX":
            self._fill_grid(self.grid_rx)
        elif t == "30 dernières TX":
            self._fill_grid(self.grid_tx)

    # ------------------------------------------------------ stations entendues
    def _add_station(self, call, snr, path=None, kind="IMG"):
        st = self.stations.get(call, {})
        st.update(time=time.time(), snr=snr, dial=self._dial_text(), kind=kind)
        if path:
            st["path"] = path
        self.stations[call] = st
        self._fill_stations()

    def _st_sort_label(self):
        self.bt_stsort.configure(text="MHz" if self.conf.get("st_sort") == "freq" else "A-Z")

    def _toggle_st_sort(self):
        self.conf["st_sort"] = "alpha" if self.conf.get("st_sort") == "freq" else "freq"
        self._st_sort_label()
        self.save_conf()
        self._st_sig = None
        self._fill_stations()

    @staticmethod
    def _mhz(f):
        return "%.3f" % (f / 1e6) if f else "—"

    def _fill_stations(self, force=True):
        """0.36 : liste comme HFImage. Notre ligne en tête (connecté), puis toutes les stations par
        ordre alphabétique : ● en ligne (Internet, avec LEUR fréquence), ○ entendue par radio ;
        * = en émission ; IMG / TXT / OK = ce qu'on a reçu d'elle. Les lignes existantes sont
        gardées et seulement modifiées (0.23)."""
        now = time.time()
        on = {}
        for k, d in self.online.items():
            call = str(d.get("call") or k).upper()
            on[hframe.file_call(call)] = dict(d, call=call)
        heard = {hframe.file_call(c): (c, st) for c, st in self.stations.items()}
        me_call = (self.callsign() or "").upper()
        me = hframe.file_call(me_call) if me_call and self.net is not None and self.net.connected else ""
        others = sorted((set(on) | set(heard)) - {me, ""})
        if self.conf.get("st_sort") == "freq":    # 0.47.9 : ma fréquence d'abord, puis par fréquence
            mine = getattr(self, "rig_freq", None) or self._dial_hz()

            def khz(k):
                f = on[k].get("freq") if k in on else heard[k][1].get("hz")
                if not f and k not in on:
                    try:
                        f = float(str(heard[k][1].get("dial") or "").replace(",", ".")) * 1e6
                    except ValueError:
                        f = None
                return round(f / 1000) if f else None

            me_k = round(mine / 1000) if mine else None
            others.sort(key=lambda k: (0 if me_k is not None and khz(k) == me_k else 1,
                                       khz(k) if khz(k) is not None else 10 ** 9, k))
        keys = ([me] if me else []) + others
        names = {}
        for k in keys:
            names[k] = me_call if k == me else (on[k]["call"] if k in on else heard[k][0])
        cw = max([7] + [len(n) for n in names.values()])
        rows_data = []
        for k in keys[:120]:
            c = names[k]
            st = heard.get(k, (None, {}))[1]
            kind = st.get("kind") or ""
            if kind == "OK" and st.get("path"):
                kind = "IMG"
            tag = (" " + kind) if kind else ""
            if k == me:
                tx = self.on_air                  # 0.49.12 : rouge seulement PTT appuyé
                txt = "● %-*s%s%6s%s" % (cw, c, "*" if tx else " ", self._mhz(getattr(self, "rig_freq", None)
                                                                          or self._dial_hz()), "")
                col = C_TX if tx else C_TEXT
            elif k in on:
                d = on[k]
                tx = self._tx_live(d, now)
                txt = "● %-*s%s%6s%s" % (cw, c, "*" if tx else " ", self._mhz(d.get("freq")), tag)
                col = C_TX if tx else ("#6fa8ff" if kind == "IMG" else C_TEXT)
            else:
                old = now - st.get("time", 0) > 1800
                f = st.get("hz")
                txt = "○ %-*s %6s%s" % (cw, c, self._mhz(f) if f else (st.get("dial") or "").replace(",", "."), tag)
                col = "#7d8a7d" if old else ("#5a78b8" if kind == "IMG" else "#5f9a6a")
            rows_data.append((c, txt, col, st.get("path")))
        sig = tuple((t, col, p) for _, t, col, p in rows_data)
        n = len(keys) - (1 if me else 0)
        f = getattr(self, "rig_freq", None) or self._dial_hz()
        self._cfg(self.lb_st, text="Stations (%d)%s" % (n, (" - " + self._mhz(f)) if f else ""))
        if sig == self._st_sig:                      # rien n'a changé
            return
        self._st_sig = sig
        rows = self.__dict__.setdefault("_st_rows", [])
        for i, (call, txt, col, p) in enumerate(rows_data):
            if i >= len(rows):
                row = ctk.CTkButton(self.st_list, height=17, corner_radius=4, fg_color="transparent",
                                    hover_color=C_BORDER, anchor="w", text="",
                                    font=ctk.CTkFont(family="Consolas", size=11))
                row.pack(fill="x")
                rows.append(row)
            self._cfg(rows[i], text_color=col, text=txt)
            rows[i].configure(command=lambda c=call, p=p: self._station_click(c, p))
            rows[i].bind("<Button-3>", lambda e, c=call: self._station_menu(e, c))     # 0.43
        while len(rows) > len(rows_data):
            r = rows.pop()
            self.__dict__.get("_wcache", {}).pop(id(r), None)
            r.destroy()

    def _dial_hz(self):
        try:
            return int(round(float(self.v_dial.get().replace(",", ".")) * 1e6))
        except (ValueError, AttributeError):
            return None

    # ------------------------------------------------- 0.43 : sites des stations (comme HFImage)
    sites_bg = "#141a2a"

    def _my_site(self):
        """Adresse de notre image1 (Site web / Digi-Sites), annoncée dans la présence ; "" sinon."""
        if not self.conf.get("web_on") or not self.conf.get("web_url"):
            return ""
        try:
            return websync.txpix_url(self._web_cfg())      # 0.43.1 : txpix1 (pas image1, partagé avec HFImage)
        except Exception:
            return ""

    @_timed("Sites des stations")
    def show_sites(self):
        w = getattr(self, "sites_win", None)
        if w is not None and w.alive():
            w.show()                              # 0.44.3 : fenêtre gardée cachée
            return
        self.sites_win = sites.SitesWindow(self)
        self.sites_win.after(150, lambda: (self.sites_win.lift(), self.sites_win.focus_force()))

    def _translate_ui(self, w):
        pass                                      # TxPix traduit tout seul (lang.install)

    def _save_conf_file(self):
        self.save_conf()

    @staticmethod
    def is_blocked(call):
        return False

    def _label(self, call):
        n = self.opnames.get(hframe.file_call(call or ""), "")
        return "%s %s" % (call, n) if n else call

    def _distance_to(self, call):
        """km entre notre locator et la station (locator connu, sinon préfixe) ; None si inconnu."""
        try:
            a = hframe.locator_latlon(self.my_loc())
            k = hframe.file_call(call)
            loc = next((d.get("loc") for d in self.online.values()
                        if hframe.file_call(str(d.get("call") or "")) == k and d.get("loc")), None) or self.locs.get(k)
            b = hframe.locator_latlon(loc) if loc else prefixes.latlon(call)
            if not a or not b:
                return None
            la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
            h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
            return 6371.0 * 2 * math.asin(math.sqrt(h))
        except Exception:
            return None

    def _station_menu(self, ev, call):
        """Clic droit sur la liste Stations (comme HFImage)."""
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Carte des stations…", command=self.open_map)
        m.add_command(label="Sites des stations…", command=self.show_sites)
        d = next((x for x in self.online.values() if str(x.get("call") or "").upper() == (call or "")), None)
        f = (d or {}).get("freq")
        m.add_command(label="Aller sur la fréquence de cette station", state="normal" if f else "disabled",
                      command=lambda: self._dial_chosen(("%.3f" % (f / 1e6)).replace(".", ",")))
        m.add_separator()
        m.add_command(label="Vider la liste des stations", command=self._clear_stations)
        m.tk_popup(ev.x_root, ev.y_root)

    def _clear_stations(self):
        """Oublie les stations entendues par radio (les stations en ligne restent)."""
        self.stations.clear()
        self._st_sig = None
        self._fill_stations()
        self.log(tr("Liste des stations vidée"))

    def _station_click(self, call, path):
        """Clic sur une station : son détail dans le Journal (comme le double-clic d'HFImage) ;
        si on a reçu une image d'elle, elle s'affiche."""
        if path:
            self._show_file(path)
            self.tabs.set("RX")
        k = hframe.file_call(call)
        name = self.opnames.get(k) or (self.v_opname.get().strip() if k == hframe.file_call(
            self.callsign() or "#") else "")
        parts = [call + ((" " + name) if name else "")]
        d = next((x for x in self.online.values() if hframe.file_call(str(x.get("call") or "")) == k), None)
        if d:
            parts.append(tr("en ligne") + ((", %s MHz" % self._mhz(d["freq"])) if d.get("freq") else "")
                         + ((" — " + tr("en émission")) if self._tx_live(d) else ""))
        loc = (d or {}).get("loc") or self.locs.get(k)
        if loc:
            parts.append(loc)
        st = next((v for c, v in self.stations.items() if hframe.file_call(c) == k), None)
        if st:
            parts.append(tr("entendue à {0}").format(time.strftime("%H:%M", time.localtime(st["time"]))))
            if st.get("dial"):
                parts.append(st["dial"] + " MHz")
            if st.get("snr") is not None:
                parts.append("S/N %+.0f dB" % st["snr"])
            what = {"IMG": "image", "TXT": "message", "OK": "Rx OK"}.get(st.get("kind"))
            if st.get("path"):
                what = "image"
            if what:
                parts.append(tr(what))
        r = next((r for r in self.rxok if hframe.file_call(r["call"]) == k), None)
        if r:
            parts.append(tr("a reçu votre image") + " (%+d dB)" % r["snr"])
        self.log(" — ".join(parts))
        self.set_status(" — ".join(parts))
    def _net_card(self, p):
        c = card(p, "Internet : stations en ligne (comme EasyPal)", C_ACCENT)
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=14, pady=(4, 12))
        self.v_net = tk.BooleanVar(value=bool(self.conf.get("net_on", True)))
        ctk.CTkCheckBox(g, text="Me signaler et voir les stations qui ont TxPix ouvert", variable=self.v_net,
                        command=self._net_apply).grid(row=0, column=0, columnspan=5, sticky="w", pady=(0, 8))
        r1 = ctk.CTkFrame(g, fg_color="transparent")
        r1.grid(row=1, column=0, columnspan=5, sticky="w")
        ctk.CTkLabel(r1, text="Serveur", text_color=C_MUTED).pack(side="left")
        self.v_nethost = tk.StringVar(value=self.conf.get("net_host") or presence.DEFAULT_HOST)
        ctk.CTkEntry(r1, textvariable=self.v_nethost, width=220).pack(side="left", padx=(8, 18))
        ctk.CTkLabel(r1, text="Port", text_color=C_MUTED).pack(side="left")
        self.v_netport = tk.StringVar(value=str(self.conf.get("net_port") or presence.DEFAULT_PORT))
        ctk.CTkEntry(r1, textvariable=self.v_netport, width=70).pack(side="left", padx=8)
        ctk.CTkButton(r1, text="Appliquer", width=100, command=self._net_apply).pack(side="left", padx=10)
        self.lb_net = ctk.CTkLabel(g, text="", anchor="w", font=ctk.CTkFont(weight="bold"))
        self.lb_net.grid(row=2, column=0, columnspan=5, sticky="w", pady=(8, 0))
        ctk.CTkLabel(g, text="Partage seulement indicatif, locator, fréquence et état réception / émission "
                             "(serveurs MQTT publics). Toutes les stations doivent utiliser le même serveur.\n"
                             "Port 1883 bloqué par un pare-feu : TxPix essaie seul 8883, 8884 et 8000. "
                             "Une image bien reçue envoie aussi le Rx OK par Internet.",
                     text_color=C_MUTED, justify="left", anchor="w", font=ctk.CTkFont(size=11)).grid(
            row=3, column=0, columnspan=5, sticky="w", pady=(4, 0))
        self._net_label()
        return c

    def _net_apply(self):
        try:
            port = int(self.v_netport.get())
        except ValueError:
            port = presence.DEFAULT_PORT
        self.conf.update(net_on=bool(self.v_net.get()),
                         net_host=self.v_nethost.get().strip() or presence.DEFAULT_HOST, net_port=port)
        self.save_conf()
        self.net_start()

    def _net_info(self):
        f = getattr(self, "rig_freq", None)
        if not f:
            try:
                f = int(round(float(self.v_dial.get().replace(",", ".")) * 1e6))
            except (ValueError, AttributeError):
                f = None
        return dict(loc=self.my_loc(), freq=f, fc=int(self.v_fc.get()), state="TX" if self.on_air else "RX",
                    app="TxPix", ver=VERSION, name=self.v_opname.get().strip()[:16], txsite=self._my_site())

    def net_start(self):
        """(Re)lance la présence sur Internet selon les réglages."""
        diag.step("stations en ligne : connexion")
        old, self.net = self.net, None
        if old is not None:
            threading.Thread(target=old.stop, daemon=True).start()
        self.online.clear()
        self._fill_stations()
        if not self.conf.get("net_on", True) or not self.callsign():
            self._net_label()
            return
        try:
            import paho.mqtt.client  # noqa: F401
        except ImportError:
            self.log("Stations en ligne : module paho-mqtt absent.")
            return
        host, port = self.conf.get("net_host") or presence.DEFAULT_HOST, int(self.conf.get("net_port") or 1883)
        self.net = presence.MultiPresence(
            host, port,
            on_station=lambda k, d: self.ui(self._net_station, k, d),
            on_rxok=lambda d: self.ui(self._net_rxok, d),
            on_state=lambda ok, why: self.ui(self._net_label),
            log=lambda m: self.ui(self.log, m))
        self._net_last = None
        self.net.start(self.callsign(), self._net_info())
        self._net_label()
        if not getattr(self, "_net_tick_on", False):
            self._net_tick_on = True
            self.after(5000, self._net_tick)

    def _net_last_reset(self):
        self._net_last = None                     # republie (prénom changé)

    def _net_tick(self):
        """Toutes les 5 s : republie si la fréquence ou l'état change, et au moins chaque minute ;
        retire les stations qui ne se sont plus signalées depuis 5 min."""
        self.after(5000, self._net_tick)
        net = self.net
        now = time.time()
        if net is not None and net.connected:
            info = self._net_info()
            key = (info["freq"], info["state"], info["loc"], info["fc"], info["name"], info["txsite"])
            if key != getattr(self, "_net_last", None) or now - getattr(self, "_net_sent", 0) > 60:
                if key != getattr(self, "_net_last", None):
                    self.after_idle(self._fill_stations)      # notre ligne (fréquence, émission)
                self._net_last, self._net_sent = key, now
                threading.Thread(target=lambda: net.update(**info), daemon=True).start()
        old = [k for k, d in self.online.items() if now - float(d.get("seen") or 0) > presence.STALE_S]
        for k in old:
            del self.online[k]
        if old or any(d.get("state") == "TX" for d in self.online.values()):   # 0.49.12 : rouge trop long
            self._fill_stations()
            self._net_label()

    TX_MAX_S = 120             # 0.49.12 : une annonce sur l'air ne dure jamais 2 min

    def _tx_live(self, d, now=None):
        """0.49.12 : station vraiment en émission ? « TX » depuis plus de TX_MAX_S = ancienne version de
        TxPix qui se dit en émission pendant le dépôt ou l'attente de fréquence libre : ignoré."""
        if d.get("state") != "TX":
            return False
        now = time.time() if now is None else now
        return now - float(d.get("tx_since") or d.get("seen") or now) < self.TX_MAX_S

    def _net_push(self):
        """0.49.12 : republie tout de suite notre état (début et fin du PTT)."""
        net = self.net
        if net is not None and net.connected:
            info = self._net_info()
            self._net_last = (info["freq"], info["state"], info["loc"], info["fc"], info["name"], info["txsite"])
            self._net_sent = time.time()
            threading.Thread(target=lambda: net.update(**info), daemon=True).start()
        self._fill_stations()

    def _net_station(self, key, d):
        if d is None:
            self.online.pop(key, None)
        else:
            call = str(d.get("call") or key).upper()
            name = str(d.get("name") or "").strip()
            if name and self.opnames.get(hframe.file_call(call)) != name.title()[:16]:
                self.opnames[hframe.file_call(call)] = name.title()[:16]
                self.after_idle(self._fill_rxok)
            new = not any(str(x.get("call") or "").upper() == call for x in self.online.values())
            now = time.time()
            prev = self.online.get(key) or {}
            if d.get("state") == "TX":            # 0.49.12 : depuis quand en émission
                since = prev.get("tx_since") if prev.get("state") == "TX" else None
                d = dict(d, tx_since=since or now)
            d = dict(d, seen=now)
            self.online[key] = d
            if d.get("loc"):
                self._note_loc(call, d.get("loc"))
            if new:                               # 0.36 : comme HFImage
                f = d.get("freq")
                self.log("%s : %s%s%s" % (tr("En ligne"), call, (" (%s)" % d["loc"]) if d.get("loc") else "",
                                          (" — %.3f MHz" % (f / 1e6)).replace(".", ",") if f else ""))
        self._fill_stations()
        self._net_label()

    def _net_rxok(self, d):
        """Rx OK reçu par Internet : même traitement que par radio."""
        try:
            ok = dict(**{"from": str(d.get("from") or "?").upper(), "to": str(d.get("to") or ""),
                         "crc": int(d.get("id") or 0) & 0xFFFFFFFF,
                         "snr": int(d["report"]) if d.get("report") is not None else 0,
                         "loc": d.get("loc") or "", "net": True})
        except (TypeError, ValueError):
            return
        if ok["crc"] in self.sent_msgs:            # 0.44 : accusé d'un de mes messages
            self._got_text_ack(ok)
            return
        if ok["crc"] not in self.sent:
            return                                # image d'une autre station : rien à faire
        self._got_rxok(ok)

    def _net_show(self, call):
        d = next((d for d in self.online.values() if str(d.get("call")).upper() == call), None)
        if not d:
            return
        f = d.get("freq")
        self.set_status("%s %s : %s%s%s" % (call, tr("en ligne"),
                        ("%.3f MHz" % (f / 1e6)).replace(".", ",") if f else "?",
                        ("  ·  " + d["loc"]) if d.get("loc") else "",
                        ("  ·  " + tr("en émission")) if self._tx_live(d) else ""))

    def _net_label(self):
        net = self.net
        n = len(self.online)
        if net is None:
            txt, col = ("Désactivé" if not self.conf.get("net_on", True) else
                        "Indiquez votre indicatif (Réglages)" if not self.callsign() else "—"), C_MUTED
            self.pill_net.set("Hors ligne", C_OFF, "0")
        elif net.connected:
            srv = net.servers()
            txt = tr("Connecté — {0} station(s) en ligne").format(n)
            if len(srv) > 1:
                txt += "  (%d/%d %s)" % (sum(1 for _, ok in srv if ok), len(srv), tr("serveurs"))
            col = C_OK
            self.pill_net.set(tr("{0} en ligne").format(n), C_OK, str(n))
        else:
            txt, col = tr("Connexion à {0}…").format(net.host), C_WARN
            self.pill_net.set(tr("En ligne…"), C_WARN, "…")
        if hasattr(self, "lb_net"):
            self.lb_net.configure(text=txt, text_color=col)

    def current_crc(self):
        """0.44.7 : image dont on montre les Rx OK : la dernière envoyée (-1 : envoi en cours, liste
        vide) ; avant tout envoi depuis le lancement : celle du dernier Rx OK reçu."""
        c = self.last_sent_crc
        if c is None and self.rxok:
            c = self.rxok[0].get("crc")
        return c

    def _fill_rxok(self):
        """0.36 : comme HFImage : une ligne par station (dernier report), par ordre alphabétique,
        « INDICATIF  +18 dB  Prénom », en couleur selon le report (couleurs de la carte)."""
        last = {}
        cur = self.current_crc()                  # 0.44.7 : seulement l'image en cours (comme la carte)
        for ok in self.rxok:                      # du plus récent au plus ancien
            if ok.get("crc") == cur:
                last.setdefault(hframe.file_call(ok["call"]), ok)
        keys = sorted(last)
        rw = max([7] + [len(last[k]["call"]) for k in keys])
        for w in self.ok_list.winfo_children():
            w.destroy()
        for k in keys[:80]:
            ok = last[k]
            name = self.opnames.get(k, "")
            if len(name) > 10:
                name = name[:9] + "."
            ctk.CTkLabel(self.ok_list, height=17, text_color=rxokmap.snr_color(ok["snr"]), anchor="w",
                         font=ctk.CTkFont(family="Consolas", size=11),
                         text="%-*s %s%s" % (rw, ok["call"], ("%+d dB" % ok["snr"]).rjust(6),
                                             (" " + name) if name else "")).pack(fill="x")
        self.lb_okn.configure(text="Rx OK (%d)" % len(keys))
    def _dial_text(self):
        f = getattr(self, "rig_freq", None)
        if f:
            return ("%.3f" % (f / 1e6)).replace(".", ",")
        return self.v_dial.get()

    # ------------------------------------------------------------ fréquence
    def _dial_chosen(self, v, qsy=True):
        v = (v or "").strip().replace(".", ",")
        try:
            hz = int(round(float(v.replace(",", ".")) * 1e6))
        except ValueError:
            return
        vals = list(self.conf.get("dials") or DIALS)
        if v not in vals:
            vals.append(v)
            vals.sort(key=lambda x: float(x.replace(",", ".")))
            self.conf["dials"] = vals
        self.v_dial.set(v)
        self._freq_label()
        self.conf["dial"] = v
        self.save_conf()
        if not qsy or radio.rig_entry(self.radio_cfg["rig"])["kind"] == "none":
            return

        side = self.sideband_for(hz)

        def run():
            try:
                msg = ""
                with self.rig_lock:
                    r = self._rig_open()
                    if r is not None:
                        try:                      # 0.46.11 : fréquence ET bande latérale (DATA gardé)
                            r.qsy(hz, side)
                            m = r.mode()
                            msg = ", %s" % m if m else ""
                        except RuntimeError as e:
                            if "bande latérale" not in str(e):
                                raise
                            r.set_freq(hz)        # liaison qui ne change pas le mode
                            msg = " (%s)" % tr("mode inchangé")
                self.ui(self.log, "QSY : %s MHz%s" % (v, msg))
            except Exception as e:
                self.ui(self.log, "QSY impossible : %s" % e)
        threading.Thread(target=run, daemon=True).start()

    @staticmethod
    def sideband_for(hz):
        """0.46.11 : usage radioamateur : LSB sous 10 MHz, USB au-dessus ; 60 m (5,25-5,45 MHz) en USB."""
        if 5_250_000 <= hz <= 5_450_000:
            return "USB"
        return "LSB" if hz < 10_000_000 else "USB"

    def _rig_poll(self):
        """0.44.12 : S-mètre lu toutes les 0,5 s ; fréquence et mode toutes les 2 s (port CAT ménagé)."""
        n = 0
        while True:
            time.sleep(0.5)
            n += 1
            if radio.rig_entry(self.radio_cfg["rig"])["kind"] == "none":
                self.rig_freq = self.rig_mode = self.rig_smeter = None
                continue
            if self.tx_busy:                      # on garde la dernière fréquence lue, S-mètre figé
                continue
            full = n % 4 == 0 or self.rig_freq is None
            try:
                with self.rig_lock:
                    r = self._rig_open()
                    if full:
                        f = r.freq() if r is not None else None
                        try:
                            md = r.mode() if r is not None else None
                        except Exception:
                            md = None
                    sm = None
                    if r is not None and not self.tx_busy:
                        try:
                            sm = r.smeter()
                        except Exception:
                            sm = None
                if full:
                    self.rig_freq = f
                    self.rig_mode = md
                self.rig_smeter = sm
                self.sm_info = getattr(r, "sm_info", "") if r is not None else ""
                self.rig_err = None
            except Exception as e:
                self.rig_freq = self.rig_mode = self.rig_smeter = None
                self.rig_err = str(e)
                time.sleep(8)
            if full:
                self.ui(self._update_pills)

    def _sm_value(self, now):
        """0.44.12 : S-mètre affiché, comme une aiguille : monte tout de suite, redescend en ~1 s ;
        plus la correction réglée (Réglages → Poste radio)."""
        raw = self.rig_smeter
        if raw is None:
            self._sm_disp = None
            return None
        try:
            raw = raw + float(self.radio_cfg.get("sm_corr") or 0)
        except (TypeError, ValueError):
            pass
        d, t = getattr(self, "_sm_disp", None), getattr(self, "_sm_t", now)
        self._sm_t = now
        if d is None or raw >= d:
            d = raw
        else:
            d = raw + (d - raw) * math.exp(-(now - t) / 0.35)
        self._sm_disp = d
        return d

    def _sm_click(self, _e=None):
        """0.44.12 : clic sur le S-mètre : comment il a été lu (journal)."""
        info = getattr(self, "sm_info", "") or tr("pas de S-mètre lu par le CAT")
        d = getattr(self, "_sm_disp", None)
        corr = self.radio_cfg.get("sm_corr") or 0
        self.log(tr("S-mètre : {0}").format(info) + ((" ; " + tr("correction {0:+g} dB").format(float(corr)))
                                                     if corr else "") +
                 (" -> %s" % radio.s_text(d) if d is not None else ""))

    # -------------------------------------------------------- page simulation
    def _page_sim(self, parent):
        p = ctk.CTkFrame(parent, fg_color="transparent")
        g = ctk.CTkFrame(p, fg_color="transparent")
        g.pack(fill="x", padx=18, pady=10)
        ctk.CTkLabel(g, text="Canal", text_color=C_MUTED).grid(row=0, column=0, sticky="w", pady=6)
        ctk.CTkOptionMenu(g, values=[tr(c) for c in channel.CHANNELS], variable=self.v_chan, width=220).grid(
            row=0, column=1, sticky="w", padx=12)
        ctk.CTkLabel(g, text="SNR (dB / 2500 Hz)", text_color=C_MUTED).grid(row=1, column=0, sticky="w", pady=6)
        self.lb_snr = ctk.CTkLabel(g, text="+3 dB", width=60)
        ctk.CTkSlider(g, from_=-15, to=20, number_of_steps=35, width=260,
                      command=lambda v: (self.v_snr.set(int(round(v))),
                                         self.lb_snr.configure(text="%+d dB" % int(round(v))))).grid(
            row=1, column=1, sticky="w", padx=12)
        g.grid_slaves(row=1, column=1)[0].set(3)
        ctk.CTkLabel(g, text="(dans 2500 Hz, comme WSJT-X)", text_color=C_MUTED,
                     font=ctk.CTkFont(size=11)).grid(row=1, column=3, sticky="w")
        self.lb_snr.grid(row=1, column=2)
        ctk.CTkLabel(g, text="Décalage de fréquence", text_color=C_MUTED).grid(row=2, column=0, sticky="w", pady=6)
        self.lb_foff = ctk.CTkLabel(g, text="+40 Hz", width=60)
        sl = ctk.CTkSlider(g, from_=-180, to=180, number_of_steps=72, width=260,
                           command=lambda v: (self.v_foff.set(int(round(v))),
                                              self.lb_foff.configure(text="%+d Hz" % int(round(v)))))
        sl.grid(row=2, column=1, sticky="w", padx=12)
        sl.set(40)
        self.lb_foff.grid(row=2, column=2)
        bf = ctk.CTkFrame(p, fg_color="transparent")
        bf.pack(anchor="w", padx=18, pady=8)
        ctk.CTkButton(bf, text="∿  Simuler l'annonce", height=38, width=220, command=self.simulate).pack(side="left")
        ctk.CTkButton(bf, text="✓  Simuler un Rx OK reçu", height=38, width=220, fg_color=C_OK,
                      hover_color=C_OK, command=self.simulate_rxok).pack(side="left", padx=10)
        ctk.CTkLabel(p, text=tr("La trame d'annonce de l'image choisie (onglet TX) passe dans un canal HF simulé.\n"
                                "Si l'image a déjà été envoyée sur le serveur, elle est téléchargée et vérifiée comme\n"
                                "une vraie réception ; sinon elle est prise sur le PC (pas d'envoi FTP)."),
                     text_color=C_MUTED, justify="left").pack(anchor="w", padx=18, pady=6)
        return p

    # --------------------------------------------------------- page réglages
    def _page_settings(self, parent):
        """Onglet Réglages d'un coup (premier clic avant la préparation en arrière-plan)."""
        g = self._page_settings_steps(parent)
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value

    def _page_settings_steps(self, parent):
        """0.44.4 : l'onglet Réglages par morceaux (yield entre les cartes) : il est préparé en
        arrière-plan après l'ouverture, sans bloquer l'affichage."""
        p = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        p.grid_columnconfigure((0, 1), weight=1, uniform="s")

        st = card(p, "Station", C_ACCENT)
        st.grid(row=0, column=0, sticky="nsew", padx=(0, 7), pady=(0, 14))
        g = ctk.CTkFrame(st, fg_color="transparent")
        g.pack(fill="x", padx=14, pady=(4, 14))
        ctk.CTkLabel(g, text="Indicatif", text_color=C_MUTED).grid(row=0, column=0, sticky="w", pady=6)
        e = ctk.CTkEntry(g, textvariable=self.v_call, width=140)
        e.grid(row=0, column=1, sticky="w", padx=12)
        e.bind("<FocusOut>", lambda ev: (self.save_conf(), self._update_pills()))
        ctk.CTkLabel(g, text="Prénom", text_color=C_MUTED).grid(row=1, column=0, sticky="w", pady=6)   # 0.36
        en = ctk.CTkEntry(g, textvariable=self.v_opname, width=140)
        en.grid(row=1, column=1, sticky="w", padx=12)
        en.bind("<FocusOut>", lambda ev: (self.save_conf(), self._net_last_reset()))
        ctk.CTkLabel(g, text="Fréquence centrale", text_color=C_MUTED).grid(row=2, column=0, sticky="w", pady=6)
        ff = ctk.CTkFrame(g, fg_color="transparent")
        ff.grid(row=2, column=1, columnspan=2, sticky="w", padx=12)
        fs = ctk.CTkSlider(ff, from_=800, to=2200, number_of_steps=28, width=130, command=self._fc_moved)
        fs.pack(side="left")
        fs.set(self.v_fc.get())
        self.fc_slider = fs
        self.lb_fc = ctk.CTkLabel(ff, text="%d Hz" % self.v_fc.get(), width=64)
        self.lb_fc.pack(side="left", padx=(8, 0))
        fr = ctk.CTkFrame(g, fg_color="transparent")             # 0.41
        fr.grid(row=3, column=1, columnspan=2, sticky="w", padx=12, pady=(0, 4))
        ctk.CTkButton(fr, text="1500 Hz", width=80, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      command=self.fc_default).pack(side="left")
        self.v_keepfc = tk.BooleanVar(value=bool(self.conf.get("keep_fc", False)))
        ctk.CTkCheckBox(fr, text="Garder au prochain lancement", variable=self.v_keepfc, checkbox_width=16,
                        checkbox_height=16, font=ctk.CTkFont(size=11),
                        command=lambda: (self.conf.update(keep_fc=bool(self.v_keepfc.get())), self.save_conf())
                        ).pack(side="left", padx=10)
        yield
        ctk.CTkLabel(g, text="Locator", text_color=C_MUTED).grid(row=8, column=0, sticky="w", pady=6)
        el = ctk.CTkEntry(g, textvariable=self.v_loc, width=100)
        el.grid(row=8, column=1, sticky="w", padx=12)
        el.bind("<FocusOut>", lambda ev: self.save_conf())
        ctk.CTkLabel(g, text="Contraste de la cascade", text_color=C_MUTED).grid(row=12, column=0, sticky="w", pady=6)
        wfc = ["Faible", "Normal", "Fort"]
        ctk.CTkSegmentedButton(g, values=[tr(x) for x in wfc], variable=self.v_wfc,
                               command=lambda v: (self.conf.update(wf_contrast=lang.back(v, wfc)), self.save_conf(),
                                                  self._draw_wf())).grid(row=12, column=1, sticky="w", padx=12)
        bl = ctk.CTkFrame(g, fg_color="transparent")
        bl.grid(row=14, column=1, sticky="w", padx=12, pady=6)
        ctk.CTkButton(bl, text="Disposition d'origine", width=160, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self.reset_layout).pack(side="left")
        ctk.CTkButton(bl, text="Enregistrer la disposition", width=180, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self.save_layout_now).pack(side="left", padx=(8, 0))
        ctk.CTkSwitch(g, text="Traduire les messages reçus", variable=self.v_mtr,
                      command=lambda: (self.conf.update(msg_translate=bool(self.v_mtr.get())), self.save_conf())
                      ).grid(row=16, column=1, sticky="w", padx=12, pady=(0, 6))
        self.v_confclose = tk.BooleanVar(value=bool(self.conf.get("confirm_close", True)))
        ctk.CTkSwitch(g, text="Demander avant de fermer", variable=self.v_confclose,
                      command=lambda: (self.conf.update(confirm_close=bool(self.v_confclose.get())),
                                       self.save_conf())).grid(row=18, column=1, sticky="w", padx=12, pady=(0, 6))
        yield
        ctk.CTkLabel(g, text="Annonce répétée", text_color=C_MUTED).grid(row=10, column=0, sticky="w", pady=6)
        ctk.CTkSegmentedButton(g, values=["1×", "2×", "3×"], variable=self.v_rep,
                               command=lambda v: self._update_preview()).grid(row=10, column=1, sticky="w", padx=12)
        # 0.47.11 : ID en CW, écrit dans la cascade, ou les deux (demande de W0TTP)
        ctk.CTkLabel(g, text="Bouton ID", text_color=C_MUTED).grid(row=11, column=0, sticky="w", pady=6)
        _idv = ("cw", "wf", "both")
        _idl = [tr("CW"), tr("Cascade"), tr("Les deux")]
        self.v_idmode = tk.StringVar(value=_idl[_idv.index(self.conf.get("id_mode", "cw"))
                                                 if self.conf.get("id_mode", "cw") in _idv else 0])

        def _set_id(v):
            self.conf["id_mode"] = _idv[_idl.index(v)] if v in _idl else "cw"
            self.save_conf()
        ctk.CTkSegmentedButton(g, values=_idl, variable=self.v_idmode, command=_set_id).grid(
            row=11, column=1, sticky="w", padx=12)
        ctk.CTkLabel(g, text="Qualité JPEG", text_color=C_MUTED).grid(row=6, column=0, sticky="w", pady=6)
        ctk.CTkOptionMenu(g, values=QUALITIES, variable=self.v_qual, width=80,
                          command=lambda v: self._update_preview()).grid(row=6, column=1, sticky="w", padx=12)
        ctk.CTkLabel(g, text="Sombre / clair", text_color=C_MUTED).grid(row=4, column=0, sticky="w", pady=6)
        sb = ctk.CTkSegmentedButton(g, values=[tr("Sombre"), tr("Clair")], variable=self.v_app,
                                    command=lambda v: self._appearance(lang.back(v, ("Sombre", "Clair"))))
        sb.grid(row=4, column=1, sticky="w", padx=12)
        ctk.CTkButton(g, text="Ma station (infos sur les images)…", fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self.trafic_dialog).grid(row=20, column=1, sticky="w",
                                                                            padx=12, pady=(4, 6))   # 0.44.8
        if self.look_name != look.TXPIX:
            sb.configure(state="disabled")         # l'ambiance choisie décide (Réglages → Apparence)

        yield
        au = card(p, "Carte son", C_ACCENT)
        au.grid(row=0, column=1, sticky="nsew", padx=(7, 0), pady=(0, 14))
        g = ctk.CTkFrame(au, fg_color="transparent")
        g.pack(fill="x", padx=14, pady=(4, 14))
        outs, ins = self._dev_lists
        ctk.CTkLabel(g, text="Sortie vers le poste", text_color=C_MUTED).grid(row=0, column=0, sticky="w", pady=6)
        self.om_out = ctk.CTkOptionMenu(g, values=outs or ["(aucune)"], variable=self.v_out, width=300,
                                        dynamic_resizing=False, command=lambda v: self._dev_chosen("out", v))
        self.om_out.grid(row=0, column=1, sticky="w", padx=12)
        ctk.CTkLabel(g, text="Entrée depuis le poste", text_color=C_MUTED).grid(row=1, column=0, sticky="w", pady=6)
        self.om_in = ctk.CTkOptionMenu(g, values=ins or ["(aucune)"], variable=self.v_in, width=300,
                                       dynamic_resizing=False, command=lambda v: self._dev_chosen("in", v))
        self.om_in.grid(row=1, column=1, sticky="w", padx=12)
        yield
        ctk.CTkLabel(g, text="Niveau d'émission", text_color=C_MUTED).grid(row=2, column=0, sticky="w", pady=6)
        ctk.CTkSlider(g, from_=0.02, to=0.9, variable=self.v_lvl, width=300,
                      command=lambda v: self.save_conf()).grid(row=2, column=1, sticky="w", padx=12)
        # 0.37 : comme HFImage
        bf = ctk.CTkFrame(g, fg_color="transparent")
        bf.grid(row=3, column=1, sticky="w", padx=12, pady=(2, 0))
        ctk.CTkButton(bf, text="Actualiser", width=100, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      command=self.rescan_audio).pack(side="left")
        ctk.CTkButton(bf, text="Tester la sortie (1 kHz)", width=170, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self.test_audio).pack(side="left", padx=8)
        self.v_allapi = tk.BooleanVar(value=bool(self.conf.get("audio_all_apis", False)))      # 0.41
        ctk.CTkCheckBox(g, text="Afficher tous les pilotes", variable=self.v_allapi,
                        checkbox_width=16, checkbox_height=16, font=ctk.CTkFont(size=11),
                        command=lambda: (self.conf.update(audio_all_apis=bool(self.v_allapi.get())),
                                         self.rescan_audio())).grid(row=9, column=1, sticky="w", padx=12, pady=(6, 2))
        ctk.CTkLabel(g, text="Kenwood : « Haut-parleurs (USB Audio CODEC) » et\n"
                             "« Microphone (USB Audio CODEC) », de préférence en [MME].\n"
                             "Réglez le niveau pour que l'ALC ne bouge pas.",
                     text_color=C_MUTED, justify="left", font=ctk.CTkFont(size=11), wraplength=300).grid(
            row=4, column=1, sticky="w", padx=12, pady=(4, 2))
        self.v_qrm = tk.BooleanVar(value=bool(self.conf.get("qrm_filter", True)))
        ctk.CTkCheckBox(g, text="Coupe-QRM à la réception (porteuses, CW, RTTY, signaux voisins)",
                        variable=self.v_qrm, command=self._qrm_toggled).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(6, 4))
        ctk.CTkSwitch(g, text="Écoute automatique au lancement", variable=self.v_auto,
                      command=self.save_conf).grid(row=6, column=1, sticky="w", padx=12, pady=6)
        ctk.CTkSwitch(g, text="Envoyer le Rx OK automatiquement", variable=self.v_autook,
                      command=self.save_conf).grid(row=7, column=1, sticky="w", padx=12, pady=(6, 0))
        ctk.CTkLabel(g, text="émission sans opérateur : vérifiez que c'est autorisé chez vous",
                     text_color=C_WARN, font=ctk.CTkFont(size=11), wraplength=300, justify="left").grid(
            row=8, column=1, sticky="w", padx=12)

        yield
        rg = card(p, "Poste radio (CAT / PTT)", C_ACCENT)
        rg.grid(row=1, column=0, sticky="nsew", padx=(0, 7))
        self.lb_radio = ctk.CTkLabel(rg, text="", text_color=C_MUTED, justify="left", wraplength=420)
        self.lb_radio.pack(anchor="w", padx=14, pady=4)
        ctk.CTkButton(rg, text="Régler le poste radio…", command=self.radio_dialog).pack(
            anchor="w", padx=14, pady=(4, 14))

        yield
        sv = card(p, "Serveur hybride (FTP)", C_ACCENT)
        sv.grid(row=1, column=1, sticky="nsew", padx=(7, 0))
        self.lb_srv = ctk.CTkLabel(sv, text="", text_color=C_MUTED, justify="left", wraplength=420)
        self.lb_srv.pack(anchor="w", padx=14, pady=4)
        ctk.CTkButton(sv, text="Régler le serveur…", command=self.server_dialog).pack(
            anchor="w", padx=14, pady=(4, 14))

        yield
        lk = yield from self._look_card_steps(p)
        lk.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        yield

        wb = card(p, "Site web / Digi-Sites", C_ACCENT)
        wb.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        self.lb_web = ctk.CTkLabel(wb, text="", text_color=C_MUTED, justify="left", wraplength=860)
        self.lb_web.pack(anchor="w", padx=14, pady=4)
        ctk.CTkButton(wb, text="Site web / Digi-Sites…", command=self.web_dialog).pack(
            anchor="w", padx=14, pady=(4, 14))
        self._web_label()

        yield
        self._net_card(p).grid(row=4, column=0, columnspan=2, sticky="ew", pady=(14, 0))   # 0.35
        yield

        dd = card(p, "Dossier de TxPix et mises à jour", C_ACCENT)
        dd.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        g = ctk.CTkFrame(dd, fg_color="transparent")
        g.pack(fill="x", padx=14, pady=(4, 0))
        ctk.CTkLabel(g, text="Dossier", text_color=C_MUTED).grid(row=0, column=0, sticky="w")
        self.lb_datadir = ctk.CTkLabel(g, text=DATA_DIR, anchor="w")
        self.lb_datadir.grid(row=0, column=1, sticky="w", padx=12)
        bf = ctk.CTkFrame(g, fg_color="transparent")
        bf.grid(row=1, column=1, sticky="w", padx=12, pady=(2, 6))
        ctk.CTkButton(bf, text="Ouvrir", width=90, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      command=lambda: self._open_path(DATA_DIR)).pack(side="left")
        ctk.CTkButton(bf, text="Changer…", width=110, command=self.change_data_dir).pack(side="left", padx=8)
        ctk.CTkLabel(g, text="images reçues et envoyées, journal des stations, fichiers WAV",
                     text_color=C_MUTED, font=ctk.CTkFont(size=11)).grid(row=2, column=1, sticky="w", padx=12)
        ctk.CTkSwitch(g, text="Rechercher les mises à jour au lancement", variable=self.v_updchk,
                      command=lambda: (self.conf.update(update_check=bool(self.v_updchk.get())), self.save_conf())
                      ).grid(row=3, column=1, sticky="w", padx=12, pady=(10, 4))
        ctk.CTkButton(g, text="Rechercher maintenant", width=180, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=lambda: self.check_update(quiet=False)).grid(
            row=4, column=1, sticky="w", padx=12, pady=(2, 14))

        yield
        ab = card(p, "À propos", C_ACCENT)
        ab.grid(row=6, column=0, columnspan=2, sticky="ew", pady=14)
        ctk.CTkLabel(ab, text="TxPix F4GOP  v%s  ·  %s  ·  f4gop.denis@gmail.com\n%s\n%s" % (
                         VERSION, tr("licence GNU GPL v3"),
                         tr("Écrit par F4GOP avec l'aide d'une intelligence artificielle (Claude, Anthropic)."),
                         tr("Poste radio et envoi FTP : modules d'HFImage F4GOP.")),
                     text_color=C_MUTED, justify="left").pack(anchor="w", padx=14, pady=(4, 14))
        return p

    # ------------------------------------------- apparence (police, ambiance), comme HFImage
    def _look_card(self, p):
        """Carte Apparence d'un coup."""
        g = self._look_card_steps(p)
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value

    def _look_card_steps(self, p):
        """0.44.4 : par morceaux (préparation de Réglages en arrière-plan)."""
        lk = card(p, "Apparence", C_ACCENT)
        g = ctk.CTkFrame(lk, fg_color="transparent")
        g.pack(fill="x", padx=14, pady=(4, 12))
        lab = lambda r, t: ctk.CTkLabel(g, text=t, text_color=C_MUTED).grid(row=r, column=0, sticky="w", pady=4)
        c = self.conf
        lab(0, "Police")
        f0 = c.get("font_family") or look.FONTS[0]
        self.v_font = ctk.StringVar(value=f0 if f0 in look.FONTS else look.FONTS[0])
        ctk.CTkOptionMenu(g, values=look.FONTS, variable=self.v_font, width=170,
                          command=lambda v: self._look_changed(font_family=v)).grid(row=0, column=1, sticky="w",
                                                                                     padx=12)
        r0 = ctk.CTkFrame(g, fg_color="transparent")
        r0.grid(row=0, column=2, sticky="w")
        ctk.CTkLabel(r0, text="Taille", text_color=C_MUTED).pack(side="left", padx=(0, 6))
        self.v_fsize = ctk.StringVar(value=str(c.get("font_size") or look.BASE_SIZE))
        ctk.CTkOptionMenu(r0, values=look.SIZES, variable=self.v_fsize, width=64,
                          command=lambda v: self._look_changed(font_size=v)).pack(side="left")
        self.v_fbold = tk.BooleanVar(value=bool(c.get("font_bold")))
        ctk.CTkCheckBox(r0, text="Gras", variable=self.v_fbold,
                        command=lambda: self._look_changed(font_bold=bool(self.v_fbold.get()))).pack(
            side="left", padx=12)
        yield
        lab(1, "Couleur du texte")
        r1 = ctk.CTkFrame(g, fg_color="transparent")
        r1.grid(row=1, column=1, columnspan=2, sticky="w", padx=12)
        self.sw_text = ctk.CTkLabel(r1, text="", width=44, height=20, corner_radius=4)
        self.sw_text.pack(side="left")
        ctk.CTkButton(r1, text="Choisir…", width=90, command=self._pick_text_color).pack(side="left", padx=6)
        ctk.CTkButton(r1, text="Couleur du thème", width=130,
                      command=lambda: self._look_changed(text_color="")).pack(side="left")
        yield
        lab(2, "Ambiance")
        r2 = ctk.CTkFrame(g, fg_color="transparent")
        r2.grid(row=2, column=1, columnspan=2, sticky="w", padx=12)
        a0 = c.get("ambiance") or look.TXPIX
        self.v_amb = ctk.StringVar(value=a0 if a0 in look.AMBIANCES else look.TXPIX)
        ctk.CTkOptionMenu(r2, values=look.AMBIANCES, variable=self.v_amb, width=170,
                          command=lambda v: self._look_changed(ambiance=v)).pack(side="left")
        ctk.CTkButton(r2, text="Couleur…", width=90, command=self._pick_amb_color).pack(side="left", padx=6)
        self.lb_season = ctk.CTkLabel(r2, text="", text_color=C_WARN)
        self.lb_season.pack(side="left", padx=6)
        yield
        self.v_season = tk.BooleanVar(value=bool(c.get("season_theme")))
        self.v_round = tk.BooleanVar(value=bool(c.get("round_btn", True)))
        self.v_btn3d = tk.BooleanVar(value=bool(c.get("btn_3d")))
        for r, (t, var, key) in enumerate((("Thème selon la saison (Halloween, Noël)", self.v_season, "season_theme"),
                                           ("Boutons arrondis", self.v_round, "round_btn"),
                                           ("Boutons en relief (3D)", self.v_btn3d, "btn_3d")), start=3):
            ctk.CTkCheckBox(g, text=t, variable=var, command=lambda k=key, v=var: self._look_check(k, v)).grid(
                row=r, column=1, columnspan=2, sticky="w", padx=12, pady=2)
        self.btn_apply = ctk.CTkButton(g, text="Appliquer maintenant (relance)", width=220,
                                       command=self.restart_app)
        self.btn_apply.grid(row=6, column=1, columnspan=2, sticky="w", padx=12, pady=(8, 0))
        self.btn_apply.grid_remove()
        ctk.CTkLabel(g, text="Les changements d'apparence redessinent la fenêtre : TxPix se relance "
                             "(2 à 3 secondes, l'écoute reprend toute seule).",
                     text_color=C_MUTED, font=ctk.CTkFont(size=11)).grid(row=7, column=1, columnspan=2,
                                                                       sticky="w", padx=12, pady=(4, 0))
        # 0.31 : langue de l'interface (comme HFImage)
        lab(8, "Langue")
        names = list(lang.LANGS.values())
        self.v_lang = ctk.StringVar(value=lang.LANGS.get(self.conf.get("lang"), "Français"))
        ctk.CTkOptionMenu(g, values=names, variable=self.v_lang, width=170,
                          command=self._lang_changed).grid(row=8, column=1, sticky="w", padx=12, pady=(10, 0))
        ctk.CTkLabel(g, text="Traductions écrites avec l'aide d'une IA : corrections bienvenues (f4gop.denis@gmail.com).",
                     text_color=C_MUTED, font=ctk.CTkFont(size=11)).grid(row=9, column=1, columnspan=2,
                                                                       sticky="w", padx=12, pady=(2, 0))
        # 0.48.12 : grands caractères (tout grandit : textes, boutons, listes)
        lab(10, "Taille de l'affichage")
        sizes = [(1.0, tr("Normale")), (1.15, tr("Grande (115 %)")), (1.3, tr("Très grande (130 %)"))]
        cur = float(c.get("ui_scale") or 1.0)
        self.v_uiscale = ctk.StringVar(value=min(sizes, key=lambda z: abs(z[0] - cur))[1])
        ctk.CTkOptionMenu(g, values=[z[1] for z in sizes], variable=self.v_uiscale, width=170,
                          command=lambda v: self._look_changed(
                              ui_scale=next(z[0] for z in sizes if z[1] == v))).grid(
            row=10, column=1, sticky="w", padx=12, pady=(10, 0))
        ctk.CTkLabel(g, text=tr("Pour mieux lire : textes, boutons et listes grandissent. Agrandissez aussi la "
                                "fenêtre (ou plein écran)."),
                     text_color=C_MUTED, font=ctk.CTkFont(size=11)).grid(row=11, column=1, columnspan=2,
                                                                       sticky="w", padx=12, pady=(2, 0))
        self._look_show()
        return lk

    def _lang_changed(self, name):
        code = next((k for k, v in lang.LANGS.items() if v == name), "fr")
        if code == self.conf.get("lang"):
            return
        self.conf["lang"] = code
        self.save_conf()
        if messagebox.askyesno("TxPix", "Appliquer la nouvelle langue maintenant ?\n\nTxPix va se relancer "
                                        "(2 à 3 secondes).", parent=self):
            self.restart_app()

    def _look_show(self):
        tc = self.conf.get("text_color")
        self.sw_text.configure(fg_color=tc or "transparent", text="" if tc else "thème",
                               text_color=C_MUTED)
        now = look.ambiance(self.conf)
        if self.conf.get("season_theme") and now != (self.conf.get("ambiance") or look.TXPIX):
            self.lb_season.configure(text="en ce moment : %s (saison)" % now)
        else:
            self.lb_season.configure(text="")

    def _look_check(self, key, var):
        kw = {key: bool(var.get())}
        if key == "btn_3d" and var.get() and not self.v_round.get():
            self.v_round.set(True)                 # le relief va avec les coins arrondis
            kw["round_btn"] = True
        self._look_changed(**kw)

    def _pick_text_color(self):
        from tkinter import colorchooser
        c = colorchooser.askcolor(color=self.conf.get("text_color") or C_TEXT[1], parent=self,
                                  title="Couleur du texte")
        if c and c[1]:
            self._look_changed(text_color=c[1])

    def _pick_amb_color(self):
        from tkinter import colorchooser
        c = colorchooser.askcolor(color=self.conf.get("modern_color") or look.MODERN_CUSTOM_DEFAULT, parent=self,
                                  title="Couleur de l'ambiance")
        if c and c[1]:
            self.v_amb.set(look.MODERN_CUSTOM)
            self._look_changed(modern_color=c[1], ambiance=look.MODERN_CUSTOM)

    def _look_changed(self, **kw):
        self.conf.update(kw)
        self.save_conf()
        self._look_show()
        self.btn_apply.grid()
        if getattr(self, "_look_asked", False):
            return
        self._look_asked = True
        if messagebox.askyesno("TxPix", "Appliquer la nouvelle apparence maintenant ?\n\n"
                                          "TxPix va se relancer (2 à 3 secondes) ; l'écoute reprend toute seule.\n"
                                          "Sinon : bouton « Appliquer maintenant », ou au prochain lancement.",
                               parent=self):
            self.restart_app()

    # ------------------------------------------------- 0.33 : dossier de travail au choix
    def _setup_data_dir(self):
        """Premier lancement : Documents\\TxPix ou un autre dossier au choix. Le contenu de l'ancien
        dossier (C:\\Users\\<nom>\\TxPix, avant la 0.33) est repris. -> message pour le journal."""
        d = self.conf.get("data_dir")
        if d and datadir.writable(d):
            set_data_dir(d)
            return None
        if d:                                     # dossier choisi devenu inaccessible (clé USB…)
            msg = tr("Dossier de TxPix inaccessible : {0}").format(d)
            messagebox.showwarning("TxPix", msg + "\n\n" + tr("Choisissez un autre dossier."))
        self.withdraw()
        new = self._ask_data_dir()
        self.deiconify()
        how, n = datadir.take_over(datadir.OLD_DIR, new)
        os.makedirs(new, exist_ok=True)
        set_data_dir(new)
        self.conf["data_dir"] = new
        self.save_conf()
        if how == "moved":
            return tr("Dossier de TxPix déplacé dans {0}").format(new)
        if how == "copied":
            return tr("Fichiers de {0} recopiés dans {1}").format(datadir.OLD_DIR, new)
        return None

    def _ask_data_dir(self):
        """Petite fenêtre : Documents\\TxPix (recommandé) ou autre dossier. -> chemin choisi."""
        dflt = datadir.default_dir()
        if os.environ.get("TXPIX_NODIALOG"):      # autotest de la fabrication : pas de question
            return dflt
        w = ctk.CTkToplevel(self, fg_color=C_BG)
        w.title("TxPix F4GOP  v%s" % VERSION)
        w.resizable(False, False)
        res = {"path": dflt}
        v = tk.StringVar(value="doc")
        other = tk.StringVar(value="")
        ctk.CTkLabel(w, text="Bienvenue dans TxPix", font=ctk.CTkFont(size=18, weight="bold"),
                     text_color=C_ACCENT).pack(anchor="w", padx=20, pady=(18, 4))
        ctk.CTkLabel(w, text="Où TxPix doit-il ranger ses images, son journal des stations et ses fichiers WAV ?",
                     justify="left").pack(anchor="w", padx=20, pady=(0, 10))
        f = ctk.CTkFrame(w, fg_color=C_CARD, corner_radius=10)
        f.pack(fill="x", padx=20)
        ctk.CTkRadioButton(f, text="Dans Documents (recommandé)", variable=v, value="doc").grid(
            row=0, column=0, columnspan=2, sticky="w", padx=14, pady=(12, 0))
        ctk.CTkLabel(f, text=dflt, text_color=C_MUTED).grid(row=1, column=0, columnspan=2, sticky="w", padx=44)
        ctk.CTkRadioButton(f, text="Autre dossier :", variable=v, value="other").grid(
            row=2, column=0, sticky="w", padx=14, pady=(12, 0))
        lb = ctk.CTkLabel(f, text="", text_color=C_MUTED, width=420, anchor="w")
        lb.grid(row=3, column=0, columnspan=2, sticky="w", padx=44, pady=(0, 12))

        def browse():
            p = filedialog.askdirectory(parent=w, initialdir=datadir.documents_dir(),
                                        title=tr("Dossier de TxPix"))
            if p:
                other.set(datadir.target_for(p))
                lb.configure(text=other.get())
                v.set("other")
        ctk.CTkButton(f, text="Parcourir…", width=110, command=browse).grid(row=2, column=1, sticky="e",
                                                                           padx=14, pady=(12, 0))
        if os.path.isdir(datadir.OLD_DIR):
            ctk.CTkLabel(w, text=tr("Les fichiers de {0} seront repris.").format(datadir.OLD_DIR),
                         text_color=C_MUTED, font=ctk.CTkFont(size=11)).pack(anchor="w", padx=20, pady=(8, 0))
        ctk.CTkLabel(w, text="(modifiable ensuite : Réglages → Dossier de TxPix)", text_color=C_MUTED,
                     font=ctk.CTkFont(size=11)).pack(anchor="w", padx=20, pady=(4, 0))

        def ok():
            p = other.get() if v.get() == "other" and other.get() else dflt
            if not datadir.writable(p):
                messagebox.showerror("TxPix", tr("Impossible d'écrire dans ce dossier :") + "\n" + p, parent=w)
                return
            res["path"] = p
            w.destroy()
        ctk.CTkButton(w, text="OK", width=120, command=ok).pack(anchor="e", padx=20, pady=16)
        w.protocol("WM_DELETE_WINDOW", ok)
        def center():
            w.update_idletasks()
            sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
            w.geometry("+%d+%d" % ((sw - w.winfo_reqwidth()) // 2, (sh - w.winfo_reqheight()) // 3))
        center()
        w.after(300, center)                      # CTkToplevel règle sa taille un peu après
        w.lift()
        w.after(200, lambda: (w.lift(), w.focus_force()))
        try:
            w.grab_set()
        except tk.TclError:
            pass
        self.wait_window(w)
        return res["path"]

    def open_manual(self):
        """0.40 : mode d'emploi PDF (français, sinon anglais), copié dans le dossier de TxPix pour
        rester ouvrable par le lecteur PDF (comme HFImage)."""
        name = "TxPix_mode_emploi.pdf" if lang.i18n.get_lang() == "fr" else "TxPix_user_manual_EN.pdf"
        here = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        src = os.path.join(here, name)
        if not os.path.exists(src):
            messagebox.showerror("TxPix", tr("Mode d'emploi introuvable."))
            return
        try:
            dst = os.path.join(DATA_DIR, name)
            if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
                shutil.copyfile(src, dst)
        except OSError:
            dst = src
        self._open_path(dst)

    @staticmethod
    def data_dir():
        return DATA_DIR

    @staticmethod
    def map_dir():
        """0.44.11 : dossier des GIF de la carte des Rx OK."""
        return MAP_DIR

    def _tidy_root(self):
        """0.44.11 : range dans leurs dossiers les cartes et les sauvegardes du log laissées à la racine."""
        moved = {}
        try:
            names = os.listdir(DATA_DIR)
        except OSError:
            return
        for n in names:
            if n.startswith("carte_rxok_") and n.endswith(".gif"):
                dest = MAP_DIR
            elif n.startswith("stations_sauvegarde_") and n.endswith(".csv"):
                dest = BAK_DIR
            else:
                continue
            try:
                os.makedirs(dest, exist_ok=True)
                if not os.path.exists(os.path.join(dest, n)):
                    shutil.move(os.path.join(DATA_DIR, n), os.path.join(dest, n))
                    moved[dest] = moved.get(dest, 0) + 1
            except OSError:
                pass
        if moved.get(MAP_DIR):
            self.log(tr("{0} carte(s) rangée(s) dans « Cartes Rx OK »").format(moved[MAP_DIR]))
        if moved.get(BAK_DIR):
            self.log(tr("{0} sauvegarde(s) du log rangée(s) dans « Sauvegardes du log »").format(moved[BAK_DIR]))

    def change_data_dir(self):
        """Réglages → Changer… : les fichiers sont recopiés dans le nouveau dossier, puis TxPix se relance."""
        p = filedialog.askdirectory(parent=self, initialdir=os.path.dirname(DATA_DIR) or HOME,
                                    title=tr("Dossier de TxPix"))
        if not p:
            return
        new = datadir.target_for(p)
        if datadir.same(new, DATA_DIR):
            return
        if datadir.inside(new, DATA_DIR):
            messagebox.showerror("TxPix", tr("Choisissez un dossier en dehors de l'actuel."))
            return
        if not datadir.writable(new):
            messagebox.showerror("TxPix", tr("Impossible d'écrire dans ce dossier :") + "\n" + new)
            return
        if not messagebox.askyesno("TxPix", tr("Nouveau dossier de TxPix :") + "\n" + new + "\n\n"
                                   + tr("Les fichiers actuels y seront recopiés (l'ancien dossier est gardé), "
                                        "puis TxPix se relancera.")):
            return
        try:
            n = datadir.copy_merge(DATA_DIR, new) if os.path.isdir(DATA_DIR) else 0
        except Exception as e:
            messagebox.showerror("TxPix", tr("Copie impossible :") + "\n%s" % e)
            return
        self.conf["data_dir"] = new
        self.save_conf()
        self.log(tr("Fichiers de {0} recopiés dans {1}").format(DATA_DIR, new) + " (%d)" % n)
        self.restart_app()

    # ------------------------------------------------- 0.33 : mise à jour automatique (comme HFImage)
    def check_update(self, quiet=True):
        if getattr(self, "_upd_busy", False):
            return
        self._upd_busy = True
        if not quiet:
            self.set_status("Recherche d'une mise à jour…")

        def run():
            try:
                info = updater.check()
                err = None
            except Exception as e:
                info, err = None, str(e)
            self.ui(self._update_result, info, err, quiet)
        threading.Thread(target=run, daemon=True).start()

    def _update_result(self, info, err, quiet):
        self._upd_busy = False
        if err:
            if not quiet:
                messagebox.showinfo("TxPix", tr("Recherche de mise à jour impossible :") + "\n" + err)
            return
        if not updater.newer(info["version"], VERSION):
            if not quiet:
                messagebox.showinfo("TxPix", tr("TxPix est à jour (version {0}).").format(VERSION))
            return
        if quiet and self.conf.get("update_skip") == info["version"]:
            return
        self._show_banner(info)

    def _show_banner(self, info):
        b = getattr(self, "banner", None)
        if b is not None:
            b.destroy()
        self.upd_info = info
        b = self.banner = ctk.CTkFrame(self, fg_color=C_TX, corner_radius=8)
        b.grid(row=1, column=0, columnspan=3, sticky="ew", padx=8, pady=(6, 0))
        self.lb_banner = ctk.CTkLabel(b, text=tr("Nouvelle version de TxPix : {0} (vous avez la {1})").format(
            info["version"], VERSION), text_color="white", font=ctk.CTkFont(size=13, weight="bold"))
        self.lb_banner.pack(side="left", padx=12, pady=6)
        ctk.CTkButton(b, text="✕", width=28, height=26, fg_color="transparent", hover_color=C_TX_H,
                      text_color="white", command=self._close_banner).pack(side="right", padx=(0, 6))
        ctk.CTkButton(b, text="Plus tard", width=90, height=26, fg_color="transparent", hover_color=C_TX_H,
                      text_color="white", border_width=1, border_color="white",
                      command=lambda: (self.conf.update(update_skip=info["version"]), self.save_conf(),
                                       self._close_banner())).pack(side="right", padx=4)
        ctk.CTkButton(b, text="Nouveautés", width=100, height=26, fg_color="transparent", hover_color=C_TX_H,
                      text_color="white", border_width=1, border_color="white",
                      command=self._update_news).pack(side="right", padx=4)
        # 0.48.8 (F4GOP) : « Mettre à jour » montre d'abord les nouveautés ; « Mettre à jour » dans
        # cette fenêtre lance la mise à jour (comme HFImage)
        self.btn_upd = ctk.CTkButton(b, text="⬇  Mettre à jour", width=140, height=26, fg_color="white",
                                     text_color=C_TX, hover_color="#e8e8e8",
                                     font=ctk.CTkFont(weight="bold"), command=self._update_news)
        self.btn_upd.pack(side="right", padx=4)
        self.log(tr("Nouvelle version de TxPix : {0} (vous avez la {1})").format(info["version"], VERSION))

    def _news_after_update(self):
        """0.48.7 : premier lancement après une mise à jour -> fenêtre « Nouveautés » (comme HFImage)."""
        prev = self.conf.get("seen_version")
        self.conf["seen_version"] = VERSION
        self.save_conf()
        # 0.48.8 (F4GOP) : les nouveautés se voient AVANT la mise à jour (bouton « Mettre à jour »),
        # plus après
    def show_news(self, since=None, last_only=False):
        import news
        try:
            news.show(self, since, VERSION, i18n.get_lang(), last_only)
        except Exception as e:
            self.log("Nouveautés : %s" % e)

    def _update_news(self):
        """0.48.8 : nouveautés de la version annoncée (et de celle d'avant), puis mise à jour sur « OK »."""
        info = getattr(self, "upd_info", None) or {}
        ver = info.get("version")
        if not ver:
            return self._do_update()
        if getattr(self, "_news_busy", False):
            return
        self._news_busy = True
        self.set_status(tr("Lecture des nouveautés…"))

        def work():
            txt = updater.fetch_changelog(ver)
            if not txt:                           # secours : les notes de la version (GitHub)
                notes = (info.get("notes") or "").split("\n---")[0]
                txt = "## Version %s\n%s" % (ver, "\n".join(
                    ("- " + ln.lstrip("-* ").strip()) for ln in notes.splitlines() if ln.strip()))

            def show():
                self._news_busy = False
                self.set_status("")
                import news
                news.show(self, VERSION, ver, i18n.get_lang(), text=txt, on_update=self._do_update)
            self.ui(show)
        threading.Thread(target=work, daemon=True, name="nouveautés").start()

    def _close_banner(self):
        b = getattr(self, "banner", None)
        if b is not None:
            b.destroy()
            self.banner = None

    def _show_notes(self):
        info = getattr(self, "upd_info", None) or {}
        w = ctk.CTkToplevel(self, fg_color=C_BG)
        w.title("TxPix %s" % info.get("version", ""))
        w.geometry("620x440")
        t = ctk.CTkTextbox(w, wrap="word")
        t.pack(fill="both", expand=True, padx=12, pady=12)
        t.insert("1.0", info.get("notes") or info.get("page") or "")
        t.configure(state="disabled")
        ctk.CTkButton(w, text="Page GitHub", command=lambda: webbrowser.open(info.get("page") or updater.PAGE_URL)
                      ).pack(side="left", padx=12, pady=(0, 12))
        ctk.CTkButton(w, text="Fermer", fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      command=w.destroy).pack(side="right", padx=12, pady=(0, 12))
        w.after(150, w.lift)

    def _do_update(self):
        info = getattr(self, "upd_info", None)
        if not info:
            return
        if not updater.frozen():                  # lancé depuis les sources Python
            webbrowser.open(info.get("page") or updater.PAGE_URL)
            return
        if not info.get("url"):
            messagebox.showinfo("TxPix", tr("Le programme de cette version n'est pas encore prêt sur GitHub : "
                                            "réessayez dans quelques minutes."))
            return
        if not updater.can_write_app():
            if messagebox.askyesno("TxPix", tr("TxPix est dans un dossier protégé : il ne peut pas se remplacer "
                                               "lui-même.") + "\n\n" + tr("Ouvrir la page de téléchargement ?")):
                webbrowser.open(info.get("page") or updater.PAGE_URL)
            return
        if self.tx_busy:
            messagebox.showinfo("TxPix", tr("Attendez la fin de l'émission."))
            return
        self.btn_upd.configure(state="disabled")

        def prog(f):
            self.ui(self.lb_banner.configure, text=tr("Téléchargement de TxPix {0} : {1} %").format(
                info["version"], int(f * 100)))

        def run():
            try:
                folder = updater.download(info, prog)
                self.ui(self._install_update, folder)
            except Exception as e:
                self.ui(self._update_failed, str(e))
        threading.Thread(target=run, daemon=True).start()

    def _update_failed(self, err):
        self.btn_upd.configure(state="normal")
        self.lb_banner.configure(text=tr("Mise à jour impossible"))
        self.log(tr("Mise à jour impossible") + " : " + err)
        messagebox.showerror("TxPix", tr("Mise à jour impossible") + " :\n" + err)

    def _install_update(self, folder):
        self.lb_banner.configure(text=tr("Installation… TxPix va se relancer."))
        self.log(tr("Installation… TxPix va se relancer."))
        self.update_idletasks()
        try:
            updater.install(folder)
        except Exception as e:
            # 0.49.11 (G8IC) : si l'installation échoue, proposer la page de téléchargement
            err = str(e)
            self.btn_upd.configure(state="normal")
            self.lb_banner.configure(text=tr("Mise à jour impossible"))
            self.log(tr("Mise à jour impossible") + " : " + err)
            if messagebox.askyesno("TxPix", tr("Mise à jour impossible") + " :\n" + err + "\n\n"
                                   + tr("Ouvrir la page de téléchargement ?")):
                webbrowser.open(updater.PAGE_URL)
            return
        self.on_close(destroy=False)
        self.destroy()

    def restart_app(self):
        """Relance TxPix pour redessiner la fenêtre (attend la fin d'une émission en cours)."""
        if self.tx_busy:
            if not getattr(self, "_restart_wait", False):
                self._restart_wait = True
                self.log("Apparence : relance dès la fin de l'émission.")
            self.after(1000, self.restart_app)
            return
        if getattr(sys, "frozen", False):
            args = [sys.executable] + sys.argv[1:]
        else:
            args = [sys.executable, os.path.abspath(sys.argv[0])] + sys.argv[1:]
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")   # nouvel .exe : nouveau dossier temporaire
        self.log("Apparence : relance de TxPix…")
        self.on_close(destroy=False)
        try:
            subprocess.Popen(args, env=env, cwd=os.getcwd(), close_fds=True)
        except Exception as e:
            messagebox.showerror("TxPix", "Relance impossible : %s\nRelancez TxPix à la main." % e)
        self.destroy()

    def _shape_buttons(self, root):
        """Boutons arrondis ou carrés, en relief (liseré clair) ou plats."""
        rnd, d3 = bool(self.conf.get("round_btn", True)), bool(self.conf.get("btn_3d"))
        if rnd and not d3:
            return
        items = root if isinstance(root, (list, tuple, type({}.values()))) else None
        todo = list(items) if items is not None else [root]
        while todo:
            w = todo.pop()
            if items is None:
                try:
                    todo.extend(w.winfo_children())
                except tk.TclError:
                    pass
            if not isinstance(w, ctk.CTkButton):
                continue
            kw = {}
            if not rnd:
                kw["corner_radius"] = 0
            if d3:
                fc = w.cget("fg_color")
                fc = fc if isinstance(fc, (list, tuple)) else (fc, fc)
                if "transparent" not in fc:
                    kw.update(border_width=1, border_color=tuple(look.shade(x, 0.45) for x in fc))
            try:
                w.configure(**kw)
            except (tk.TclError, ValueError):
                pass

    # --------------------------------------------------------- apparence
    def _appearance(self, v):
        ctk.set_appearance_mode("dark" if v == "Sombre" else "light")
        for view in (self.rx_pic, self.tx_pic):
            view.configure(bg=self._pic_bg())
        self.after(50, self.smeter.draw)
        self._style_panes()
        self._style_ttk()
        self.save_conf()
        self._update_preview()
        if self.current:
            self._show_file(self.current)
        else:
            self._set_pic(self.rx_pic, None, "En attente d'une image…")

    def _update_pills(self):
        if hasattr(self, "btn"):
            self._style_buttons()
        call = self.callsign()
        self._set_text(self.lb_call, call or "indicatif ?")
        if self.in_stream is not None:
            self.pill_rx.set("Écoute %d Hz" % self.v_fc.get(), C_OK, "%d Hz" % self.v_fc.get())
        else:
            self.pill_rx.set("Écoute arrêtée", C_OFF, "Arrêt")
        e = radio.rig_entry(self.radio_cfg["rig"])
        ptt = self.radio_cfg.get("ptt", "VOX")
        if e["kind"] == "none":
            self.pill_rig.set("Pas de CAT · PTT %s" % ptt, C_OFF, ptt)
        elif self.rig_err:
            self.pill_rig.set("Poste : pas de réponse", C_WARN, "CAT ?")
        else:
            name = getattr(self.rig, "model", "") or radio.rig_label(self.radio_cfg["rig"])
            self.pill_rig.set(name, C_ACCENT, name if len(name) <= 8 else name[:7] + "…")
        h = self.conf["hyb"]
        ok = bool(h.get("host") and h.get("url"))
        self.pill_srv.set("Serveur %s" % (h.get("host") if ok else "non réglé"), C_OK if ok else C_WARN,
                          "FTP" if ok else "FTP ?")
        if hasattr(self, "lb_radio"):
            self._set_text(self.lb_radio, radio.describe(self.radio_cfg))
            self._set_text(self.lb_srv, ("%s  →  %s" % (h.get("host"), self.hyb_cfg()["url"]))
                           if ok else "Pas encore réglé : nécessaire pour envoyer des images.")

    @staticmethod
    def _set_text(w, text):
        """0.46.6 : change le texte d'une étiquette seulement s'il est différent (pas de redessin inutile)."""
        if getattr(w, "_txt_last", None) != text:
            w._txt_last = text
            w.configure(text=text)

    # ------------------------------------------------------------- aides
    # 0.41 : Windows présente chaque carte une fois par pilote (MME, DirectSound, WASAPI, WDM-KS) :
    # on ne garde que MME (conseillé pour les Kenwood), sans les entrées « bis » de Windows
    ALIASES = ("mappeur de sons microsoft", "microsoft sound mapper", "pilote de capture audio principal",
               "pilote de son principal", "primary sound capture driver", "primary sound driver")

    @staticmethod
    def _dev_key(label):
        """Nom de la carte sans numéro ni pilote, en minuscules, espaces réduits, 31 lettres (MME coupe)."""
        name = label.split(":", 1)[-1]
        name = name.rsplit("  [", 1)[0] if "  [" in name else name
        return " ".join(name.lower().split())[:31]

    def _devices(self, out):
        res = []
        try:
            apis = [a["name"] for a in sd.query_hostapis()]
            show_all = bool(self.conf.get("audio_all_apis", False))
            has_mme = any("MME" in a for a in apis)
            seen = set()
            for i, d in enumerate(sd.query_devices()):
                n = d["max_output_channels"] if out else d["max_input_channels"]
                if n <= 0:
                    continue
                api = apis[d["hostapi"]]
                label = "%d : %s  [%s]" % (i, d["name"], api)
                if not show_all:
                    if has_mme and "MME" not in api:
                        continue
                    k = self._dev_key(label)
                    if any(k.startswith(a) for a in self.ALIASES) or k in seen:
                        continue
                    seen.add(k)
                res.append(label)
        except Exception:
            pass
        return res

    # ------------------------------------------------- 0.37 : carte son (comme HFImage)
    def fc_default(self):
        """0.41 : fréquence centrale remise à 1500 Hz (la même chez tout le monde)."""
        self.v_fc.set(1500)
        if hasattr(self, "fc_slider"):
            self.fc_slider.set(1500)
            self.lb_fc.configure(text="1500 Hz")
        self.save_conf()
        self._restart_rx()
        self._update_pills()
        self.log(tr("Fréquence centrale : 1500 Hz"))

    def _qrm_toggled(self):
        self.conf["qrm_filter"] = bool(self.v_qrm.get())
        self.save_conf()
        self.log(tr("Coupe-QRM à la réception : {0}").format(tr("marche") if self.conf["qrm_filter"] else tr("arrêt")))

    def _dev_chosen(self, kind, label):
        """0.48.13 : une carte hors MME est d'abord essayée dans un petit processus à part : si son pilote
        plante (FlexRadio DAX en WASAPI…), seul ce processus se ferme, et la carte est refusée."""
        var = self.v_out if kind == "out" else self.v_in
        key = "out_dev" if kind == "out" else "in_dev"
        prev = self.conf.get(key) or ""
        if _WINF and "[MME]" not in label and label != "(aucune)":
            self.configure(cursor="watch")
            self.set_status(tr("Essai de la carte son « {0} »…").format(label))
            self.update_idletasks()
            try:
                ok, txt = pavariant.dev_probe(_pa, kind, label)
            finally:
                self.configure(cursor="")
            for k in ("plantage du pilote", "bloquée", "essai impossible"):
                if txt.startswith(k):
                    txt = tr(k) + txt[len(k):]
            txt = tr(txt)
            self.log(tr("Essai de la carte son « {0} » : {1}").format(label, txt))
            if not ok:
                var.set(prev if prev in self._dev_lists[0 if kind == "out" else 1] else
                        self._pick_dev(self._dev_lists[0 if kind == "out" else 1], prev, kind == "out"))
                messagebox.showwarning("TxPix", tr(
                    "Cette carte son ne peut pas être utilisée avec ce pilote :\n{0}\n\nRésultat de l'essai : {1}.\n\n"
                    "Choisissez la même carte en [MME] (décochez « Afficher tous les pilotes »).").format(
                    label, txt), parent=self)
                self.set_status("")
                return
            self.set_status("")
        self.save_conf()
        if kind == "in":
            self._restart_rx()

    def _rescan_probe(self, was):
        """0.48.15 (KK4TW) : avant de relire la liste des cartes son dans TxPix, on la lit dans un petit
        processus à part. Si elle y plante (pilote FlexRadio DAX lancé après TxPix…), on cherche une version
        de PortAudio qui supporte ce pilote, puis TxPix se relance avec elle. -> True : relecture sans risque."""
        global _pa
        self.configure(cursor="watch")
        self.set_status(tr("Cartes son : essai de la liste…"))
        self.update_idletasks()
        try:
            ok, txt = pavariant.probe(_pa)
            diag.step("cartes son : essai à part (PortAudio %s) : %s" % (_pa, txt))
            if ok:
                return True
            self.log(tr("Cartes son : la liste fait planter PortAudio {0} ({1}) : essai des autres versions…")
                     .format(_pa, txt))
            for v in pavariant.available():
                if v == _pa:
                    continue
                ok, t2 = pavariant.probe(v)
                diag.step("cartes son : essai à part (PortAudio %s) : %s" % (v, t2))
                self.log("PortAudio %s (%s) : %s" % (v, pavariant.LABEL[v], tr(t2) if ok else t2))
                if ok:
                    pavariant.write_choice(v)
                    messagebox.showinfo("TxPix", tr(
                        "Un pilote audio (FlexRadio DAX…) fait planter la version « {0} » de la bibliothèque du son.\n\n"
                        "La version « {1} » ({2}) le supporte : TxPix va se relancer avec elle.").format(
                        _pa, v, tr(pavariant.LABEL[v])), parent=self)
                    self.restart_app()
                    return False
            messagebox.showwarning("TxPix", tr(
                "Un pilote audio (FlexRadio DAX…) fait planter toutes les versions de la bibliothèque du son.\n\n"
                "TxPix garde la liste actuelle des cartes son. Fermez ce pilote, ou utilisez une carte virtuelle "
                "(VB-Cable…). ⚙ → Préparer un rapport pour F4GOP."), parent=self)
            if was:
                self.after(300, self.toggle_rx)
            return False
        finally:
            self.configure(cursor="")
            self.set_status("")

    def rescan_audio(self):
        """Relit la liste des cartes son (câble USB du poste branché après l'ouverture de TxPix)."""
        if self.tx_busy or sd is None:
            return
        was = self.in_stream is not None
        if was:
            self.toggle_rx()
        if _WINF and not self._rescan_probe(was):  # 0.48.15 : essai à part d'abord (FlexRadio DAX)
            return
        diag.step("cartes son : nouvelle liste (%s)…" % ("tous les pilotes" if self.conf.get("audio_all_apis")
                                                         else "MME"))
        try:
            sd._terminate()
            sd._initialize()
        except Exception as e:
            self.log("Cartes son : %s" % e)
        diag.step("cartes son : liste relue")
        outs, ins = self._devices(True), self._devices(False)
        self._dev_lists = (outs, ins)
        self.v_out.set(self._pick_dev(outs, self.v_out.get(), True))
        self.v_in.set(self._pick_dev(ins, self.v_in.get(), False))
        if hasattr(self, "om_out"):
            self.om_out.configure(values=outs or ["(aucune)"])
            self.om_in.configure(values=ins or ["(aucune)"])
        self.save_conf()
        self.log(tr("Cartes son : {0} sortie(s), {1} entrée(s)").format(len(outs), len(ins)))
        if was:
            self.after(300, self.toggle_rx)

    def test_audio(self):
        """Tonalité 1 kHz de 2 s sur la sortie choisie, au niveau d'émission, sans PTT (comme HFImage)."""
        if sd is None or self.tx_busy:
            return
        if not self.v_out.get():
            messagebox.showinfo("TxPix", tr("Choisissez d'abord la sortie audio."))
            return
        lvl = float(self.v_lvl.get())
        n = int(2.0 * FS_CARD)
        t = np.arange(n) / FS_CARD
        env = np.minimum(1.0, np.minimum(t, t[::-1]) / 0.01)
        sig = (lvl * env * np.sin(2 * np.pi * 1000 * t)).astype(np.float32)
        try:
            diag.step("sortie audio : ouverture %s (tonalité d'essai)…" % self.v_out.get())
            sd.play(sig, FS_CARD, device=self._dev_index(self.v_out.get()))
            self.after(2500, lambda: diag.step("sortie audio : fermée"))
            self.log(tr("Tonalité de test 1 kHz (2 s) sur {0}").format(self.v_out.get()))
        except Exception as e:
            messagebox.showerror("TxPix", tr("Sortie audio impossible :") + "\n%s" % e)

    def _pick_dev(self, lst, saved, out):
        if saved:
            name = saved.split(":", 1)[-1].strip()
            for s in lst:
                if s.split(":", 1)[-1].strip() == name:
                    return s
            # 0.41 : même carte sous un autre pilote (liste sans doublons) : on la retrouve par son nom
            k = self._dev_key(saved)
            for s in lst:
                k2 = self._dev_key(s)
                if len(min(k, k2, key=len)) >= 8 and (k.startswith(k2) or k2.startswith(k)):
                    self._dev_note = getattr(self, "_dev_note", []) + [(saved, s)]
                    return s
        try:
            idx = sd.default.device[1 if out else 0]
            for s in lst:
                if int(s.split(":")[0]) == idx:
                    return s
        except Exception:
            pass
        return lst[0] if lst else ""

    @staticmethod
    def _dev_index(label):
        try:
            return int(label.split(":")[0]) if label else None
        except ValueError:
            return None

    def baud(self):
        return modem.BAUD

    def callsign(self):
        return "".join(c for c in self.v_call.get().upper() if c.isalnum() or c == "/")

    def repeats(self):
        try:
            return max(1, int(self.v_rep.get().rstrip("×")))
        except ValueError:
            return 1

    def _restart_rx(self):
        if self.in_stream is not None:
            self.toggle_rx()
            self.toggle_rx()

    def _fc_moved(self, v):
        f = int(round(v / 50) * 50)
        if f != self.v_fc.get():
            self.v_fc.set(f)
            self.lb_fc.configure(text="%d Hz" % f)
            if hasattr(self, "_fc_job"):
                self.after_cancel(self._fc_job)
            self._fc_job = self.after(500, lambda: (self.save_conf(), self._restart_rx(), self._update_pills()))

    def _wf_click(self, ev):
        f = int(round(ev.x / max(1, self.wf.winfo_width() - 1) * WF_FMAX / 10) * 10)
        f = max(800, min(2200, f))
        self.v_fc.set(f)
        if hasattr(self, "lb_fc"):                # onglet Réglages déjà dessiné
            self.lb_fc.configure(text="%d Hz" % f)
            self.fc_slider.set(f)
        self.set_status("Fréquence centrale : %d Hz" % f)
        self.save_conf()
        self._restart_rx()
        self._update_pills()

    def log(self, txt):
        line = time.strftime("%H:%M:%S  ") + i18n.units(tr(txt)) + "\n"
        diag.journal(line)                        # 0.47.2 : Journal gardé dans TxPix_journal.txt
        self.logbox.insert("end", line)
        self.logbox.see("end")

    def set_status(self, txt):
        self.status.configure(text=tr(txt))

    def _pic_bg(self):
        return C_PIC[1] if ctk.get_appearance_mode() == "Dark" else C_PIC[0]

    def _set_pic(self, view, img, text=""):
        """Grande image (onglets RX / TX) : image fixe, ou None pour le texte d'attente."""
        if img is None:
            view.placeholder = text or getattr(view, "default_text", "")
        view.set_image(img)
        self._cmp_mirror(view, ("pic", img, text or getattr(view, "default_text", "")))

    def _set_anim(self, view, src):
        """GIF animé (octets ou chemin) joué en boucle ; image fixe si ce n'est pas un GIF animé."""
        try:
            frames, durs = imgfmt.gif_frames(src)
        except Exception:
            frames, durs = [], []
        if len(frames) > 1:
            view.set_animation(frames, durs)
            self._cmp_mirror(view, ("anim", frames, durs))
            return True
        return False

    @staticmethod
    def _open_path(p):
        try:
            if sys.platform.startswith("win"):
                os.startfile(p)
            elif sys.platform == "darwin":
                os.system('open "%s"' % p)
            else:
                os.system('xdg-open "%s" &' % p)
        except Exception:
            pass

    def save_conf(self):
        c = self.conf
        try:
            c["callsign"] = self.callsign()
            c["opname"] = self.v_opname.get().strip()[:16]
            c["fc"] = int(self.v_fc.get())
            c["size"] = self.v_size.get()
            c["quality"] = int(self.v_qual.get())
            c["repeats"] = self.repeats()
            c["auto_rx"] = bool(self.v_auto.get())
            c["auto_rxok"] = bool(self.v_autook.get())
            c["out_dev"], c["in_dev"] = self.v_out.get(), self.v_in.get()
            c["level"] = round(float(self.v_lvl.get()), 3)
            c["appearance"] = lang.back(self.v_app.get(), ("Sombre", "Clair"))
            c["dial"] = self.v_dial.get()
            c["txt_inclus"] = bool(self.v_txtinc.get())
            c["wait_free"] = bool(self.v_waitfree.get())
            c["locator"] = self.v_loc.get().strip().upper()
            c["locs"] = self.locs
        except (AttributeError, tk.TclError, ValueError):
            pass
        try:
            with open(CONF_PATH, "w", encoding="utf-8") as f:
                json.dump(c, f, ensure_ascii=False, indent=1)
        except OSError as e:
            self.log("Réglages non enregistrés : %s" % e)

    # -------------------------------------------------------- image à envoyer
    # ------------------------------------------------- 0.48.5 : glisser-déposer une image sur TX
    IMG_EXT = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff")

    def _dnd_ready(self):
        """Charge TkDnD (module tkinterdnd2) une fois ; False s'il manque."""
        if getattr(self, "_dnd_ok", None) is None:
            try:
                from tkinterdnd2 import TkinterDnD
                TkinterDnD._require(self)
                self._dnd_ok = True
            except Exception as e:
                self._dnd_ok = False
                diag.step("glisser-déposer indisponible : %s" % e)
        return self._dnd_ok

    def _dnd_target(self, view, compact=False):
        if not self._dnd_ready():
            return
        try:
            from tkinterdnd2 import DND_FILES, DND_TEXT
            view.drop_target_register(DND_FILES, DND_TEXT)
            hl = view.cget("highlightthickness"), view.cget("highlightbackground")

            def enter(e):
                if compact and getattr(self, "_cmp_side", "RX") != "TX":
                    self._cmp_side_set("TX")
                view.configure(highlightthickness=3, highlightbackground=self._color(C_ACCENT),
                               highlightcolor=self._color(C_ACCENT))
                return e.action

            def leave(e):
                view.configure(highlightthickness=hl[0], highlightbackground=hl[1])
                return e.action

            def drop(e):
                leave(e)
                self._dropped(e.data)
                return e.action
            view.dnd_bind("<<DropEnter>>", enter)
            view.dnd_bind("<<DropLeave>>", leave)
            view.dnd_bind("<<Drop>>", drop)
        except Exception as e:
            diag.step("glisser-déposer : %s" % e)

    def _color(self, c):
        return c[1] if isinstance(c, (tuple, list)) and ctk.get_appearance_mode() == "Dark" else \
            (c[0] if isinstance(c, (tuple, list)) else c)

    def _dropped(self, data):
        """Fichier image (Explorateur) ou lien d'image (navigateur) lâché sur TX."""
        if self.tx_busy:
            return
        try:
            items = list(self.tk.splitlist(data))
        except Exception:
            items = [data]
        import re
        for it in items:
            it = str(it).strip()
            if it.lower().startswith("file://"):
                from urllib.parse import unquote, urlparse
                u = urlparse(it)
                it = unquote(u.path)
                if sys.platform.startswith("win") and re.match(r"^/[A-Za-z]:", it):
                    it = it[1:]
            if os.path.isfile(it):
                if it.lower().endswith(self.IMG_EXT):
                    self.load_image(it)
                    self.tabs.set("TX")
                else:
                    messagebox.showerror("TxPix", tr("Ce fichier n'est pas une image : {0}").format(
                        os.path.basename(it)), parent=self)
                return
            m = re.search(r"https?://\S+", it)
            if m:
                self._drop_url(m.group(0))
                return
        messagebox.showerror("TxPix", tr("Rien d'utilisable dans ce qui a été déposé."), parent=self)

    def _drop_url(self, url):
        """Image glissée depuis une page web : téléchargée dans le dossier TX, puis chargée."""
        self.set_status(tr("Téléchargement de l'image déposée…"))

        def work():
            try:
                import urllib.request
                import netssl
                req = urllib.request.Request(url, headers={"User-Agent": "TxPix/" + VERSION})
                with urllib.request.urlopen(req, timeout=20, context=netssl.context()) as r:
                    data = r.read(30 * 1024 * 1024)
                im = Image.open(io.BytesIO(data))
                im.load()
                ext = {"JPEG": ".jpg", "PNG": ".png", "GIF": ".gif", "WEBP": ".webp", "BMP": ".bmp"}.get(
                    im.format or "", ".png")
                os.makedirs(TX_DIR, exist_ok=True)
                p = os.path.join(TX_DIR, time.strftime("web_%Y%m%d_%H%M%S") + ext)
                with open(p, "wb") as fh:
                    fh.write(data)
                self.ui(lambda: (self.load_image(p), self.tabs.set("TX")))
            except Exception as e:
                msg = tr("Image déposée non téléchargée : {0}").format(e)
                self.ui(lambda: messagebox.showerror("TxPix", msg, parent=self))
        threading.Thread(target=work, daemon=True, name="dépôt-image").start()

    def open_webcam(self):
        """0.48 : photo avec la webcam -> onglet TX (OpenCV chargé seulement ici)."""
        w = getattr(self, "_webcam", None)
        if w is not None and w.winfo_exists():
            w.lift()
            return
        if self.tx_busy:
            return
        import webcam
        self._webcam = webcam.WebcamWindow(self, TX_DIR)

    def choose_image(self):
        p = filedialog.askopenfilename(title="Choisir une image", filetypes=[
            ("Images", "*.jpg *.jpeg *.png *.bmp *.gif *.webp *.tif *.tiff"), ("Tous", "*.*")])
        if p:
            self.load_image(p)

    def load_image(self, p):
        try:
            with open(p, "rb") as fh:
                self.src_bytes = fh.read()
            self.src_img = Image.open(io.BytesIO(self.src_bytes))
            self.src_img.load()
            self.src_path = p
        except Exception as e:
            messagebox.showerror("TxPix", "Image illisible : %s" % e)
            return
        self.deco.new_image()                     # bulles effacées, sauf « Garder les bulles »
        self._prep_cache.clear()
        self._update_preview()
        self.tabs.set("TX")

    # ---------------------------------------------- image du correspondant, logo, bulles (0.24)
    # ------------------------------------------------- édition à la souris sur l'image TX (0.29)
    def _cmp_click(self, e):
        """Clic (sans glisser) sur une partie vide de l'image TX : choix de l'image, comme HFImage."""
        p0 = getattr(self, "_cmp_press", None)
        self._cmp_press = None
        if p0 is None or abs(e.x - p0[0]) > 4 or abs(e.y - p0[1]) > 4 or self.tx_pic.zoom > 1.0:
            return
        if self.src_img is not None and self.edit._cmp_edit_click:
            self.edit._cmp_edit_click = False
            return                                    # clic sur un texte / logo : pas d'ouverture
        if not self.tx_busy:
            self.choose_image()

    def _edit_preview(self, size):
        """Aperçu rapide pendant un déplacement à la souris (image à la taille de l'écran)."""
        self._tx_shown = None
        img = ImageOps.exif_transpose(self.src_img)
        img = img.convert("RGBA" if decodlg.trafic.has_alpha(img) else "RGB").resize(size, Image.BILINEAR)
        if self.deco.shown() and not self._animated_src():
            img = self.deco.compose(img)[0]
        img = img.convert("RGB")
        if self.v_txtinc.get():
            img = self._overlay(img)
        bubs = self.deco.text_bubbles()
        return bubbles.draw(img, bubs) if bubs else img

    def paste_image(self):
        """Image copiée (navigateur, capture d'écran, fichier copié) -> image à émettre."""
        if self.tx_busy:
            return
        try:
            from PIL import ImageGrab
            data = ImageGrab.grabclipboard()
        except Exception as e:
            self.log("Presse-papiers illisible : %s" % e)
            data = None
        if isinstance(data, list):
            files = [f for f in data if str(f).lower().endswith(decodlg.PIP_LOCAL_TYPES)]
            if files:
                self.load_image(files[0])
                return
            data = None
        if data is None:
            messagebox.showinfo("TxPix", "Pas d'image dans le presse-papiers.")
            return
        d = os.path.join(os.path.dirname(TX_DIR), "Images collées")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, time.strftime("collee_%Y%m%d_%H%M%S.png"))
        data.save(p, "PNG")
        self.load_image(p)

    def save_tx_image(self):
        """Enregistre l'image TX telle qu'elle partira (logo, bulles compris)."""
        try:
            data, ext, img = self._prepare()
        except Exception as e:
            messagebox.showinfo("TxPix", str(e))
            return
        call = (self.callsign() or "TxPix").replace("/", "-")
        p = filedialog.asksaveasfilename(parent=self, defaultextension="." + ext,
                                         initialfile="%s_%s.%s" % (call, time.strftime("%Y%m%d_%H%M"), ext),
                                         filetypes=[(ext.upper(), "*." + ext)])
        if p:
            with open(p, "wb") as fh:
                fh.write(data)
            self.log("Image enregistrée : %s" % p)

    def copy_tx_image(self):
        """Image TX dans le presse-papiers de Windows (pour la coller ailleurs)."""
        try:
            img = self._prepare()[2].convert("RGB")
        except Exception as e:
            messagebox.showinfo("TxPix", str(e))
            return
        if not sys.platform.startswith("win"):
            messagebox.showinfo("TxPix", "Copie de l'image possible seulement sous Windows.")
            return
        import ctypes
        from ctypes import wintypes
        buf = io.BytesIO()
        img.save(buf, "BMP")
        dib = buf.getvalue()[14:]                 # sans l'en-tête de fichier BMP
        k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
        k32.GlobalAlloc.restype = wintypes.HGLOBAL
        k32.GlobalLock.restype = ctypes.c_void_p
        h = k32.GlobalAlloc(0x0042, len(dib))
        ptr = k32.GlobalLock(h)
        ctypes.memmove(ptr, dib, len(dib))
        k32.GlobalUnlock(h)
        if u32.OpenClipboard(None):
            u32.EmptyClipboard()
            u32.SetClipboardData(8, h)            # CF_DIB
            u32.CloseClipboard()
            self.log("Image TX copiée dans le presse-papiers.")

    def _pip_toggle(self):
        self.conf["pip_on"] = bool(self.v_pipon.get())
        self.deco.save()
        if self.conf["pip_on"] and not any(not self.deco.mine(p) for p in self.deco.pips):
            self.deco.pip_dialog(RX_DIR)
        else:
            self._update_preview()

    def _logo_toggle(self):
        self.conf["logo_on"] = bool(self.v_logoon.get())
        self.deco.save()
        if self.conf["logo_on"] and not any(self.deco.mine(p) for p in self.deco.pips):
            messagebox.showinfo("TxPix", "Pas encore de logo : bouton « … » à côté de « Image du "
                                           "correspondant », puis « Image du PC… » (un PNG à fond transparent "
                                           "est posé comme un logo).")
        self._update_preview()

    def _animated_src(self):
        b = self.src_bytes or b""
        return b[:6] in (b"GIF87a", b"GIF89a") and getattr(self.src_img, "n_frames", 1) > 1

    def _tx_size(self):
        size = self.v_size.get()
        return None if size == "Originale" else int(size.split()[0])

    # ------------------------------------------------- 0.44.8 : Ma station (comme HFImage)
    @_timed("Ma station")
    def trafic_dialog(self):
        """Fenêtre « Mes conditions de trafic » (bandeau incrusté sur l'image émise)."""
        w = getattr(self, "_tc_win", None)
        if w is not None and w.winfo_exists():
            w.lift()
            return
        self._style_ttk()
        w = self._tc_win = tk.Toplevel(self)
        w.title("TxPix — " + tr("Ma station (infos sur les images)"))
        w.transient(self)
        w.resizable(False, False)
        f = ttk.Frame(w, padding=12)
        f.pack(fill="both", expand=True)
        c = dict(trafic.DEFAULT, **{k: v for k, v in self.conf.items() if k.startswith("tc_")})
        model = getattr(self.rig, "model", "") if self.rig is not None else ""
        v = {k: tk.StringVar(value=str(c[k])) for k in ("tc_rig", "tc_power", "tc_ant", "tc_qth", "tc_extra")}
        b = {k: tk.BooleanVar(value=bool(c[k])) for k in ("tc_on", "tc_call", "tc_loc", "tc_freq", "tc_date")}
        pos_names = {"bas": tr("En bas"), "haut": tr("En haut")}
        size_names = {"petite": tr("Petite"), "normale": tr("Normale"), "grande": tr("Grande")}
        v_pos = tk.StringVar(value=pos_names.get(c["tc_pos"], pos_names["bas"]))
        v_size = tk.StringVar(value=size_names.get(c["tc_size"], size_names["normale"]))
        ttk.Checkbutton(f, text="Ajouter ces informations sur les images émises", variable=b["tc_on"]).grid(
            row=0, column=0, columnspan=3, sticky="w")
        rows = [("Poste", "tc_rig", tr("vide = poste lu par CAT") + (f" ({model})" if model else "")),
                ("Puissance (W)", "tc_power", "ex. 100"), ("Antenne", "tc_ant", tr("ex. dipôle 40 m, Yagi 3 él.")),
                ("QTH", "tc_qth", "ex. Flers (61)"), ("Autre", "tc_extra", "ex. TNX QSO 73 !")]
        for i, (lab, k, hint) in enumerate(rows, 1):
            ttk.Label(f, text=lab).grid(row=i, column=0, sticky="w", pady=2)
            ttk.Entry(f, textvariable=v[k], width=30).grid(row=i, column=1, sticky="w", padx=6, pady=2)
            ttk.Label(f, text=hint, foreground="#777").grid(row=i, column=2, sticky="w")
        cf = ttk.Frame(f)
        cf.grid(row=7, column=0, columnspan=3, sticky="w", pady=(6, 0))
        for k, lab in (("tc_call", "Indicatif"), ("tc_loc", "Locator"), ("tc_freq", "Fréquence (CAT)"),
                       ("tc_date", clocktz.label(tr("Date et heure")))):
            ttk.Checkbutton(cf, text=lab, variable=b[k]).pack(side="left", padx=(0, 10))
        pf = ttk.Frame(f)
        pf.grid(row=8, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Label(pf, text="Position").pack(side="left")
        ttk.Combobox(pf, textvariable=v_pos, values=list(pos_names.values()), width=8, state="readonly").pack(
            side="left", padx=6)
        ttk.Label(pf, text="Taille du texte").pack(side="left", padx=(10, 0))
        ttk.Combobox(pf, textvariable=v_size, values=list(size_names.values()), width=9, state="readonly").pack(
            side="left", padx=6)
        # 2.50 (Keith Woodley) : heure du bandeau en UTC, en heure locale avec son décalage, ou date seule
        time_names = {"auto": tr("Comme l'horloge"), "utc": "UTC",
                      "local": tr("Heure locale") + f" ({trafic.utc_offset()})", "date": tr("Date seule")}
        v_time = tk.StringVar(value=time_names.get(c.get("tc_time", "auto"), time_names["auto"]))
        ttk.Label(pf, text="Heure").pack(side="left", padx=(10, 0))
        cbt = ttk.Combobox(pf, textvariable=v_time, values=list(time_names.values()), width=18, state="readonly")
        cbt.pack(side="left", padx=6)
        # format de la date : 2.14, un seul réglage dans Réglages → Station (bandeau et carte QSL)
        # --- police et couleurs
        fams = list(trafic.fonts()) or ["Arial"]
        v_font = tk.StringVar(value=c["tc_font"] if c["tc_font"] in fams else
                              ("Arial" if "Arial" in fams else fams[0]))
        sb = {k: tk.BooleanVar(value=bool(c[k])) for k in ("tc_bold", "tc_italic", "tc_frame")}
        col = {k: tk.StringVar(value=c[k]) for k in ("tc_color", "tc_stroke", "tc_bg", "tc_callcolor")}
        v_alpha = tk.IntVar(value=int(c["tc_alpha"]))
        sf = ttk.LabelFrame(f, text="Police et couleurs", padding=8)
        sf.grid(row=9, column=0, columnspan=3, sticky="we", pady=(8, 0))
        r1 = ttk.Frame(sf)
        r1.pack(fill="x")
        ttk.Label(r1, text="Police").pack(side="left")
        ttk.Combobox(r1, textvariable=v_font, values=fams, width=26, state="readonly").pack(side="left", padx=6)
        ttk.Checkbutton(r1, text="Gras", variable=sb["tc_bold"]).pack(side="left", padx=(6, 0))
        ttk.Checkbutton(r1, text="Italique", variable=sb["tc_italic"]).pack(side="left", padx=(6, 0))
        r2 = ttk.Frame(sf)
        r2.pack(fill="x", pady=(6, 0))

        def swatch(parent, key, label, can_none=False):
            fr = ttk.Frame(parent)
            fr.pack(side="left", padx=(0, 12))
            ttk.Label(fr, text=label).pack(side="left")
            btn = tk.Button(fr, width=3, relief="solid", bd=1)
            btn._no_theme = True
            btn.pack(side="left", padx=4)

            def paint(*_):
                vv = col[key].get()
                btn.configure(bg=vv or "#d9d9d9", activebackground=vv or "#d9d9d9",
                              text="" if vv else "—")

            def pick():
                from tkinter import colorchooser
                rgb, hx = colorchooser.askcolor(color=col[key].get() or "#ffffff", parent=w)
                if hx:
                    col[key].set(hx)
            btn.configure(command=pick)
            if can_none:
                ttk.Button(fr, text="✕", width=2, command=lambda: col[key].set("")).pack(side="left")
            col[key].trace_add("write", paint)
            paint()

        swatch(r2, "tc_color", tr("Texte"))
        swatch(r2, "tc_callcolor", tr("Indicatif"), True)
        swatch(r2, "tc_stroke", tr("Contour"), True)
        swatch(r2, "tc_bg", tr("Fond"))
        r3 = ttk.Frame(sf)
        r3.pack(fill="x", pady=(6, 0))
        ttk.Label(r3, text="Opacité du fond").pack(side="left")
        lb_a = ttk.Label(r3, width=5)
        ttk.Scale(r3, from_=0, to=100, variable=v_alpha, length=160,
                  command=lambda x: (v_alpha.set(round(float(x) / 5) * 5))).pack(side="left", padx=6)
        lb_a.pack(side="left")
        v_alpha.trace_add("write", lambda *a: lb_a.configure(text=f"{v_alpha.get()} %"))
        lb_a.configure(text=f"{v_alpha.get()} %")
        ttk.Checkbutton(r3, text="Filet de couleur au bord du bandeau", variable=sb["tc_frame"]).pack(
            side="left", padx=(12, 0))
        presets = {tr("Modèles…"): None,
                   tr("Classique (blanc sur noir)"): ("#ffffff", "", "#000000", "#000000", 60, False),
                   tr("Jaune et rouge"): ("#ffff00", "#ff4040", "#000000", "#002060", 70, True),
                   tr("Vert radio"): ("#7CFC00", "#ffffff", "#000000", "#003000", 75, True),
                   tr("Noir sur blanc"): ("#000000", "#c00000", "", "#ffffff", 80, False),
                   tr("Sans fond (contour seul)"): ("#ffffff", "#ffd700", "#000000", "#000000", 0, False)}
        v_pre = tk.StringVar(value=tr("Modèles…"))

        def apply_preset(*_):
            p = presets.get(v_pre.get())
            if p:
                for k, x in zip(("tc_color", "tc_callcolor", "tc_stroke", "tc_bg"), p[:4]):
                    col[k].set(x)
                v_alpha.set(p[4])
                sb["tc_frame"].set(p[5])
                v_pre.set(tr("Modèles…"))
        cb_pre = ttk.Combobox(r1, textvariable=v_pre, values=list(presets), width=22, state="readonly")
        cb_pre.pack(side="right", padx=(12, 0))
        cb_pre.bind("<<ComboboxSelected>>", apply_preset)
        cv = tk.Label(f, bg="black")
        cv._no_theme = True
        cv.grid(row=10, column=0, columnspan=3, pady=(10, 0))

        def store():
            for k, var in v.items():
                self.conf[k] = var.get().strip()
            for k, var in b.items():
                self.conf[k] = bool(var.get())
            self.conf["tc_pos"] = next(k for k, n in pos_names.items() if n == v_pos.get())
            self.conf["tc_size"] = next(k for k, n in size_names.items() if n == v_size.get())
            self.conf["tc_time"] = next((k for k, n in time_names.items() if n == v_time.get()), "auto")
            self.conf["tc_font"] = v_font.get()
            for k, var in sb.items():
                self.conf[k] = bool(var.get())
            for k, var in col.items():
                self.conf[k] = var.get()
            self.conf["tc_alpha"] = int(v_alpha.get())
            self.save_conf()

        def preview(*_):
            store()
            base = self.src_img.convert("RGB") if self.src_img is not None else \
                Image.new("RGB", (640, 480), (40, 90, 140))
            base = base.copy()
            base.thumbnail((640, 480))
            on = self.conf.get("tc_on")
            self.conf["tc_on"] = True
            try:
                im = self._tc_apply(base)
            finally:
                self.conf["tc_on"] = on
            im = im.copy()
            im.thumbnail((480, 360))
            from PIL import ImageTk
            self._tc_photo = ImageTk.PhotoImage(im)
            cv.configure(image=self._tc_photo)
            self._update_preview()

        for var in list(v.values()) + list(b.values()) + list(sb.values()) + list(col.values()) + [
                v_pos, v_size, v_font, v_alpha]:
            var.trace_add("write", lambda *a: self._tc_preview_later(preview))
        bt = ttk.Frame(f)
        bt.grid(row=11, column=0, columnspan=3, sticky="e", pady=(10, 0))
        ttk.Button(bt, text="OK", command=lambda: (store(), w.destroy(), self._update_preview())).pack(side="left")
        preview()

    def _tc_preview_later(self, fn):
        """Aperçu regroupé (le curseur d'opacité envoie beaucoup d'événements)."""
        if getattr(self, "_tc_job", None):
            self.after_cancel(self._tc_job)
        self._tc_job = self.after(120, lambda: (setattr(self, "_tc_job", None), fn()))

    def _tc_apply(self, base):
        """0.44.8 : bandeau « Ma station » (Mes conditions de trafic d'HFImage) sur l'image émise."""
        if base is None or not self.conf.get("tc_on"):
            return base
        f = getattr(self, "rig_freq", None)
        freq = ("%.3f MHz" % (f / 1e6)).replace(".", ",") if f else ""
        model = getattr(self.rig, "model", "") if getattr(self, "rig", None) is not None else ""
        items = trafic.parts(self.conf, self.callsign(), self.my_loc(), model or "", freq)
        style = {k: self.conf[k] for k in ("tc_font", "tc_bold", "tc_italic", "tc_color", "tc_stroke", "tc_bg",
                                           "tc_alpha", "tc_callcolor", "tc_frame") if k in self.conf}
        return trafic.overlay(base, items, self.conf.get("tc_pos", "bas"), self.conf.get("tc_size", "normale"),
                              style, self.callsign())

    def _tc_key(self):
        """Ce qui change le bandeau (clé du cache de l'image émise ; l'heure y est : refaite avant d'émettre)."""
        if not self.conf.get("tc_on"):
            return None
        f = getattr(self, "rig_freq", None)
        model = getattr(self.rig, "model", "") if getattr(self, "rig", None) is not None else ""
        return (tuple(trafic.parts(self.conf, self.callsign(), self.my_loc(), model or "", str(f or ""))),
                tuple(sorted((k, str(v)) for k, v in self.conf.items() if k.startswith("tc_"))))

    def tx_base(self, limit=None):
        """Image émise sans les bulles : image + incrustations + texte inclus (réduite à la taille d'envoi)."""
        if self.src_img is None:
            return None
        w = self._tx_size() or limit
        if limit and w:
            w = min(w, limit)
        txt = self.inc_text() if self.v_txtinc.get() else None
        key = ("base", id(self.src_img), w, self.deco.key() if self.deco.shown() else "", txt, self._tc_key())
        c = self._prep_cache.get("base")
        if c and c[0] == key:
            return c[1]
        img = ImageOps.exif_transpose(self.src_img)
        img = img.convert("RGBA" if decodlg.trafic.has_alpha(img) else "RGB")
        if w:
            img.thumbnail((w, w), Image.LANCZOS)
        if self.deco.shown():
            img = self.deco.compose(img)[0]
        img = img.convert("RGB")
        if txt is not None:
            img = self._overlay(img)
        img = self._tc_apply(img)                 # 0.44.8 : bandeau « Ma station »
        self._prep_cache["base"] = (key, img)
        return img

    def _prepare(self, wait=True):
        """-> (octets, extension, image d'aperçu). Bulles animées : GIF animé (calculé en tâche de fond
        pour l'aperçu ; wait=False : None tant qu'il n'est pas prêt)."""
        if self.src_img is None:
            raise RuntimeError("choisissez d'abord une image")
        bubs = self.deco.text_bubbles()
        plain = not self.v_txtinc.get() and not self.deco.shown() and not bubs and not self.conf.get("tc_on")
        if self.v_size.get() == "Originale" and plain:
            ext = os.path.splitext(self.src_path)[1].lower().lstrip(".") or "jpg"
            return self.src_bytes, ("jpg" if ext == "jpeg" else ext), self.src_img
        bj = json.dumps(bubs, sort_keys=True)
        # 0.29 : un GIF animé part toujours animé (comme HFImage : bulles dessinées sur chaque image,
        # réduit s'il dépasse 2 Mo ; logo et images incrustées ne sont pas posés sur un GIF animé)
        if self._animated_src() and not bubs and len(self.src_bytes) <= decodlg.GIF_MAX_BYTES:
            return self.src_bytes, "gif", self.src_img.convert("RGB")
        if self._animated_src() or (bubs and bubbles.has_anim(bubs)):
            # GIF animé (émoticônes animées, bandeau défilant, ou GIF d'origine animé)
            key = ("gif", id(self.src_img), self._tx_size(), bj, self.deco.key(),
                   self.inc_text() if self.v_txtinc.get() else None)
            c = self._prep_cache.get("gif")
            if c and c[0] == key:
                return c[1]
            if not wait:
                if self._gif_job != key:
                    self._gif_job = key
                    threading.Thread(target=self._gif_worker, args=(key,), daemon=True).start()
                return None
            res = self._make_gif(key)
            self._prep_cache["gif"] = (key, res)
            return res
        img = self.tx_base()
        if bubs:
            img = bubbles.draw(img, bubs)
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "JPEG", quality=int(self.v_qual.get()), optimize=True)
        return buf.getvalue(), "jpg", img

    def _make_gif(self, key):
        bj = key[3]
        if self._animated_src() and not json.loads(bj):
            data, how = imgfmt.gif_shrink(self.src_bytes, decodlg.GIF_MAX_BYTES)
        elif self._animated_src():
            data, how = bubbles.gif_with_bubbles(self.src_bytes, bj, decodlg.GIF_MAX_BYTES)
        else:
            base = self.tx_base(limit=1024)
            data, how = bubbles.make_gif(base, bj, min(1024, base.width), decodlg.GIF_MAX_BYTES)
        if how:
            self.ui(self.log, "GIF animé : %s" % how)
        im = Image.open(io.BytesIO(data))
        im.seek(0)
        return data, "gif", im.convert("RGB")

    def _gif_worker(self, key):
        try:
            res = self._make_gif(key)
        except Exception as e:
            self.ui(self.log, "GIF animé impossible : %s" % e)
            self._gif_job = None
            return
        self._prep_cache["gif"] = (key, res)
        self._gif_job = None
        self.ui(self._update_preview)

    def _update_preview(self):
        nb = modem.FRAME3_BYTES                   # 0.46 : trame courte, si le lien y tient
        try:
            if len(hframe.encode("F4GOP", 1, 1, self.hyb_cfg()["url"] or "x/", 0, "jpg")) != nb:
                nb = modem.FRAME_BYTES[modem.BAUD]
        except Exception:
            pass
        secs = len(modem.transmission_bits([b"\0" * nb] * self.repeats(), self.baud())) / self.baud()
        if self.src_img is None:
            self._tx_shown = None
            self._set_pic(self.tx_pic, None, "Cliquez ici pour ouvrir une image")
            self.save_conf()
            return
        try:
            res = self._prepare(wait=False)
        except Exception as e:
            self.tx_line.configure(text="  Erreur : %s" % e)
            return
        if res is None:                          # GIF animé en préparation : aperçu fixe en attendant
            img = self.src_img.convert("RGB") if self._animated_src() else \
                bubbles.draw(self.tx_base(), self.deco.text_bubbles())
            self._tx_shown = None
            self._set_pic(self.tx_pic, img.convert("RGB"))
            self.tx_line.configure(text="  Préparation du GIF animé (bulles animées)…")
            return
        data, ext, img = res
        key = (id(data), len(data))
        if getattr(self, "_tx_shown", None) != key:      # 0.29 : GIF animé joué dans l'aperçu
            self._tx_shown = key
            if not (ext == "gif" and self._set_anim(self.tx_pic, data)):
                self._set_pic(self.tx_pic, img.convert("RGB"))
        self.cell[("tx", "size")].configure(text=fmt_size(len(data)))
        self.lb_file.configure(text=os.path.basename(self.src_path)[:40])
        self.tx_line.configure(text="  de %s      %d × %d pixels      %s%s      annonce radio %.1f s" % (
            self.callsign() or "?", img.width, img.height, fmt_size(len(data)),
            "  (GIF animé)" if ext == "gif" and data[:3] == b"GIF" and data != self.src_bytes else "", secs))
        self._preup_schedule(data, ext)
        self.save_conf()

    # ------------------------------------------------- 0.48.9 : dépôt à l'avance
    PREUP_DELAY_MS = 3000         # l'image ne bouge plus depuis 3 s
    PREUP_MAX_AGE = 15 * 60       # un dépôt d'avance plus vieux est refait à l'émission

    def _preup_key(self, data):
        return zlib.crc32(data), len(data)

    def _preup_cfg_key(self, cfg):
        return cfg["host"], cfg["dir"], cfg["url"], self.callsign()

    def _preup_schedule(self, data, ext):
        """Programme le dépôt de l'image TX 3 s après son dernier changement."""
        if self._preup_after is not None:
            try:
                self.after_cancel(self._preup_after)
            except Exception:
                pass
            self._preup_after = None
        if not self.conf.get("preup", True) or self.tx_busy:
            return
        key = self._preup_key(data)
        p = self._preup
        if p and p["key"] == key:
            return                                # déjà déposée
        lu = self.last_upload
        if lu and (lu[2], lu[1]) == key:
            return                                # image déjà envoyée (Renvoyer s'en sert)
        self._preup_after = self.after(self.PREUP_DELAY_MS, lambda: self._preup_start(data, ext))

    def _preup_start(self, data, ext):
        self._preup_after = None
        if not self.conf.get("preup", True) or self.tx_busy:
            return
        cfg = self.hyb_cfg()
        call = self.callsign()
        if not call or not cfg["host"] or not cfg["url"] or not hframe.url_fits(cfg["url"]):
            return
        key = self._preup_key(data)
        if self._preup_busy is not None:          # un dépôt est en cours : celui-ci attend son tour
            if self._preup_busy != key:
                self._preup_next = (data, ext)
            return
        p = self._preup
        if p and p["key"] == key and p["cfg"] == self._preup_cfg_key(cfg):
            return
        self._preup_busy = key
        self._preup_frac = 0.0
        threading.Thread(target=self._preup_worker, args=(data, ext, cfg, call), daemon=True,
                         name="depot-avance").start()

    def _preup_worker(self, data, ext, cfg, call):
        ext = ext if ext in hframe.EXTS else "jpg"
        stamp = int(time.time())
        name = hframe.file_name(call, stamp, ext)
        t0 = time.time()

        def prog(fr):
            self._preup_frac = fr
        try:
            keep = int(self.conf["hyb"].get("keep", 10) or 0)
            hybrid.upload(cfg, name, data, progress=prog, keep=keep, call=call)
            url, base = hybrid.verify_public(cfg, name, data)
            self._preup = {"key": self._preup_key(data), "cfg": self._preup_cfg_key(cfg), "name": name,
                           "base": base, "stamp": stamp, "ext": ext, "t": time.time()}
            self.ui(self.log, tr("Image TX déposée à l'avance ({0}, {1} s) : l'émission partira tout de suite.")
                    .format(fmt_size(len(data)), ("%.1f" % (time.time() - t0)).replace(".", ",")))
        except Exception as e:
            self.ui(self.log, tr("Dépôt à l'avance impossible ({0}) : l'image sera déposée à l'émission.").format(e))
        finally:
            self._preup_busy = None
            nxt, self._preup_next = self._preup_next, None
            if nxt is not None:
                self.ui(self._preup_start, *nxt)

    def _preup_ready(self, data, cfg):
        """-> dépôt d'avance utilisable pour ces octets, en attendant la fin s'il est en cours ; ou None."""
        if not self.conf.get("preup", True):
            return None
        key = self._preup_key(data)
        while self._preup_busy == key:            # dépôt d'avance de cette image en cours : on le suit
            if self.stop_tx_flag.is_set():
                raise _TxStopped()
            fr = self._preup_frac
            self.ui(self.tx_bar.set, fr)
            self.ui(self.cell[("tx", "xfer")].configure, text="%.0f %%" % (100 * fr))
            self.ui(self._tx_btn_phase, tr("■ Dépôt {0} %").format("%.0f" % (100 * fr)), "upload")
            time.sleep(0.2)
        p = self._preup
        if p and p["key"] == key and p["cfg"] == self._preup_cfg_key(cfg) \
                and time.time() - p["t"] < self.PREUP_MAX_AGE:
            return p
        return None

    # --------------------------------------------------------- serveur FTP
    def hyb_cfg(self):
        h = self.conf["hyb"]
        d = (h.get("dir") or "").strip().strip("/")
        url = h.get("url", "").strip()
        if url:
            url = url.rstrip("/") + "/"
        hf = hfimage_dir()
        if hf is not None and same_dir(d, hf) or (hf is None and same_dir(d, "hfimage")):
            # même dossier qu'HFImage : sous-dossier, le ménage n'efface jamais ses images
            d = (d + "/" if d else "") + SUBDIR
            url = (url + SUBDIR + "/") if url else ""
        return {"host": h.get("host", "").strip(), "port": int(h.get("port") or 21),
                "user": h.get("user", "").strip(), "password": hybrid.unprotect(h.get("pass", "")),
                "dir": d, "tls": bool(h.get("tls")), "url": url}

    @_timed("Serveur hybride")
    def server_dialog(self):
        ServerDialog(self)

    # ------------------------------------------------- site web / Digi-Sites (comme HFImage)
    def _web_cfg(self):
        c = self.hyb_cfg()                         # même serveur FTP que le mode hybride…
        if self.conf.get("web_own"):               # …ou un serveur à part
            try:
                port = int(self.conf.get("web_port") or 21)
            except (TypeError, ValueError):
                port = 21
            c.update(host=str(self.conf.get("web_host") or "").strip(), port=port,
                     user=str(self.conf.get("web_user") or "").strip(),
                     password=hybrid.unprotect(self.conf.get("web_pass") or ""),
                     tls=bool(self.conf.get("web_tls")))
        c.update(dir=self.conf.get("web_dir", "") or "", url=self.conf.get("web_url", ""),
                 count=int(self.conf.get("web_count", 20) or 20), call=self.callsign() or "NOCALL")
        return c

    def _web_caption(self, call, when=None):
        parts = [call or "?", time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(when or time.time())), "GMSK"]
        band = audio.band_of(self.rig_freq) if self.rig_freq else ""
        if band:
            parts.append(band)
        return "  ".join(parts)

    def _web_blocked(self, call):
        skip = {c.strip().upper() for c in str(self.conf.get("web_block", "")).replace(";", ",").split(",")}
        return (call or "").upper() in skip

    def _web_queue(self, kind, path, call):
        """Mise en ligne automatique d'une image reçue (image1…) ou émise (TX1…)."""
        if not self.conf.get("web_on") or not path or not os.path.exists(path):
            return
        if kind == "tx" and not self.conf.get("web_tx", True):
            return
        if kind == "rx" and self._web_blocked(call):
            return
        if not self._web_cfg()["host"]:
            self.log("Site web : serveur FTP non réglé (Réglages → Serveur hybride, ou Site web / Digi-Sites).")
            return
        cap = self._web_caption(call if kind == "rx" else tr("émise par") + " " + (call or "?"))
        self.web.add(self._web_cfg(), kind, path, cap)

    def _web_recent(self):
        """Dernières images reçues et émises (de la plus récente à la plus ancienne)."""
        out = []
        for d, kind in ((RX_DIR, "rx"), (TX_DIR, "tx")):
            lst = []
            for p in self._list_images(d):
                call = os.path.basename(p).split("_")[0]
                if kind == "rx" and self._web_blocked(call):
                    continue
                if kind == "tx" and not self.conf.get("web_tx", True):
                    break
                lst.append((p, self._web_caption(call if kind == "rx" else tr("émise par") + " " + call,
                                                 os.path.getmtime(p))))
            out.append(lst)
        return out[0], out[1]

    def _web_label(self):
        if not hasattr(self, "lb_web"):
            return
        u = websync.page_url(self._web_cfg())
        if self.conf.get("web_on") and u:
            txt = ("Mise en ligne automatique : OUI%s\nAdresse à donner à Digi-Sites : %s\nPage de vos images : %s"
                   % ("  (images émises aussi)" if self.conf.get("web_tx", True) else "",
                      websync.digisites_url(self._web_cfg()), u))
        else:
            txt = "Mise en ligne automatique : non  —  chaque image reçue peut aller sur votre site (image1), comme HFImage."
        if hasattr(self, "lb_web"):
            self.lb_web.configure(text=txt)

    def _rx_menu(self, ev):
        if not self.current or not os.path.exists(self.current):
            return
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Mettre cette image en ligne (Site web / Digi-Sites)", command=self.web_upload_shown)
        m.add_command(label="Ouvrir l'image", command=self.open_current)
        m.add_command(label="Copier l'image", command=lambda: self.copy_image(self.current))    # 0.47.8
        m.add_separator()                         # 0.47.11 : demande de W0TTP
        m.add_command(label=tr("Retirer de l'écran"), command=self.hide_rx)
        m.add_command(label=tr("Supprimer l'image…"), command=self.delete_rx)
        m.tk_popup(ev.x_root, ev.y_root)

    def hide_rx(self):
        """0.47.11 : l'image reçue disparaît de l'écran (onglet RX, vignette, mode réduit) ; le fichier
        reste dans le dossier des images reçues."""
        self.current = None
        self._set_pic(self.rx_pic, None, tr("Image retirée de l'écran"))
        self._thumb_src = None
        w, h = self.thumb_box
        blank = Image.new("RGB", (max(1, int(w)), max(1, int(h))), self._pic_bg())
        self._imgs["thumb"] = ctk.CTkImage(blank, blank, size=(int(w), int(h)))
        self.thumb.configure(image=self._imgs["thumb"])
        self.lb_from.configure(text="—")
        self.rx_line.configure(text="")
        if self.cmp is not None and self._cmp_side == "RX":
            self._cmp_paint()

    def delete_rx(self):
        """0.47.11 : supprime le fichier de l'image affichée (après confirmation) et la retire de l'écran."""
        p = self.current
        if not p or not os.path.exists(p):
            return
        if not messagebox.askyesno("TxPix", tr("Supprimer {0} ?").format(os.path.basename(p)), parent=self):
            return
        self.hide_rx()
        try:
            os.remove(p)
            self.log(tr("Image supprimée : {0}").format(os.path.basename(p)))
        except OSError as e:
            self.log(tr("Impossible de supprimer {0} : {1}").format(os.path.basename(p), e))
        self._fill_grid(self.grid_rx)

    def web_upload_shown(self):
        """Clic droit sur l'image RX : mise en ligne de cette image (si elle a été manquée)."""
        p = self.current
        cfg = self._web_cfg()
        if not cfg["host"]:
            messagebox.showinfo("TxPix", "Serveur FTP non réglé : Réglages → Serveur hybride, ou Site web / Digi-Sites.")
            return
        call = os.path.basename(p).split("_")[0]
        tx = os.path.dirname(os.path.abspath(p)) == os.path.abspath(TX_DIR)
        self.web.add(cfg, "tx" if tx else "rx", p,
                     self._web_caption((tr("émise par") + " " + call) if tx else call, os.path.getmtime(p)))
        self.log("Site web : image envoyée sur le serveur FTP (%s)." % os.path.basename(p))

    @_timed("Site web")
    def web_dialog(self):
        w = getattr(self, "_web_win", None)
        if w is not None and w.winfo_exists():
            w.lift()
            return
        self._style_ttk()
        w = self._web_win = tk.Toplevel(self)
        w.title("Site web / Digi-Sites")
        w.transient(self)
        w.resizable(False, False)
        f = ttk.Frame(w, padding=12)
        f.pack(fill="both", expand=True)
        v_on = tk.BooleanVar(value=bool(self.conf.get("web_on")))
        v_tx = tk.BooleanVar(value=bool(self.conf.get("web_tx", True)))
        v_dir = tk.StringVar(value=self.conf.get("web_dir", ""))
        v_url = tk.StringVar(value=self.conf.get("web_url", ""))
        v_n = tk.StringVar(value=str(self.conf.get("web_count", 20)))
        v_block = tk.StringVar(value=self.conf.get("web_block", ""))
        ttk.Label(f, text=tr("Comme HFImage et EasyPal : chaque image reçue est mise en ligne sur votre site sous le nom\n"
                             "image1, sans extension (les précédentes glissent : image2, image3…), avec indicatif,\n"
                             "date UTC, GMSK et bande. Digi-Sites lit image1 à la racine du site (dossier vide).\n"
                             "Vos images émises vont dans TX1.jpg … TX5.jpg ; la page s'appelle txpix.html."),
                  justify="left").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(f, text="Mettre en ligne les images reçues", variable=v_on).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Checkbutton(f, text="Mettre aussi en ligne mes images émises (TX1 … TX5)", variable=v_tx).grid(
            row=2, column=0, columnspan=2, sticky="w")
        rows = [("Dossier sur le serveur", ttk.Entry(f, textvariable=v_dir, width=30)),
                ("Lien public de ce dossier", ttk.Entry(f, textvariable=v_url, width=40)),
                ("Nombre d'images reçues gardées", ttk.Combobox(f, textvariable=v_n, values=["10", "20", "30", "50"],
                                                                width=5, state="readonly")),
                ("Ne pas mettre en ligne (indicatifs)", ttk.Entry(f, textvariable=v_block, width=30))]
        for i, (lab, wd) in enumerate(rows):
            ttk.Label(f, text=lab).grid(row=3 + i, column=0, sticky="w", pady=2)
            wd.grid(row=3 + i, column=1, sticky="w", padx=6, pady=2)
        v_own = tk.BooleanVar(value=bool(self.conf.get("web_own")))
        v_host = tk.StringVar(value=self.conf.get("web_host", ""))
        v_port = tk.StringVar(value=str(self.conf.get("web_port", 21)))
        v_user = tk.StringVar(value=self.conf.get("web_user", ""))
        v_pass = tk.StringVar(value=hybrid.unprotect(self.conf.get("web_pass") or ""))
        v_tls = tk.BooleanVar(value=bool(self.conf.get("web_tls")))
        sf = ttk.LabelFrame(f, padding=6)
        sf.configure(labelwidget=ttk.Checkbutton(sf, text="Autre serveur FTP pour le site (sinon : celui du mode "
                                                            "hybride)", variable=v_own, command=lambda: own_ui()))
        sf.grid(row=7, column=0, columnspan=2, sticky="we", pady=(8, 0))
        own_w = []
        for i, (lab, var, wd) in enumerate((("Serveur FTP", v_host, 30), ("Port", v_port, 6),
                                            ("Identifiant", v_user, 30), ("Mot de passe", v_pass, 30))):
            ttk.Label(sf, text=lab).grid(row=i, column=0, sticky="w", pady=1)
            e = ttk.Entry(sf, textvariable=var, width=wd, show="•" if var is v_pass else "")
            e.grid(row=i, column=1, sticky="w", padx=6, pady=1)
            own_w.append(e)
            if var is v_pass:                     # 0.49.20 (F4EEH)
                bt = ttk.Button(sf, width=10)
                bt.grid(row=i, column=2, sticky="w", pady=1)
                passbtn.link(e, bt)
                own_w.append(bt)
        ck_tls = ttk.Checkbutton(sf, text="FTPS (connexion chiffrée)", variable=v_tls)
        ck_tls.grid(row=4, column=1, sticky="w", padx=6)
        own_w.append(ck_tls)

        def own_ui():
            for e in own_w:
                e.state(["!disabled"] if v_own.get() else ["disabled"])
        own_ui()
        lb = ttk.Label(f, text="", foreground="#2fa84f", wraplength=540, justify="left")
        lb.grid(row=8, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(f, text=tr("Serveur FTP, identifiant et mot de passe : ceux du mode hybride (Réglages),\n"
                          "ou ceux de « Autre serveur FTP pour le site ».\n"
                          "Dossier vide = racine du site (comme EasyPal et HFImage).\n"
                          "Ex. qsl.net : dossier vide, lien https://www.qsl.net/f4gop\n"
                          "Ex. : dossier « dsstv », lien http://monsite.free.fr/dsstv"),
                  justify="left").grid(row=9, column=0, columnspan=2, sticky="w", pady=(6, 0))

        def store():
            d = v_dir.get().strip()
            if "://" in d or d.lower().startswith("www."):
                if not v_url.get().strip():
                    u = d if "://" in d else "https://" + d
                    if u.rsplit("/", 1)[-1].lower().startswith(("image", "tx", "txpix", "hfimage")):
                        u = u.rsplit("/", 1)[0]
                    v_url.set(u)
                d = ""
                v_dir.set("")
                messagebox.showinfo("TxPix", "« Dossier sur le serveur » est le dossier FTP (ex. dsstv), pas une "
                                               "adresse web. L'adresse a été placée dans « Lien public » et le dossier "
                                               "mis à la racine du site : vérifiez avant d'envoyer.", parent=w)
            try:
                port = int(v_port.get() or 21)
            except ValueError:
                port = 21
            h = v_host.get().strip()
            for pre in ("ftp://", "ftps://", "http://", "https://"):
                if h.lower().startswith(pre):
                    h = h[len(pre):]
            self.conf.update(web_on=bool(v_on.get()), web_tx=bool(v_tx.get()),
                             web_dir=d.strip("/"), web_url=v_url.get().strip(),
                             web_count=int(v_n.get() or 20), web_block=v_block.get().strip(),
                             web_own=bool(v_own.get()), web_host=h.strip("/"), web_port=port,
                             web_user=v_user.get().strip(), web_pass=hybrid.protect(v_pass.get()),
                             web_tls=bool(v_tls.get()))
            self.save_conf()
            self._web_label()
            u = websync.page_url(self._web_cfg())
            lb.configure(text=("Adresse à donner à Digi-Sites : %s\nPage de vos images : %s"
                               % (websync.digisites_url(self._web_cfg()), u)) if u else "")

        def send_page():
            store()
            if not v_url.get().strip():
                messagebox.showerror("TxPix", "Renseignez le lien public du dossier (adresse web où l'on voit "
                                                "les images).", parent=w)
                return
            if not self._web_cfg()["host"]:
                messagebox.showerror("TxPix", "Réglez d'abord le serveur FTP (Réglages → Serveur hybride, ou "
                                                "« Autre serveur FTP pour le site » ci-dessus).", parent=w)
                return
            rx, tx = self._web_recent()
            self.web.resync(self._web_cfg(), rx, tx)
            lb.configure(text="Envoi de la page en cours… (résultat dans le Journal)")

        def test_site():
            store()
            cfg = self._web_cfg()
            if not cfg["host"] or not cfg["url"]:
                messagebox.showerror("TxPix", "Renseignez le serveur FTP et le lien public du dossier.", parent=w)
                return
            lb.configure(text="Test du serveur du site en cours…")

            def run():
                try:
                    url, base = hybrid.test_server(cfg)
                    msg = "Site web : serveur OK, dépôt FTP et lecture par le lien public réussis."
                    if base.rstrip("/") != cfg["url"].rstrip("/"):
                        msg += "\nLien public à corriger : %s" % base
                    self.ui(self.log, msg)
                    self.ui(messagebox.showinfo, "TxPix", msg)
                except Exception as e:
                    self.ui(self.log, "Test du serveur du site échoué : %s" % e)
                    self.ui(messagebox.showerror, "TxPix", "Test du serveur du site échoué :\n%s" % e)
            threading.Thread(target=run, daemon=True).start()

        b = ttk.Frame(f)
        b.grid(row=10, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(b, text="Tester le serveur", command=test_site).pack(side="left", padx=(0, 6))
        ttk.Button(b, text="Envoyer la page maintenant", command=send_page).pack(side="left")
        ttk.Button(b, text="Enregistrer", command=lambda: (store(), self.log("Site web : réglages enregistrés."))
                   ).pack(side="left", padx=6)
        ttk.Button(b, text="Fermer", command=lambda: (store(), w.destroy())).pack(side="left")
        store()

    # --------------------------------------------------------------- émission
    def _tx_btn_stop(self, on):
        """0.44.7 : pendant tout l'envoi, ÉMISSION devient « ■ ARRÊTER » (rouge)."""
        b = self.btn_tx
        if on:
            if not hasattr(self, "_tx_btn_look"):
                self._tx_btn_look = {k: b.cget(k) for k in ("text", "fg_color", "hover_color")}
            # 0.49.5 : préparation en orange ; rouge seulement quand le poste émet (_tx_btn_phase « air »)
            b.configure(state="normal", text=tr("■ ARRÊTER"), fg_color=TX_PHASE["upload"][0],
                        hover_color=TX_PHASE["upload"][1], text_color="#ffffff", command=self.stop_tx)
            self._fit_btn_fonts()
        else:
            look = getattr(self, "_tx_btn_look", None)
            b.configure(command=self.send, text=(look or {}).get("text", tr("ÉMISSION")), state="normal")
            self._btn_sig = None                  # 0.49.5 : retour à la couleur des autres boutons
            self._style_buttons()
            self._fit_btn_fonts()

    def _tx_btn_phase(self, text, kind):
        """0.48.9 : le bouton ■ ARRÊTER montre où en est l'envoi (dépôt, attente, émission)."""
        if not self.tx_busy:
            return
        col = TX_PHASE[kind]
        b = self.btn_tx
        if b.cget("text") != text:
            b.configure(text=text, fg_color=col[0], hover_color=col[1], text_color="#ffffff")
            self._fit_btn_fonts()                 # 0.49.5 : texte plus long : police 10 si besoin

    def send(self):
        if self.tx_busy:
            self.stop_tx()
            return
        if not self.callsign():
            messagebox.showerror("TxPix", "Indiquez votre indicatif (Réglages).")
            return
        try:
            data, ext, img = self._prepare()
        except Exception as e:
            messagebox.showerror("TxPix", str(e))
            return
        cfg = self.hyb_cfg()
        if not cfg["host"] or not cfg["url"]:
            messagebox.showerror("TxPix", "Réglez d'abord le serveur hybride (Réglages).")
            return
        self._prev_crc = self.last_sent_crc       # 0.44.7 : nouvelle image : la liste Rx OK repart de zéro
        self.last_sent_crc = -1
        self._fill_rxok()
        self._start_tx(self._send_worker, data, ext, cfg)

    def resend(self):
        if self.tx_busy:
            return
        if self.last_upload is None:
            self.log("Aucune image envoyée pour l'instant.")
            self.set_status("Aucune image envoyée pour l'instant.")
            return
        self._start_tx(self._announce_worker, *self.last_upload)

    def _start_tx(self, fn, *args):
        self.tx_busy = True
        self.stop_tx_flag.clear()
        self._tx_btn_stop(True)                   # 0.44.7 : ÉMISSION -> ■ ARRÊTER
        self.tx_bar.set(0)
        threading.Thread(target=self._tx_thread, args=(fn, args), daemon=True).start()

    def _tx_thread(self, fn, args):
        try:
            fn(*args)
        except _TxStopped:
            self.ui(self.log, tr("Envoi arrêté : rien n'a été émis."))
            self.ui(self.set_status, tr("Envoi arrêté."))
        except Exception as e:
            self.ui(self.log, "ERREUR : %s" % e)
            self.ui(self.set_status, "Erreur : %s" % e)
        finally:
            self.tx_busy = False
            if self.last_sent_crc == -1:          # envoi arrêté ou raté avant le dépôt : liste d'avant
                self.last_sent_crc = self._prev_crc
                self.ui(self._fill_rxok)
            self.ui(self._tx_btn_stop, False)

    def _send_worker(self, data, ext, cfg):
        call = self.callsign()
        if not hframe.url_fits(cfg["url"]):
            raise RuntimeError("lien public du dossier trop long pour la trame radio "
                               "(%d caractères au plus) : raccourcir le dossier" % hframe.URL_MAX)
        ext = ext if ext in hframe.EXTS else "jpg"
        if self._preup_after is not None:         # 0.48.9 : plus de dépôt d'avance programmé
            self.ui(self._preup_cancel)
        pre = self._preup_ready(data, cfg)
        if pre is not None:
            self.ui(self.log, tr("Image déjà déposée à l'avance : émission immédiate."))
            self.ui(self.tx_bar.set, 1)
            self.ui(self.cell[("tx", "xfer")].configure, text="100 %")
            self._preup = None
            self._sent_done(pre["base"], data, pre["stamp"], pre["ext"], pre["name"], call)
            return
        stamp = int(time.time())
        name = hframe.file_name(call, stamp, ext)
        self.ui(self.set_status, "Envoi de l'image sur %s…" % cfg["host"])
        self.ui(self.log, "Hybride : dépôt de %s sur %s…" % (fmt_size(len(data)), cfg["host"]))
        def prog(fr):
            if self.stop_tx_flag.is_set():        # 0.44.7 : ■ ARRÊTER pendant le dépôt
                raise _TxStopped()
            self.ui(self.tx_bar.set, fr)
            self.ui(self.cell[("tx", "xfer")].configure, text="%.0f %%" % (100 * fr))
            self.ui(self._tx_btn_phase, tr("■ Dépôt {0} %").format("%.0f" % (100 * fr)), "upload")
        keep = int(self.conf["hyb"].get("keep", 10) or 0)
        t0 = time.time()
        hybrid.upload(cfg, name, data, progress=prog, keep=keep, call=call)
        t1 = time.time()
        self.ui(self.set_status, "Vérification du lien public…")
        self.ui(self._tx_btn_phase, tr("■ Vérification"), "upload")
        if self.stop_tx_flag.is_set():
            raise _TxStopped()
        url, base = hybrid.verify_public(cfg, name, data)
        if self.stop_tx_flag.is_set():
            raise _TxStopped()
        self.ui(self.log, "Hybride : image en ligne et vérifiée : %s" % url)
        self.ui(self.log, tr("Votre image déposée en {0} s, lien vérifié en {1} s").format(
            ("%.1f" % (t1 - t0)).replace(".", ","), ("%.1f" % (time.time() - t1)).replace(".", ",")))
        self._sent_done(base, data, stamp, ext, name, call)

    def _preup_cancel(self):
        if self._preup_after is not None:
            try:
                self.after_cancel(self._preup_after)
            except Exception:
                pass
            self._preup_after = None

    def _sent_done(self, base, data, stamp, ext, name, call):
        """Image en ligne et vérifiée : on la retient, puis l'annonce part."""
        self.last_upload = (base, len(data), zlib.crc32(data), stamp, ext)
        self.sent[zlib.crc32(data)] = name
        self.last_sent_crc = zlib.crc32(data)        # 0.43 : carte « Dernière image »
        try:
            os.makedirs(TX_DIR, exist_ok=True)
            with open(os.path.join(TX_DIR, name), "wb") as fh:
                fh.write(data)
            self.ui(self._web_queue, "tx", os.path.join(TX_DIR, name), call)
        except OSError:
            pass
        if self.stop_tx_flag.is_set():
            raise _TxStopped()
        self._announce_worker(*self.last_upload)

    def _announce_worker(self, base, size, crc, stamp, ext):
        self.sent.setdefault(crc, hframe.file_name(self.callsign(), stamp, ext))
        payload = hframe.encode(self.callsign(), size, crc, base, stamp, ext, self.my_loc())
        self._tx_frames(payload, self.repeats(), "l'annonce")

    # ------------------------------------------------------- émission commune
    def _wav48(self, path, lvl):
        """Fichier WAV -> son mono 48 kHz (float32) au niveau d'émission."""
        fs, x = dsp.read_wav(path)
        x = np.asarray(x, dtype=np.float64)
        if x.ndim > 1:
            x = x.mean(axis=1)
        peak = np.abs(x).max() or 1.0
        x = x / peak
        if fs != FS_CARD:
            x = dsp.resample(x, int(fs), FS_CARD)
        return (0.9 * lvl * x).astype(np.float32)

    WAIT_CALM_S = 2.0          # 0.44.9 : la station repassée en réception, encore 2 s avant d'émettre
    WAIT_MAX_S = 300           # 0.44.9 : 5 min au plus
    BANDS = ((1800e3, 2000e3, "160 m"), (3500e3, 4000e3, "80 m"), (5250e3, 5450e3, "60 m"),
             (7000e3, 7300e3, "40 m"), (10100e3, 10150e3, "30 m"), (14000e3, 14350e3, "20 m"),
             (18068e3, 18168e3, "17 m"), (21000e3, 21450e3, "15 m"), (24890e3, 24990e3, "12 m"),
             (28000e3, 29700e3, "10 m"), (50000e3, 54000e3, "6 m"))

    @classmethod
    def band_of(cls, hz):
        for lo, hi, name in cls.BANDS:
            if lo <= hz <= hi:
                return name
        return None

    def _freq_busy(self):
        """0.44.9 (demande de F4GOP) : occupée si une station de la liste est en rouge (en émission)
        sur la même bande, ou si une trame TxPix est en cours de réception (mot de synchro presque
        parfait : le bruit ne le déclenche pas). Plus de critère de niveau sonore (trop sensible au bruit).
        -> raison, ou None."""
        now = time.time()
        if self.in_stream is not None:
            d = self.rx_demod
            if d is not None and now - getattr(d, "last_strong", 0) < 2:
                return tr("trame TxPix en cours")
        f = getattr(self, "rig_freq", None) or self.dial_hz()
        if f:
            band = self.band_of(f)
            me = hframe.file_call(self.callsign() or "#")
            for d in list(self.online.values()):
                try:
                    g = int(d.get("freq") or 0)
                except (TypeError, ValueError):
                    continue
                same = (band is not None and self.band_of(g) == band) or abs(g - int(f)) <= 3000
                c = str(d.get("call") or "")
                if same and self._tx_live(d, now) and c and hframe.file_call(c) != me \
                        and now - float(d.get("seen") or 0) < 60:
                    return tr("{0} en émission sur {1}").format(c, band or ("%.3f MHz" % (g / 1e6)).replace(".", ","))
        return None

    def _wait_free(self, what):
        """« Attendre fréquence libre » : départ 2 s après la fin de l'émission attendue (5 min au plus)."""
        if not self.v_waitfree.get():
            return True
        t0 = time.time()
        calm_since = None
        said = None
        while time.time() - t0 < self.WAIT_MAX_S:
            if self.stop_tx_flag.is_set():
                return False
            why = self._freq_busy()
            now = time.time()
            if why is None:
                if not said:                      # 0.48.19 : libre dès le départ -> pas d'attente
                    return True
                calm_since = calm_since or now
                if now - calm_since >= self.WAIT_CALM_S:
                    if said:
                        self.ui(self.log, tr("Fréquence libre : départ de l'émission ({0}).").format(tr(what)))
                    return True
            else:
                calm_since = None
                if why != said:
                    self.ui(self.log, tr("Fréquence occupée ({0}) : émission en attente ({1}).").format(why, tr(what)))
                    said = why
                self.ui(self._tx_btn_phase, tr("■ Fréquence occupée"), "wait")
                self.ui(self.set_status, tr("Fréquence occupée ({0}) : en attente {1} s…").format(
                    why, int(now - t0)))
            time.sleep(0.25)
        self.ui(self.log, tr("Fréquence toujours occupée après 5 min : {0} annulé.").format(tr(what)))
        return False

    def _transmit(self, sig, what, wrap_wav=True, wait=True):
        """Passe en émission et joue `sig` (48 kHz). Ajoute begin.wav / end.wav s'ils existent."""
        if wait and not self._wait_free(what):
            return False
        lvl, fc = float(self.v_lvl.get()), int(self.v_fc.get())
        parts = []
        if wrap_wav:
            for name in ("begin.wav",):
                pth = os.path.join(WAV_DIR, name)
                if os.path.exists(pth):
                    try:
                        parts.append(self._wav48(pth, lvl))
                        parts.append(np.zeros(int(0.3 * FS_CARD), np.float32))
                    except Exception as e:
                        self.ui(self.log, "%s illisible : %s" % (name, e))
        parts.append(np.asarray(sig, np.float32))
        if wrap_wav:
            pth = os.path.join(WAV_DIR, "end.wav")
            if os.path.exists(pth):
                try:
                    parts.append(np.zeros(int(0.3 * FS_CARD), np.float32))
                    parts.append(self._wav48(pth, lvl))
                except Exception as e:
                    self.ui(self.log, "end.wav illisible : %s" % e)
        sig = np.concatenate(parts)
        method = self.radio_cfg.get("ptt", "VOX")
        if method == "VOX":                       # 0,5 s de porteuse : le VOX bascule
            k = int(0.5 * FS_CARD)
            lead = (0.7 * lvl * np.sin(2 * np.pi * fc * np.arange(k) / FS_CARD)).astype(np.float32)
            sig = np.concatenate([lead, sig])
        rig = self._rig_open()
        if not self._wait_rig_free(rig, what):   # 0.43.1 : poste partagé avec HFImage
            return False
        data_back = self._data_auto_on(rig)       # DATA auto : LSB -> LSB-DATA juste avant d'émettre
        ptt = radio.Ptt(self._ptt_cfg(rig), rig)
        dur = len(sig) / FS_CARD
        self.rx_pause = True
        self.ui(self.set_status, "ÉMISSION : %s (%.1f s)…" % (what, dur))
        self.ui(self._tx_btn_phase, tr("■ EN ÉMISSION"), "air")
        self.ui(self.log, "Émission : %s, %.1f s, PTT %s" % (what, dur, method))
        try:
            ptt.tx()
            self.on_air = True                    # 0.49.12 : « en émission » pour les autres seulement maintenant
            self.ui(self._net_push)
            time.sleep(0.15)
            diag.step("sortie audio : ouverture %s (émission)…" % self.v_out.get())
            sd.play(sig, FS_CARD, device=self._dev_index(self.v_out.get()))
            self.tx_mon = sig                     # la cascade montre notre émission
            t0 = time.time()
            while time.time() - t0 < dur + 0.1:
                if self.stop_tx_flag.is_set():
                    sd.stop()
                    self.ui(self.log, "Émission arrêtée.")
                    break
                self.ui(self.tx_bar.set, min(1, (time.time() - t0) / dur))
                time.sleep(0.1)
            sd.wait()
            diag.step("sortie audio : fermée")
            time.sleep(0.1)
        finally:
            err = ptt.close()
            if self.on_air:
                self.on_air = False
                self.ui(self._net_push)
            self.tx_mon = None
            self.rx_hold = time.time() + 0.6      # le poste repasse en réception (AGC, relais)
            self.rx_pause = False
            self._listen_t = time.time()          # 0.43.2
            if err:
                self.ui(self.log, "ATTENTION : retour en réception impossible (%s) - vérifiez le poste !" % err)
            self._data_auto_off(rig, data_back)   # retour en LSB / USB (phonie)
        self.ui(self.set_status, tr("Émission terminée ({0}).").format(tr(what)))
        return True

    # ------------------------------------------------------------- « DATA auto » (0.30)
    def _data_auto_toggle(self):
        self.conf["data_policy"] = "none" if self.conf.get("data_policy") == "auto" else "auto"
        self.save_conf()
        self._data_auto_paint()
        on = self.conf["data_policy"] == "auto"
        self.log("DATA auto %s : %s" % ("allumé" if on else "éteint",
                                        "le poste passe en DATA pour émettre, puis revient en LSB / USB / FM" if on
                                        else "TxPix ne touche pas au mode du poste"))
        if on and radio.rig_entry(self.radio_cfg["rig"])["kind"] == "none":
            self.log("DATA auto : aucun poste en CAT (Poste radio…) : le mode ne peut pas être changé.")

    def _data_auto_paint(self):
        b = getattr(self, "btn_dauto", None)
        if b is None:
            return
        if self.conf.get("data_policy") == "auto":
            b.configure(fg_color=C_OK, hover_color=C_OK, text_color="#ffffff")
        else:
            b.configure(fg_color=C_CARD2, hover_color=C_BORDER, text_color=C_MUTED)

    def _data_auto_on(self, rig):
        """DATA auto : LSB / USB / FM -> LSB-DATA / USB-DATA / FM-DATA juste avant d'émettre.
        -> mode à remettre après l'émission (« LSB » / « USB » / « FM »), ou None.
        0.49.15 (M0GRY) : FM -> FM-DATA (SSTV numérique en FM sur 144 MHz)."""
        if self.conf.get("data_policy") != "auto" or rig is None or not getattr(rig, "reads_freq", True):
            return None
        t0 = time.time()
        try:
            with self.rig_lock:
                m = (rig.mode() or "").upper().replace(" ", "")
                if not m or rig.is_data(m):
                    return None                   # déjà en DATA (ou mode inconnu) : rien à faire
                if rig.is_fm(m):
                    if not getattr(rig, "fm_data", False):
                        self.ui(self.log, tr("DATA auto : cette liaison avec le poste (%s) ne sait pas passer en "
                                             "FM-DATA, poste laissé en FM.") % (rig.model or rig.kind))
                        return None
                    m = "FM"
                elif m not in ("LSB", "USB"):
                    self.ui(self.log, tr("DATA auto : le poste est en %s, mode laissé tel quel.") % m)
                    return None
                rig._side_hint = m                # 0.48.19 : mode déjà lu, pas de deuxième lecture
                try:
                    ok, msg = rig.set_mode("data")
                finally:
                    rig._side_hint = None
                time.sleep(0.1)
            self.ui(self.log, tr("DATA auto : %s (%s s).") % (tr(msg.rstrip(". ")),
                                                             ("%.1f" % (time.time() - t0)).replace(".", ",")))
            return m
        except Exception as e:
            self.ui(self.log, "DATA auto : %s" % e)
            self.ui(self.log, tr("ATTENTION : DATA auto impossible, le poste est resté en phonie : le son de la "
                                 "carte risque de ne pas être émis (passez le poste en DATA à la main)."))
            return None

    def _data_auto_off(self, rig, side):
        """Après l'émission : retour en LSB / USB / FM (phonie), vérifié par le CAT."""
        if not side or rig is None:
            return
        time.sleep(0.5)                           # le poste finit de repasser en réception
        m = ""
        for _ in range(3):
            try:
                with self.rig_lock:
                    rig.set_voice(side)
                    time.sleep(0.4)
                    m = rig.mode() or ""
                if rig.voice_ok(m, side):
                    self.ui(self.log, tr("DATA auto : retour en %s.") % side)
                    return
            except Exception as e:
                m = str(e)
            time.sleep(0.3)
        self.ui(self.log, tr("DATA auto : retour en %s non confirmé (mode lu : %s)") % (side, m or "?"))

    def _tx_frames(self, payload, n, what, wrap_wav=True):
        b, fc, lvl = self.baud(), int(self.v_fc.get()), float(self.v_lvl.get())
        frames = list(payload) * n if isinstance(payload, list) else [payload] * n   # 0.46.4 : long message
        tx = modem.TxStream(modem.transmission_bits(frames, b), b, fc, fs=FS_CARD, amplitude=lvl)
        return self._transmit(tx.read(tx.total), what, wrap_wav)

    def stop_tx(self):
        if self.tx_busy and not self.stop_tx_flag.is_set():
            self.log(tr("Arrêt demandé : l'envoi s'arrête."))
        self.stop_tx_flag.set()

    # ----------------------------------------------------------- Accord, ID
    def tune(self):
        """Accord : porteuse de 3 s à la fréquence centrale (boîte d'accord, ALC)."""
        if self.tx_busy:
            return
        fc, lvl = int(self.v_fc.get()), float(self.v_lvl.get())
        sig = (0.9 * lvl * np.sin(2 * np.pi * fc * np.arange(3 * FS_CARD) / FS_CARD)).astype(np.float32)
        self._start_tx(self._transmit, sig, "accord (porteuse 3 s)", False, False)

    MORSE = {"A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.", "H": "....",
             "I": "..", "J": ".---", "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---", "P": ".--.",
             "Q": "--.-", "R": ".-.", "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
             "Y": "-.--", "Z": "--..", "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
             "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.", "/": "-..-."}

    def cw_signal(self, text, wpm=20):
        fc, lvl = float(self.v_fc.get()), float(self.v_lvl.get())
        dot = 1.2 / wpm
        keys = []                                  # (allumé ?, durée en points)
        for word in text.upper().split():
            for ch in word:
                code = self.MORSE.get(ch)
                if not code:
                    continue
                for sym in code:
                    keys += [(True, 1 if sym == "." else 3), (False, 1)]
                keys[-1] = (False, 3)
            keys[-1] = (False, 7)
        out = []
        r = int(0.005 * FS_CARD)
        ramp = 0.5 - 0.5 * np.cos(np.pi * np.arange(r) / r)
        for on, units in keys:
            n = int(units * dot * FS_CARD)
            if on:
                env = np.ones(n)
                env[:r] *= ramp
                env[-r:] *= ramp[::-1]
                t = np.arange(n) / FS_CARD
                out.append(0.9 * lvl * env * np.sin(2 * np.pi * fc * t))
            else:
                out.append(np.zeros(n))
        return np.concatenate(out).astype(np.float32)

    def wf_id_signal(self, text, width_hz=1000.0, row_s=0.15, rows=18):
        """0.47.11 : ID dans la cascade (« ID vidéo » de fldigi) : le texte écrit en lettres, une ligne
        de points à la fois (bas du texte d'abord : la cascade descend), 1000 Hz de large autour de la
        fréquence audio de TxPix, environ 2 s."""
        from qsl import _font
        fc, lvl = float(self.v_fc.get()), float(self.v_lvl.get())
        f = _font(rows, True)
        tw = int(ImageDraw.Draw(Image.new("L", (1, 1))).textlength(text, font=f)) + 4
        im = Image.new("L", (tw, rows + 8), 0)
        ImageDraw.Draw(im).text((2, 0), text, fill=255, font=f)
        a = np.array(im) > 100
        if not a.any():
            return np.zeros(0, np.float32)
        ys, xs = np.where(a.any(1))[0], np.where(a.any(0))[0]
        a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        h, w = a.shape
        width_hz = min(width_hz, max(300.0, 2.0 * (min(fc, 3000.0 - fc) - 50.0)))   # reste dans 50-2950 Hz
        freqs = fc - width_hz / 2 + np.arange(w) * (width_hz / max(1, w - 1))
        n = int(row_s * FS_CARD)
        t = np.arange(n) / FS_CARD
        r = int(0.01 * FS_CARD)
        env = np.ones(n)
        ramp = 0.5 - 0.5 * np.cos(np.pi * np.arange(r) / r)
        env[:r] *= ramp
        env[-r:] *= ramp[::-1]
        ph = np.random.default_rng(len(text)).uniform(0, 2 * np.pi, w)
        out = []
        for row in a[::-1]:
            s = np.zeros(n)
            for j in np.where(row)[0]:
                s += np.sin(2 * np.pi * freqs[j] * t + ph[j])
            out.append(s * env)
        x = np.concatenate(out)
        x *= 0.9 * lvl / (np.max(np.abs(x)) + 1e-9)
        return x.astype(np.float32)

    def send_cwid(self):
        """ID : l'indicatif en CW (20 mots/min) sur la fréquence audio du signal, ou écrit dans la
        cascade (0.47.11, Réglages « ID »), ou les deux."""
        if self.tx_busy:
            return
        if not self.callsign():
            messagebox.showerror("TxPix", "Indiquez votre indicatif (Réglages).")
            return
        mode = self.conf.get("id_mode", "cw")
        parts = []
        if mode in ("wf", "both"):
            parts.append(self.wf_id_signal(self.callsign()))
        if mode in ("cw", "both") or not parts:
            if parts:
                parts.append(np.zeros(int(0.3 * FS_CARD), np.float32))
            parts.append(self.cw_signal("DE " + self.callsign()))
        what = {"wf": "ID cascade", "both": "ID cascade + CW"}.get(mode, "ID CW")
        self._start_tx(self._transmit, np.concatenate(parts).astype(np.float32), what, False, True)

    # ------------------------------------------------------------------ texte
    def _cq_text(self):
        return "CQ CQ de %s %s" % (self.callsign(), self.conf.get("locator", "")).strip()

    def _73_text(self):
        return "73 de %s" % self.callsign()

    def inc_text(self):
        """0.44.1 : texte inclus sur l'image, sur une seule ligne (un retour à la ligne empêchait
        Pillow de dessiner le bandeau : « can't measure length of multiline text »)."""
        return " ".join(str(self.conf.get("msg") or "").split())

    def send_text(self, text):
        text = " ".join((text or "").split())
        if not text or self.tx_busy:
            return
        nb = len(text.encode("utf-8"))
        if nb > hframe.TEXT_LONG_MAX:             # 0.46.2 : avant, la fin était coupée sans rien dire
            messagebox.showwarning("TxPix", tr("Message trop long : {0} octets pour {1} au plus.\n"
                                               "Les lettres accentuées (é, è, à…) comptent pour 2.\n"
                                               "Raccourcissez-le un peu.").format(nb, hframe.TEXT_LONG_MAX),
                                   parent=getattr(self, "_txt_win", None) or self)
            return
        if not self.callsign():
            messagebox.showerror("TxPix", "Indiquez votre indicatif (Réglages).")
            return
        payload = hframe.encode_text_parts(self.callsign(), text)    # 0.46.4 : 1 à 4 trames
        sent = hframe.text_of_parts(payload)
        self._last_sent_text = text
        self._message(self.callsign(), sent, mine=True)
        self.tabs.set("Messages")                 # 0.46.1 : on voit tout de suite le message parti
        iid = self.text_id(self.callsign(), sent)          # 0.44 : accusés de réception
        self.sent_msgs.pop(iid, None)
        self.sent_msgs[iid] = dict(text=sent, t=time.time(), acks={})
        for k in list(self.sent_msgs)[:-50]:
            del self.sent_msgs[k]
        self._save_msgs()
        self._start_tx(self._tx_frames, payload, 1, "texte « %s »" % sent[:30] +
                       (" (%d trames)" % len(payload) if len(payload) > 1 else ""))

    # ------------------------------------------------- 0.44 : envoi texte avec accusés (comme HFImage)
    @staticmethod
    def text_id(call, text):
        """Identifiant d'un message : le même chez l'émetteur et chez qui le reçoit."""
        return zlib.crc32(("TXT|%s|%s" % (hframe.file_call(call or ""), text)).encode("utf-8")) & 0xFFFFFFFF

    def _save_msgs(self):
        self.conf["sent_msgs"] = [dict(id=k, **v) for k, v in list(self.sent_msgs.items())[-50:]]
        self.save_conf()
        self._fill_sent()

    def _ack_text(self, call, text, snr):
        """Message décodé : accusé de réception par Internet à l'émetteur (sans émettre)."""
        if not call or hframe.file_call(call) == hframe.file_call(self.callsign() or "#"):
            return
        if self.net is not None and self.net.connected:
            if self.net.send_rxok(call, self.text_id(call, text), None if snr is None else int(round(snr)),
                                  self.my_loc()):
                self.log(tr("Accusé de réception envoyé par Internet à {0}").format(call))

    def _got_text_ack(self, ok):
        me = hframe.file_call(self.callsign() or "#")
        if hframe.file_call(ok["to"]) != me:
            return
        m = self.sent_msgs.get(ok["crc"])
        if m is None or ok["from"] in m["acks"]:
            return
        m["acks"][ok["from"]] = [ok.get("snr"), time.time()]
        self._note_loc(ok["from"], ok.get("loc"))
        self.log(">>> " + tr("Message reçu par {0} ({1})").format(ok["from"], "%+d dB" % ok["snr"])
                 + " : « %s »" % m["text"][:30])
        self._save_msgs()

    def _msg_status(self, m):
        acks = sorted(m["acks"].items(), key=lambda kv: kv[1][1])
        if not acks:
            return tr("pas encore d'accusé")
        return ",  ".join("✓ %s (%+d dB) %s" % (c, int(v[0] or 0), time.strftime("%H:%M", time.localtime(v[1])))
                          for c, v in acks)

    def _fill_sent(self):
        tv = getattr(self, "tv_sent", None)
        if tv is None or not tv.winfo_exists():
            return
        tv.delete(*tv.get_children())
        for iid, m in reversed(list(self.sent_msgs.items())):
            tv.insert("", "end", iid=str(iid), tags=("ok",) if m["acks"] else (),
                      values=(time.strftime("%H:%M", time.localtime(m["t"])), m["text"], self._msg_status(m)))

    def msg_window(self):
        """0.46.3 : fenêtre « Message reçu » (comme HFImage), créée une fois puis cachée / montrée."""
        w = getattr(self, "_msg_win", None)
        if w is None or not w.winfo_exists():
            import msgwin
            msgwin.set_colors(C_BG=C_BG, C_CARD=C_CARD, C_CARD2=C_CARD2, C_TEXT=C_TEXT, C_MUTED=C_MUTED,
                              C_BORDER=C_BORDER)
            w = self._msg_win = msgwin.MessageWindow(self)
        return w

    def reply_to(self, call, parent=None):
        """0.46.3 : Répondre : Envoi texte avec « F4EKQ de F4GOP : »."""
        import msgwin
        msgwin.start_reply(self, hframe.file_call(call) if call else "", parent)

    def _msgbox_menu(self, ev):
        """0.46.3 : clic droit sur un message reçu de l'onglet Messages : y répondre."""
        import re
        tb = self.msgbox._textbox
        line = tb.get("@%d,%d linestart" % (ev.x, ev.y), "@%d,%d lineend" % (ev.x, ev.y))
        m = re.match(r"←\s+\S+(?:\s\S+)?\s+(\S+)\s", line)
        if not m:
            return
        call = m.group(1)
        mm = tk.Menu(self, tearoff=0)
        mm.add_command(label=tr("Répondre à {0}").format(call), command=lambda: self.reply_to(call))
        mm.tk_popup(ev.x_root, ev.y_root)

    def clear_messages(self):
        """0.46.1 : vide l'onglet Messages (après confirmation)."""
        if not self.msgbox.get("1.0", "end").strip():
            return
        if messagebox.askyesno("TxPix", tr("Effacer tous les messages de l'onglet Messages ?"), parent=self):
            self.msgbox.delete("1.0", "end")
            self.conf["msg_hist"] = []
            self.save_conf()

    def _sent_msg_sel(self, _e=None):
        sel = self.tv_sent.selection()
        m = self.sent_msgs.get(int(sel[0])) if sel else None
        try:
            self.lb_sent_full.configure(text=("« %s »\n%s : %s" % (m["text"], tr("Reçu par"), self._msg_status(m)))
                                        if m else "")
        except (tk.TclError, AttributeError):
            pass

    def _sent_msg_menu(self, ev):
        """0.46.1 : clic droit sur un message envoyé : le supprimer."""
        iid = self.tv_sent.identify_row(ev.y)
        if not iid:
            return
        self.tv_sent.selection_set(iid)
        m = tk.Menu(self, tearoff=0)
        m.add_command(label=tr("Supprimer ce message"), command=lambda: self._sent_msg_delete(int(iid)))
        m.add_command(label=tr("Tout effacer…"), command=self._sent_msg_clear)
        m.tk_popup(ev.x_root, ev.y_root)

    def _sent_msg_delete(self, iid):
        self.sent_msgs.pop(iid, None)
        self._save_msgs()

    def _sent_msg_clear(self):
        if not self.sent_msgs:
            return
        if messagebox.askyesno("TxPix", tr("Effacer les {0} messages envoyés de la liste ?").format(len(self.sent_msgs)),
                               parent=self._txt_win):
            self.sent_msgs.clear()
            self._save_msgs()

    def _sent_msg_show(self, _e=None):
        sel = self.tv_sent.selection()
        m = self.sent_msgs.get(int(sel[0])) if sel else None
        if m:
            messagebox.showinfo(tr("Message envoyé"), "%s\n\n%s\n\n%s : %s" % (
                time.strftime("%d/%m/%Y %H:%M", time.localtime(m["t"])), m["text"], tr("Reçu par"),
                self._msg_status(m).replace(",  ", "\n")), parent=self._txt_win)

    def _text_closed(self, w):
        """Fermeture d'« Envoi Texte » : fenêtre cachée, texte enregistré, et image TX refaite si
        « Txt inclus » est allumé (0.49.19, M0GRY : l'ancien texte restait affiché)."""
        self.conf["txt_geom"] = w.geometry()
        self.save_conf()
        w.withdraw()                              # 0.44.3 : cachée, rouverte tout de suite
        if self.v_txtinc.get():
            self._update_preview()

    @_timed("Envoi texte")
    def text_dialog(self):
        w = getattr(self, "_txt_win", None)
        if w is not None and w.winfo_exists():
            w.deiconify()
            w.lift()
            return
        self._style_ttk()
        w = self._txt_win = ctk.CTkToplevel(self, fg_color=C_BG)
        w.title("TxPix F4GOP — " + tr("Envoi texte"))
        w.transient(self)
        w.geometry(self.conf.get("txt_geom") or "760x500")
        w.minsize(560, 380)
        c = card(w, "Texte à envoyer (176 octets au plus)", C_ACCENT)
        c.pack(padx=12, pady=(12, 6), fill="x")
        box = self._txt_box = ctk.CTkTextbox(c, height=80, fg_color=C_CARD2, text_color=C_TEXT, wrap="word")
        box.pack(padx=12, pady=(6, 0), fill="x")
        box.insert("1.0", self.conf.get("msg", ""))
        cnt = ctk.CTkLabel(c, text="", text_color=C_MUTED, font=ctk.CTkFont(size=11))
        cnt.pack(anchor="e", padx=12)

        def count(_=None):
            t = " ".join(box.get("1.0", "end").split())
            n = len(t.encode("utf-8"))
            txt = "%d / %d %s" % (n, hframe.TEXT_LONG_MAX, tr("octets"))
            if t and n <= hframe.TEXT_LONG_MAX:       # 0.46.4 : nombre de trames et durée
                ps = hframe.encode_text_parts(self.callsign() or "F4GOP", t)
                secs = len(modem.transmission_bits(ps, modem.BAUD)) / modem.BAUD
                txt += "  ·  " + tr("{0} trame(s)").format(len(ps)) + "  ·  %.0f s" % secs
            cnt.configure(text=txt, text_color=C_TX if n > hframe.TEXT_LONG_MAX else C_MUTED)
            self.conf["msg"] = " ".join(box.get("1.0", "end").split())     # 0.44.1 : une seule ligne
        box.bind("<KeyRelease>", count)
        self._txt_count = count                   # 0.46.4 : appelé après « Répondre… »
        box.bind("<Return>", lambda e: "break")     # 0.44.1 : pas de retour à la ligne (message d'une ligne)
        box.bind("<KP_Enter>", lambda e: "break")
        count()
        bf = ctk.CTkFrame(c, fg_color="transparent")
        bf.pack(fill="x", padx=12, pady=(2, 10))
        for lbl, fn in (("CQ", lambda: (box.delete("1.0", "end"), box.insert("1.0", self._cq_text()), count())),
                        ("73", lambda: (box.delete("1.0", "end"), box.insert("1.0", self._73_text()), count()))):
            ctk.CTkButton(bf, text=lbl, width=50, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                          command=fn).pack(side="left", padx=(0, 6))
        v_inc = tk.BooleanVar(value=bool(self.v_txtinc.get()))

        def inc():
            count()
            if bool(v_inc.get()) != bool(self.v_txtinc.get()):
                self.toggle_txtinc()
        ctk.CTkCheckBox(bf, text="Inclure ce texte avec l'image", variable=v_inc, command=inc).pack(
            side="left", padx=(8, 0))
        self._txt_inc_var = v_inc

        def close():
            count()                               # 0.49.19 : aussi un texte collé à la souris
            self._text_closed(w)
        ctk.CTkButton(bf, text="Fermer", width=90, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      command=close).pack(side="right")
        ctk.CTkButton(bf, text="➤  Envoyer le texte seul", width=170, fg_color=C_TX, hover_color=C_TX_H,
                      command=lambda: (count(), self.save_conf(), self.send_text(box.get("1.0", "end")))).pack(
            side="right", padx=6)
        w.protocol("WM_DELETE_WINDOW", close)
        sc = card(w, "Messages envoyés — reçus par", C_ACCENT)
        sc.pack(padx=12, pady=(0, 12), fill="both", expand=True)
        dark = ctk.get_appearance_mode() == "Dark"
        i = 1 if dark else 0
        st = ttk.Style(self)
        fam = LOOK["family"] or "Segoe UI"
        st.configure("Msg.Treeview", background=C_CARD2[i], fieldbackground=C_CARD2[i], foreground=C_TEXT[i],
                     rowheight=22 + 2 * LOOK["delta"], borderwidth=0, font=(fam, 10 + LOOK["delta"]))
        st.configure("Msg.Treeview.Heading", background=C_CARD[i], foreground=C_ACCENT[i],
                     font=(fam, 10 + LOOK["delta"], "bold"), relief="flat")
        st.map("Msg.Treeview", background=[("selected", C_ACCENT[i])], foreground=[("selected", "#ffffff")])
        tf = tk.Frame(sc, bg=C_CARD2[i])
        tf.pack(fill="both", expand=True, padx=12, pady=(6, 12))
        tv = self.tv_sent = ttk.Treeview(tf, columns=("h", "txt", "st"), show="headings", height=6, style="Msg.Treeview")
        for col, title, wd in (("h", "Heure", 60), ("txt", "Message", 260), ("st", "Reçu par", 360)):
            tv.heading(col, text=tr(title), anchor="w")
            tv.column(col, width=wd, anchor="w", stretch=col != "h")
        tv.tag_configure("ok", foreground=C_OK[i])
        sb = ttk.Scrollbar(tf, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(fill="both", expand=True)
        tv.bind("<Double-Button-1>", self._sent_msg_show)
        tv.bind("<Button-3>", self._sent_msg_menu)            # 0.46.1 : supprimer
        tv.bind("<<TreeviewSelect>>", self._sent_msg_sel)     # 0.46.2 : en entier sous la liste
        tv.bind("<Button-2>", self._sent_msg_menu)
        self.lb_sent_full = ctk.CTkLabel(sc, text="", justify="left", anchor="w", wraplength=680,
                                         text_color=C_TEXT)                 # 0.46.2
        self.lb_sent_full.pack(fill="x", padx=12, pady=(0, 4))
        fb = ctk.CTkFrame(sc, fg_color="transparent")                       # 0.46.1
        fb.pack(fill="x", padx=12, pady=(0, 8))
        ctk.CTkButton(fb, text="Tout effacer…", width=120, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self._sent_msg_clear).pack(side="right")
        ctk.CTkLabel(fb, text="Double-clic : le message en entier ; clic droit : le supprimer.  Les stations en "
                              "TxPix 0.44 ou plus renvoient un accusé par Internet.", text_color=C_MUTED,
                     font=ctk.CTkFont(size=11), wraplength=560, justify="left").pack(side="left", anchor="w")
        self._fill_sent()

    def _msg_render(self, e):
        """0.46.2 : une ligne de l'onglet Messages (heure, ou date et heure si ce n'est pas aujourd'hui)."""
        t = e.get("t") or time.time()
        when = time.strftime("%H:%M:%S" if time.strftime("%Y%m%d", time.localtime(t)) == time.strftime("%Y%m%d")
                             else "%d/%m %H:%M", time.localtime(t))
        if e.get("kind") == "trad":
            self.msgbox.insert("end", "   ↳ %s\n" % e.get("text", ""), "trad")
            self._cmp_msg_set(getattr(self, "_cmp_head", ""), e.get("text", ""))   # 0.47.5 : traduction
            return
        snr = e.get("snr")
        self._cmp_head = "%s %s : " % (when[-8:-3] if len(when) >= 8 else when, e.get("call", ""))
        self._cmp_msg_set(self._cmp_head, e.get("text", ""))
        self.msgbox.insert("end", ("→ " if e.get("mine") else "← ") + "%s  %-9s %s%s\n" % (
            when, e.get("call", ""), e.get("text", ""), ("   (S/N %+.0f dB)" % snr) if snr is not None else ""))

    def _cmp_msg_set(self, head, text):
        """Dernier message du mode réduit (3 lignes au plus, la suite dans Messages)."""
        self._cmp_msg = head + text
        if len(self._cmp_msg) > 125:
            self._cmp_msg = self._cmp_msg[:122].rstrip() + "…"
        if getattr(self, "cmp_msg", None) is not None:
            self.cmp_msg.configure(text=self._cmp_msg)

    def _msg_store(self, e):
        h = self.conf.setdefault("msg_hist", [])
        h.append(e)
        del h[:-200]
        self.save_conf()

    def _msg_tab(self):
        """0.46.2 : message reçu : onglet Messages ; si une image arrive, après son affichage (10 s)."""
        if getattr(self, "_dl_count", 0) > 0:
            self._msg_tab_wait = True
            return
        self._msg_tab_wait = False
        self.tabs.set("Messages")
        self.msgbox.see("end")

    def _message(self, call, text, mine=False, snr=None):
        e = dict(t=time.time(), call=call, text=text, mine=bool(mine), snr=snr)
        self._msg_render(e)
        self._msg_store(e)
        self.msgbox.see("end")
        if not mine:
            self._msg_tab()
            try:
                self.msg_window().add(call, text, snr)       # 0.46.3 : fenêtre « Message reçu »
            except Exception as ex:
                self.log("Fenêtre des messages : %s" % ex)
            self._rx_meta("Message de %s : %s" % (call, text[:40]))
            self.set_status("Message de %s : %s" % (call, text))
            self.log_station(call, "texte", snr, text)
            self._translate_msg(text)

    # 0.32 : traduction des messages reçus dans la langue du programme (comme HFImage)
    def _translate_msg(self, text):
        """Le message part tel qu'il a été écrit ; à la réception, il est traduit par Internet
        (Google Traduction, puis MyMemory) ; l'original reste affiché au-dessus."""
        if not self.conf.get("msg_translate", True):
            return
        target = lang.i18n.get_lang()
        translate.translate_async(text, target,
                                  lambda res: res and self.ui(self._show_translation, target, res, text))

    def _show_translation(self, target, res, text=None):
        out, src = res
        pair = "%s → %s" % ((src or "?").upper(), target.upper())
        w = getattr(self, "_msg_win", None)
        if text is not None and w is not None and w.winfo_exists():
            w.set_translation(text, out, pair)               # 0.46.3
        e = dict(t=time.time(), kind="trad", text="%s (%s) : %s" % (tr("traduction"), pair, out))
        self._msg_render(e)
        self._msg_store(e)
        self.msgbox.see("end")
        self.log("%s (%s) : %s" % (tr("Traduction du message"), pair, out[:80]))

    # ------------------------------------------------------------------- WAVE
    def wave_dialog(self):
        """Fenêtre WAVE, comme celle d'HFImage (0.26)."""
        os.makedirs(WAV_DIR, exist_ok=True)
        w = getattr(self, "_wav_win", None)
        if w is not None and w.winfo_exists():
            self._wav_refresh()
            w.lift()
            return
        self._style_ttk()
        w = self._wav_win = tk.Toplevel(self)
        w.title("TxPix F4GOP — WAVE")
        w.transient(self)
        f = ttk.LabelFrame(w, text="Lire fichier Wave", padding=8)
        f.pack(fill="both", expand=True, padx=8, pady=8)
        self.lst_wav = tk.Listbox(f, height=14, width=52, activestyle="none", exportselection=False)
        self.lst_wav.pack(fill="both", expand=True)
        self.lst_wav.bind("<Double-Button-1>", lambda e: self.wav_play())
        g = ttk.Frame(f)
        g.pack(fill="x", pady=(8, 0))
        rows = [
            [("Mettre comme « begin.wav »", lambda: self.wav_set("begin.wav")),
             ("Retirer « begin.wav »", lambda: self.wav_unset("begin.wav"))],
            [("Mettre comme « end.wav »", lambda: self.wav_set("end.wav")),
             ("Retirer « end.wav »", lambda: self.wav_unset("end.wav"))],
            [("ÉMISSION", self.wav_play), ("SORTIE", w.destroy), ("Effacer", self.wav_delete),
             ("Renommer", self.wav_rename)],
            [("Importer…", self.wav_import), ("Texte waterfall…", self.wft_dialog),
             ("Dossier", lambda: self._open_path(WAV_DIR))],
        ]
        for r, row in enumerate(rows):
            span = 4 // len(row)
            for c, (txt, cmd) in enumerate(row):
                ttk.Button(g, text=txt, command=cmd).grid(row=r, column=c * span, columnspan=span,
                                                          sticky="ew", padx=2, pady=2)
        for c in range(4):
            g.columnconfigure(c, weight=1, uniform="w")
        self.btn_rec = ttk.Button(g, text="", command=self.toggle_record)
        self.btn_rec.grid(row=4, column=0, columnspan=4, sticky="ew", padx=2, pady=(6, 2))
        ttk.Label(f, text="begin.wav part avant chaque émission, end.wav après (comme EasyPal).").pack(
            anchor="w", pady=(6, 0))
        self._rec_label()
        self._wav_refresh()

    def _rec_label(self):
        b = getattr(self, "btn_rec", None)
        if b is not None and b.winfo_exists():
            b.configure(text="■ Arrêter l'enregistrement" if self.rec_wav is not None else "● Enregistrer RX")

    def _wav_refresh(self):
        lst = getattr(self, "lst_wav", None)
        if lst is None or not lst.winfo_exists():
            return
        try:
            files = sorted((x for x in os.listdir(WAV_DIR) if x.lower().endswith(".wav")), key=str.lower)
        except OSError:
            files = []
        lst.delete(0, "end")
        for name in files:
            mark = {"begin.wav": "   ← avant chaque émission",
                    "end.wav": "   ← après chaque émission"}.get(name.lower(), "")
            lst.insert("end", name + tr(mark))
        self._wav_names = files

    def _wav_selected(self):
        sel = self.lst_wav.curselection()
        if not sel:
            messagebox.showinfo("TxPix", "Choisissez d'abord un fichier dans la liste.", parent=self._wav_win)
            return None
        return os.path.join(WAV_DIR, self._wav_names[sel[0]])

    def wav_set(self, target):
        p = self._wav_selected()
        if not p:
            return
        dst = os.path.join(WAV_DIR, target)
        if os.path.abspath(p) != os.path.abspath(dst):
            shutil.copyfile(p, dst)
        self.log("%s → %s" % (os.path.basename(p), target))
        self._wav_refresh()

    def wav_unset(self, target):
        p = os.path.join(WAV_DIR, target)
        if os.path.exists(p):
            os.remove(p)
            self.log("%s retiré." % target)
        self._wav_refresh()

    def wav_delete(self):
        p = self._wav_selected()
        if p and messagebox.askyesno("TxPix", "Effacer %s ?" % os.path.basename(p), parent=self._wav_win):
            os.remove(p)
            self._wav_refresh()

    def wav_rename(self):
        from tkinter import simpledialog
        p = self._wav_selected()
        if not p:
            return
        new = simpledialog.askstring("TxPix", "Nouveau nom :", initialvalue=os.path.basename(p),
                                     parent=self._wav_win)
        if not new:
            return
        if not new.lower().endswith(".wav"):
            new += ".wav"
        os.replace(p, os.path.join(WAV_DIR, os.path.basename(new)))
        self._wav_refresh()

    def wav_import(self):
        ps = filedialog.askopenfilenames(parent=self._wav_win, filetypes=[("WAV", "*.wav")])
        for p in ps:
            shutil.copy(p, WAV_DIR)
        self._wav_refresh()

    def wav_play(self):
        p = self._wav_selected()
        if not p or self.tx_busy:
            return
        try:
            sig = self._wav48(p, float(self.v_lvl.get()))
        except Exception as e:
            messagebox.showerror("TxPix", "Fichier illisible :\n%s" % e, parent=self._wav_win)
            return
        self._start_tx(self._transmit, sig, "WAV « %s »" % os.path.basename(p), False, True)

    def toggle_record(self):
        """● Enregistrer RX : le son reçu (12 kHz) dans un fichier RX_date_heure.wav."""
        if self.rec_wav is not None:
            with self.rec_lock:
                w, self.rec_wav = self.rec_wav, None
                w.close()
            self._rec_label()
            self._style_buttons()
            self._wav_refresh()
            self.log("Enregistrement arrêté : %s" % self.rec_path)
            return
        if self.in_stream is None:
            messagebox.showinfo("TxPix", "Lancez d'abord l'écoute : l'enregistrement prend le son reçu.")
            return
        os.makedirs(WAV_DIR, exist_ok=True)
        self.rec_path = os.path.join(WAV_DIR, time.strftime("RX_%Y%m%d_%H%M%S.wav"))
        w = wave.open(self.rec_path, "wb")
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(modem.FS)
        with self.rec_lock:
            self.rec_wav = w
        self._rec_label()
        self._style_buttons()
        self.log("Enregistrement du son reçu : %s" % self.rec_path)

    # -------------------------------------------------------------- Txt inclus
    def toggle_txtinc(self):
        self.v_txtinc.set(not self.v_txtinc.get())
        v = getattr(self, "_txt_inc_var", None)
        if v is not None:
            try:
                v.set(bool(self.v_txtinc.get()))
            except tk.TclError:
                pass
        if self.v_txtinc.get() and not self.conf.get("msg"):
            self.text_dialog()
        self._style_buttons()
        self.save_conf()
        self._update_preview()

    def _overlay(self, img):
        """Bandeau en bas de l'image : indicatif, date et texte."""
        from PIL import ImageFont
        img = img.convert("RGB").copy()
        w, h = img.size
        bh = max(22, int(h * 0.075))
        txt = "  ·  ".join(t for t in (self.callsign(), time.strftime("%d/%m/%Y %H:%M"),
                                       self.inc_text()) if t)
        band = Image.new("RGBA", (w, bh), (0, 0, 0, 150))
        img.paste(band, (0, h - bh), band)
        d = ImageDraw.Draw(img)
        size = int(bh * 0.5)
        font = load_font(size, bold=True)
        while size > 8 and d.textlength(txt, font=font) > w - bh:
            size -= 1
            font = load_font(size, bold=True)
        d.text((int(bh * 0.4), h - bh / 2), txt, fill=(255, 255, 255), font=font, anchor="lm")
        return img

    # --------------------------------------------------------------- Relire RX
    def replay_rx(self):
        """Redécode les 15 dernières minutes reçues (par exemple après un changement de fréquence centrale)."""
        if not self.rx_hist:
            self.log("Relire RX : rien d'enregistré (l'écoute n'a pas tourné).")
            self.set_status("Relire RX : rien d'enregistré.")
            return
        audio12 = np.concatenate(list(self.rx_hist)).astype(np.float64)
        self.log("Relire RX : %.0f s de réception, centre %d Hz…" % (len(audio12) / modem.FS, self.v_fc.get()))
        self.set_status("Relire RX en cours…")

        def run(a, fc):
            demod = modem.StreamDemod(self.baud(), fc)
            wf = Waterfall()
            qf = qrmfilter.QrmFilter(fc) if self.conf.get("qrm_filter", True) else None    # 0.37
            if qf is not None:
                a = np.concatenate([a, np.zeros(qf.BLOCK + 2 * qf.CTX)])
            n = 0
            step = int(2 * modem.FS)
            for i in range(0, len(a), step):
                chunk = a[i:i + step]
                wf.rows(chunk)
                for fr in demod.feed(qf.process(chunk) if qf is not None else chunk):
                    n += 1
                    self._on_frame(fr, None, wf.snr(fc + fr["freq_offset"], fr.get("seconds") or modem.frame_seconds(self.baud())))
            for fr in demod.flush():
                n += 1
                self._on_frame(fr, None, None)
            self.ui(self.log, "Relire RX terminé : %d trame(s) trouvée(s)." % n)
            self.ui(self.set_status, "Relire RX terminé : %d trame(s)." % n)
        threading.Thread(target=run, args=(audio12, int(self.v_fc.get())), daemon=True).start()

    # ------------------------------------------------------------ Log Station
    def log_station(self, call, kind, snr=None, info=""):
        line = [time.strftime("%d/%m/%Y"), time.strftime("%H:%M:%S"), call, kind,
                "" if snr is None else "%+.0f" % snr, self._dial_text(), info]
        try:
            new = not os.path.exists(LOG_CSV)
            with open(LOG_CSV, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
                if new:
                    f.write("Date;Heure;Indicatif;Type;S/N (dB);Fréquence (MHz);Détail\n")
                f.write(";".join(str(x).replace(";", ",") for x in line) + "\n")
        except OSError as e:
            self.log("Log Station non écrit : %s" % e)
        self._show_log_line(line)

    def _show_log_line(self, line):
        d, h, call, kind, snr, freq, info = line
        self.logst.insert("1.0", "%s %s  %-9s %-6s %5s  %7s  %s\n" % (d, h[:5], call, kind, snr, freq, info[:60]))

    def _load_log(self):
        try:
            with open(LOG_CSV, encoding="utf-8-sig") as f:
                rows = [l.rstrip("\n").split(";") for l in f.readlines()[1:]][-300:]
        except OSError:
            rows = []
        for r in rows:
            if len(r) >= 7:
                self._show_log_line(r[:6] + [";".join(r[6:])])

    def clear_log(self):
        """0.44.8 : efface le Log Station (après une copie de sauvegarde dans le dossier TxPix)."""
        try:
            with open(LOG_CSV, encoding="utf-8-sig") as f:
                n = max(0, len(f.readlines()) - 1)
        except OSError:
            n = 0
        if n == 0:
            self.logst.delete("1.0", "end")
            return
        bak = os.path.join(BAK_DIR, "stations_sauvegarde_%s.csv" % time.strftime("%Y-%m-%d_%H%M"))
        if not messagebox.askyesno("TxPix", tr("Effacer les {0} lignes du Log Station ?").format(n) + "\n\n" +
                                   tr("Une copie est gardée : {0}").format(os.path.basename(bak)), parent=self):
            return
        try:
            os.makedirs(BAK_DIR, exist_ok=True)
            shutil.copy(LOG_CSV, bak)
            os.remove(LOG_CSV)
        except OSError as e:
            messagebox.showerror("TxPix", str(e), parent=self)
            return
        self.logst.delete("1.0", "end")
        self.log(tr("Log Station effacé ({0} lignes) ; copie : {1}").format(n, bak))

    def export_log(self):
        if not os.path.exists(LOG_CSV):
            messagebox.showinfo("TxPix", "Le journal des stations est encore vide.")
            return
        p = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                         initialfile="TxPix_stations.csv")
        if p:
            import shutil
            shutil.copy(LOG_CSV, p)
            self.log("Journal des stations exporté : %s" % p)

    # ----------------------------------------------------------------- IMG/QSL
    def qsl_dialog(self):
        """IMG/QSL : la fenêtre « Carte QSL » d'HFImage (style, cadres, modèles, textes à placer)."""
        w = getattr(self, "_qsl_win", None)
        if w is not None and w.winfo_exists():
            w.lift()
            return
        self._style_ttk()
        self._qsl_win = qsldlg.open_qsl(self)

    # --------------------------------------------------------------- Fréquence
    def _freq_label(self):
        self.btn_freq.configure(text="%s ▾" % self.v_dial.get())

    def freq_menu(self, anchor=None):
        m = tk.Menu(self, tearoff=0)
        for f in self.conf.get("dials") or DIALS:
            m.add_command(label="%s MHz" % f, command=lambda x=f: self._dial_chosen(x))
        m.add_separator()
        m.add_command(label="Autre fréquence…", command=self._other_freq)
        if getattr(self, "rig_freq", None):
            m.add_command(label="Ajouter la fréquence du poste (%s MHz)" % self._dial_text(),
                          command=lambda: self._dial_chosen(self._dial_text(), qsy=False))
        a = anchor or self.btn_freq
        x, y = a.winfo_rootx(), a.winfo_rooty() + a.winfo_height()
        m.tk_popup(x, y)

    def _other_freq(self):
        d = ctk.CTkInputDialog(text="Fréquence en MHz (ex. 7,058) :", title="Fréquence")
        v = d.get_input()
        if v:
            self._dial_chosen(v)


    def send_rxok(self):
        """Bouton : confirme à l'émetteur que son image est bien reçue."""
        if self.pending_ok is None or self.tx_busy:
            return
        if not self.callsign():
            messagebox.showerror("TxPix", "Indiquez votre indicatif (Réglages).")
            return
        to, crc, snr = self.pending_ok
        self.pending_ok = None
        self.btn_ok.configure(state="disabled", text="✓  Rx OK envoyé à %s" % to, fg_color=C_CARD)
        payload = hframe.encode_rxok(self.callsign(), to, crc, snr, self.my_loc())
        self._start_tx(self._tx_frames, payload, 1, "Rx OK pour %s" % to, False)   # 0.44.6 : sans begin/end.wav
        if self.net is not None and self.net.connected:          # 0.35 : aussi par Internet
            self.net.send_rxok(to, crc, None if snr is None else int(round(snr)), self.my_loc())

    def _auto_rxok(self, tries=0):
        """Rx OK automatique : délai au hasard, puis seulement si la fréquence est libre."""
        if self.pending_ok is None:
            return
        busy = self.tx_busy
        if not busy and self.rx_wf is not None:
            lvl = self.rx_wf.snr(float(self.v_fc.get()), 1.0)
            busy = lvl is not None and lvl > -3
        if busy:
            if tries < 6:
                self.after(int(random.uniform(3, 8) * 1000), lambda: self._auto_rxok(tries + 1))
            else:
                self.log("Rx OK automatique abandonné : fréquence occupée (bouton « Envoyer Rx OK » possible).")
            return
        self.send_rxok()

    # -------------------------------------------------------------- réception
    def _switch_rx(self):
        want = bool(self.sw_rx.get())
        if want != (self.in_stream is not None):
            self.toggle_rx()

    def toggle_rx(self):
        if sd is None:
            self.sw_rx.deselect()
            self.log("Carte son indisponible.")
            return
        if self.in_stream is None:
            raw = queue.Queue()

            def cb(indata, n, t, status):
                raw.put(indata[:, 0].copy())
            try:
                diag.step("écoute : ouverture de l'entrée audio « %s »…" % self.v_in.get())
                self.in_stream = sd.InputStream(samplerate=FS_CARD, channels=1, dtype="float32",
                                                device=self._dev_index(self.v_in.get()),
                                                callback=cb, blocksize=4800)
                self.in_stream.start()
                diag.step("écoute : entrée audio ouverte")
            except Exception as e:
                self.in_stream = None
                self.sw_rx.deselect()
                self.log("ERREUR carte son : %s" % e)
                self.set_status("Carte son : %s" % e)
                return
            self.rx_stop = threading.Event()
            threading.Thread(target=self._rx_worker,
                             args=(raw, self.baud(), int(self.v_fc.get()), self.rx_stop),
                             daemon=True).start()
            self.sw_rx.select()
            self.log("Écoute : %d bauds, %d Hz" % (self.baud(), self.v_fc.get()))
        else:
            if self.rec_wav is not None:          # plus d'écoute : l'enregistrement s'arrête
                self.toggle_record()
            self.rx_stop.set()
            try:
                self.in_stream.abort()            # 0.34 : coupure nette (stop attendait la fin du tampon)
                self.in_stream.close()
            except Exception:
                pass
            self.in_stream = None
            self.sw_rx.deselect()
        self._update_pills()

    def _rx_worker(self, raw, baud, fc, stop):
        dec = Decim48to12()
        qf = None
        demod = modem.StreamDemod(baud, fc)
        self.rx_demod = demod
        wf = Waterfall()
        mon_cur, mon_pos, mon_dec, mon_wf = None, 0, None, None
        paused = False
        while not stop.is_set():
            try:
                x = raw.get(timeout=0.3)
            except queue.Empty:
                continue
            # 0.44.3 : si le PC a pris du retard, les paquets en attente sont traités d'un coup
            # (moins de travail par paquet) au lieu de s'accumuler
            more = []
            while len(more) < 4:
                try:
                    more.append(raw.get_nowait())
                except queue.Empty:
                    break
            if more:
                x = np.concatenate([x] + more)
            t_busy = time.perf_counter()
            if self.rx_pause or time.time() < self.rx_hold:
                paused = True
                # émission : le poste est muet ; ni cascade ni S/N avec ce silence. On montre à la
                # place le son envoyé au poste, au même rythme (notre trame défile en direct).
                mon = self.tx_mon
                if mon is not None:
                    if mon is not mon_cur:
                        mon_cur, mon_pos, mon_dec, mon_wf = mon, 0, Decim48to12(), Waterfall()
                    seg = mon[mon_pos:mon_pos + len(x)].astype(np.float64)
                    mon_pos += len(x)
                    if len(seg) < len(x):
                        seg = np.concatenate([seg, np.zeros(len(x) - len(seg))])
                    rows = mon_wf.rows(mon_dec.process(seg))
                    if rows is not None:
                        self.q.put(("wftx", rows))
                continue
            if paused:                            # reprise : on repart propre (pas de « clic » blanc)
                paused = False
                dec = Decim48to12()
                wf.rest = np.zeros(0)
            self.rx_peak = max(self.rx_peak * 0.9, float(np.abs(x).max()))
            rms = float(np.sqrt(np.mean(x.astype(np.float64) ** 2))) + 1e-9
            self.rx_dbfs = 20 * np.log10(rms) if self.rx_dbfs is None else \
                0.7 * self.rx_dbfs + 0.3 * 20 * np.log10(rms)
            t1 = time.perf_counter()
            a = dec.process(x.astype(np.float64))
            t2 = time.perf_counter()
            self.rx_prof["décimation 48→12 kHz"] = self.rx_prof.get("décimation 48→12 kHz", 0.0) + t2 - t1
            self.rx_hist.append(a.astype(np.float32))
            if self.rec_wav is not None:
                with self.rec_lock:
                    if self.rec_wav is not None:
                        self.rec_wav.writeframes(np.clip(a * 32767, -32767, 32767).astype("<i2").tobytes())
            t1 = time.perf_counter()
            rows = wf.rows(a)
            self.rx_prof["cascade (calcul)"] = self.rx_prof.get("cascade (calcul)", 0.0) + time.perf_counter() - t1
            if rows is not None:
                self.q.put(("wf", rows))
            self.rx_wf = wf
            try:
                on = bool(self.conf.get("qrm_filter", True))      # 0.37 : coupe-QRM devant le décodeur
                if on and (qf is None or qf.fc != fc):
                    qf = qrmfilter.QrmFilter(fc)
                elif not on:
                    qf = None
                if self.rx_dec_pause:             # 0.44.5 : « Mesurer la vitesse », 2e moitié
                    raise _SkipDecode
                t1 = time.perf_counter()
                y = qf.process(a) if qf is not None else a
                t2 = time.perf_counter()
                self.rx_prof["coupe-QRM"] = self.rx_prof.get("coupe-QRM", 0.0) + t2 - t1
                if len(y):                        # 0.42 : jamais de morceau vide au décodeur
                    for fr in demod.feed(y):
                        self._on_frame(fr, None, wf.snr(fc + fr["freq_offset"], fr.get("seconds") or modem.frame_seconds(baud)))
                self._check_missed(demod)
            except _SkipDecode:
                pass
            except Exception as e:
                self.q.put(("log", "ERREUR décodage : %s" % e))
            self.rx_busy += time.perf_counter() - t_busy   # 0.44.3 : pour « Mesurer la vitesse »
            self.rx_chunks += 1 + len(more)
            time.sleep(0.002)                     # 0.44.3 : on laisse la main à l'affichage (clics)

    MISS_WAIT = 20          # 0.49.6 : une répétition (2×, 3×) peut encore réussir pendant ce temps
    MISS_GAP = 30           # au plus une ligne « non décodée » toutes les 30 s

    def _check_missed(self, demod):
        """0.49.6 (W0TTP) : une annonce entendue (synchro presque parfaite) mais pas décodée, dont
        aucune répétition (2×, 3×) n'a été décodée, est notée dans le Journal (deux stations en même
        temps ?). Ce que l'autre station a envoyé au même moment ne la cache pas."""
        now = time.time()
        old = [m for m in demod.missed if now - m[0] >= self.MISS_WAIT]
        if not old:
            return
        demod.missed = [m for m in demod.missed if now - m[0] < self.MISS_WAIT]
        frames = [(pos, sec) for d, pos, sec in self._rx_frames
                  if d == id(demod) and pos is not None and sec]

        def repetition(pos):
            """Une autre copie de la même annonce (2×, 3× : exactement une ou deux trames d'écart),
            avant ou après, a été décodée : l'image n'est pas perdue. Une trame d'une autre station
            (même en même temps) ne compte pas."""
            return any(abs(abs(p - pos) - k * sec) < 0.1 for p, sec in frames for k in (1, 2))

        lost = [m for m in old if not repetition(m[1])]
        if not lost or now - self._miss_logged < self.MISS_GAP:
            return
        self._miss_logged = now
        t0 = lost[-1][0]
        self.q.put(("log", tr("Annonce entendue à {0} mais pas décodée (deux stations en même temps, "
                              "ou brouillage ?).").format(time.strftime("%H:%M:%S", time.localtime(t0)))))
        name = self._save_miss_wav(now, t0)
        if name:
            self.q.put(("log", tr("Son de cette annonce gardé pour F4GOP : {0} (dans le rapport).").format(name)))

    MISS_KEEP = 5            # 0.49.8 : sons d'annonces ratées gardés (les plus récents)

    def _save_miss_wav(self, now, t0):
        """0.49.8 (W0TTP) : 15 s du son reçu autour d'une annonce ratée (12 s avant, 3 s après le moment
        où elle a été repérée), en WAV dans le dossier Diagnostic, pour que F4GOP l'écoute et la rejoue."""
        try:
            import glob
            import wave
            folder = diag.DIR or DATA_DIR
            blocks = list(self.rx_hist)
            if not blocks:
                return ""
            audio = np.concatenate(blocks)
            back = int((now - t0) * modem.FS)                 # échantillons reçus depuis l'annonce
            end = max(0, len(audio) - back + 3 * modem.FS)
            start = max(0, end - 15 * modem.FS)
            seg = audio[start:end]
            if len(seg) < modem.FS:
                return ""
            name = "TxPix_annonce_ratee_%s.wav" % time.strftime("%Y%m%d_%H%M%S", time.localtime(t0))
            os.makedirs(folder, exist_ok=True)
            with wave.open(os.path.join(folder, name), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(modem.FS)
                w.writeframes(np.clip(seg * 32767, -32767, 32767).astype("<i2").tobytes())
            old = sorted(glob.glob(os.path.join(folder, "TxPix_annonce_ratee_*.wav")))
            for f in old[:-self.MISS_KEEP]:
                try:
                    os.remove(f)
                except OSError:
                    pass
            return name
        except Exception as e:                                # jamais de souci pour l'écoute
            self.q.put(("log", tr("Son de l'annonce ratée non gardé : {0}").format(e)))
            return ""

    def _text_done(self, call, text, snr, local):
        """Message complet (une trame, ou les morceaux rassemblés) : affiché, accusé de réception."""
        k = (call, text)
        if time.time() - self.seen_txt.get(k, 0) > 300:
            self.seen_txt[k] = time.time()
            self.ui(self._message, call or "?", text, False, snr)
            self.ui(self._add_station, call or "?", snr, None, "TXT")
            if local is None:
                self.ui(self._ack_text, call, text, snr)          # 0.44

    def _got_part(self, ann, snr, local):
        """0.46.4 : morceaux d'un long message ; complet -> affiché ; sinon, au bout d'un moment, ce qui
        est arrivé, avec « […] » à la place des morceaux perdus (sans accusé de réception)."""
        key = (ann["from"], ann["id"])
        now = time.time()
        for k in [k for k, v in self.txt_parts.items() if now - v["t"] > 600]:
            del self.txt_parts[k]
        st = self.txt_parts.setdefault(key, dict(n=ann["n"], parts={}, t=now, snr=[], done=False, partial=False))
        st["t"] = now
        st["parts"][ann["idx"]] = ann["chunk"]
        if snr is not None:
            st["snr"].append(snr)
        mean = (sum(st["snr"]) / len(st["snr"])) if st["snr"] else None
        if len(st["parts"]) >= st["n"] and not st["done"]:
            st["done"] = True
            text = b"".join(st["parts"][i] for i in range(st["n"])).decode("utf-8", "replace")
            self._text_done(ann["from"], text, mean, local)
            return
        if not st["done"]:
            wait = int(((st["n"] - ann["idx"]) * 6.0 + 8) * 1000)      # fin prévue des morceaux + marge
            self.ui(self.after, wait, lambda: self._part_timeout(key, local))

    def _part_timeout(self, key, local):
        st = self.txt_parts.get(key)
        if not st or st["done"] or st["partial"] or time.time() - st["t"] < 6:
            return
        st["partial"] = True
        text = " ".join(st["parts"][i].decode("utf-8", "replace") if i in st["parts"] else "[…]"
                        for i in range(st["n"]))
        mean = (sum(st["snr"]) / len(st["snr"])) if st["snr"] else None
        self._message(key[0] or "?", text + "   (" + tr("{0} morceau(x) sur {1}").format(len(st["parts"]), st["n"]) + ")",
                      False, mean)
        self._add_station(key[0] or "?", mean, None, "TXT")

    def _on_frame(self, fr, local, snr=None):
        if local is None:
            self._last_frame_t = time.time()      # 0.44.7 : « Attendre fréquence libre »
            # 0.49.6 : position dans le flux, pour reconnaître les répétitions d'une annonce ratée
            self._rx_frames = (self._rx_frames + [
                (id(self.rx_demod), fr.get("time"), fr.get("seconds"))])[-30:]
        try:
            ann = hframe.decode(fr["payload"])
        except Exception as e:
            self.ui(self.log, "Trame ignorée : %s" % e)
            return
        if ann["type"] in ("rxok", "text", "textpart"):
            self.ui(self._frame_seen, fr, snr, None)
        if ann["type"] == "textpart":                  # 0.46.4 : un morceau d'un long message
            self._got_part(ann, snr, local)
            return
        if ann["type"] == "rxok":
            self.ui(self._got_rxok, ann)
            return
        if ann["type"] == "text":
            self._text_done(ann["from"], ann["text"], snr, local)
            return
        ann["snr"] = snr
        call = ann["callsign"] or "?"
        self.ui(self._frame_seen, fr, snr, ann)
        key = (ann["crc"], ann["size"])
        snr_txt = ("S/N %+.0f dB" % snr) if snr is not None else "S/N ?"
        self.ui(self.log, "Annonce de %s : %s (%s), %s, écart %+.0f Hz"
                % (call, ann["url"], fmt_size(ann["size"]), snr_txt, fr["freq_offset"]))
        self.ui(self._note_loc, call, ann.get("loc"))
        self.ui(self._add_station, call, snr)
        if time.time() - self.seen.get(key, 0) < 600:
            # 0.49.6 (W0TTP) : on le dit, sauf pour les répétitions (2×, 3×) de la même annonce
            # et une seule ligne par nouvel envoi (pas une par copie d'un renvoi en 2× ou 3×)
            first, now = self.seen_from.get(key), time.time()
            if first and now - first[1] > 40 and now - first[2] > 40:
                self.seen_from[key] = (first[0], first[1], now)
                self.ui(self.log, tr("Même image que celle reçue à {0} de {1} : pas retéléchargée.")
                        .format(time.strftime("%H:%M", time.localtime(first[1])), first[0]))
            return
        self.seen[key] = time.time()
        self.seen_from[key] = (call, time.time(), time.time())
        self.ui(self.lb_from.configure, text=call)
        self.ui(self._rx_meta, "Annonce de %s  ·  %s  ·  %s" % (
            call, snr_txt, time.strftime("%H:%M:%S")))
        self.ui(self.set_status, "Annonce de %s : téléchargement de %s…" % (call, fmt_size(ann["size"])))
        threading.Thread(target=self._fetch, args=(ann, local), daemon=True).start()

    def _frame_seen(self, fr, snr, ann):
        self.flash("sync", C_OK, 3)
        self.flash("trame", C_OK, 5)
        if snr is not None:
            self.last_snr = snr
        self.cell[("rx", "off")].configure(text="%+.0f Hz" % fr["freq_offset"])
        if ann is not None:
            self.cell[("rx", "size")].configure(text=fmt_size(ann["size"]))

    def _download(self, url, size, crc, tries=4):
        """Téléchargement de l'image annoncée, avec progression (mêmes contrôles qu'HFImage)."""
        import urllib.request
        import netssl
        last = None
        for k in range(tries):
            try:
                hybrid._check_url(url)
                if size <= 0 or size > hybrid.MAX_DOWNLOAD:
                    raise hybrid.Refused("taille annoncée invalide (%d octets)" % size)
                hybrid._check_public_url(url)
                req = urllib.request.Request(url, headers={"User-Agent": hybrid.USER_AGENT})
                opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=netssl.context()),
                                                     hybrid._PublicRedirect())
                buf = bytearray()
                with opener.open(req, timeout=20) as r:
                    while len(buf) <= size:
                        chunk = r.read(16384)
                        if not chunk:
                            break
                        buf += chunk
                        self.ui(self.cell[("rx", "xfer")].configure, text="%.0f %%" % min(100, 100 * len(buf) / size))
                data = bytes(buf)
                if len(data) != size:
                    head = data[:600].lower()
                    if b"<html" in head or b"<!doctype" in head:
                        raise RuntimeError("le serveur renvoie une page web (erreur 404 ?) au lieu de l'image")
                    raise RuntimeError("taille reçue %d au lieu de %d octets" % (len(data), size))
                if zlib.crc32(data) != crc:
                    raise RuntimeError("CRC32 différent : ce n'est pas l'image annoncée")
                return data
            except hybrid.Refused:
                raise
            except Exception as e:
                last = e
                self.ui(self.log, "Téléchargement : essai %d/%d échoué (%s)" % (k + 1, tries, e))
                if k + 1 < tries:
                    time.sleep(5)
        raise RuntimeError(str(last))

    def _fetch(self, ann, local):
        self._dl_count = getattr(self, "_dl_count", 0) + 1          # 0.46.2
        try:
            self._fetch2(ann, local)
        finally:
            self._dl_count -= 1
            if getattr(self, "_msg_tab_wait", False) and self._dl_count == 0:
                self.ui(self.after, 10000, self._msg_tab)

    def _fetch2(self, ann, local):
        try:
            if local is not None:
                data = local
                if len(data) != ann["size"] or zlib.crc32(data) != ann["crc"]:
                    raise RuntimeError("taille ou CRC32 différents")
                self.ui(self.log, "Simulation : image prise sur le PC (pas de téléchargement).")
            else:
                self.ui(self.set_status, "Téléchargement de l'image de %s…" % ann["callsign"])
                self.ui(self.flash, "dl", C_WARN, None)
                self.ui(self.cell[("rx", "xfer")].configure, text="0 %")
                t0 = time.time()
                data = self._download(ann["url"], ann["size"], ann["crc"])
                self.ui(self.log, (tr("Image de {0} téléchargée en {1} s ({2})")
                                   .format(ann["callsign"] or "?", ("%.1f" % (time.time() - t0)).replace(".", ","),
                                           fmt_size(len(data)))))
            ann["sim"] = local is not None
            path = os.path.join(RX_DIR, ann["name"])
            if ann.get("snr") is not None:
                self.snr_of[ann["name"]] = ann["snr"]
            with open(path, "wb") as fh:
                fh.write(data)
            self.ui(self.led_off, "dl")
            self.ui(self.cell[("rx", "xfer")].configure, text="100 %")
            self.ui(self._received, ann, path)
        except Exception as e:
            self.ui(self.flash, "dl", C_TX, 8)
            self.ui(self.cell[("rx", "xfer")].configure, text="échec")
            self.seen.pop((ann["crc"], ann["size"]), None)
            self.ui(self.log, "Image de %s non reçue : %s" % (ann["callsign"] or "?", e))
            self.ui(self.set_status, "Téléchargement impossible.")

    def _received(self, ann, path):
        self.flash("image", C_OK, 15)
        self._last_img = (ann["callsign"] or "?", time.time())       # 0.43.2
        self._show_file(path)
        self.tabs.set("RX")
        call = ann["callsign"] or "?"
        self._add_station(call, ann.get("snr"), path)
        if not ann.get("sim"):
            self.log_station(call, "image", ann.get("snr"), os.path.basename(path))
        self.log(">>> IMAGE REÇUE de %s : %s" % (call, os.path.basename(path)))
        self.set_status("Image reçue de %s." % call)
        self.bell()
        if not ann.get("sim") and hframe.file_call(call) != hframe.file_call(self.callsign() or "#"):
            self._web_queue("rx", path, call)       # pas ma propre image entendue en retour
        if hframe.file_call(call) == hframe.file_call(self.callsign() or "#"):
            return                                # ma propre image (simulation)
        self.pending_ok = (call, ann["crc"], ann.get("snr"))
        if not ann.get("sim") and self.net is not None and self.net.connected:
            # 0.35 : Rx OK par Internet, tout de suite et sans émettre (comme HFImage) ; le bouton
            # « Envoyer Rx OK » reste pour le confirmer aussi par radio
            snr = ann.get("snr")
            if self.net.send_rxok(call, ann["crc"], None if snr is None else int(round(snr)), self.my_loc()):
                self.log(tr("Rx OK envoyé par Internet à {0}").format(call))
        self.btn_ok.configure(state="normal", text="✓  Envoyer Rx OK à %s" % call, fg_color=C_OK,
                              text_color="#ffffff")
        if self.v_autook.get() and not ann.get("sim"):
            self.after(int(random.uniform(2, 15) * 1000), self._auto_rxok)

    def my_loc(self):
        return hframe.valid_locator(self.conf.get("locator") or "")

    def _note_loc(self, call, loc):
        """Mémorise le locator d'une station (pour la carte), 500 stations au plus."""
        if not call or not loc:
            return
        k = hframe.file_call(call)
        if self.locs.get(k) == loc:
            return
        self.locs.pop(k, None)
        self.locs[k] = loc
        while len(self.locs) > 500:
            self.locs.pop(next(iter(self.locs)))
        if self._map_win is not None and self._map_win.winfo_exists():
            self._map_win.layout()

    # ------------------------------------------------- 0.44.3 : « Mesurer la vitesse… »
    SPEED_S = 20
    SPEED_FUNCS = ("_poll", "_draw_wf", "_wf_add", "_update_status", "_listen_line", "_fill_stations",
                   "_fill_rxok", "_show_file", "_update_preview", "_set_thumb", "_net_tick")

    def speed_test(self):
        """Mesure pendant 20 s, pendant que l'opérateur se sert de TxPix normalement, puis rapport à copier."""
        if getattr(self, "_speed", None):
            return
        w = ctk.CTkToplevel(self, fg_color=C_BG)
        w.title("TxPix — " + tr("Mesurer la vitesse"))
        w.geometry("640x520")
        w.transient(self)
        lb = ctk.CTkLabel(w, text="", justify="left", wraplength=600)
        lb.pack(padx=14, pady=(14, 6), anchor="w")
        pb = ctk.CTkProgressBar(w)
        pb.pack(fill="x", padx=14)
        pb.set(0)
        box = ctk.CTkTextbox(w, font=ctk.CTkFont(family="Consolas", size=12), fg_color=C_CARD2)
        box.pack(fill="both", expand=True, padx=14, pady=10)
        bf = ctk.CTkFrame(w, fg_color="transparent")
        bf.pack(fill="x", padx=14, pady=(0, 12))
        bt_copy = ctk.CTkButton(bf, text="Copier le rapport", state="disabled")
        bt_copy.pack(side="left")
        ctk.CTkButton(bf, text="Fermer", width=90, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      command=w.destroy).pack(side="right")
        lb.configure(text=tr("Mesure en cours pendant {0} s : servez-vous de TxPix normalement (onglets, "
                             "images, fenêtres…). Le rapport s'affiche ensuite.").format(self.SPEED_S))
        cost, calls = {}, {}

        def wrap(name):
            f = getattr(self, name, None)
            if f is None:
                return
            def timed(*a, **k):
                t = time.perf_counter()
                try:
                    return f(*a, **k)
                finally:
                    cost[name] = cost.get(name, 0.0) + time.perf_counter() - t
                    calls[name] = calls.get(name, 0) + 1
            timed.__name__ = name                 # 0.46.5 : vrai nom dans le détail de _poll
            setattr(self, name, timed)
        for n in self.SPEED_FUNCS:
            wrap(n)
        lags = []
        lags2 = []
        import modem as _m
        prof0 = dict(self.rx_prof)
        self._poll_cost = {}                      # 0.46.5
        bg0 = dict(self._bg_cost)
        self._speed_bg0 = bg0
        mprof0 = dict(_m.PROF)
        st = self._speed = dict(t0=time.time(), cpu=time.process_time(), busy=self.rx_busy, chunks=self.rx_chunks,
                                last=None, half=None)

        def tick():
            if self._speed is None:
                return
            now = time.perf_counter()
            el = time.time() - st["t0"]
            if st["last"] is not None:
                (lags2 if st["half"] else lags).append(max(0.0, now - st["last"] - 0.05))
            st["last"] = now
            if st["half"] is None and el >= self.SPEED_S / 2:
                # 0.44.5 : 2e moitié : décodeur en pause (l'écoute et la cascade continuent)
                st["half"] = dict(cpu=time.process_time(), t=time.time(), busy=self.rx_busy,
                                  prof={k: self.rx_prof.get(k, 0.0) - prof0.get(k, 0.0) for k in self.rx_prof},
                                  mprof={k: _m.PROF[k] - mprof0.get(k, 0) for k in _m.PROF})
                self.rx_dec_pause = True
                try:
                    lb.configure(text=tr("2e moitié : décodeur en pause (la réception reprend juste après)."))
                except tk.TclError:
                    pass
            try:
                pb.set(min(1.0, el / self.SPEED_S))
            except tk.TclError:
                pass
            if el < self.SPEED_S:
                self.after(50, tick)
            else:
                finish()

        def finish():
            self.rx_dec_pause = False
            dur = time.time() - st["t0"]
            cpu = time.process_time() - st["cpu"]
            for n in self.SPEED_FUNCS:
                self.__dict__.pop(n, None)          # retour aux fonctions normales
            self._speed = None
            h = st["half"]
            d1 = h["t"] - st["t0"]
            d2 = time.time() - h["t"]
            halves = dict(d1=d1, d2=d2, cpu1=h["cpu"] - st["cpu"], cpu2=time.process_time() - h["cpu"],
                          busy1=h["busy"] - st["busy"], busy2=self.rx_busy - h["busy"], lags1=lags, lags2=lags2,
                          prof=h["prof"], mprof=h["mprof"])
            rep = self._speed_report(dur, cpu, lags + lags2, cost, calls, self.rx_busy - st["busy"],
                                     self.rx_chunks - st["chunks"], halves)
            self.log(tr("Mesure de la vitesse terminée"))
            try:
                box.insert("1.0", rep)
                lb.configure(text=tr("Mesure terminée. « Copier le rapport », puis collez-le dans un message à F4GOP."))
                bt_copy.configure(state="normal", command=lambda: (self.clipboard_clear(), self.clipboard_append(rep),
                                                                   bt_copy.configure(text=tr("Copié ✓"))))
            except tk.TclError:
                pass
        self.after(50, tick)

    def _speed_report(self, dur, cpu, lags, cost, calls, busy, chunks, halves=None):
        import platform
        L = []
        L.append("TxPix F4GOP %s — %s" % (VERSION, time.strftime("%Y-%m-%d %H:%M")))
        proc = os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor() or platform.machine()
        L.append("Système : %s, Python %s, %s, %s cœurs" % (platform.platform(), platform.python_version(),
                                                            proc, os.cpu_count()))
        try:
            scale = ctk.ScalingTracker.get_window_scaling(self)
        except Exception:
            scale = "?"
        L.append("Écran %dx%d, agrandissement %s, fenêtre %s, police %s%s, thème %s" % (
            self.winfo_screenwidth(), self.winfo_screenheight(), scale, self.geometry(),
            LOOK.get("family") or "défaut", " %+d" % LOOK.get("delta", 0) + (" gras" if LOOK.get("bold") else ""),
            self.look_name))
        L.append("Ouverture du programme : %s s" % ("%.1f" % self._ready_s if hasattr(self, "_ready_s") else "?"))
        L.append("")
        L.append("Mesure sur %.0f s :" % dur)
        L.append("  Processeur utilisé par TxPix : %.0f %% d'un cœur" % (100 * cpu / dur))
        L.append("  Décodeur (réception) : %.0f %% du temps, %d paquets de son%s" % (
            100 * busy / dur, chunks, "" if self.in_stream is not None else "  (écoute arrêtée)"))
        if lags:
            a = np.array(lags) * 1000
            L.append("  Retard des clics / de l'affichage : moyen %.0f ms, 95 %% %.0f ms, pire %.0f ms" % (
                a.mean(), np.percentile(a, 95), a.max()))
        if halves:
            def lag_txt(v):
                if not v:
                    return "?"
                a = np.array(v) * 1000
                return "moyen %.0f ms, 95 %% %.0f ms, pire %.0f ms" % (a.mean(), np.percentile(a, 95), a.max())
            L.append("")
            L.append("  1re moitié, décodeur en marche (%.0f s) : processeur %.0f %%, décodeur %.0f %%, clics %s" % (
                halves["d1"], 100 * halves["cpu1"] / halves["d1"], 100 * halves["busy1"] / halves["d1"],
                lag_txt(halves["lags1"])))
            L.append("  2e moitié, décodeur en pause (%.0f s) : processeur %.0f %%, réception %.0f %%, clics %s" % (
                halves["d2"], 100 * halves["cpu2"] / halves["d2"], 100 * halves["busy2"] / halves["d2"],
                lag_txt(halves["lags2"])))
            L.append("  Détail de la réception (1re moitié, % du temps) :")
            for k, v in sorted(halves["prof"].items(), key=lambda kv: -kv[1]):
                L.append("    %-22s %5.1f %%" % (k, 100 * v / halves["d1"]))
            mp = halves["mprof"]
            for k in ("mélange", "recherche", "essais"):
                L.append("    décodeur : %-11s %5.1f %%" % (k, 100 * mp.get(k, 0) / halves["d1"]))
            L.append("    décodeur : %d trames essayées, %d bonnes (en %.0f s)" % (mp.get("n_essais", 0),
                                                                                mp.get("n_trames", 0), halves["d1"]))
            L.append("")
        L.append("  Affichage (fil principal) :")
        for n in sorted(cost, key=lambda n: -cost[n]):
            L.append("    %-16s %5.1f %%   %4d fois, %6.1f ms chacune" % (n, 100 * cost[n] / dur, calls[n],
                                                                         1000 * cost[n] / calls[n]))
        pc = getattr(self, "_poll_cost", {})          # 0.46.5 : ce que fait _poll, appel par appel
        if pc:
            L.append("  Dans _poll (réception, poste, Internet…) :")
            for n, (c, k) in sorted(pc.items(), key=lambda kv: -kv[1][0])[:10]:
                L.append("    %-22s %5.1f %%   %4d fois, %6.2f ms chacune" % (n[:22], 100 * c / dur, k, 1000 * c / k))
        bg0 = getattr(self, "_speed_bg0", {})
        L.append("  Fenêtres ouvertes pendant la mesure :")
        used = {k: v - bg0.get(k, 0.0) for k, v in self._bg_cost.items() if v - bg0.get(k, 0.0) > 0}
        if used:
            for k, v in sorted(used.items(), key=lambda kv: -kv[1]):
                L.append("    %-22s %5.1f %%" % (k, 100 * v / dur))
        else:
            L.append("    (aucune)")
        L.append("")
        L.append("Fenêtres (temps de construction) :")
        if self._open_ms:
            for k, (a, b) in self._open_ms.items():
                L.append("  %-22s 1re %6.0f ms, dernière %6.0f ms" % (k, a, b))
        else:
            L.append("  (aucune ouverte depuis le lancement)")
        L.append("")
        L.append("Stations : %d en ligne, %d entendues, %d Rx OK ; image TX %s ; cascade %dx%d" % (
            len(self.online), len(self.stations), len(self.rxok),
            "%dx%d" % self.src_img.size if getattr(self, "src_img", None) is not None else "aucune",
            self.wf.winfo_width(), self.wf.winfo_height()))
        return "\n".join(L) + "\n"

    def setup_wizard(self):
        """0.45 : assistant de réglage en 5 étapes (station, carte son, poste, serveur, résumé)."""
        w = getattr(self, "_wizard", None)
        if w is not None and w.winfo_exists():
            w.lift()
            return
        import wizard
        self._wizard = wizard.SetupWizard(self)

    def _first_run_wizard(self):
        if os.environ.get("TXPIX_NODIALOG") or self.conf.get("wizard_done"):
            return
        if self.callsign() and self.conf.get("hyb", {}).get("host"):
            return                                # station déjà réglée : pas d'assistant
        self.setup_wizard()

    def gear_menu(self):
        """Menu de la roue crantée (⚙) : les fonctions moins courantes."""
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Assistant de réglage…", command=self.setup_wizard)             # 0.45
        m.add_separator()
        m.add_command(label="Texte waterfall…", command=self.wft_dialog)
        m.add_command(label="Site web / Digi-Sites…", command=self.web_dialog)
        m.add_command(label="Carte des Rx OK", command=self.open_map)
        m.add_separator()
        m.add_command(label="Poste radio (CAT / PTT)…", command=self.radio_dialog)
        m.add_command(label="Serveur hybride…", command=self.server_dialog)
        m.add_command(label="Apparence…", command=lambda: self.tabs.set("Réglages"))
        m.add_separator()
        m.add_command(label="Dossier des fichiers WAV",
                      command=lambda: (os.makedirs(WAV_DIR, exist_ok=True), self._open_path(WAV_DIR)))
        m.add_command(label="Sites des stations…", command=self.show_sites)                 # 0.43
        m.add_command(label="Mode d'emploi (PDF)", command=self.open_manual)                # 0.40
        m.add_command(label="Ma station (infos sur les images)…", command=self.trafic_dialog)   # 0.44.8
        m.add_command(label="Mesurer la vitesse…", command=self.speed_test)                  # 0.44.3
        m.add_command(label="Préparer un rapport pour F4GOP…", command=self.make_report)     # 0.48.10
        m.add_command(label="Soutenir TxPix (don)…", command=lambda: webbrowser.open(DONATE_URL))   # 0.43.3
        m.add_command(label="Dossier de TxPix", command=lambda: self._open_path(DATA_DIR))
        m.add_command(label="Nouveautés de TxPix…", command=lambda: self.show_news(None))      # 0.48.7
        m.add_command(label="Rechercher une mise à jour", command=lambda: self.check_update(quiet=False))
        m.add_command(label="À propos de TxPix", command=self.about)
        b = self.btn_gear
        m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def make_report(self):
        """0.48.10 : journal, fichiers de diagnostic et réglages (sans mot de passe) en un seul zip."""
        import report
        try:
            sc = "%d × %d, agrandissement %s" % (self.winfo_screenwidth(), self.winfo_screenheight(),
                                                 ctk.ScalingTracker.get_window_scaling(self))
        except Exception:
            sc = ""
        h = self.conf.get("hyb", {})
        info = {"version": VERSION, "call": self.callsign(), "data_dir": DATA_DIR, "screen": sc,
                "pa": "%s (%s)" % (_pa, pavariant.LABEL.get(_pa, "")) if _pa else "",
                "out_dev": self.v_out.get(), "in_dev": self.v_in.get(),
                "rig": radio.describe(self.radio_cfg),
                "server": "%s  dossier « %s »  lien %s  FTPS %s" % (h.get("host", ""), h.get("dir", ""),
                                                                 self.hyb_cfg()["url"], "oui" if h.get("tls") else "non"),
                "net": "%s, %d station(s) en ligne" % ("connecté" if self.net is not None and self.net.connected
                                                        else "non connecté", len(self.online)),
                "lang": self.conf.get("lang", "")}
        try:
            self.save_conf()
            try:
                hl = radio.rigctld_log()
            except Exception:
                hl = None
            path, files = report.build(info, self.conf, diag.DIR or DATA_DIR, diag.DIR or DATA_DIR,
                                       extra=[(hl, "rigctld.log")])
        except Exception as e:
            messagebox.showerror("TxPix", tr("Rapport impossible : {0}").format(e))
            return
        self.log(tr("Rapport pour F4GOP prêt : {0}").format(path))
        report.ReportWindow(self, path, files, VERSION, self.callsign())

    def wft_dialog(self):
        w = getattr(self, "_wft_win", None)
        if w is not None and w.w.winfo_exists():
            w.w.lift()
            return
        self._wft_win = wftdlg.WftWindow(self, WAV_DIR)

    def dial_hz(self):
        try:
            return int(round(float(self.v_dial.get().replace(",", ".")) * 1e6))
        except (ValueError, AttributeError):
            return None

    def dedication(self):
        w = getattr(self, "_ded_win", None)
        if w is not None and w.winfo_exists():
            w.lift()
            return
        w = self._ded_win = ctk.CTkToplevel(self, fg_color=C_BG)
        w.title("Dédié à W3WVG")
        w.transient(self)
        w.resizable(False, False)
        c = card(w, None)
        c.pack(padx=16, pady=16)
        here = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        try:                                      # 0.48.4 : l'image de l'hommage (F4GOP)
            im = Image.open(os.path.join(here, "hommage_w3wvg.jpg")).convert("RGB")
            side = max(320, min(620, self.winfo_screenheight() - 300))
            im = im.resize((side, side), Image.LANCZOS)
            self._imgs["hommage"] = ctk.CTkImage(im, im, size=(side, side))
            ctk.CTkLabel(c, text="", image=self._imgs["hommage"]).pack(padx=14, pady=(14, 6))
            if i18n.get_lang() != "fr":           # le texte de l'image est en français : traduction dessous
                ctk.CTkLabel(c, text=tr(DEDICATION), wraplength=side, justify="center",
                             font=ctk.CTkFont(size=12)).pack(padx=14, pady=(2, 4))
        except Exception:                         # image absente : l'ancienne présentation
            self._imgs["us_big"] = ctk.CTkImage(draw_us_flag(120, 64), draw_us_flag(120, 64), size=(120, 64))
            ctk.CTkLabel(c, text="", image=self._imgs["us_big"]).pack(pady=(18, 8))
            ctk.CTkLabel(c, text="W3WVG", font=ctk.CTkFont(size=22, weight="bold"), text_color=C_ACCENT).pack()
            ctk.CTkLabel(c, text=DEDICATION, wraplength=420, justify="center",
                         font=ctk.CTkFont(size=13)).pack(padx=24, pady=(10, 6))
            ctk.CTkLabel(c, text="Denis F4GOP", font=ctk.CTkFont(size=13, slant="italic"),
                         text_color=C_MUTED).pack(pady=(0, 6))
        ctk.CTkButton(c, text="Fermer", width=100, command=w.destroy).pack(pady=(6, 14))

    def about(self):
        messagebox.showinfo("TxPix", ("TxPix F4GOP  v%s\n\nImages en mode hybride (Internet + annonce GMSK sur HF)."
                                      "\nLicence GNU GPL v3  ·  f4gop.denis@gmail.com\n\n" % VERSION)
                            + DEDICATION + "\n\nÉcrit par F4GOP avec l'aide d'une intelligence artificielle "
                            "(Claude, Anthropic).\nModules d'HFImage F4GOP ; fond de carte Natural Earth ; "
                            "émoticônes Twemoji (CC-BY 4.0).")

    @_timed("Carte des Rx OK")
    def open_map(self):
        w = self._map_win
        if w is not None and w.winfo_exists():
            w.show()                              # 0.44.3 : fenêtre gardée cachée, rouverte tout de suite
            return
        self._map_win = rxokmap.RxOkMap(self, bg=C_BG, font_family=LOOK["family"])

    def _got_rxok(self, ok):
        self._note_loc(ok["from"], ok.get("loc"))
        if not ok.get("net"):                     # 0.36 : par Internet, la station n'a pas été « entendue »
            self._add_station(ok["from"] or "?", ok.get("snr"), None, "OK")
        me = hframe.file_call(self.callsign() or "#")
        if hframe.file_call(ok["to"]) == me and ok["crc"] in self.sent:
            if not any(r["call"] == ok["from"] and r["crc"] == ok["crc"] for r in self.rxok):
                self.rxok.insert(0, dict(call=ok["from"], snr=ok["snr"], time=time.time(), crc=ok["crc"],
                                         name=self.sent[ok["crc"]], loc=ok.get("loc") or ""))
                self._fill_rxok()
                if self._map_win is not None and self._map_win.winfo_exists():
                    self._map_win.replay()
                self.log_station(ok["from"], "rx ok", ok["snr"], self.sent[ok["crc"]])
            self.log(">>> Rx OK de %s (S/N %+d dB) pour %s" % (ok["from"], ok["snr"], self.sent[ok["crc"]])
                     + ("  (Internet)" if ok.get("net") else ""))
            self.set_status("Rx OK de %s." % ok["from"])
        elif not ok.get("net"):
            self.log("Rx OK de %s pour %s (pas pour moi)" % (ok["from"], ok["to"]))

    def _show_file(self, path):
        if not path:
            return
        try:
            img = Image.open(path)
            img.load()
            if not (path.lower().endswith(".gif") and self._set_anim(self.rx_pic, path)):
                self._set_pic(self.rx_pic, img.convert("RGB"))
            if self.cmp is not None and self._cmp_side == "RX":
                self._cmp_paint()
            self._set_thumb(img.convert("RGB"))
            name = os.path.basename(path)
            snr = self.snr_of.get(name)
            self.lb_from.configure(text=name.split("_")[0])
            self.rx_line.configure(text="  de %s      %s      %s      %d × %d pixels      %s" % (
                name.split("_")[0], ("S/N=%+.0f dB" % snr) if snr is not None else "S/N=?",
                time.strftime("%d/%m/%Y  %H:%M", time.localtime(os.path.getmtime(path))),
                img.width, img.height, fmt_size(os.path.getsize(path))))
            self.current = path
        except Exception as e:
            self.rx_line.configure(text="  Image illisible : %s" % e)

    def _load_gallery(self):
        files = self._list_images(RX_DIR)
        for p in reversed(files[:40]):          # stations des images déjà reçues
            call = os.path.basename(p).split("_")[0]
            self.stations[call] = dict(time=os.path.getmtime(p), snr=None, dial="", path=p)
        self._fill_stations()
        if files:
            self._show_file(files[0])

    def open_current(self):
        if self.current:
            self._open_path(self.current)

    # ------------------------------------------------------------ simulation
    def simulate(self):
        try:
            data, ext, img = self._prepare()
        except Exception as e:
            messagebox.showerror("TxPix", str(e))
            return
        call = self.callsign() or "F4GOP"
        ext = ext if ext in hframe.EXTS else "jpg"
        if self.last_upload and self.last_upload[1:3] == (len(data), zlib.crc32(data)):
            base, _, _, stamp, ext = self.last_upload
            local = None
        else:
            base, stamp, local = "https://exemple.fr/hfimage/txpix/", int(time.time()), data
        b, fc, n = self.baud(), int(self.v_fc.get()), self.repeats()
        args = (hframe.encode(call, len(data), zlib.crc32(data), base, stamp, ext, self.my_loc()), b, fc, n, local,
                self.v_snr.get(), lang.back(self.v_chan.get(), channel.CHANNELS), self.v_foff.get())
        self.log("Simulation : %s, SNR %+d dB, décalage %+d Hz, annonce %d×"
                 % (lang.back(self.v_chan.get(), channel.CHANNELS), self.v_snr.get(), self.v_foff.get(), n))
        self.set_status("Simulation en cours…")
        self.seen.clear()
        self.tabs.set("RX")
        threading.Thread(target=self._sim_worker, args=args, daemon=True).start()

    def simulate_rxok(self):
        """Une station fictive (F5TEST) confirme la réception de ma dernière image."""
        if not self.sent:
            messagebox.showinfo("TxPix", "Envoyez d'abord une image : le Rx OK confirme la dernière image envoyée.")
            return
        crc = list(self.sent)[-1]
        payload = hframe.encode_rxok("F5TEST", self.callsign() or "F4GOP", crc, -4, "JN03TO")
        self.log("Simulation : Rx OK de F5TEST, %s, SNR %+d dB" % (lang.back(self.v_chan.get(), channel.CHANNELS), self.v_snr.get()))
        threading.Thread(target=self._sim_worker, args=(payload, self.baud(), int(self.v_fc.get()), 1, None,
                                                         self.v_snr.get(), lang.back(self.v_chan.get(), channel.CHANNELS), self.v_foff.get()),
                         daemon=True).start()

    def _sim_worker(self, payload, b, fc, n, local, snr, chan, foff):
        tx = modem.TxStream(modem.transmission_bits([payload] * n, b), b, fc)
        ch = channel.ChannelStream(snr, chan, foff, duration_s=tx.total / modem.FS + 5)
        demod = modem.StreamDemod(b, fc)
        wf = Waterfall()
        found = 0
        qf = qrmfilter.QrmFilter(fc) if self.conf.get("qrm_filter", True) else None

        def feed(a):
            nonlocal found
            rows = wf.rows(a)
            if rows is not None:
                self.q.put(("wf", rows))
            for fr in demod.feed(qf.process(a) if qf is not None else a):
                found += 1
                self._on_frame(fr, local, wf.snr(fc + fr["freq_offset"], fr.get("seconds") or modem.frame_seconds(b)))
            time.sleep(len(a) / modem.FS / 2)        # 2 fois plus vite que le temps réel

        feed(ch.noise(int(1.0 * modem.FS)))
        while tx.remaining():
            feed(ch.process(tx.read_analytic(int(0.25 * modem.FS))))
        feed(ch.noise(int(1.5 * modem.FS)))
        if qf is not None:
            feed(np.zeros(qrmfilter.QrmFilter.BLOCK + 2 * qrmfilter.QrmFilter.CTX))
        for fr in demod.flush():
            found += 1
            self._on_frame(fr, local, wf.snr(fc + fr["freq_offset"], fr.get("seconds") or modem.frame_seconds(b)))
        self.ui(self.log, "Simulation terminée : %d trame(s) décodée(s) sur %d." % (found, n))
        if not found:
            self.ui(self.set_status, "Simulation : trame non décodée (signal trop faible ou fading).")

    # ------------------------------------------------------------ boucle
    def _poll(self):
        if getattr(self, "_closing", False):      # 0.49.9 (W0TTP) : fenêtre en train de se fermer
            return
        k = 0
        try:
            while k < 300:
                kind, val = self.q.get_nowait()
                k += 1
                if kind == "call":
                    fn, a = val
                    pc = self._poll_cost if getattr(self, "_speed", None) is not None else None
                    t = time.perf_counter() if pc is not None else 0.0
                    try:
                        fn(*a[0], **a[1])
                    except Exception:
                        traceback.print_exc()
                    if pc is not None:                    # 0.46.5 : détail de « Mesurer la vitesse »
                        n = getattr(fn, "__name__", "?")
                        c = pc.setdefault(n, [0.0, 0])
                        c[0] += time.perf_counter() - t
                        c[1] += 1
                elif kind == "log":
                    pc = self._poll_cost if getattr(self, "_speed", None) is not None else None
                    t = time.perf_counter() if pc is not None else 0.0
                    self.log(val)
                    if pc is not None:
                        c = pc.setdefault("log (journal)", [0.0, 0])
                        c[0] += time.perf_counter() - t
                        c[1] += 1
                elif kind in ("wf", "wftx"):
                    self._wf_add(val, kind == "wftx")
        except queue.Empty:
            pass
        if self.wf_dirty:
            self._draw_wf()
        self._update_status()
        if int(time.time()) % 5 == 0 and hasattr(self, "st_list"):
            self._fill_stations(force=False)
        if self.in_stream is not None:
            pass
        self.after(120, self._poll)

    @staticmethod
    def _pct(a, q):
        """0.46.5 : comme np.percentile (interpolation linéaire, même résultat), mais par np.partition :
        plusieurs fois plus rapide sur une ligne de cascade."""
        a = np.asarray(a, dtype=np.float64).ravel()
        n = len(a)
        pos = q / 100.0 * (n - 1)
        k = int(np.floor(pos))
        f = pos - k
        if k + 1 >= n:
            return float(np.partition(a, n - 1)[n - 1])
        part = np.partition(a, [k, k + 1])
        return float(part[k] + (part[k + 1] - part[k]) * f)

    def _wf_add(self, rows, tx=False):
        """Nouvelles lignes de la cascade ; leurs couleurs sont fixées maintenant (comme HFImage) :
        une émission ne fausse plus l'échelle, et le retour en réception est tout de suite normal."""
        rng = WF_RANGE.get(self.conf.get("wf_contrast", "Normal"), 30.0)
        rows = np.asarray(rows, dtype=np.float64)
        m = len(rows)
        if tx:
            top = self._pct(rows, 99.9)
            if self.wf_tx[0] and getattr(self, "wf_txtop", None) is not None:
                top = max(top, self.wf_txtop - 0.5)      # même échelle pendant toute l'émission
            self.wf_txtop = top                        # (un silence en fin d'émission reste sombre)
            lo, hi = top - rng - 12, top
            # fond de bruit léger autour de notre signal propre (sinon tout noir)
            rows = np.maximum(rows, lo + np.clip(np.random.normal(3.5, 2.2, rows.shape), 0, None))
        else:
            med = self._pct(rows, 20)
            pk = self._pct(rows, 99.7)
            if self.wf_floor is None or self.wf_rows == 0:
                self.wf_floor, self.wf_peak = med, pk
            else:
                self.wf_floor = 0.85 * self.wf_floor + 0.15 * med
                self.wf_peak = max(pk, 0.9 * self.wf_peak + 0.1 * pk)
            lo = self.wf_floor
            hi = max(self.wf_peak, lo + rng)            # un simple souffle reste sombre
        m = min(m, WF_H)
        if m == 0:
            return
        rows = rows[-m:]
        # 0.46.5 : décalage sur place (plus de recopie de toute la cascade), récent en haut
        self.wf_data[m:] = self.wf_data[:-m]
        self.wf_data[:m] = rows[::-1]
        for arr, v in ((self.wf_lo, lo), (self.wf_hi, hi), (self.wf_tx, tx)):
            arr[m:] = arr[:-m]
            arr[:m] = v
        self.wf_rows = min(WF_H, self.wf_rows + m)
        # 0.46.5 : les nouvelles lignes sont coloriées une fois, à leur arrivée (échelle de leur arrivée)
        rgb = getattr(self, "_wf_rgb", None)
        if rgb is not None:
            rgb[m:] = rgb[:-m]
            rgb[:m] = self._wf_color(self.wf_data[:m], self.wf_lo[:m], self.wf_hi[:m])
        self.wf_dirty = True

    def _wf_color(self, data, lo, hi):
        norm = (data - lo[:, None]) / (hi[:, None] - lo[:, None] + 1e-9)
        return WF_LUT[np.clip(norm[:, self._wf_cols] * 255, 0, 255).astype(np.uint8)]

    def _draw_wf(self):
        """Cascade. 0.23 : les éléments du dessin sont gardés et seulement mis à jour (plus rapide)."""
        if not hasattr(self, "v_fc"):                    # fenêtre encore en construction
            return
        self.wf_dirty = False
        cv = self.wf
        cw, ch = max(60, cv.winfo_width()), max(WF_TOP + 20, cv.winfo_height())
        h = min(WF_H, ch - WF_TOP)                       # lignes visibles
        img = self.wf_data
        silent = (self.in_stream is not None and self.rx_dbfs is not None and self.rx_dbfs < SILENT_DBFS
                  and not self.rx_pause)
        if getattr(self, "_wf_size", None) != (cw, h):    # taille changée : on refait le décor
            self._wf_size = (cw, h)
            self._wf_cols = np.minimum((np.arange(cw) * WF_W / cw).astype(int), WF_W - 1)
            self._wf_rgb = self._wf_color(self.wf_data, self.wf_lo, self.wf_hi)     # 0.46.5 : tout, une fois
            cv.delete("all")
            self._imgs["wf"] = tk.PhotoImage(width=cw, height=h)
            cv.create_image(0, WF_TOP, anchor="nw", image=self._imgs["wf"])
            # 0.48.1 : spectre plein (comme HFImage) : surface orangée sous la courbe, trait clair dessus
            self._wf_fill = cv.create_polygon(0, SPEC_H - 2, cw, SPEC_H - 2, cw, SPEC_H - 2,
                                              fill="#a85e14", outline="")
            cv.create_line(0, SPEC_H - 1, cw, SPEC_H - 1, fill="#5a6270")            # ligne de base
            for f in range(100, 3000, 100):              # échelle : petits traits tous les 100 Hz
                x = f / WF_FMAX * (cw - 1)
                big = f % 500 == 0
                cv.create_line(x, SPEC_H - 1, x, SPEC_H + (3 if big else 1), fill="#8f9aa7" if big else "#5a6270")
            for f in range(500, 3000, 500):              # échelle des fréquences
                cv.create_text(f / WF_FMAX * (cw - 1), SPEC_H + 9, text=str(f), fill="#8f9aa7",
                               font=("Segoe UI", 7))
            self._wf_spec = cv.create_line(0, SPEC_H - 3, cw, SPEC_H - 3, fill="#ffb347", width=1)
            self._wf_band = cv.create_line(0, 0, 0, 0, fill="#ff6b4a", width=3)
            self._wf_silent = cv.create_text(cw / 2, WF_TOP + h / 2, text="pas de signal d'entrée",
                                             fill="#8f9aa7", font=("Segoe UI", 10), state="hidden")
            self._wf_txsig = None
        cols = self._wf_cols
        rgb = self._wf_rgb[:h]                            # 0.46.5 : lignes déjà coloriées à leur arrivée
        if silent:                                        # pas de son : noir, sauf nos lignes d'émission
            rgb = np.where(self.wf_tx[:h, None, None], rgb, WF_LUT[0])
        data = b"P6\n%d %d\n255\n" % (cw, h) + np.ascontiguousarray(rgb).tobytes()
        self._imgs["wf"].configure(data=data, format="ppm")
        # courbe du spectre (moyenne des dernières lignes, lissée), même règle de contraste
        # 0.48.2 : plus réactif (comme HFImage) : la dernière ligne seule, sans moyenne dans le temps ;
        # seule l'échelle (bas / haut) bouge lentement, pour que la courbe ne saute pas.
        nr = min(1, max(1, self.wf_rows))
        norm = (img[:nr] - self.wf_lo[:nr, None]) / (self.wf_hi[:nr, None] - self.wf_lo[:nr, None] + 1e-9)
        recent = np.mean(norm, axis=0)
        self.spec = np.convolve(recent, np.ones(3) / 3, mode="same")
        lo_now = np.percentile(self.spec, 5)
        hi_now = max(np.percentile(self.spec, 99.9), lo_now + 0.6)
        sl = getattr(self, "_spec_scale", None)
        if sl is None:
            sl = (lo_now, hi_now)
        else:
            sl = (0.9 * sl[0] + 0.1 * lo_now, max(hi_now, 0.95 * sl[1] + 0.05 * hi_now))
        self._spec_scale = sl
        smin = sl[0]
        smax = sl[1] + 0.25 * (sl[1] - sl[0])
        xs = np.arange(0, cw, 2)
        if silent:
            ys = np.full(len(xs), SPEC_H - 3.0)
        else:
            ys = SPEC_H - 3 - (self.spec[cols[xs]] - smin) / (smax - smin + 1e-9) * (SPEC_H - 6)
        pts = np.column_stack([xs, np.clip(ys, 2, SPEC_H - 2)]).ravel().tolist()
        cv.coords(self._wf_spec, *pts)
        cv.coords(self._wf_fill, 0, SPEC_H - 2, *pts, xs[-1], SPEC_H - 2)    # 0.48.1 : surface pleine
        # trait rouge à gauche : lignes de notre émission (refait seulement s'il a bougé)
        txr = self.wf_tx[:h]
        edges = np.flatnonzero(np.diff(np.concatenate([[0], txr.astype(int), [0]]))) if txr.any() else []
        sig = tuple(int(e) for e in edges)
        if sig != self._wf_txsig:
            self._wf_txsig = sig
            cv.delete("txm")
            for a, b2 in zip(sig[::2], sig[1::2]):
                cv.create_rectangle(0, WF_TOP + a, 4, WF_TOP + b2, fill="#ff4a3d", outline="", tags="txm")
                if b2 - a > 16:
                    cv.create_text(7, WF_TOP + a + 7, text="TX", anchor="w", fill="#ff6b4a",
                                   font=("Segoe UI", 8, "bold"), tags="txm")
        cv.itemconfigure(self._wf_silent, state="normal" if silent else "hidden")
        # trait rouge : bande occupée par le signal GMSK
        b, fc = self.baud(), self.v_fc.get()
        cv.coords(self._wf_band, (fc - 0.52 * b) / WF_FMAX * (cw - 1), WF_TOP - 4,
                  (fc + 0.52 * b) / WF_FMAX * (cw - 1), WF_TOP - 4)

    # ---------------------------------------------------------- disposition
    def _style_panes(self):
        i = 1 if ctk.get_appearance_mode() == "Dark" else 0
        col = C_BORDER[i]
        if getattr(self, "look_name", look.TXPIX) != look.TXPIX:
            col = SASH_COL[i]                      # ambiance : séparateurs discrets (liseré trop vif)
        for p in (getattr(self, "pmain", None), getattr(self, "ptop", None), getattr(self, "pleft", None),
                  getattr(self, "plists", None), getattr(self, "cmp_pw", None)):
            if p is not None:
                p.configure(bg=col)

    # ------------------------------------------- 0.47 : mode réduit
    def _build_compact(self):
        """Partie droite du mode réduit : dernière image, dernier message, boutons."""
        f = self.cmp = ctk.CTkFrame(self.pmain, fg_color=C_BG, corner_radius=0)
        # 0.47.1 : image | stations séparées par une barre réglable à la souris (position gardée)
        self.cmp_pw = tk.PanedWindow(f, orient="vertical", sashwidth=7, sashrelief="flat", bd=0,
                                     opaqueresize=True, sashcursor="sb_v_double_arrow")
        c = card(self.cmp_pw)
        hd = ctk.CTkFrame(c, fg_color="transparent")
        hd.pack(fill="x", padx=8, pady=(6, 0))
        # 0.47.1 : image reçue (RX) ou image à émettre (TX), comme les onglets du mode complet
        self.cmp_seg = ctk.CTkSegmentedButton(hd, values=["RX", "TX"], height=24, width=110,
                                              selected_color=C_ACCENT, command=self._cmp_side_set)
        self.cmp_seg.pack(side="left")
        self.cmp_from = ctk.CTkLabel(hd, text="", text_color=C_ACCENT, font=ctk.CTkFont(size=11))
        self.cmp_from.pack(side="right")
        self.cmp_pic = imageview.ImageView(c, placeholder=tr("En attente d'une image…"), width=300, height=180,
                                           bg=self._pic_bg())
        self.cmp_pic.pack(fill="both", expand=True, padx=8, pady=(4, 8))
        self.cmp_pic.menu_cb = self._cmp_menu                              # 0.47.5 : clic droit
        self._dnd_target(self.cmp_pic, compact=True)                       # 0.48.5
        self.cmp_pic.bind("<ButtonPress-1>", lambda e: setattr(self, "_cmp_p0", (e.x, e.y)), add="+")
        self.cmp_pic.bind("<ButtonRelease-1>", self._cmp_pic_click, add="+")
        self.cmp_pic.bind("<Double-Button-1>", lambda e: self._cmp_side == "RX" and self.current and
                          self.open_current(), add="+")
        self.cmp_slot = ctk.CTkFrame(self.cmp_pw, fg_color=C_BG, corner_radius=0)     # liste des stations
        self.cmp_pw.add(c, minsize=150, height=int(self.conf.get("cmp_split", 300)), stretch="always")
        self.cmp_pw.add(self.cmp_slot, minsize=120, stretch="always")
        self.cmp_pw.bind("<ButtonRelease-1>", lambda e: self._cmp_split_save(), add="+")
        self._style_panes()

        m = card(f, "Dernier message", C_ACCENT)
        m.pack(side="bottom", fill="x", padx=(4, 0), pady=(4, 4))
        m.header.pack_configure(padx=8, pady=(6, 0))
        self.cmp_msg = ctk.CTkLabel(m, text=getattr(self, "_cmp_msg", "") or tr("Aucun message"),
                                    text_color=C_TEXT, font=ctk.CTkFont(size=12), anchor="w", justify="left",
                                    wraplength=290, cursor="hand2")
        self.cmp_msg.pack(fill="x", padx=10, pady=(2, 8))
        self.cmp_msg.bind("<Button-1>", lambda e: (self.set_compact(False), self.tabs.set("Messages")))
        b = ctk.CTkFrame(f, fg_color="transparent")
        b.pack(side="bottom", fill="x", padx=(4, 0), pady=(0, 2), before=m)
        b.grid_columnconfigure((0, 1, 2), weight=1, uniform="c")
        BtnCls = self._btn_cls()
        BtnCls(b, text="Mode complet", height=28, fg_color=C_ACCENT, text_color=C_ON_ACCENT,
                      font=ctk.CTkFont(size=12, weight="bold"),
                      command=lambda: self.set_compact(False)).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        BtnCls(b, text="Carte", height=28, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      command=self.open_map).grid(row=0, column=1, sticky="ew", padx=3)
        BtnCls(b, text="Réglages", height=28, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      command=lambda: (self.set_compact(False), self.tabs.set("Réglages"))).grid(
            row=0, column=2, sticky="ew", padx=(3, 0))
        self.cmp_pw.pack(side="top", fill="both", expand=True)     # après le message et les boutons
        self._cmp_side_set(getattr(self, "_cmp_side", "RX"))

    def _cmp_split_save(self):
        try:
            self.conf["cmp_split"] = int(self.cmp_pw.sash_coord(0)[1])
            self.save_conf()
        except (tk.TclError, IndexError):
            pass

    def _cmp_mirror(self, view, what):
        """0.47.1 : ce qui est affiché en RX / TX, recopié dans l'image du mode réduit."""
        side = "RX" if view is getattr(self, "rx_pic", None) else "TX" if view is getattr(self, "tx_pic", None) else None
        if side is None:
            return
        if not hasattr(self, "_cmp_last"):
            self._cmp_last = {}
        self._cmp_last[side] = what
        if self.cmp is not None and getattr(self, "_cmp_side", "RX") == side:
            self._cmp_paint()

    def _cmp_paint(self):
        side = getattr(self, "_cmp_side", "RX")
        what = getattr(self, "_cmp_last", {}).get(side)
        v = self.cmp_pic
        if what is None:
            v.placeholder = tr("En attente d'une image…") if side == "RX" else tr("Cliquez ici pour ouvrir une image")
            v.set_image(None)
        elif what[0] == "anim":
            v.set_animation(what[1], what[2])
        else:
            if what[1] is None:
                v.placeholder = tr(what[2])
            v.set_image(what[1])
        if side == "RX":
            p = self.current
            self.cmp_from.configure(text="%s · %s" % (os.path.basename(p).split("_")[0], time.strftime(
                "%H:%M", time.localtime(os.path.getmtime(p)))) if p and os.path.exists(p) else "")
        else:
            self.cmp_from.configure(text=self.cell[("tx", "size")].cget("text") if self.src_img is not None
                                    and ("tx", "size") in self.cell else "")

    def _cmp_side_set(self, side):
        self._cmp_side = side if side in ("RX", "TX") else "RX"
        if self.cmp is None:
            return
        if self.cmp_seg.get() != self._cmp_side:
            self.cmp_seg.set(self._cmp_side)
        self._cmp_paint()

    def _cmp_menu(self, ev):
        """0.47.5 : clic droit sur l'image du mode réduit (comme en mode complet)."""
        if self._cmp_side == "RX":
            return self._rx_menu(ev)
        m = tk.Menu(self, tearoff=0)
        st = "disabled" if self.tx_busy else "normal"
        m.add_command(label=tr("Coller l'image (Ctrl+V)"), command=self.paste_image, state=st)
        m.add_command(label=tr("Ouvrir une image…"), command=self.choose_image, state=st)
        m.add_command(label=tr("Photo avec la webcam…"), command=self.open_webcam, state=st)     # 0.48
        if self.src_img is not None:
            m.add_command(label=tr("Copier l'image TX"), command=self.copy_tx_image)           # 0.47.8
            m.add_separator()
            m.add_command(label=tr("Retoucher (mode complet)"),
                          command=lambda: (self.set_compact(False), self.tabs.set("TX")))
        m.tk_popup(ev.x_root, ev.y_root)

    def _ctrl_v(self, ev):
        """0.47.5 : Ctrl+V colle une image copiée (sauf dans une zone de texte)."""
        w = self.focus_get()
        if isinstance(w, (tk.Entry, tk.Text, ttk.Entry, ttk.Combobox)):
            return None
        try:
            from PIL import ImageGrab
            data = ImageGrab.grabclipboard()
        except Exception:
            data = None
        if data is None:
            return None
        self.paste_image()
        return "break"

    def _cmp_pic_click(self, e):
        """Mode réduit : clic sur l'image TX -> choix de l'image (double-clic en RX : ouverture)."""
        p0 = getattr(self, "_cmp_p0", None)
        self._cmp_p0 = None
        if p0 is None or abs(e.x - p0[0]) > 4 or abs(e.y - p0[1]) > 4:
            return
        if self._cmp_side == "TX" and not self.tx_busy:
            self.choose_image()

    def set_compact(self, on, start=False):
        """0.47 : mode réduit (fenêtre d'environ 683 x 728 pour tenir à côté d'HFImage sur un écran
        de 1366 x 768) ou mode complet. Chaque mode garde sa taille et sa place."""
        on = bool(on)
        if not start and on == bool(self.conf.get("compact")):
            return
        if not start:
            self._geom_save()                     # taille du mode qu'on quitte
        try:
            self.state("normal")
        except tk.TclError:
            pass
        self.conf["compact"] = on
        Pill.compact = on
        if on:
            if self.cmp is None:
                self._build_compact()
            self.pmain.forget(self._right)
            self.pmain.add(self.cmp, minsize=280, stretch="always")
            self.pleft.forget(self._stp)          # stations à droite, sous l'image
            self._stp.pack(in_=self.cmp_slot, fill="both", expand=True)
            self._stp.lift()
            for w in (self._ded, self._sigf, self.btn_compact):
                w.pack_forget()
            if start:
                self._cmp_min()
            else:
                self._cmp_geometry()              # 0.49.14 : ramenée dans l'écran (M0GRY)
        else:
            if self.cmp is not None:
                self.pmain.forget(self.cmp)
                self._stp.pack_forget()
                self.pleft.add(self._stp, minsize=S(110), height=S(LAYOUT0["stations"]), stretch="never")
                self._stp.lift()
            self.pmain.add(self._right, minsize=520, stretch="always")
            self.btn_compact.pack(side="right", padx=(6, 12), before=self.pill_srv)
            self._ded.pack(side="right", padx=(6, 10), after=self.pill_net)
            self._sigf.pack(side="left", padx=4, after=self.fbox)
            self.geometry(self._visible_geom(self.conf.get("win_geom") or "1330x1010"))
        for p in (self.pill_net, self.pill_rx, self.pill_rig, self.pill_srv):
            try:                                  # pastilles plus serrées en mode réduit
                p.configure(padx=9 if on else 12, font=ctk.CTkFont(size=11 if on else 12))
                p.pack_configure(padx=2 if on else 6)
            except (tk.TclError, ValueError):
                pass
            p.refresh()
        self.pill_srv.pack_configure(padx=(2, 6) if on else (6, 16))
        self._st_legend.configure(wraplength=300 if on else 0, height=26 if on else 13)
        self.lb_freq.configure(font=ctk.CTkFont(family="Consolas", size=20 if on else 24, weight="bold"))
        self.fbox.pack_configure(padx=(6, 4) if on else (14, 8))
        self.lb_call.pack_configure(padx=2 if on else 6)
        if on:
            self.lb_mhz.pack_forget()
        elif not self.lb_mhz.winfo_ismapped():
            self.lb_mhz.pack(side="left", padx=(0, 6), pady=4, after=self.lb_freq)
        self.save_conf()
        self.after(150, self._place_compact if on else self._back_full)

    def _place_compact(self):
        try:
            self.update_idletasks()
            self.pmain.sash_place(0, S(345), 0)
            self.update_idletasks()
            h = self.cmp_pw.winfo_height()
            self.cmp_pw.sash_place(0, 0, max(150, min(h - 120, int(self.conf.get("cmp_split", 300)))))
            self.update_idletasks()
            self.ptop.sash_place(0, 0, self.rx_h0)
        except (tk.TclError, IndexError):
            pass

    def _back_full(self):
        self._fit_minsize()
        self._restore_layout()
        if self.conf.get("win_zoomed"):
            self._zoom()

    # ------------------------------------------- 0.46.10 : taille et place de la fenêtre gardées
    @staticmethod
    def _on_a_screen(x, y):
        """Le point (x, y) est-il sur un écran branché ? (Windows : tous les écrans, positions négatives
        comprises ; ailleurs : on fait confiance au gestionnaire de fenêtres)."""
        if not sys.platform.startswith("win"):
            return True
        try:
            import ctypes
            from ctypes import wintypes
            pt = wintypes.POINT(int(x), int(y))
            return bool(ctypes.windll.user32.MonitorFromPoint(pt, 0))     # 0 : aucun écran
        except Exception:
            return True

    def _work_area(self, x=None, y=None):
        """0.49.14 : zone utile de l'écran (sans la barre des tâches), en vrais pixels : celui qui contient
        le point (x, y), sinon l'écran principal."""
        if sys.platform.startswith("win"):
            try:
                import ctypes
                from ctypes import wintypes

                class MONITORINFO(ctypes.Structure):
                    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
                u = ctypes.windll.user32
                pt = wintypes.POINT(int(x or 0), int(y or 0))
                mon = u.MonitorFromPoint(pt, 1 if x is None else 2)   # 1 : principal, 2 : le plus proche
                mi = MONITORINFO()
                mi.cbSize = ctypes.sizeof(MONITORINFO)
                if mon and u.GetMonitorInfoW(mon, ctypes.byref(mi)):
                    r = mi.rcWork
                    return r.left, r.top, r.right, r.bottom
            except Exception:
                pass
        try:
            return 0, 0, self.winfo_screenwidth(), self.winfo_screenheight() - 40
        except tk.TclError:
            return None

    def _win_scale(self):
        try:
            return float(ctk.ScalingTracker.get_window_scaling(self))
        except Exception:
            return 1.0

    def _cmp_min(self):
        """0.49.14 : taille minimale du mode réduit, jamais plus grande que l'écran."""
        mw, mh = CMP_MIN
        work, sc = self._work_area(), self._win_scale()
        if work:
            mw = min(mw, int((work[2] - work[0] - 16 * sc) / sc))
            mh = min(mh, int((work[3] - work[1] - 40 * sc) / sc))
        self.minsize(max(300, mw), max(300, mh))

    def _cmp_geometry(self):
        """0.49.14 (M0GRY) : taille et place du mode réduit, ramenées dans l'écran si elles dépassent
        (échelle Windows 125 / 150 %, écran plus petit, taille enregistrée trop grande)."""
        geom = self._visible_geom(self.conf.get("win_geom_cmp") or CMP_GEOM)
        import re
        m = re.match(r"\d+x\d+([+-]-?\d+)([+-]-?\d+)$", geom or "")
        if m:
            work = self._work_area(int(m.group(1).replace("+-", "-")) + 120, int(m.group(2).replace("+-", "-")) + 15)
        else:
            work = self._work_area()
        fit = fit_cmp_geom(geom, self._win_scale(), work) if work else geom
        self._cmp_min()
        self.geometry(fit)

    def _visible_geom(self, geom):
        """Taille et position enregistrées ; si la fenêtre était sur un écran débranché, on garde la
        taille et Windows la place sur l'écran principal."""
        import re
        m = re.match(r"(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)$", geom or "")
        if not m:
            return geom
        w, h, x, y = int(m.group(1)), int(m.group(2)), int(m.group(3).replace("+-", "-")), int(m.group(4).replace("+-", "-"))
        if self._on_a_screen(x + 120, y + 15):     # le haut de la fenêtre (barre de titre) est visible
            return geom
        return "%dx%d" % (w, h)

    def _geom_changed(self, ev=None):
        """Taille, place, plein écran ou séparateurs changés : enregistrés 2 s après."""
        if ev is not None and ev.widget is not self:
            return
        if getattr(self, "_geom_job", None):
            self.after_cancel(self._geom_job)
        self._geom_job = self.after(2000, self._geom_save)

    def _geom_save(self, quiet=True):
        self._geom_job = None
        try:
            st = self.state()
        except tk.TclError:
            return
        if st == "iconic":                        # réduite dans la barre des tâches : on ne touche à rien
            return
        zoomed = st == "zoomed"
        if self.conf.get("compact"):              # 0.47 : taille et place du mode réduit à part
            if not zoomed:
                self.conf["win_geom_cmp"] = self.geometry()
            self.save_conf()
            return
        if not zoomed:
            self.conf["win_geom"] = self.geometry()
        self.conf["win_zoomed"] = zoomed
        self._save_layout()
        self.save_conf()
        if not quiet:
            self.log(tr("Disposition enregistrée : {0}").format(self.conf.get("win_geom", "")) +
                     (" (" + tr("plein écran") + ")" if zoomed else ""))

    def _zoom(self):
        try:
            if sys.platform.startswith("win"):
                self.state("zoomed")
            else:
                self.attributes("-zoomed", True)
        except tk.TclError:
            pass

    def _fit_minsize(self):
        """0.46.10 : largeur minimale selon la police et la langue : les titres des onglets doivent
        tenir (police normale : environ 1100 ; Arial +2 gras : environ 1200)."""
        if self.conf.get("compact"):
            self._cmp_min()
            return
        try:
            self.update_idletasks()
            need = self.pmain.sash_coord(0)[0] + self.tabs._segmented_button.winfo_reqwidth() + 60
            self.minsize(max(1100, min(int(need), self.winfo_screenwidth() - 40)), 800)
        except (tk.TclError, AttributeError, IndexError):
            pass

    def _watch_geom(self):
        self._fit_minsize()
        self.bind("<Configure>", self._geom_changed, add="+")
        for p in ("pmain", "ptop", "pleft", "plists"):           # séparateurs déplacés à la souris
            w = getattr(self, p, None)
            if w is not None:
                w.bind("<ButtonRelease-1>", lambda e: self._geom_changed(), add="+")

    def save_layout_now(self):
        self._geom_save(quiet=False)
        messagebox.showinfo("TxPix", tr("Taille, place et disposition de la fenêtre enregistrées.\n"
                                        "Vous les retrouverez au prochain lancement."), parent=self)

    def _save_layout(self):
        try:
            x = self.pmain.sash_coord(0)[0]
            y = self.pleft.sash_coord(0)[1]
            lx = self.plists.sash_coord(0)[0]
            self.conf["layout"] = {"main": int(x / UI_S), "stations": int((self.pleft.winfo_height() - y) / UI_S),
                                   "lists": round(lx / max(1, self.plists.winfo_width()), 3),
                                   "rx": int(self.ptop.sash_coord(0)[1] / UI_S)}   # 0.48.12 : sans l'agrandissement
        except (tk.TclError, IndexError):
            pass

    def _rx_fit(self):
        """La fenêtre Réception garde au moins sa hauteur utile (agrandissement compris)."""
        try:
            self.update_idletasks()
            need = max(self.rx_h0, max(c.winfo_reqheight() for c in self._rxp.winfo_children()))
            if self.ptop.sash_coord(0)[1] < need:
                self.rx_h0 = need
                self.ptop.paneconfigure(self._rxp, minsize=need)
                self._restore_layout()
        except (tk.TclError, ValueError, AttributeError, IndexError):
            pass

    def _restore_layout(self, lay=None):
        lay = lay or self.conf.get("layout") or LAYOUT0
        try:
            self.update_idletasks()
            x = max(S(300), min(S(560), S(int(lay.get("main", LAYOUT0["main"])))))
            self.pmain.sash_place(0, x, 0)
            self.update_idletasks()
            th = self.ptop.winfo_height()
            try:                                  # 0.48.12 : hauteur réelle (agrandissement compris)
                need = max(c.winfo_reqheight() + c.winfo_y() for c in self._rxp.winfo_children())
                if need > self.rx_h0:
                    self.rx_h0 = need
                    self.ptop.paneconfigure(self._rxp, minsize=need)
            except (tk.TclError, ValueError, AttributeError):
                pass
            rh = S(int(lay.get("rx") or 0))         # 0.35 : hauteur de la fenêtre Réception
            rh = max(self.rx_h0, min(th - 360, rh)) if rh else self.rx_h0
            self.ptop.sash_place(0, 0, rh)
            self.update_idletasks()
            hh = self.pleft.winfo_height()
            sh = max(S(110), min(hh - S(110), S(int(lay.get("stations", LAYOUT0["stations"])))))
            self.pleft.sash_place(0, 0, hh - sh)
            self.update_idletasks()
            lw = self.plists.winfo_width()
            part = max(0.2, min(0.8, float(lay.get("lists", LAYOUT0["lists"]))))
            self.plists.sash_place(0, max(S(80), min(lw - S(80), int(lw * part))), 0)
        except (tk.TclError, ValueError, TypeError):
            pass

    def reset_layout(self):
        """Disposition d'origine (comme HFImage)."""
        try:
            self.state("normal")
        except tk.TclError:
            pass
        self.geometry("1330x1010")
        self.conf["layout"] = dict(LAYOUT0)
        self.after(200, self._restore_layout)
        self.save_conf()

    def _set_icon(self):
        """Icône de la fenêtre : le logo TxPix (fichier txpix.ico, aussi icône du .exe)."""
        here = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        ico = os.path.join(here, "txpix.ico")
        try:
            if sys.platform.startswith("win") and os.path.exists(ico):
                self.iconbitmap(default=ico)      # aussi pour les fenêtres tkinter (QSL, site web…)
                # les fenêtres CustomTkinter (carte, serveur…) remettraient leur propre icône :
                # on leur donne la nôtre dès leur création
                base_init = ctk.CTkToplevel.__init__
                if not getattr(base_init, "_txpix", False):
                    def init(tl, *a, **kw):
                        base_init(tl, *a, **kw)
                        try:
                            tl.iconbitmap(ico)
                        except Exception:
                            pass
                    init._txpix = True
                    ctk.CTkToplevel.__init__ = init
            else:
                from PIL import ImageTk
                self._icon = ImageTk.PhotoImage(draw_logo(64, "#2fbf71", bg="#14171c"))
                self.iconphoto(True, self._icon)
        except Exception:
            pass

    def _close_request(self):
        """0.34 (comme HFImage) : la croix demande confirmation (Réglages → « Demander avant de fermer »)."""
        if self.tx_busy:
            if not messagebox.askyesno("TxPix", tr("Émission en cours : l'arrêter et fermer TxPix ?")):
                return
        elif self.conf.get("confirm_close", True) and not messagebox.askyesno("TxPix", tr("Fermer TxPix ?")):
            return
        self.withdraw()                           # la fenêtre disparaît tout de suite
        self.update_idletasks()
        self.stop_tx_flag.set()
        self._close_when_idle(time.time() + 8)

    def _close_when_idle(self, limit):
        """Attend la fin de l'émission (PTT relâché) avant de fermer, 8 s au plus."""
        if self.tx_busy and time.time() < limit:
            self.after(100, lambda: self._close_when_idle(limit))
            return
        if self.tx_busy:                          # sécurité : PTT relâché quoi qu'il arrive
            try:
                with self.rig_lock:
                    if self.rig is not None:
                        self.rig.ptt(False)
            except Exception:
                pass
        self.on_close()

    def on_close(self, destroy=True):
        self._closing = True                      # 0.49.9 (W0TTP) : plus de rafraîchissement après
        diag.step(diag.END_STEP)                  # 0.48.13 : pas un plantage
        try:                                      # 0.48.6 : place de « Sites des stations » retenue
            w = getattr(self, "sites_win", None)
            if w is not None and w.winfo_exists() and not getattr(w, "_hidden", False):
                w._save_geom()
        except Exception:
            pass
        self._geom_save()                         # 0.46.10 : sauf fenêtre réduite ; plein écran gardé à part
        self.stop_tx_flag.set()
        self.deco._keep_save()                    # logo et images du PC gardés pour la prochaine fois
        if self.rec_wav is not None:
            self.toggle_record()
        self.save_conf()
        if self.in_stream is not None:
            self.toggle_rx()
        self._rig_close()
        net, self.net = self.net, None
        if net is not None:                       # 0.35 : présence effacée tout de suite
            try:
                net.stop()
            except Exception:
                pass
        if destroy:
            self.destroy()

    def ui(self, fn, *a, **kw):
        self.q.put(("call", (fn, (a, kw))))


class ServerDialog(ctk.CTkToplevel):
    """Réglages du serveur hybride (FTP + lien public), comme dans HFImage."""

    def __init__(self, app):
        super().__init__(app, fg_color=C_BG)
        self.app = app
        self.title("Serveur hybride")
        self.transient(app)
        self.resizable(False, False)
        h = app.conf["hyb"]
        self.v = {
            "host": ctk.StringVar(value=h.get("host", "")),
            "port": ctk.StringVar(value=str(h.get("port", 21))),
            "user": ctk.StringVar(value=h.get("user", "")),
            "pass": ctk.StringVar(value=hybrid.unprotect(h.get("pass", ""))),
            "dir": ctk.StringVar(value=h.get("dir", "hfimage")),
            "url": ctk.StringVar(value=h.get("url", "")),
            "keep": ctk.StringVar(value=str(h.get("keep", 10))),
        }
        self.v_tls = tk.BooleanVar(value=bool(h.get("tls")))
        c = card(self, "Serveur hybride (FTP)", C_ACCENT)
        c.pack(padx=14, pady=14, fill="both")
        import hosts                              # 0.48.11 : fiches d'hébergeurs
        hosts.picker(c, self.v, width=330).pack(padx=14, pady=(8, 0), anchor="w")
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(padx=14, pady=8)
        rows = [("Serveur FTP", "host", 280), ("Port", "port", 70), ("Identifiant", "user", 200),
                ("Mot de passe", "pass", 200), ("Dossier sur le serveur", "dir", 200),
                ("Lien public du dossier", "url", 360), ("Images gardées sur le serveur", "keep", 70)]
        for r, (lbl, key, w) in enumerate(rows):
            ctk.CTkLabel(g, text=lbl, text_color=C_MUTED).grid(row=r, column=0, sticky="w", pady=4)
            if key == "pass":                     # 0.49.20 (F4EEH) : bouton Afficher / Masquer
                pf = ctk.CTkFrame(g, fg_color="transparent")
                pf.grid(row=r, column=1, sticky="w", padx=12, pady=4)
                self.en_pass = ctk.CTkEntry(pf, textvariable=self.v[key], width=w)
                self.en_pass.pack(side="left")
                self.bt_pass = ctk.CTkButton(pf, width=90, fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER)
                self.bt_pass.pack(side="left", padx=(8, 0))
                passbtn.link(self.en_pass, self.bt_pass)
                continue
            ctk.CTkEntry(g, textvariable=self.v[key], width=w).grid(row=r, column=1, sticky="w", padx=12, pady=4)
        ctk.CTkCheckBox(g, text="FTPS (chiffré)", variable=self.v_tls).grid(row=len(rows), column=1,
                                                                            sticky="w", padx=12, pady=6)
        self.v_preup = tk.BooleanVar(value=bool(app.conf.get("preup", True)))     # 0.48.9
        ctk.CTkCheckBox(g, text=tr("Déposer l'image à l'avance (émission immédiate)"),
                        variable=self.v_preup).grid(row=len(rows) + 1, column=1, sticky="w", padx=12, pady=(0, 6))
        ctk.CTkLabel(c, text=tr("Dossier conseillé : « {0} ». Si vous choisissez le dossier d'HFImage, les images\n"
                                "vont dans son sous-dossier « {1} » : celles d'HFImage ne sont jamais effacées.\n"
                                "Le lien public doit être l'adresse web de ce dossier, assez courte pour la trame\n"
                                "radio (environ 50 caractères). Le mot de passe est chiffré sur ce PC et n'est\n"
                                "jamais émis par radio.").format(SUBDIR, SUBDIR),
                     text_color=C_MUTED, justify="left").pack(anchor="w", padx=14)
        bf = ctk.CTkFrame(c, fg_color="transparent")
        bf.pack(fill="x", padx=14, pady=12)
        ctk.CTkButton(bf, text=tr("Tester"), width=100, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self.test).pack(side="left")
        ctk.CTkButton(bf, text="Annuler", width=100, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self.destroy).pack(side="right")
        ctk.CTkButton(bf, text="OK", width=100, command=self.ok).pack(side="right", padx=8)
        self.res = ctk.CTkLabel(c, text="", wraplength=460, justify="left", text_color=C_MUTED)
        self.res.pack(anchor="w", padx=14, pady=(0, 12))
        self.after(100, self.grab_set)

    def _values(self):
        h = {k: v.get().strip() for k, v in self.v.items()}
        h["port"] = int(h["port"] or 21)
        h["keep"] = int(h["keep"] or 0)
        h["tls"] = bool(self.v_tls.get())
        h["pass"] = hybrid.protect(self.v["pass"].get())
        return h

    def ok(self):
        try:
            self.app.conf["hyb"] = self._values()
        except ValueError:
            messagebox.showerror("TxPix", "Port et nombre d'images : des nombres.", parent=self)
            return
        self.app.conf["preup"] = bool(self.v_preup.get())
        self.app.save_conf()
        self.app._update_pills()
        self.app.log("Serveur hybride : %s" % self.app.conf["hyb"]["host"])
        self.destroy()

    def test(self):
        try:
            old = self.app.conf["hyb"]
            self.app.conf["hyb"] = self._values()
            cfg = self.app.hyb_cfg()
            self.app.conf["hyb"] = old
        except ValueError:
            return
        if cfg["url"] and not hframe.url_fits(cfg["url"]):
            self.res.configure(text=tr("Lien public trop long pour la trame radio : {0}\n"
                                       "Raccourcissez le dossier (environ 50 caractères au plus).").format(cfg["url"]))
            return
        self.res.configure(text=tr("Test en cours…"))

        def run():
            try:
                url, base = hybrid.test_server(cfg)
                msg = tr("Serveur OK : dépôt FTP et lien public vérifiés.\nImages déposées dans « {0} », lien {1}").format(
                    cfg["dir"] or tr("(racine)"), base)
            except Exception as e:
                msg = tr("Échec : {0}").format(e)
            self.app.ui(self.res.configure, text=msg)
            self.app.ui(self.app.log, tr("Test du serveur : ") + msg)
        threading.Thread(target=run, daemon=True).start()


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--selftest":      # 0.33 : contrôle de la fabrication
        import selftest
        sys.exit(selftest.run(sys.argv[2]))
    if len(sys.argv) >= 3 and sys.argv[1] == "--guitest":       # 0.33 : fenêtre ouverte puis fermée
        import selftest
        sys.exit(selftest.gui(App, sys.argv[2]))
    app = App()
    if os.environ.get("TXPIX_AUTOCLOSE"):      # essai de la fabrication : vraie fermeture par la croix
        app.conf["confirm_close"] = False
        app.after(int(float(os.environ["TXPIX_AUTOCLOSE"]) * 1000), app._close_request)
    app.mainloop()
    # 0.34 : réglages déjà enregistrés, carte son et CAT fermés : sortie immédiate, sans attendre que
    # Python décharge une à une ses bibliothèques (fermeture lente sous Windows).
    # 0.34.1 : le .exe Windows n'a pas de console (sys.stdout = None) : vider seulement si elle existe
    for _f in (sys.stdout, sys.stderr):
        try:
            if _f is not None:
                _f.flush()
        except Exception:
            pass
    os._exit(0)
