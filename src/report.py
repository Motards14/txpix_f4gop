"""TxPix 0.48.10 : « Préparer un rapport pour F4GOP… » (menu ⚙).

Rassemble dans un seul fichier zip, rangé dans Documents\\TxPix\\Diagnostic (0.48.17) :
- rapport.txt : version, système, écran, cartes son, poste, serveur (sans mot de passe),
  version de PortAudio retenue ;
- reglages.json : les réglages de TxPix, SANS aucun mot de passe ;
- TxPix_demarrage.txt, TxPix_plantage.txt, TxPix_journal.txt (+ .old) : les fichiers de diag.py.
Rien n'est envoyé : l'OM joint lui-même le fichier à un message.
"""
import datetime
import io
import json
import os
import platform
import sys
import urllib.parse
import webbrowser
import zipfile

import customtkinter as ctk

from lang import tr

C_CARD = ("#ffffff", "#1d2128")
C_CARD2 = ("#f4f6f9", "#232830")
C_BORDER = ("#d9dee6", "#2c323c")
C_MUTED = ("#6b7684", "#8f9aa7")
C_TEXT = ("#1c2430", "#e4e8ee")
C_ACCENT = ("#2f7de1", "#3b8ef0")
C_OK = ("#2e9e5b", "#3fbf73")

EMAIL = "f4gop.denis@gmail.com"
SECRET_WORDS = ("pass", "pwd", "secret", "token", "key_", "apikey")
HIDDEN = "(caché)"


def _secret(k):
    k = str(k).lower()
    return any(w in k for w in SECRET_WORDS)


