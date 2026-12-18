"""TxPix F4GOP - mise à jour automatique depuis les « Releases » GitHub (0.33, comme HFImage).

- check()     : dernière version publiée (numéro, nouveautés, lien de l'archive, taille, empreinte)
- download()  : télécharge l'archive (zip Windows, tar.gz Linux), vérifie taille et SHA-256, la
                décompresse dans un dossier temporaire -> dossier de la nouvelle version
- install()   : lance un petit script qui attend la fermeture de TxPix, recopie la nouvelle
                version par-dessus l'ancienne (dossier _internal remplacé en entier) et relance TxPix

TxPix est un programme « en dossier » (TxPix_F4GOP.exe + _internal ; version Windows 7 : tous les
fichiers à côté de l'exe) : Windows ne permet pas de
remplacer les fichiers d'un programme ouvert, d'où le script lancé après la fermeture.
Seuls les fichiers publiés sur github.com/Motards14/txpix_f4gop sont acceptés.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

import netssl

REPO = "Motards14/txpix_f4gop"
LATEST_URL = os.environ.get("TXPIX_UPDATE_URL") or "https://api.github.com/repos/%s/releases/latest" % REPO
PAGE_URL = "https://github.com/%s/releases/latest" % REPO
try:
    from buildinfo import LEGACY            # version Windows 7 / 8 (Python 3.8)
except ImportError:
    LEGACY = False
WIN = sys.platform.startswith("win")
TOP = "TxPix_F4GOP"                         # dossier du programme dans l'archive
EXE = TOP + (".exe" if WIN else "")
ASSET_NAME = (("TxPix_F4GOP_Win7.zip" if LEGACY else "TxPix_F4GOP_Windows.zip") if WIN
              else "TxPix_F4GOP_Linux.tar.gz")
ALLOWED = ("https://github.com/%s/releases/download/" % REPO,)
UA = {"User-Agent": "TxPix-F4GOP-updater", "Accept": "application/vnd.github+json"}
RATE_LIMIT_MSG = "GitHub limite le nombre de vérifications : réessayez dans une heure."
RETRY_WAITS = (5, 15)


def parse_version(s):
    """« v0.33 » / « 0.33.1 » -> (0, 33, 1) ; None si illisible."""
    m = re.search(r"(\d+(?:\.\d+)+)", s or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


def newer(remote, local):
    r, l = parse_version(remote), parse_version(local)
    if not r or not l:
        return False
    n = max(len(r), len(l))
    return r + (0,) * (n - len(r)) > l + (0,) * (n - len(l))


def _transient(e):
    import socket
    if isinstance(e, urllib.error.HTTPError):
        return e.code in (408, 425, 429, 500, 502, 503, 504)
    if isinstance(e, (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError)):
        return True
    return isinstance(e, ValueError) and "incomplet" in str(e)


def _retry(fn, waits=None):
    import time
    waits = RETRY_WAITS if waits is None else waits
    for i in range(len(waits) + 1):
        try:
            return fn()
        except Exception as e:
            if i == len(waits) or not _transient(e):
                raise
            time.sleep(waits[i])


def check(timeout=10):
    """-> dict(version, notes, url, size, sha256, page) de la dernière version publiée."""
    return _retry(lambda: _check_once(timeout))


def _check_once(timeout):
    try:
        return _check_api(timeout)
    except urllib.error.HTTPError as e:
        if e.code == 404 and not os.environ.get("TXPIX_UPDATE_URL"):
            raise RuntimeError("aucune version publiée pour l'instant") from e
        if os.environ.get("TXPIX_UPDATE_URL"):
            raise
        try:
            return check_page(timeout)          # API limitée à 60 questions par heure : page du site
        except Exception:
            if e.code in (403, 429):
                raise RuntimeError(RATE_LIMIT_MSG) from e
            raise e


def _check_api(timeout):
    req = urllib.request.Request(LATEST_URL, headers=UA)
    with netssl.urlopen(req, timeout) as r:
        d = json.loads(r.read().decode("utf-8"))
    asset = next((a for a in d.get("assets", []) if a.get("name") == ASSET_NAME), None)
    v = parse_version(d.get("tag_name"))
    info = {"version": ".".join(map(str, v)) if v else d.get("tag_name", "?"),
            "notes": (d.get("body") or "").strip(), "page": d.get("html_url") or PAGE_URL,
            "url": None, "size": None, "sha256": None}
    if asset:
        info["url"] = asset.get("browser_download_url")
        info["size"] = asset.get("size")
        dig = asset.get("digest") or ""
        if dig.startswith("sha256:"):
            info["sha256"] = dig.split(":", 1)[1].lower()
    return info


def fetch_changelog(version, timeout=8):
    """0.48.8 : CHANGELOG.md de la version annoncée (texte), pour montrer les nouveautés AVANT la
    mise à jour. Lu sur GitHub (étiquette vX.Y de la version, sinon la branche principale)."""
    import netssl
    for ref in ("v" + version, "main"):
        url = "https://raw.githubusercontent.com/%s/%s/CHANGELOG.md" % (REPO, urllib.parse.quote(ref))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]})
            with urllib.request.urlopen(req, timeout=timeout, context=netssl.context()) as r:
                txt = r.read(2_000_000).decode("utf-8", "replace")
            if "## Version" in txt:
                return txt
        except Exception:
            continue
    return None


def check_page(timeout=10):
    """Secours sans l'API : …/releases/latest renvoie vers …/releases/tag/vX.YY."""
    op = urllib.request.build_opener()
    req = urllib.request.Request(PAGE_URL, headers={"User-Agent": UA["User-Agent"]})
    with op.open(req, timeout=timeout) as r:
        final = r.geturl()
    m = re.search(r"/releases/tag/([^/?#]+)", final)
    if not m:
        raise RuntimeError("page des versions GitHub illisible")
    tag = urllib.parse.unquote(m.group(1))
    v = parse_version(tag)
    info = {"version": ".".join(map(str, v)) if v else tag, "notes": "", "page": final,
            "url": None, "size": None, "sha256": None}
    url = "%s%s/%s" % (ALLOWED[0], urllib.parse.quote(tag), ASSET_NAME)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"], "Range": "bytes=0-0"})
        with op.open(req, timeout=timeout) as r:
            cr = r.headers.get("Content-Range") or ""
            size = int(cr.rsplit("/", 1)[1]) if "/" in cr and cr.rsplit("/", 1)[1].isdigit() else 0
        info["url"] = url
        info["size"] = size or None
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    return info


