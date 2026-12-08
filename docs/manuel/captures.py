"""Captures d'écran du mode d'emploi (0.45), en français et en anglais.

    DISPLAY=:9 python docs/manuel/captures.py fr      (puis en)

Station fictive F4GOP, image reçue par la simulation, stations et Rx OK mis en scène.
Les images vont dans docs/manuel/images (fr_*.jpg / en_*.jpg).
"""
import json
import os
import shutil
import sys
import time

LANG = sys.argv[1] if len(sys.argv) > 1 else "fr"
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", "..", "src"))
OUT = os.path.join(HERE, "images")
LOGO = sys.argv[2] if len(sys.argv) > 2 else os.path.join(SRC, "essai_txpix.jpg")
DOCIMG = os.path.normpath(os.path.join(HERE, "..", "images"))
# images reçues de la mise en scène : affiches de F4GOP et F5PTY, logo, puis d'autres si présentes
PICS = [os.path.join(DOCIMG, "affiche_f5pty.jpg"), LOGO, os.path.join(DOCIMG, "txpix_et_hfimage.jpg"),
        os.path.join(DOCIMG, "affiche_txpix.jpg"), LOGO, os.path.join(DOCIMG, "affiche_txpix.jpg")]
WEB = "/tmp/txpix_man_web"
import functools, http.server, threading  # noqa: E401,E402
os.makedirs(WEB, exist_ok=True)
_hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(
    http.server.SimpleHTTPRequestHandler, directory=WEB))
_hs.RequestHandlerClass.log_message = lambda *a: None
threading.Thread(target=_hs.serve_forever, daemon=True).start()
WEBURL = "http://127.0.0.1:%d/" % _hs.server_address[1]
os.environ["no_proxy"] = "127.0.0.1"

H = "/tmp/txpix_man_" + LANG
shutil.rmtree(H, ignore_errors=True)
os.makedirs(H + "/Documents/TxPix")
os.environ["HOME"] = H
os.environ["TXPIX_NODIALOG"] = "1"
json.dump({"callsign": "F4GOP", "opname": "Denis", "locator": "IN98QR", "lang": LANG, "update_check": False,
           "net_on": False, "wizard_done": True, "dial": "7,058", "data_dir": H + "/Documents/TxPix",
           "radio": {"rig": "kenwood", "port": "COM5", "ptt": "CAT"},
           "hyb": {"host": "ftp.qsl.net", "port": 21, "user": "f4gop", "pass": "", "dir": "txpix",
                   "url": "https://www.qsl.net/f4gop/", "keep": 10}},
          open(H + "/.txpix.json", "w"))
sys.path.insert(0, SRC)
os.chdir(SRC)
import hframe          # noqa: E402
import hybrid          # noqa: E402
hybrid._check_public_url = lambda url: None      # vignettes servies en local pour les captures
import txpix as g      # noqa: E402
from PIL import Image, ImageGrab  # noqa: E402

K = LANG + "_"
app = g.App()
app.geometry("1600x1000+0+0")


def grab(w, name, crop=None):
    w.update_idletasks()
    w.update()
    x, y = w.winfo_rootx(), w.winfo_rooty()
    im = ImageGrab.grab().crop((x, y, x + w.winfo_width(), y + w.winfo_height())).convert("RGB")
    if crop:
        im = im.crop(crop)
    im.save(os.path.join(OUT, K + name + ".jpg"), quality=90)
    print("capture", K + name, im.size)


STEPS = []
_before = set()


def tops():
    out, todo = [], list(app.winfo_children())
    while todo:
        t = todo.pop()
        if isinstance(t, g.tk.Toplevel):
            out.append(t)
        todo.extend(t.winfo_children())
    return out


def opening(fn):
    """Ouvre une fenêtre ; la suivante capture celle qui est apparue."""
    global _before
    _before = {t for t in tops() if t.winfo_viewable()}
    fn()


def newest():
    new = [t for t in tops() if t.winfo_viewable() and t not in _before]
    return new[-1]


def step(delay):
    def deco(fn):
        STEPS.append((delay, fn))
        return fn
    return deco


def run(i=0):
    if i >= len(STEPS):
        app.after(300, app.on_close)
        return
    delay, fn = STEPS[i]

    def go():
        try:
            fn()
        except Exception:
            import traceback
            traceback.print_exc()
        run(i + 1)
    app.after(delay, go)                  # attente AVANT l'étape (le temps que la fenêtre se dessine)


