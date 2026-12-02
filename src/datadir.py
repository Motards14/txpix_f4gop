"""TxPix F4GOP - dossier de travail (0.33).

Images reçues et envoyées, journal des stations, fichiers WAV et modèles de QSL sont rangés dans
un seul dossier : Documents\\TxPix par défaut (le vrai dossier Documents, même déplacé sur D: ou
dans OneDrive, comme HFImage), ou un autre dossier choisi au premier lancement ou dans Réglages.
Avant la 0.33, TxPix rangeait tout dans C:\\Users\\<nom>\\TxPix : ce dossier est repris.
"""
import os
import shutil
import subprocess
import sys

NAME = "TxPix"
OLD_DIR = os.path.join(os.path.expanduser("~"), NAME)      # emplacement d'avant la 0.33


def documents_dir():
    """Le vrai dossier Documents (Windows : même déplacé ; Linux : dossier XDG « Documents »)."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD),
                            ("d", ctypes.c_ubyte * 8)]
            fid = GUID(0xFDD39AD0, 0x238F, 0x46AF,
                       (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
            ptr = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(ptr)) == 0:
                path = ptr.value
                ctypes.windll.ole32.CoTaskMemFree(ptr)
                if path and os.path.isdir(path):
                    return path
        except Exception:
            pass
    else:
        try:
            out = subprocess.run(["xdg-user-dir", "DOCUMENTS"], capture_output=True, text=True,
                                 timeout=3).stdout.strip()
            if out and os.path.isdir(out) and os.path.abspath(out) != os.path.expanduser("~"):
                return out
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def default_dir():
    return os.path.join(documents_dir(), NAME)


def target_for(parent):
    """Dossier choisi -> dossier de travail : un sous-dossier « TxPix » y est créé, sauf si le
    dossier choisi s'appelle déjà TxPix."""
    parent = os.path.abspath(parent)
    if os.path.basename(parent.rstrip("\\/")).lower() == NAME.lower():
        return parent
    return os.path.join(parent, NAME)


def same(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def writable(d):
    try:
        os.makedirs(d, exist_ok=True)
        t = os.path.join(d, ".txpix_test_%d" % os.getpid())
        with open(t, "w") as f:
            f.write("ok")
        os.remove(t)
        return True
    except Exception:
        return False


def inside(child, parent):
    c = os.path.normcase(os.path.abspath(child))
    p = os.path.normcase(os.path.abspath(parent))
    return c != p and c.startswith(p.rstrip("\\/") + os.sep)


def copy_merge(src, dst):
    """Recopie src dans dst sans rien écraser (un fichier déjà présent dans dst est gardé).
    -> nombre de fichiers recopiés."""
    n = 0
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        out = os.path.join(dst, rel) if rel != "." else dst
        os.makedirs(out, exist_ok=True)
        for f in files:
            b = os.path.join(out, f)
            if not os.path.exists(b):
                shutil.copy2(os.path.join(root, f), b)
                n += 1
    return n


def take_over(old, new):
    """Reprend le contenu de l'ancien dossier dans le nouveau. Dossier neuf -> l'ancien est
    simplement déplacé (instantané, sans doublon) ; sinon ses fichiers sont recopiés.
    -> (« moved » | « copied » | None, nombre de fichiers)."""
    if not old or not os.path.isdir(old) or same(old, new) or inside(new, old):
        return None, 0
    try:
        if not os.listdir(old):
            return None, 0
    except OSError:
        return None, 0
    try:
        if os.path.isdir(new) and not os.listdir(new):      # dossier vide (créé par le test d'écriture)
            os.rmdir(new)
    except OSError:
        pass
    if not os.path.exists(new):
        try:
            os.makedirs(os.path.dirname(new), exist_ok=True)
            shutil.move(old, new)
            return "moved", sum(len(f) for _, _, f in os.walk(new))
        except Exception:
            pass
    try:
        return "copied", copy_merge(old, new)
    except Exception:
        return None, 0
