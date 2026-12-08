"""TxPix 0.48 : prendre une photo avec la webcam et la mettre dans l'onglet TX.

OpenCV (cv2) n'est chargé qu'à l'ouverture de cette fenêtre (rien au démarrage de TxPix).
La caméra est lue dans une tâche à part ; l'aperçu est rafraîchi environ 15 fois par seconde,
en petit, et se met en pause pendant une émission. La caméra est libérée à la fermeture.
"""
import os
import sys
import threading
import time

import customtkinter as ctk
from PIL import Image, ImageDraw

from lang import tr

C_BG = ("#eef1f5", "#14171c")
C_CARD = ("#ffffff", "#1d2128")
C_CARD2 = ("#f4f6f9", "#232830")
C_BORDER = ("#d9dee6", "#2c323c")
C_MUTED = ("#6b7684", "#8f9aa7")
C_TEXT = ("#1c2430", "#e4e8ee")
C_TX = ("#e0563b", "#ff6b4a")
C_OK = ("#1f9e5a", "#2fbf71")

PREVIEW = (704, 396)
RESOLUTIONS = {"640 × 480": (640, 480), "1280 × 720": (1280, 720), "1920 × 1080": (1920, 1080)}
MAX_CAMS = 5


def _font(size, bold=False):
    try:
        from qsl import _font as f
        return f(size, bold)
    except Exception:
        from PIL import ImageFont
        return ImageFont.load_default()


def _open(cv2, idx):
    """Ouvre la caméra idx (DirectShow sous Windows : démarrage rapide)."""
    if sys.platform.startswith("win"):
        cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
        if cap is not None and cap.isOpened():
            return cap
        cap = cv2.VideoCapture(idx, cv2.CAP_MSMF)
    else:
        cap = cv2.VideoCapture(idx)
    return cap if cap is not None and cap.isOpened() else None