# ------------------------------------------------------------------ mise en scène
@step(1500)
def stage():
    rx = g.RX_DIR
    os.makedirs(rx, exist_ok=True)
    for (call, hh), f in zip((("DL6MKM", 8), ("M0GRY", 9), ("EA4ABC", 10), ("F1ABL", 11), ("I2XYZ", 12),
                               ("W3WVG", 13)), PICS):
        im = Image.open(f).convert("RGB")
        im.thumbnail((1280, 1280))
        im.save(os.path.join(rx, "%s_20261204_%02d0000.jpg" % (call, hh)), quality=88)
        site = os.path.join(WEB, call.lower())
        os.makedirs(site, exist_ok=True)
        im.save(os.path.join(site, "txpix1"), "JPEG", quality=85)
    app._load_gallery()
    app.load_image(LOGO)
    now = time.time()
    for call, loc, f, name, st in (("DL6MKM", "JO52RF", 7058000, "Klaus", "TX"), ("EA4ABC", "IN80DL", 7058000, "Juan", "RX"),
                                   ("F1ABL", "JN18EU", 7058000, "Alain", "RX"), ("M0GRY", "IO91WM", 14230000, "Pete", "RX"),
                                   ("W3WVG", "EN92BD", 14230000, "Dick", "RX")):
        app.online[call] = dict(call=call, loc=loc, freq=f, state=st, name=name, seen=now,
                                txsite=WEBURL + "%s/txpix1" % call.lower())
        app.opnames[call] = name
        app._note_loc(call, loc)
    app._add_station("OH2ABC", -9, None, "TXT")
    app._add_station("I2XYZ", -12, None, "IMG")
    app.sent[7] = "F4GOP_20261204_090000.jpg"
    app.last_sent_crc = 7
    for c, loc, s in (("DL6MKM", "JO52RF", 3), ("EA4ABC", "IN80DL", 12), ("F1ABL", "JN18EU", 8),
                      ("I2XYZ", "JN45", -12), ("M0GRY", "IO91WM", -5), ("W3WVG", "EN92BD", -7)):
        fr = hframe.decode(hframe.encode_rxok(c, "F4GOP", 7, s, loc))
        fr["snr"] = s
        app._got_rxok(fr)
    app._fill_stations()
    app.v_chan.set(app.v_chan.get())
    app.v_snr.set(3)
    app.v_foff.set(40)
    app.simulate()




@step(15000)
def received():
    p = os.path.join(g.RX_DIR, "W3WVG_20261204_130000.jpg")
    app._received({"callsign": "W3WVG", "crc": 99, "snr": 3.0, "sim": True}, p)
    app.tabs.set("RX")


@step(1200)
def main_rx():
    grab(app, "principale")
    app.tabs.set("TX")
    app._tab_changed()


@step(1200)
def tx():
    grab(app, "tx")
    app.tabs.set("30 dernières RX")
    app._tab_changed()


@step(2500)
def galerie():
    grab(app, "galerie", crop=(360, 60, 1600, 660))
    app.tabs.set("Réglages")
    app._tab_changed()


@step(1500)
def reglages1():
    grab(app, "reglages1", crop=(360, 60, 1600, 1000))
    try:
        sf = [w for w in app.tabs.tab("Réglages").winfo_children()][0]
        sf._parent_canvas.yview_moveto(0.5)
    except Exception:
        pass


@step(900)
def reglages2():
    grab(app, "reglages2", crop=(360, 60, 1600, 1000))
    app.tabs.set("Simulation")
    app._tab_changed()


@step(1500)
def simulation():
    grab(app, "simulation", crop=(360, 60, 1600, 660))
    app.tabs.set("Log")
    app._tab_changed()


@step(900)
def journal():
    app.tabs.set("RX")
    app.open_map()
    app._map_win.geometry("1000x690+0+0")


@step(14000)
def carte():
    grab(app._map_win, "carte")
    app._map_win.close()
    app.show_sites()
    app.sites_win.geometry("760x320+0+0")


@step(4000)
def sites():
    grab(app.sites_win, "sites")
    app.sites_win.close() if hasattr(app.sites_win, "close") else app.sites_win.withdraw()
    app.radio_dialog()
    now = time.time()
    msgs = (("CQ CQ de F4GOP, images TxPix sur 7,058" if LANG == "fr" else "CQ CQ de F4GOP, TxPix pictures on 7.058",
             {"DL6MKM": [3, now - 600], "F1ABL": [8, now - 590]}, now - 620),
            ("Merci Pete, belle image ! 73" if LANG == "fr" else "Thanks Pete, nice picture! 73",
             {"M0GRY": [-5, now - 200]}, now - 240),
            ("QRZ ?", {}, now - 30))
    for text, acks, t in msgs:
        app.sent_msgs[app.text_id("F4GOP", text)] = dict(text=text, t=t, acks=acks)