def frozen():
    """Programme lancé depuis l'exe (et non depuis les sources Python) ?"""
    return bool(getattr(sys, "frozen", False))


def app_dir():
    return os.path.dirname(os.path.abspath(sys.executable))


def can_write_app():
    """Le dossier du programme accepte-t-il l'écriture (pas « Program Files » sans droits) ?"""
    for d in (app_dir(), os.path.join(app_dir(), "_internal")):
        if not os.path.isdir(d):
            continue
        t = os.path.join(d, ".txpix_test_%d" % os.getpid())
        try:
            with open(t, "w") as f:
                f.write("ok")
            os.remove(t)
        except OSError:
            return False
    return True


def work_dir():
    d = os.path.join(tempfile.gettempdir(), "TxPix_F4GOP_update")
    os.makedirs(d, exist_ok=True)
    return d


def download(info, progress=lambda f: None):
    """Télécharge et décompresse la nouvelle version. -> dossier « TxPix_F4GOP » décompressé."""
    archive = _retry(lambda: _download_once(info, progress))
    out = os.path.join(work_dir(), "new_" + info["version"])
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    try:
        extract(archive, out)
    finally:
        try:
            os.remove(archive)
        except OSError:
            pass
    folder = os.path.join(out, TOP)
    if not os.path.isfile(os.path.join(folder, EXE)):
        raise ValueError("archive sans le programme %s" % EXE)
    return folder


def _download_once(info, progress):
    url = info.get("url") or ""
    if not os.environ.get("TXPIX_UPDATE_URL") and not url.startswith(ALLOWED):
        raise ValueError("adresse de téléchargement refusée : %s" % url)
    dest = os.path.join(work_dir(), ASSET_NAME)
    part = dest + ".part"
    h = hashlib.sha256()
    got = 0
    req = urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]})
    with netssl.urlopen(req, 30) as r, open(part, "wb") as f:
        total = info.get("size") or int(r.headers.get("Content-Length") or 0)
        while True:
            b = r.read(256 * 1024)
            if not b:
                break
            f.write(b)
            h.update(b)
            got += len(b)
            if total:
                progress(min(1.0, got / total))
    if info.get("size") and got != info["size"]:
        os.remove(part)
        raise ValueError("fichier incomplet (%d octets au lieu de %d)" % (got, info["size"]))
    if info.get("sha256") and h.hexdigest() != info["sha256"]:
        os.remove(part)
        raise ValueError("empreinte SHA-256 différente : fichier abîmé, mise à jour refusée")
    os.replace(part, dest)
    return dest


def _safe_name(name):
    n = name.replace("\\", "/")
    parts = [p for p in n.split("/") if p not in ("", ".")]
    return (parts and parts[0] == TOP and ".." not in parts and not n.startswith("/")
            and not re.match(r"^[A-Za-z]:", n))


