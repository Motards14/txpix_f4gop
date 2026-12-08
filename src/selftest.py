"""TxPix F4GOP - autotest du programme fabriqué (0.33).

`TxPix_F4GOP --selftest rapport.txt` : vérifie, sans ouvrir la fenêtre, que le programme fabriqué
par GitHub contient tout ce qu'il faut (modem GMSK, trames, carte son, images, interface), puis
écrit un rapport. Utilisé par la fabrication automatique avant de publier une version.
"""
import sys
import time
import traceback


def run(path):
    lines, ok = [], True

    def step(name, fn):
        nonlocal ok
        t0 = time.time()
        try:
            r = fn()
            lines.append("%s: %s -> OK (%.1f s)" % (name, r or "", time.time() - t0))
        except Exception as e:
            ok = False
            lines.append("%s: %s -> ÉCHEC" % (name, e))
            lines.append(traceback.format_exc())

    def modem_loop():
        import numpy as np
        import channel
        import hframe
        import modem
        pl = hframe.encode("F4GOP", 123456, 0xDEADBEEF, "https://example.org/dsstv/", int(time.time()),
                           "jpg", "IN98QR")
        a = modem.modulate([pl], 250)
        y = channel.apply_channel(a, 10, "AWGN", freq_offset=37.0, seed=5)
        got = [r["payload"] for r in modem.demodulate(np.asarray(y), 250)]
        if pl not in got:
            raise RuntimeError("trame non décodée")
        d = hframe.decode(pl)
        if "F4GOP" not in str(d):
            raise RuntimeError("trame mal relue : %r" % d)
        return "GMSK 250 bauds, S/N +10 dB, trame décodée"

    def portaudio():
        import sounddevice as sd
        return "PortAudio : " + sd.get_portaudio_version()[1]

    def images():
        import io
        from PIL import Image
        import imgfmt  # noqa: F401
        im = Image.new("RGB", (320, 240), (40, 80, 160))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=70)
        Image.open(io.BytesIO(b.getvalue())).load()
        g = io.BytesIO()
        im.save(g, "GIF", save_all=True, append_images=[im.rotate(90)], duration=200, loop=0)
        return "JPEG + GIF animé"

    def interface():
        import customtkinter  # noqa: F401
        import dsp  # noqa: F401
        import paho.mqtt.client  # noqa: F401
        import presence  # noqa: F401
        if "scipy" in sys.modules:
            raise RuntimeError("scipy chargé (ouverture lente)")
        import lang
        import translate  # noqa: F401
        import updater
        import websync  # noqa: F401
        lang.load_table()
        return "modules présents, mise à jour : %s" % updater.ASSET_NAME

    def ssl_ok():
        import netssl  # noqa: F401
        import ssl
        return ssl.OPENSSL_VERSION

    step("Modem GMSK", modem_loop)
    step("Carte son", portaudio)
    step("Images", images)
    step("Interface", interface)
    def webcam_ok():                     # 0.48 : OpenCV embarqué (webcam)
        import cv2
        import numpy as np
        im = cv2.resize(np.zeros((72, 128, 3), np.uint8), (64, 36), interpolation=cv2.INTER_AREA)
        if im.shape != (36, 64, 3):
            raise RuntimeError("cv2.resize")
        return "OpenCV %s" % cv2.__version__

    step("SSL", ssl_ok)
    step("Webcam", webcam_ok)
    lines.append("RÉSULTAT : %s" % ("OK" if ok else "ÉCHEC"))
    with open(path, "w", encoding="utf-8") as f:
        f.write("TxPix F4GOP - autotest (%s)\n" % sys.platform + "\n".join(lines) + "\n")
    return 0 if ok else 1


def gui(app_class, path):
    """Ouvre la fenêtre de TxPix (premier lancement, dossier par défaut), parcourt les onglets,
    puis la ferme. -> 0 si aucune erreur."""
    import os
    os.environ["TXPIX_NODIALOG"] = "1"
    errs = []
    lines = []
    try:
        app = app_class()
        app.report_callback_exception = lambda *e: errs.append("".join(traceback.format_exception(*e)))

        def tour(names, i=0):
            if i < len(names):
                try:
                    app.tabs.set(names[i])
                except Exception as e:
                    errs.append("onglet %s : %s" % (names[i], e))
                app.after(400, lambda: tour(names, i + 1))
            else:
                try:                              # 0.44.1 : texte inclus sur deux lignes (bogue de la 0.44)
                    import tempfile
                    from PIL import Image
                    p = os.path.join(tempfile.mkdtemp(), "essai.jpg")
                    Image.new("RGB", (640, 480), (40, 90, 160)).save(p)
                    app.conf["msg"], old = "ligne 1\nligne 2", app.conf.get("msg")
                    app.v_txtinc.set(True)
                    app.load_image(p)
                    app.tx_base()
                    app._overlay(Image.new("RGB", (640, 480)))
                    lines.append("Texte inclus sur deux lignes : OK")
                    app.conf["msg"] = old
                    app.v_txtinc.set(False)
                except Exception:
                    errs.append("texte inclus : " + traceback.format_exc())
                try:                              # 0.44.2 : curseur visible dans les zones de texte
                    import tkinter as tk
                    app._style_ttk()
                    top = tk.Toplevel(app)
                    for w in (tk.Text(top), tk.Entry(top)):
                        bg, cur = (top.winfo_rgb(w.cget(k)) for k in ("background", "insertbackground"))
                        if abs(sum(bg) - sum(cur)) < 3 * 0x4000:
                            errs.append("curseur invisible : %s sur %s" % (w.cget("insertbackground"),
                                                                           w.cget("background")))
                    top.destroy()
                    lines.append("Curseur des zones de texte : OK")
                except Exception:
                    errs.append("curseur : " + traceback.format_exc())
                try:                               # 0.45 : les 5 pages de l'assistant de réglage
                    app.setup_wizard()
                    wz = app._wizard
                    for _ in range(4):
                        wz.next()
                        wz.update()
                    if wz.step != 4 or not os.path.exists(os.path.join(
                            getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "essai_txpix.jpg")):
                        errs.append("assistant : page %d, image d'essai absente ?" % wz.step)
                    wz.close()
                    lines.append("Assistant de réglage : OK")
                except Exception:
                    errs.append("assistant : " + traceback.format_exc())
                mod = sys.modules.get(app_class.__module__)
                lines.append("Dossier : %s" % getattr(mod, "DATA_DIR", "?"))
                app.after(500, lambda: app.on_close())
        app.after(2500, lambda: tour(["RX", "TX", "Messages", "Log", "Simulation", "Réglages", "Journal"]))
        app.mainloop()
    except Exception:
        errs.append(traceback.format_exc())
    lines += errs
    lines.append("RÉSULTAT : %s" % ("ÉCHEC" if errs else "OK"))
    with open(path, "w", encoding="utf-8") as f:
        f.write("TxPix F4GOP - essai de la fenêtre\n" + "\n".join(lines) + "\n")
    return 1 if errs else 0
