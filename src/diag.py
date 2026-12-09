"""TxPix 0.47.2 : fichiers de diagnostic dans le dossier Documents.

- TxPix_demarrage.txt : chaque étape du démarrage (refait à chaque lancement). Si TxPix se bloque,
  la dernière ligne dit où.
- TxPix_plantage.txt : en cas de plantage (même d'un pilote, « 0xc0000374 »…), ce que faisait
  chaque tâche de TxPix à cet instant, et les erreurs Python non rattrapées.
- TxPix_journal.txt : copie du Journal (1 Mo au plus, l'ancien est gardé en .old).
Ces fichiers ne sont jamais envoyés : l'OM les joint lui-même à un message s'il le veut.
"""
import faulthandler
import os
import platform
import sys
import threading
import time
import traceback

DIR = ""
_start = None
_crash = None
_journal = None
_lock = threading.Lock()
_t0 = time.time()
JOURNAL_MAX = 1_000_000
AUDIO_STEP = "ouverture de la carte son (PortAudio"
audio_crashed = False       # 0.47.3 : le démarrage précédent s'est arrêté au chargement de PortAudio
# 0.48.13 : TxPix s'est arrêté en ouvrant l'écoute, en relisant les cartes son ou en ouvrant la sortie
LISTEN_STEPS = ("écoute : ouverture de l'entrée audio", "écoute : entrée audio ouverte",
                "cartes son : nouvelle liste", "sortie audio : ouverture")
listen_crashed = ""         # étape où le lancement précédent s'est arrêté (vide : rien)
END_STEP = "fermeture normale"


def _docs():
    try:
        import datadir
        return datadir.documents_dir()
    except Exception:
        return os.path.join(os.path.expanduser("~"), "Documents")


SUBDIR = "Diagnostic"
OLD_NAMES = ("TxPix_demarrage.txt", "TxPix_demarrage_precedent.txt", "TxPix_plantage.txt",
             "TxPix_plantage.txt.old", "TxPix_journal.txt", "TxPix_journal.txt.old")


def _tidy(docs):
    """0.48.17 : les fichiers des versions d'avant (dans Documents) rejoignent Documents\\TxPix\\Diagnostic."""
    try:
        names = [n for n in os.listdir(docs) if n in OLD_NAMES or
                 (n.startswith("TxPix_rapport_") and n.lower().endswith(".zip"))]
    except OSError:
        return
    for n in names:
        src, dst = os.path.join(docs, n), os.path.join(DIR, n)
        try:
            if os.path.isfile(src):
                if os.path.exists(dst):
                    os.remove(dst)
                os.replace(src, dst)
        except OSError:
            pass


def path(name):
    return os.path.join(DIR, "TxPix_" + name + ".txt")


def start():
    """Tout au début du programme : fichier de démarrage et enregistreur de plantage."""
    global DIR, _start, _crash, audio_crashed, listen_crashed
    try:
        docs = _docs()
        DIR = os.path.join(docs, "TxPix", SUBDIR)  # 0.48.17 : un seul dossier, plus de fichiers épars
        os.makedirs(DIR, exist_ok=True)
        _tidy(docs)
        try:                                       # 0.47.3 : dernière étape du lancement précédent
            with open(path("demarrage"), encoding="utf-8") as f:
                last = [ln for ln in f.read().splitlines() if ln.strip()][-1]
            audio_crashed = AUDIO_STEP in last
            body = last.split("s  ", 1)[-1]
            listen_crashed = body if any(k in body for k in LISTEN_STEPS) else ""
        except Exception:
            audio_crashed = False
            listen_crashed = ""
        try:                                       # 0.48.10 : le lancement d'avant est gardé (rapport)
            if os.path.exists(path("demarrage")):
                os.replace(path("demarrage"), path("demarrage_precedent"))
        except OSError:
            pass
        _start = open(path("demarrage"), "w", encoding="utf-8", buffering=1)
        _start.write("TxPix F4GOP : démarrage du %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
        _start.write("Windows / système : %s ; Python %s ; programme : %s\n" % (
            platform.platform(), platform.python_version(), sys.executable))
        _start.flush()
    except Exception:
        _start = None
    try:
        p = path("plantage")
        if os.path.exists(p) and os.path.getsize(p) > 300_000:
            os.replace(p, p + ".old")
        _crash = open(p, "a", encoding="utf-8")
        _crash.write("\n=== TxPix lancé le %s ===\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
        _crash.flush()
        faulthandler.enable(file=_crash, all_threads=True)

        def hook(t, v, tb):
            crash_text("Erreur non rattrapée", "".join(traceback.format_exception(t, v, tb)))
            sys.__excepthook__(t, v, tb)
        sys.excepthook = hook

        def thook(a):
            crash_text("Erreur dans la tâche « %s »" % getattr(a.thread, "name", "?"),
                       "".join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))
        threading.excepthook = thook
    except Exception:
        _crash = None


def step(txt):
    """Une étape du démarrage (temps écoulé depuis le lancement)."""
    if _start is None:
        return
    try:
        _start.write("%6.2f s  %s\n" % (time.time() - _t0, txt))
        _start.flush()
    except Exception:
        pass


def started():
    step("démarrage terminé, fenêtre prête")


def crash_text(title, text):
    if _crash is None:
        return
    try:
        with _lock:
            _crash.write("%s  %s\n%s\n" % (time.strftime("%H:%M:%S"), title, text))
            _crash.flush()
    except Exception:
        pass


def journal(line):
    """Copie d'une ligne du Journal sur le disque."""
    global _journal
    try:
        with _lock:
            if _journal is None:
                p = path("journal")
                if os.path.exists(p) and os.path.getsize(p) > JOURNAL_MAX:
                    os.replace(p, p + ".old")
                _journal = open(p, "a", encoding="utf-8")
                _journal.write("\n=== %s ===\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
            _journal.write(line.rstrip("\n") + "\n")
            _journal.flush()
            if _journal.tell() > JOURNAL_MAX:
                _journal.close()
                _journal = None
                os.replace(path("journal"), path("journal") + ".old")
    except Exception:
        _journal = None