def extract(archive, out):
    """Décompresse en refusant tout fichier hors du dossier TxPix_F4GOP."""
    if archive.endswith(".zip"):
        import zipfile
        with zipfile.ZipFile(archive) as z:
            for m in z.infolist():
                if not _safe_name(m.filename):
                    raise ValueError("archive refusée (%s)" % m.filename)
            z.extractall(out)
    else:
        import tarfile
        with tarfile.open(archive, "r:gz") as t:
            for m in t.getmembers():
                if not _safe_name(m.name) or not (m.isfile() or m.isdir() or m.issym()):
                    raise ValueError("archive refusée (%s)" % m.name)
            try:
                t.extractall(out, filter="data")      # liens vers l'extérieur refusés
            except TypeError:                         # Python trop ancien : liens vérifiés ci-dessus
                for m in t.getmembers():
                    if m.issym() and (m.linkname.startswith("/") or ".." in m.linkname.split("/")):
                        raise ValueError("archive refusée (%s)" % m.name)
                t.extractall(out)


WIN_SCRIPT = r"""@echo off
rem TxPix F4GOP : mise a jour (attend la fermeture de TxPix, recopie, relance)
set "PID=%~1"
set "NEW=%~2"
set "APP=%~3"
set "WORK=%~4"
:wait
tasklist /FI "PID eq %PID%" 2>nul | find "%PID%" >nul
if not errorlevel 1 (
  ping -n 2 127.0.0.1 >nul
  goto wait
)
ping -n 2 127.0.0.1 >nul
if not exist "%NEW%\_internal\" goto flat
robocopy "%NEW%\_internal" "%APP%\_internal" /MIR /R:20 /W:1 /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto fail
robocopy "%NEW%" "%APP%" /R:20 /W:1 /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto fail
goto done
:flat
rem version Windows 7 (PyInstaller 5) : tous les fichiers a cote de l'exe
robocopy "%NEW%" "%APP%" /E /R:20 /W:1 /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto fail
:done
echo ok> "%WORK%\update_ok.txt"
goto run
:fail
echo echec> "%WORK%\update_failed.txt"
:run
set PYINSTALLER_RESET_ENVIRONMENT=1
start "" "%APP%\TxPix_F4GOP.exe"
"""

LINUX_SCRIPT = r"""#!/bin/sh
# TxPix F4GOP : mise a jour (attend la fermeture de TxPix, recopie, relance)
PID="$1"; NEW="$2"; APP="$3"; WORK="$4"
while kill -0 "$PID" 2>/dev/null; do sleep 0.5; done
ok=1
rm -rf "$APP/_internal.new"
cp -a "$NEW/_internal" "$APP/_internal.new" && rm -rf "$APP/_internal" \
  && mv "$APP/_internal.new" "$APP/_internal" || ok=0
for f in "$NEW"/*; do
  [ -f "$f" ] && { cp -f "$f" "$APP/" || ok=0; }
done
chmod 755 "$APP/TxPix_F4GOP" 2>/dev/null
if [ "$ok" = 1 ]; then echo ok > "$WORK/update_ok.txt"; else echo echec > "$WORK/update_failed.txt"; fi
PYINSTALLER_RESET_ENVIRONMENT=1 nohup "$APP/TxPix_F4GOP" >/dev/null 2>&1 &
"""


def install(new_folder, pid=None, app=None):
    """Lance le script de remplacement (il attend la fermeture de TxPix). L'appelant doit se fermer."""
    work = work_dir()
    pid = str(pid or os.getpid())
    app = app or app_dir()
    for f in ("update_ok.txt", "update_failed.txt"):
        try:
            os.remove(os.path.join(work, f))
        except OSError:
            pass
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    # 0.49.11 (G8IC) : le script est écrit en octets. Avec open(..., encoding="ascii"), Python devait
    # charger le module encodings.ascii depuis _internal à ce moment-là ; chez G8IC ce chargement a raté :
    # « Update failed : unknown encoding: ascii ». str.encode("ascii") n'a besoin d'aucun module.
    if WIN:
        script = os.path.join(work, "maj_txpix.bat")
        with open(script, "wb") as f:
            f.write(WIN_SCRIPT.replace("\r\n", "\n").replace("\n", "\r\n").encode("ascii"))
        flags = 0x08000000 | 0x00000200                    # sans fenêtre | nouveau groupe
        subprocess.Popen(["cmd", "/c", script, pid, new_folder, app, work], env=env,
                         cwd=work, close_fds=True, creationflags=flags)
    else:
        script = os.path.join(work, "maj_txpix.sh")
        with open(script, "wb") as f:
            f.write(LINUX_SCRIPT.encode("ascii"))
        os.chmod(script, 0o755)
        subprocess.Popen(["/bin/sh", script, pid, new_folder, app, work], env=env, cwd=work,
                         close_fds=True, start_new_session=True)
    return True


def cleanup():
    """Au démarrage : efface les fichiers de la dernière mise à jour.
    -> « ok », « echec » ou None (pas de mise à jour récente)."""
    work = os.path.join(tempfile.gettempdir(), "TxPix_F4GOP_update")
    if not os.path.isdir(work):
        return None
    res = None
    for f, r in (("update_ok.txt", "ok"), ("update_failed.txt", "echec")):
        if os.path.exists(os.path.join(work, f)):
            res = r
    shutil.rmtree(work, ignore_errors=True)
    return res