@step(2000)
def poste():
    grab(app._radio_win, "poste")
    app._radio_win.destroy()
    opening(app.text_dialog)


@step(1500)
def texte():
    w = newest()
    grab(w, "texte")
    w.destroy() if not hasattr(w, 'close') else w.withdraw()
    opening(app.trafic_dialog)


@step(1500)
def mastation():
    w = newest()
    grab(w, "mastation")
    w.destroy() if not hasattr(w, 'close') else w.withdraw()
    opening(app.wave_dialog)


@step(1500)
def wave():
    w = newest()
    grab(w, "wave")
    w.destroy() if not hasattr(w, 'close') else w.withdraw()
    opening(app.wft_dialog)


@step(1500)
def wft():
    w = newest()
    grab(w, "wft")
    w.destroy() if not hasattr(w, 'close') else w.withdraw()
    app.setup_wizard()


@step(1500)
def wiz1():
    grab(app._wizard, "assistant1")
    w = app._wizard
    w.step = 3
    w.show()
    w.sv["user"].set("f4gop")
    w.sv["pass"].set("secret")
    w.sv["url"].set("https://www.qsl.net/f4gop/")
    w.lb_srv.configure(text="✓ " + g.tr("Serveur OK : dépôt FTP et lien public vérifiés ({0})").format(
        "https://www.qsl.net/f4gop/txpix/"))
    w.server_ok = True


@step(1000)
def wiz4():
    w = app._wizard
    grab(w, "assistant4")
    w._store_3()
    w.status[1] = (True, "USB Audio CODEC / USB Audio CODEC")
    w.status[2] = (True, "TS-990 : 7,058 MHz  ·  S-mètre S7" if LANG == "fr" else "TS-990: 7.058 MHz  ·  S-meter S7")
    w.step = 4
    w.show()


@step(1000)
def wiz5():
    grab(app._wizard, "assistant5")
    app._wizard.destroy()


def grab_widget(wd, name, pad=4):
    """Capture d'un seul widget (avec une petite marge)."""
    wd.update_idletasks()
    x, y = wd.winfo_rootx() - pad, wd.winfo_rooty() - pad
    im = ImageGrab.grab().crop((x, y, x + wd.winfo_width() + 2 * pad, y + wd.winfo_height() + 2 * pad)).convert("RGB")
    im.save(os.path.join(OUT, K + name + ".jpg"), quality=90)
    print("capture", K + name, im.size)


# ------------------------------------------------------------------ 0.48.9 : nouveautés depuis la 0.46
@step(1200)
def tri_mhz():
    app.conf["st_sort"] = "freq"
    app._st_sort_label()
    app._st_sig = None
    app._fill_stations()


@step(800)
def tri():
    grab_widget(app._stp, "tri")
    app.set_compact(True)


@step(2500)
def reduit():
    app.tabs.set("RX")
    grab(app, "reduit")
    app.set_compact(False)


@step(2500)
def retour():
    app.geometry("1600x1000+0+0")
    import numpy as np
    import webcam

    class FakeCap:
        def isOpened(self):
            return True

        def set(self, k, v):
            pass

        def read(self):
            time.sleep(1 / 25)
            im = Image.open(PICS[0]).convert("RGB").resize((1280, 720))
            return True, np.asarray(im)[:, ::-1, ::-1].copy()   # retournée : l'effet miroir la remet à l'endroit

        def release(self):
            pass
    webcam._open = lambda cv2, i: FakeCap() if i == 0 else None
    app.open_webcam()


@step(9000)
def webcam_cap():
    w = app._webcam
    grab(w, "webcam")
    w.close()
    import news
    text = open(os.path.join(HERE, "..", "..", "CHANGELOG.md"), encoding="utf-8").read()
    app._news_win = news.show(app, None, g.VERSION, LANG, text=text, on_update=lambda: None)


@step(2500)
def nouveautes():
    w = app._news_win
    grab(w, "nouveautes")
    w.destroy()
    app.tabs.set("Réglages")
    app._tab_changed()
    opening(app.speed_test)


@step(32000)
def vitesse():
    w = newest()
    grab(w, "vitesse")


app.after(2500, run)
app.mainloop()
