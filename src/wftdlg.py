"""TxPix F4GOP - Texte (ou image) dans le waterfall, repris d'HFImage F4GOP (module wavtext.py).

Le texte est dessiné en points ; chaque ligne de points devient une tranche de temps où l'on émet
une tonalité par point allumé : sur la cascade du correspondant, le texte se lit, comme dans EasyPal.
"""
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np
from PIL import Image, ImageOps, ImageTk

import wavtext

APP = "TxPix"
HFIMAGE_KEYS = ("wft_text", "wft_font", "wft_neg", "wft_sens", "wav_volume")
SENS = {"auto": "Auto (LSB / USB du poste)", "normal": "Normal (USB)", "lsb": "Inversé (LSB)"}


def import_hfimage(conf, hc):
    if conf.get("wft_done"):
        return
    conf["wft_done"] = True
    for k in HFIMAGE_KEYS:
        if k in hc and k not in conf:
            conf[k] = hc[k]


def mirror(sens, rig_mode, rig_freq):
    """Texte retourné ? « lsb » : oui ; « normal » : non ; « auto » : poste en LSB (CAT),
    sinon fréquence sous 10 MHz."""
    if sens == "lsb":
        return True
    if sens == "normal":
        return False
    m = str(rig_mode or "").upper()
    if "LSB" in m or m.startswith("PKTL"):
        return True
    if "USB" in m or m.startswith("PKTU"):
        return False
    return bool(rig_freq) and rig_freq < 10_000_000