def clean(obj):
    """Copie des réglages sans aucun mot de passe (toutes profondeurs)."""
    if isinstance(obj, dict):
        return {k: (HIDDEN if _secret(k) and v not in ("", None) else clean(v)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    return obj


def _sound_lines():
    out = []
    try:
        import sounddevice as sd
        apis = [a["name"] for a in sd.query_hostapis()]
        for i, d in enumerate(sd.query_devices()):
            api = apis[d["hostapi"]] if d["hostapi"] < len(apis) else "?"
            out.append("  %2d  [%s]  %s  (entrées %d, sorties %d)" % (
                i, api, d["name"], d["max_input_channels"], d["max_output_channels"]))
    except Exception as e:
        out.append("  cartes son illisibles : %s" % e)
    return out


def summary(info):
    """Texte de rapport.txt. info : dict préparé par TxPix (version, indicatif, poste…)."""
    L = ["Rapport TxPix F4GOP %s" % info.get("version", "?"),
         "Préparé le %s UTC" % datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"),
         "Indicatif : %s" % (info.get("call") or "?"), "",
         "Système : %s %s (%s), Python %s" % (platform.system(), platform.release(), platform.version(),
                                            platform.python_version()),
         "Machine : %s, %s processeurs" % (platform.machine(), os.cpu_count()),
         "Programme : %s" % ("compilé" if getattr(sys, "frozen", False) else "sources"),
         "Dossier de TxPix : %s" % info.get("data_dir", "?")]
    for k, lbl in (("screen", "Écran"), ("pa", "PortAudio retenu"), ("out_dev", "Sortie son"),
                   ("in_dev", "Entrée son"), ("rig", "Poste"), ("server", "Serveur"), ("net", "Stations en ligne"),
                   ("lang", "Langue")):
        if info.get(k) not in (None, ""):
            L.append("%s : %s" % (lbl, info[k]))
    L += ["", "Cartes son vues par TxPix :"] + _sound_lines()
    return "\n".join(L) + "\n"


def build(info, conf, diag_dir, out_dir, extra=()):
    """Fabrique le zip et renvoie (chemin, liste des fichiers mis dedans)."""
    call = "".join(c for c in str(info.get("call") or "TxPix") if c.isalnum()) or "TxPix"
    name = "TxPix_rapport_%s_%s.zip" % (call, datetime.datetime.now().strftime("%Y%m%d_%H%M"))
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, name)
    put = []
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("rapport.txt", summary(info))
        put.append("rapport.txt")
        z.writestr("reglages.json", json.dumps(clean(conf), ensure_ascii=False, indent=1, default=str))
        put.append("reglages.json")
        for base in ("TxPix_demarrage.txt", "TxPix_demarrage_precedent.txt", "TxPix_plantage.txt",
                     "TxPix_plantage.txt.old", "TxPix_journal.txt", "TxPix_journal.txt.old"):
            p = os.path.join(diag_dir, base)
            if os.path.isfile(p):
                z.write(p, base)
                put.append(base)
        import glob                                   # 0.49.8 : sons des annonces ratées (5 au plus)
        for p in sorted(glob.glob(os.path.join(diag_dir, "TxPix_annonce_ratee_*.wav")))[-5:]:
            try:                                      # effacé entre-temps (5 gardés au plus)
                z.write(p, os.path.basename(p))
                put.append(os.path.basename(p))
            except OSError:
                pass
        for p, base in extra:                         # 0.48.14 : journal de Hamlib (rigctld)…
            try:
                if p and os.path.isfile(p):
                    z.write(p, base)
                    put.append(base)
            except OSError:
                pass
    return path, put


def mail_url(version, call):
    subj = "TxPix %s - rapport de %s" % (version, call or "?")
    body = tr("Bonjour Denis,\n\nVoici le rapport de TxPix (fichier joint).\n\nCe qui se passe :\n\n\n73")
    return "mailto:%s?subject=%s&body=%s" % (EMAIL, urllib.parse.quote(subj), urllib.parse.quote(body))


def open_in_folder(path):
    try:
        if sys.platform.startswith("win"):
            import subprocess
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif sys.platform == "darwin":
            os.system('open -R "%s"' % path)
        else:
            os.system('xdg-open "%s" &' % os.path.dirname(path))
    except Exception:
        pass


class ReportWindow(ctk.CTkToplevel):
    def __init__(self, app, path, files, version, call):
        super().__init__(app)
        self.title(tr("Rapport pour F4GOP"))
        self.transient(app)
        self.resizable(False, False)
        self.path = path
        box = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=12, border_width=1, border_color=C_BORDER)
        box.pack(padx=14, pady=14, fill="both", expand=True)
        ctk.CTkLabel(box, text="✓ " + tr("Rapport prêt"), font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=C_OK).pack(anchor="w", padx=16, pady=(14, 4))
        ctk.CTkLabel(box, text=os.path.basename(path), font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=C_TEXT).pack(anchor="w", padx=16)
        try:
            size = "%.0f ko" % (os.path.getsize(path) / 1024)
        except OSError:
            size = ""
        ctk.CTkLabel(box, text=tr("dans {0}").format(os.path.dirname(path)) + ("   (%s)" % size if size else ""),
                     text_color=C_MUTED).pack(anchor="w", padx=16, pady=(0, 8))
        ctk.CTkLabel(box, text=tr("Contenu :") + "\n  • " + "\n  • ".join(files), justify="left",
                     text_color=C_TEXT).pack(anchor="w", padx=16)
        ctk.CTkLabel(box, text=tr("Aucun mot de passe n'est dans ce fichier, et rien n'est envoyé tout seul.\n"
                                  "Joignez-le à un message pour F4GOP ({0}).").format(EMAIL),
                     justify="left", text_color=C_MUTED).pack(anchor="w", padx=16, pady=(10, 4))
        bf = ctk.CTkFrame(box, fg_color="transparent")
        bf.pack(fill="x", padx=16, pady=(8, 14))
        ctk.CTkButton(bf, text=tr("Ouvrir le dossier"), width=150, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=lambda: open_in_folder(self.path)).pack(side="left")
        ctk.CTkButton(bf, text=tr("Écrire à F4GOP"), width=150,
                      command=lambda: webbrowser.open(mail_url(version, call))).pack(side="left", padx=8)
        ctk.CTkButton(bf, text=tr("Fermer"), width=100, fg_color=C_CARD2, text_color=C_TEXT,
                      hover_color=C_BORDER, command=self.destroy).pack(side="right")
        self.after(50, self.lift)
