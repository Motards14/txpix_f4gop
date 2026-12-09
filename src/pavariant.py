"""TxPix 0.47.6 : choix de la version de PortAudio (Windows).

Certains pilotes audio (FlexRadio DAX…) font planter PortAudio pendant qu'il fait la liste des
périphériques (Pa_Initialize, « 0xc0000374 »). TxPix embarque trois versions de PortAudio :
  A : MME + DirectSound + WASAPI (celle de sounddevice, refaite sans WDM-KS ni ASIO)
  B : MME + WASAPI
  C : MME seul, sans la lecture des noms par WDM-KS
Après un plantage dans PortAudio, chaque version est essayée dans un petit processus séparé
(« TxPix_F4GOP.exe --pa-probe <dll> ») : un plantage n'y ferme que ce processus. La première qui
marche est retenue (fichier ~/.txpix_portaudio) pour les lancements suivants.
"""
import os
import subprocess
import sys

ORDER = ("A", "B", "C")
LABEL = {"A": "MME + DirectSound + WASAPI", "B": "MME + WASAPI", "C": "MME seul"}
CHOICE_FILE = os.path.join(os.path.expanduser("~"), ".txpix_portaudio")


def probe_main(path):
    """Dans le petit processus d'essai : ouvre PortAudio, fait la liste, referme. Code 0 = bon."""
    import ctypes
    try:
        lib = ctypes.CDLL(path)
        r = lib.Pa_Initialize()
        n = lib.Pa_GetDeviceCount() if r == 0 else -1
        lib.Pa_Terminate()
    except Exception:
        os._exit(4)
    os._exit(0 if r == 0 and n >= 0 else 3)


def _base():
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def path_of(v):
    b = _base()
    if v == "A":
        return os.path.join(b, "_sounddevice_data", "portaudio-binaries", "libportaudio64bit.dll")
    return os.path.join(b, "pa_variants", "portaudio_%s.dll" % v)


def available():
    return [v for v in ORDER if os.path.exists(path_of(v))]


def read_choice():
    try:
        with open(CHOICE_FILE, encoding="utf-8") as f:
            v = f.read().strip()[:1]
        return v if v in ORDER else "A"
    except OSError:
        return "A"


def write_choice(v):
    try:
        with open(CHOICE_FILE, "w", encoding="utf-8") as f:
            f.write(v + "\n")
    except OSError:
        pass


def probe(v, timeout=20):
    """Essai d'une version dans un processus séparé -> (bon ?, texte)."""
    p = path_of(v)
    if not os.path.exists(p):
        return False, "absente"
    try:
        r = subprocess.run([sys.executable, "--pa-probe", p], timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return False, "bloquée (plus de %d s)" % timeout
    except Exception as e:
        return False, "essai impossible : %s" % e
    if r.returncode == 0:
        return True, "bonne"
    return False, "plantage (code 0x%08X)" % (r.returncode & 0xFFFFFFFF)


def search(step):
    """Essaie les versions dans l'ordre ; retient et rend la première bonne (ou None)."""
    for v in available():
        ok, txt = probe(v)
        step("PortAudio %s (%s) : %s" % (v, LABEL[v], txt))
        if ok:
            write_choice(v)
            return v
    return None


# ------------------------------------------------------------------ 0.48.13 : essai d'une carte son
def dev_probe_main(v, kind, label):
    """Petit processus d'essai : ouvre la carte « label » (in / out) une demi-seconde. Code 0 = bonne.
    Un pilote qui plante (FlexRadio DAX en WASAPI…) ne ferme que ce processus, pas TxPix."""
    import ctypes.util as cu
    import time
    p = path_of(v)
    if os.path.exists(p):
        fl = cu.find_library
        cu.find_library = lambda name: p if "portaudio" in str(name).lower() else fl(name)
    try:
        import numpy as np
        import sounddevice as sd
        apis = [a["name"] for a in sd.query_hostapis()]
        idx = int(label.split(":", 1)[0].strip())
        d = sd.query_devices(idx)
        if "%d : %s  [%s]" % (idx, d["name"], apis[d["hostapi"]]) != label:
            os._exit(6)                             # la liste a changé : carte introuvable
        if kind == "out":
            st = sd.OutputStream(device=idx, samplerate=48000, channels=1, dtype="float32")
            st.start()
            st.write(np.zeros((4800, 1), np.float32))
        else:
            st = sd.InputStream(device=idx, samplerate=48000, channels=1, dtype="float32")
            st.start()
            st.read(4800)
        time.sleep(0.5)
        st.stop()
        st.close()
    except Exception:
        os._exit(5)                                 # erreur propre (format refusé…)
    os._exit(0)


def dev_probe(v, kind, label, timeout=25):
    """-> (bonne ?, texte). Essaie la carte dans un processus séparé (programme compilé seulement)."""
    try:
        r = subprocess.run([sys.executable, "--dev-probe", v or "A", kind, label], timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return False, "bloquée (plus de %d s)" % timeout
    except Exception as e:
        return True, "essai impossible : %s" % e     # on n'empêche pas l'OM si l'essai ne peut pas tourner
    if r.returncode == 0:
        return True, "bonne"
    if r.returncode == 5:
        return False, "refusée par le pilote (format)"
    if r.returncode == 6:
        return False, "introuvable (liste changée : Actualiser)"
    return False, "plantage du pilote (code 0x%08X)" % (r.returncode & 0xFFFFFFFF)
