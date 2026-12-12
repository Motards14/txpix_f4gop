# Spécification PyInstaller de TxPix F4GOP : programme « en dossier » (démarrage rapide, 0.23)
#   dist/TxPix_F4GOP/TxPix_F4GOP(.exe) + dist/TxPix_F4GOP/_internal/
# - Windows (Python 3.12) ; sert aussi à la version Windows 7 / 8 (Python 3.8, CRT universelle embarquée)
# - Linux (Ubuntu 22.04) : PortAudio du système embarqué
import glob as _glob
import os as _os
import sys

WIN = sys.platform.startswith("win")
LEGACY = sys.version_info < (3, 9)
_ucrt = [(f, '.') for f in _glob.glob('ucrt/*.dll')] if LEGACY else []
_pa = [(f, 'pa_variants') for f in _glob.glob('pa_variants/*.dll')]   # 0.47.6 : PortAudio B et C
if not WIN:
    _pa = [(p, '.') for p in ('/usr/lib/x86_64-linux-gnu/libportaudio.so.2', '/usr/lib/libportaudio.so.2')
           if _os.path.exists(p)][:1]
from PyInstaller.utils.hooks import collect_data_files
MODULES = ['audio', 'bubbles', 'buildinfo', 'channel', 'clocktz', 'datadir', 'decodlg', 'dsp', 'fec', 'hframe', 'hybrid', 'i18n', 'i18n_ru', 'i18n_txpix', 'i18n_zh', 'imageview', 'imgfmt', 'lang', 'look', 'modem', 'netssl', 'prefixes', 'presence', 'qrmfilter', 'qsl', 'qsldlg', 'radio', 'radiodlg', 'riglist', 'rxokmap', 'selftest', 'sites', 'tci', 'trafic', 'translate', 'txedit', 'updater', 'wavtext', 'websync', 'wftdlg', 'wizard', 'msgwin', 'diag', 'pavariant', 'webcam', 'news', 'report', 'hosts', 'btn3d']   # modules de TxPix (src/*.py)
_datas = [('carte.bin', '.'), ('txpix.ico', '.'), ('txpix.png', '.'), ('logo_txpix.png', '.'), ('essai_txpix.jpg', '.'), ('hommage_w3wvg.jpg', '.'), ('../CHANGELOG.md', '.'), ('LICENSE.txt', '.'),
          ('LISEZMOI.txt', '.'), ('TxPix_mode_emploi.pdf', '.'), ('TxPix_user_manual_EN.pdf', '.'), ('emoji/*.png', 'emoji')]
_datas += collect_data_files('customtkinter') + collect_data_files('certifi') + collect_data_files('tkinterdnd2')

a = Analysis(['txpix.py'], pathex=['.'],
             binaries=_ucrt + _pa,
             datas=_datas,
             hiddenimports=MODULES + ["PIL._tkinter_finder", "PIL.ImageTk", "serial.tools.list_ports", "paho.mqtt.client",
                                      "tkinter.colorchooser", "tkinter.simpledialog", "cv2", "tkinterdnd2"]
                           + (["comtypes", "comtypes.client"] if WIN else []),
             excludes=['scipy', 'matplotlib', 'pandas', 'IPython', 'pytest',
                       'setuptools', 'pkg_resources', 'comtypes.test'])


def _keep(entry):
    name = entry[0].replace('\\', '/')
    if 'portaudio-binaries' in name and not name.endswith('libportaudio64bit.dll'):
        return False                      # ARM, 32 bits et ASIO inutiles
    if name.startswith(('_tcl_data/tzdata', '_tcl_data/msgs', '_tk_data/msgs', '_tk_data/images')):
        return False
    return True


a.binaries = [b for b in a.binaries if _keep(b)]
a.datas = [d for d in a.datas if _keep(d)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='TxPix_F4GOP',
          console=bool(_os.environ.get('TXPIX_CONSOLE')),     # diagnostic de la fabrication upx=False,
          icon='txpix.ico' if WIN else None, strip=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='TxPix_F4GOP')