class WftWindow:
    def __init__(self, app, wav_dir):
        self.app, self.wav_dir = app, wav_dir
        self.img = None
        self.photo = None
        app._style_ttk()
        w = self.w = tk.Toplevel(app)
        w.title("TxPix — Texte / image waterfall")
        w.transient(app)
        w.resizable(False, False)
        conf = app.conf
        f = ttk.LabelFrame(w, text="Texte ou image dans le waterfall", padding=8)
        f.pack(fill="both", expand=True, padx=8, pady=8)
        self.txt = tk.Text(f, height=4, width=34, wrap="none", bg="black", fg="#ffe066",
                           insertbackground="white", font=("TkDefaultFont", 12, "bold"))
        self.txt.pack(fill="x")
        self.txt.insert("1.0", conf.get("wft_text") or app.callsign() or "")
        self.cv = tk.Canvas(f, width=264, height=110, bg="black", highlightthickness=0)
        self.cv.pack(pady=(6, 0))
        o = ttk.Frame(f)
        o.pack(fill="x", pady=(6, 0))
        self.v_vol = tk.IntVar(value=int(conf.get("wav_volume", 5)))
        self.lb_vol = ttk.Label(o, text="")
        ttk.Scale(o, from_=1, to=10, variable=self.v_vol, length=150,
                  command=lambda v: self._vol()).pack(side="left")
        self.lb_vol.pack(side="left", padx=6)
        o2 = ttk.Frame(f)
        o2.pack(fill="x", pady=(4, 0))
        ttk.Label(o2, text="Police").pack(side="left")
        self.v_font = tk.StringVar(value=conf.get("wft_font", "Arial"))
        cb = ttk.Combobox(o2, textvariable=self.v_font, values=list(wavtext.FONTS), width=16, state="readonly")
        cb.pack(side="left", padx=6)
        cb.bind("<<ComboboxSelected>>", lambda e: self.preview())
        self.v_neg = tk.BooleanVar(value=bool(conf.get("wft_neg")))
        ttk.Checkbutton(o2, text="Négatif", variable=self.v_neg, command=self.preview).pack(side="left", padx=6)
        o3 = ttk.Frame(f)
        o3.pack(fill="x", pady=(4, 0))
        ttk.Label(o3, text="Sens").pack(side="left")
        from lang import tr
        self.v_sens = tk.StringVar(value=tr(SENS.get(conf.get("wft_sens", "auto"), SENS["auto"])))
        cbs = ttk.Combobox(o3, textvariable=self.v_sens, values=[tr(v) for v in SENS.values()], width=26,
                           state="readonly")
        cbs.pack(side="left", padx=6)
        cbs.bind("<<ComboboxSelected>>", lambda e: self._store())
        ttk.Label(f, text="Inversé (LSB) : lisible à l'endroit sur les cascades RF (SDR, WebSDR).",
                  wraplength=330, justify="left").pack(anchor="w", pady=(2, 0))
        oi = ttk.Frame(f)
        oi.pack(fill="x", pady=(4, 0))
        ttk.Button(oi, text="Image…", command=self.pick_image).pack(side="left")
        ttk.Button(oi, text="Texte", command=self.text_mode).pack(side="left", padx=4)
        self.lb_src = ttk.Label(oi, text="")
        self.lb_src.pack(side="left", padx=4)
        b = ttk.Frame(f)
        b.pack(fill="x", pady=(8, 0))
        for i, (t, cmd) in enumerate((("Émission", self.send), ("Sauve (WAV)", self.save),
                                      ("Effacer texte", lambda: (self.txt.delete("1.0", "end"), self.text_mode())),
                                      ("Fermer", self.close))):
            ttk.Button(b, text=t, command=cmd).grid(row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
        b.columnconfigure(0, weight=1)
        b.columnconfigure(1, weight=1)
        self.lb_info = ttk.Label(f, text="")
        self.lb_info.pack(anchor="w", pady=(4, 0))
        self.txt.bind("<KeyRelease>", lambda e: self.preview())
        w.protocol("WM_DELETE_WINDOW", self.close)
        self._vol()
        self.preview()

    def _vol(self):
        self.lb_vol.configure(text="Volume %d" % int(self.v_vol.get()))       # traduit à l'affichage

    def _store(self):
        c = self.app.conf
        c["wft_text"] = self.txt.get("1.0", "end").strip()
        c["wft_font"] = self.v_font.get()
        c["wft_neg"] = bool(self.v_neg.get())
        from lang import tr
        c["wft_sens"] = next((k for k, v in SENS.items() if tr(v) == self.v_sens.get() or v == self.v_sens.get()),
                             "auto")
        c["wav_volume"] = int(self.v_vol.get())
        self.app.save_conf()

    def pick_image(self):
        p = filedialog.askopenfilename(parent=self.w, filetypes=[
            ("Images", "*.jpg *.jpeg *.png *.gif *.bmp *.webp"), ("Tous", "*.*")])
        if not p:
            return
        try:
            im = Image.open(p)
            im.seek(0)
            self.img = ImageOps.exif_transpose(im).convert("RGB")
        except Exception as e:
            messagebox.showerror(APP, "Image illisible : %s" % e, parent=self.w)
            return
        self.lb_src.configure(text=os.path.basename(p))
        self.preview()

    def text_mode(self):
        self.img = None
        self.lb_src.configure(text="")
        self.preview()

    def bitmap(self):
        if self.img is not None:
            return wavtext.render_image(self.img, negative=bool(self.v_neg.get()))
        t = self.txt.get("1.0", "end").strip()
        if not t:
            return None
        return wavtext.render(t, self.v_font.get(), bool(self.v_neg.get()))

    def preview(self):
        self.cv.delete("all")
        bm = self.bitmap()
        if bm is None:
            self.lb_info.configure(text="")
            return
        im = wavtext.preview(bm, 1)
        im = im.resize((264, max(8, min(110, int(264 * bm.shape[0] / bm.shape[1])))), Image.NEAREST)
        self.photo = ImageTk.PhotoImage(im)
        self.cv.create_image(132, 55, image=self.photo)
        self.lb_info.configure(text="Durée : %.1f s  ·  %.0f à %.0f Hz" % (
            bm.shape[0] * wavtext.ROW_S + 0.6, wavtext.F_LO, wavtext.F_HI))

    def _mirror(self):
        a = self.app
        return mirror(a.conf.get("wft_sens", "auto"), a.rig_mode, a.rig_freq or a.dial_hz())

    def send(self):
        self._store()
        bm = self.bitmap()
        if bm is None:
            messagebox.showinfo(APP, "Écrivez d'abord le texte à envoyer.", parent=self.w)
            return
        if self.app.tx_busy:
            return
        mir = self._mirror()
        if mir:
            self.app.log("Texte waterfall retourné pour la LSB (lisible à l'endroit sur les cascades RF).")
        x = wavtext.synth(bm, int(self.v_vol.get()), mirror=mir).astype(np.float64)
        from scipy.signal import resample_poly
        sig = resample_poly(x, 6, 1)                     # 8 kHz -> 48 kHz (carte son)
        sig = np.clip(sig / wavtext.PEAK * 0.9 * float(self.app.v_lvl.get()), -1, 1).astype(np.float32)
        what = "image waterfall" if self.img is not None else "texte waterfall"
        self.app._start_tx(self.app._transmit, sig, what, False, True)

    def save(self):
        self._store()
        bm = self.bitmap()
        if bm is None:
            messagebox.showinfo(APP, "Écrivez d'abord le texte à envoyer.", parent=self.w)
            return
        os.makedirs(self.wav_dir, exist_ok=True)
        p = filedialog.asksaveasfilename(parent=self.w, initialdir=self.wav_dir, defaultextension=".wav",
                                         initialfile="image_waterfall.wav" if self.img is not None
                                         else "texte_waterfall.wav", filetypes=[("WAV", "*.wav")])
        if not p:
            return
        if not p.lower().endswith(".wav"):
            p += ".wav"
        from scipy.io import wavfile
        wavfile.write(p, wavtext.FS, wavtext.synth(bm, int(self.v_vol.get()), mirror=self._mirror()))
        self.app.log("Texte waterfall enregistré : %s" % p)
        if messagebox.askyesno(APP, "L'utiliser comme « begin.wav » (avant chaque émission) ?", parent=self.w):
            import shutil
            shutil.copyfile(p, os.path.join(self.wav_dir, "begin.wav"))
            self.app.log("begin.wav remplacé par le texte waterfall.")
        if hasattr(self.app, "_wav_refresh"):
            self.app._wav_refresh()

    def close(self):
        self._store()
        self.w.destroy()