class WebcamWindow(ctk.CTkToplevel):
    def __init__(self, app, tx_dir=""):
        super().__init__(app, fg_color=C_BG)
        self.app = app
        self.tx_dir = tx_dir
        self.title(tr("TxPix — Webcam"))
        self.transient(app)
        self.resizable(False, False)
        self.cv2 = None
        self.cap = None
        self.cams = []
        self.frame = None              # dernière image de la caméra (BGR, numpy)
        self.still = None              # photo prise (PIL, RGB, à l'endroit)
        self.lock = threading.Lock()
        self.run = False
        self.count = 0                 # compte à rebours en cours
        self._img = None
        self.conf = app.conf

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(12, 6))
        ctk.CTkLabel(top, text=tr("Caméra"), text_color=C_MUTED).pack(side="left")
        self.v_cam = ctk.StringVar(value=tr("Recherche des caméras…"))
        self.om_cam = ctk.CTkOptionMenu(top, values=[self.v_cam.get()], variable=self.v_cam, width=200,
                                        command=lambda v: self._restart())
        self.om_cam.pack(side="left", padx=8)
        self.v_res = ctk.StringVar(value=self.conf.get("cam_res", "1280 × 720"))
        ctk.CTkOptionMenu(top, values=list(RESOLUTIONS), variable=self.v_res, width=120,
                          command=lambda v: self._restart()).pack(side="left", padx=4)
        self.v_mirror = ctk.BooleanVar(value=bool(self.conf.get("cam_mirror", True)))
        ctk.CTkCheckBox(top, text=tr("Effet miroir"), variable=self.v_mirror).pack(side="right")

        box = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=12)
        box.pack(padx=14, pady=4)
        self.view = ctk.CTkLabel(box, text=tr("Ouverture de la caméra…"), width=PREVIEW[0], height=PREVIEW[1],
                                 text_color=C_MUTED)
        self.view.pack(padx=14, pady=14)

        opt = ctk.CTkFrame(self, fg_color="transparent")
        opt.pack(fill="x", padx=14, pady=4)
        self.v_count = ctk.BooleanVar(value=bool(self.conf.get("cam_count", True)))
        ctk.CTkCheckBox(opt, text=tr("Compte à rebours 3 s"), variable=self.v_count).pack(side="left")
        ctk.CTkLabel(opt, text=tr("La photo va dans l'onglet TX ; elle est aussi enregistrée dans le dossier TX."),
                     text_color=C_MUTED, font=ctk.CTkFont(size=11)).pack(side="right")

        bt = ctk.CTkFrame(self, fg_color="transparent")
        bt.pack(fill="x", padx=14, pady=(8, 12))
        self.b_take = ctk.CTkButton(bt, text=tr("Prendre la photo"), fg_color=C_TX, height=34, width=200,
                                    font=ctk.CTkFont(size=13, weight="bold"), command=self.take)
        self.b_use = ctk.CTkButton(bt, text="✓  " + tr("Utiliser cette photo"), fg_color=C_OK, height=34,
                                   width=220, font=ctk.CTkFont(size=13, weight="bold"), command=self.use)
        self.b_again = ctk.CTkButton(bt, text="↺  " + tr("Reprendre"), fg_color=C_CARD2, text_color=C_TEXT,
                                     hover_color=C_BORDER, height=34, width=130, command=self.again)
        ctk.CTkButton(bt, text=tr("Annuler"), fg_color=C_CARD2, text_color=C_TEXT, hover_color=C_BORDER,
                      height=34, width=110, command=self.close).pack(side="right")
        self.b_take.pack(side="left")
        self.b_take.configure(state="disabled")

        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(50, self._load)

    # ------------------------------------------------------------------ caméra
    def _load(self):
        """Charge OpenCV et cherche les caméras dans une tâche à part (peut prendre 1 à 3 s)."""
        def work():
            try:
                import cv2
                self.cv2 = cv2
                try:
                    cv2.setLogLevel(0)
                except Exception:
                    pass
            except Exception as e:
                msg = tr("Bibliothèque de la webcam absente : {0}").format(e)
                self.after(0, lambda: self._fail(msg))
                return
            found = []
            for i in range(MAX_CAMS):
                cap = _open(cv2, i)
                if cap is None:
                    continue
                ok = cap.read()[0]
                cap.release()
                if ok:
                    found.append(i)
            self.after(0, lambda: self._cams_found(found))
        threading.Thread(target=work, daemon=True, name="webcam-recherche").start()

    def _cams_found(self, found):
        if not self.winfo_exists():
            return
        if not found:
            self._fail(tr("Aucune webcam trouvée. Vérifiez qu'elle est branchée et qu'aucun autre "
                          "programme ne l'utilise (Windows : Paramètres → Confidentialité → Caméra)."))
            return
        self.cams = found
        names = [tr("Caméra {0}").format(n + 1) for n in range(len(found))]
        self.om_cam.configure(values=names)
        last = int(self.conf.get("cam_index", 0))
        self.v_cam.set(names[found.index(last)] if last in found else names[0])
        self._restart()

    def _fail(self, txt):
        self.view.configure(text=txt, image=None, wraplength=PREVIEW[0] - 40)
        self.b_take.configure(state="disabled")

    def _cam_index(self):
        names = self.om_cam.cget("values")
        v = self.v_cam.get()
        return self.cams[list(names).index(v)] if v in names and self.cams else (self.cams[0] if self.cams else 0)

    def _restart(self):
        """(Re)ouvre la caméra choisie à la résolution choisie."""
        if not self.cams:
            return
        self._stop()
        idx = self._cam_index()
        w, h = RESOLUTIONS.get(self.v_res.get(), (1280, 720))
        self.conf["cam_index"] = idx
        self.conf["cam_res"] = self.v_res.get()
        self.still = None
        self._show_buttons(False)
        self.run = True
        self.v_mirror_now = bool(self.v_mirror.get())

        def reader():
            cap = _open(self.cv2, idx)
            if cap is None:
                self.after(0, lambda: self._fail(tr("La caméra ne s'ouvre pas (déjà utilisée par un autre programme ?).")))
                return
            cap.set(self.cv2.CAP_PROP_FRAME_WIDTH, w)
            cap.set(self.cv2.CAP_PROP_FRAME_HEIGHT, h)
            self.cap = cap
            cv2 = self.cv2
            while self.run:
                ok, fr = cap.read()
                if not ok:
                    time.sleep(0.05)
                    continue
                # aperçu préparé ici (réduction, miroir, couleurs) : l'interface n'a plus qu'à l'afficher
                h0, w0 = fr.shape[:2]
                k = min(PREVIEW[0] / w0, PREVIEW[1] / h0)
                small = cv2.resize(fr, (max(1, int(w0 * k)), max(1, int(h0 * k))), interpolation=cv2.INTER_AREA)
                if self.v_mirror_now:
                    small = cv2.flip(small, 1)
                prev = Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB))
                with self.lock:
                    self.frame = fr
                    self.prev = prev
            cap.release()
        self.thread = threading.Thread(target=reader, daemon=True, name="webcam")
        self.thread.start()
        self.b_take.configure(state="normal")
        self._tick()

    def _stop(self):
        self.run = False
        t = getattr(self, "thread", None)
        if t is not None and t.is_alive():
            t.join(timeout=1.5)
        self.cap = None
        with self.lock:
            self.frame = None

    # ------------------------------------------------------------------ aperçu
    def _rgb(self, fr):
        return Image.fromarray(fr[:, :, ::-1].copy())

    def _tick(self):
        """Aperçu ~15 images/s (en pause pendant une émission ou quand une photo est prise)."""
        if not self.run or not self.winfo_exists():
            return
        self.v_mirror_now = bool(self.v_mirror.get())
        if self.still is None and not getattr(self.app, "tx_busy", False):
            with self.lock:
                im, self.prev = getattr(self, "prev", None), None
            if im is not None:
                d = ImageDraw.Draw(im)
                d.ellipse((12, 12, 26, 26), fill=(230, 40, 40))
                d.text((32, 9), tr("EN DIRECT"), fill="white", font=_font(14, True))
                if self.count:
                    cx, cy = im.width // 2, im.height // 2
                    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
                    ImageDraw.Draw(ov).ellipse((cx - 55, cy - 55, cx + 55, cy + 55), fill=(0, 0, 0, 140))
                    im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
                    ImageDraw.Draw(im).text((cx, cy), str(self.count), fill="white", font=_font(70, True),
                                            anchor="mm")
                self._set(im)
        self.after(80, self._tick)

    def _set(self, im):
        """Affiche im : la même image Tk est réutilisée (pas de nouvelle CTkImage à chaque fois)."""
        from PIL import ImageTk
        ph = getattr(self, "_ph", None)
        if ph is not None and ph.width() == im.width and ph.height() == im.height:
            ph.paste(im)
        else:
            self._ph = ImageTk.PhotoImage(im)
            self.view._label.configure(image=self._ph)
            self.view.configure(text="")

    # ------------------------------------------------------------------ boutons
    def _show_buttons(self, taken):
        for b in (self.b_take, self.b_use, self.b_again):
            b.pack_forget()
        if taken:
            self.b_use.pack(side="left")
            self.b_again.pack(side="left", padx=8)
        else:
            self.b_take.pack(side="left")

    def take(self):
        if self.frame is None:
            return
        self.conf["cam_count"] = bool(self.v_count.get())
        self.conf["cam_mirror"] = bool(self.v_mirror.get())
        if self.v_count.get() and not self.count:
            self.b_take.configure(state="disabled")
            self.count = 3
            self.after(1000, self._countdown)
        elif not self.count:
            self._snap()

    def _countdown(self):
        if not self.winfo_exists():
            return
        self.count -= 1
        if self.count > 0:
            self.after(1000, self._countdown)
        else:
            self.b_take.configure(state="normal")
            self._snap()

    def _snap(self):
        with self.lock:
            fr = self.frame
        if fr is None:
            return
        self.still = self._rgb(fr)                  # pleine résolution, à l'endroit (jamais en miroir)
        im = self.still.copy()
        im.thumbnail(PREVIEW)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, im.width - 1, im.height - 1), outline=(47, 191, 113), width=4)
        d.text((12, 9), tr("PHOTO PRISE"), fill=(47, 191, 113), font=_font(14, True))
        self._set(im)
        self._show_buttons(True)

    def again(self):
        self.still = None
        self._show_buttons(False)

    def use(self):
        if self.still is None:
            return
        d = self.tx_dir or os.path.expanduser("~")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, time.strftime("webcam_%Y%m%d_%H%M%S.jpg"))
        try:
            self.still.save(p, "JPEG", quality=92)
        except OSError as e:
            self._fail(tr("Photo non enregistrée : {0}").format(e))
            return
        app = self.app
        self.close()
        app.load_image(p)
        try:
            app.tabs.set("TX")
        except Exception:
            pass
        app.log(tr("Photo de la webcam : {0}").format(os.path.basename(p)))

    def close(self):
        self._stop()
        try:
            self.app.save_conf()
        except Exception:
            pass
        self.destroy()
