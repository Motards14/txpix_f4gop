"""TxPix F4GOP - fenêtre « Carte QSL » (IMG/QSL), reprise d'HFImage F4GOP.

Champs, police, couleurs, taille de l'indicatif, bandeaux, cadres lumineux (doré / néon),
aperçu où l'on déplace les textes à la souris, modèles (fond + style + place des textes),
choix du fond. Le dessin de la carte est celui d'HFImage (module qsl.py).
"""
import io
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog, colorchooser

from PIL import Image, ImageTk

import clocktz
import qsl

clocktz.MODE = "utc"                 # carte QSL : date et heure en UTC
APP = "TxPix"


def open_qsl(app):
    win = tk.Toplevel(app)
    win.title("Carte QSL")
    win.transient(app)
    pad = dict(padx=8, pady=3)
    fields = {}
    now = clocktz.fmt("%Y-%m-%d %H:%M", suffix=False)
    me = "".join(c for c in (app.callsign() or "").upper() if c.isalnum())
    last = ""
    for c, st in sorted(app.stations.items(), key=lambda kv: -kv[1]["time"]):
        if c and c != "?" and "".join(ch for ch in c.upper() if ch.isalnum()) != me:
            last = c
            break
    freq = (app._dial_text() + " MHz") if app._dial_text() else app.conf.get("qsl_freq", "7,058 MHz")

    def report_for(call):
        snr = (app.stations.get(call.strip().upper()) or {}).get("snr")
        return "SNR %+.0f dB" % snr if snr is not None else ""

    for i, (key, lab, val) in enumerate((("to", "Indicatif du correspondant", last),
                                         ("utc", clocktz.label("Date / heure"), now),
                                         ("freq", "Fréquence", freq),
                                         ("report", "Report", report_for(last)),
                                         ("msg", "Message", "TNX QSO, 73 !"))):
        ttk.Label(win, text=lab).grid(row=i, column=0, sticky="w", **pad)
        v = tk.StringVar(value=val)
        ttk.Entry(win, textvariable=v, width=32).grid(row=i, column=1, **pad)
        fields[key] = v
    auto = {"report": fields["report"].get()}

    def to_changed(*_):
        # le report suit l'indicatif tant qu'on ne l'a pas modifié à la main
        if fields["report"].get() == auto["report"]:
            auto["report"] = report_for(fields["to"].get())
            fields["report"].set(auto["report"])

    fields["to"].trace_add("write", to_changed)
    base = app.src_img
    if base is not None and base is getattr(app, "_qsl_card", None):
        base = app._qsl_bg                # on repart du fond d'origine de la carte précédente
    bg = {"img": base}
    lab_bg = ttk.Label(win, text="Fond : image TX" if base is not None else "Fond : dégradé")
    lab_bg.grid(row=5, column=0, columnspan=2, sticky="w", padx=8)

    # ---- style : police, couleurs, taille de l'indicatif, bandeaux (gardé pour la prochaine fois)
    style = dict(qsl.DEFAULT_STYLE, **(app.conf.get("qsl_style") or {}))
    sf = ttk.LabelFrame(win, text="Style de la carte", padding=6)
    sf.grid(row=6, column=0, columnspan=2, sticky="we", padx=8, pady=(6, 0))
    v_font = tk.StringVar(value=style["font"])
    ttk.Label(sf, text="Police").grid(row=0, column=0, sticky="w")
    cbf = ttk.Combobox(sf, textvariable=v_font, values=list(qsl.FONTS), state="readonly", width=18)
    cbf.grid(row=0, column=1, columnspan=3, sticky="w", padx=4, pady=2)
    swatches = {}

    def pick_color(key, label):
        c = colorchooser.askcolor(color=style[key], parent=win, title=label)
        if c and c[1]:
            style[key] = c[1]
            swatches[key].configure(bg=c[1], activebackground=c[1])
            refresh()

    for i, (key, label) in enumerate((("call", "Indicatif"), ("text", "Texte"),
                                      ("accent", "Locator / correspondant"), ("band", "Bandeaux"))):
        r, c = 1 + i // 2, (i % 2) * 2
        b = tk.Button(sf, text="    ", bg=style[key], activebackground=style[key], relief="ridge", width=3,
                      command=lambda k=key, l=label: pick_color(k, l))
        b.grid(row=r, column=c, sticky="w", padx=(0, 4), pady=2)
        swatches[key] = b
        ttk.Label(sf, text=label).grid(row=r, column=c + 1, sticky="w", padx=(0, 10))
    v_size = tk.IntVar(value=int(style["call_size"]))
    v_alpha = tk.IntVar(value=int(style["band_alpha"]))
    ttk.Label(sf, text="Taille de l'indicatif").grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))
    ttk.Scale(sf, from_=60, to=130, variable=v_size, command=lambda v: refresh()).grid(
        row=3, column=2, columnspan=2, sticky="we", pady=(4, 0))
    ttk.Label(sf, text="Opacité des bandeaux").grid(row=4, column=0, columnspan=2, sticky="w")
    ttk.Scale(sf, from_=0, to=100, variable=v_alpha, command=lambda v: refresh()).grid(
        row=4, column=2, columnspan=2, sticky="we")
    v_hh = tk.IntVar(value=int(style.get("head_h", 100)))
    v_bh = tk.IntVar(value=int(style.get("band_h", 100)))
    ttk.Label(sf, text="Hauteur du bandeau du haut").grid(row=5, column=0, columnspan=2, sticky="w")
    ttk.Scale(sf, from_=qsl.BAND_MIN, to=qsl.BAND_MAX, variable=v_hh, command=lambda v: refresh()).grid(
        row=5, column=2, columnspan=2, sticky="we")
    ttk.Label(sf, text="Hauteur du bandeau du bas").grid(row=6, column=0, columnspan=2, sticky="w")
    ttk.Scale(sf, from_=qsl.BAND_MIN, to=qsl.BAND_MAX, variable=v_bh, command=lambda v: refresh()).grid(
        row=6, column=2, columnspan=2, sticky="we")
    # cadres lumineux autour des textes, à la place des bandeaux
    v_frames = tk.BooleanVar(value=bool(style.get("frames")))
    v_glow = tk.IntVar(value=int(style.get("frame_glow", 60)))
    ttk.Checkbutton(sf, text="Cadres lumineux (à la place des bandeaux)", variable=v_frames,
                    command=lambda: refresh()).grid(row=7, column=0, columnspan=3, sticky="w", pady=(6, 0))
    fc = style.get("frame_color", "#ffc440")
    b = tk.Button(sf, text="    ", bg=fc, activebackground=fc, relief="ridge", width=3,
                  command=lambda: pick_color("frame_color", "Couleur des cadres"))
    b.grid(row=7, column=3, sticky="e", pady=(6, 0))
    swatches["frame_color"] = b
    ttk.Label(sf, text="Halo des cadres").grid(row=8, column=0, columnspan=2, sticky="w")
    ttk.Scale(sf, from_=0, to=100, variable=v_glow, command=lambda v: refresh()).grid(
        row=8, column=2, columnspan=2, sticky="we")
    fstyles = {"dore": "Doré (contour net)", "neon": "Néon (tube lumineux)"}
    v_fstyle = tk.StringVar(value=fstyles.get(style.get("frame_style"), fstyles["dore"]))
    ttk.Label(sf, text="Style des cadres").grid(row=9, column=0, columnspan=2, sticky="w")
    cbs = ttk.Combobox(sf, textvariable=v_fstyle, values=list(fstyles.values()), state="readonly", width=20)
    cbs.grid(row=9, column=2, columnspan=2, sticky="w", pady=2)
    cbs.bind("<<ComboboxSelected>>", lambda e: refresh())
    pf = ttk.Frame(sf)
    pf.grid(row=10, column=0, columnspan=4, sticky="w", pady=(2, 0))
    ttk.Label(pf, text="Couleurs néon").pack(side="left", padx=(0, 6))

    def preset(col):
        style["frame_color"] = col
        swatches["frame_color"].configure(bg=col, activebackground=col)
        v_frames.set(True)
        v_fstyle.set(fstyles["neon"])
        refresh()
    for name, col in qsl.NEON_COLORS.items():
        tk.Button(pf, text="  ", bg=col, activebackground=col, relief="ridge", width=2,
                  command=lambda c=col: preset(c)).pack(side="left", padx=1)

    def reset_style():
        style.update(qsl.DEFAULT_STYLE)
        style["pos"] = {}
        v_font.set(style["font"]); v_size.set(style["call_size"]); v_alpha.set(style["band_alpha"])
        v_hh.set(style["head_h"]); v_bh.set(style["band_h"])
        v_frames.set(style["frames"]); v_glow.set(style["frame_glow"])
        v_fstyle.set(fstyles["dore"])
        for k, sw in swatches.items():
            sw.configure(bg=style[k], activebackground=style[k])
        refresh()

    ttk.Button(sf, text="Style d'origine", command=reset_style).grid(row=11, column=0, columnspan=2,
                                                                    sticky="w", pady=(6, 0))

    def reset_pos():
        style["pos"] = {}
        refresh()
    ttk.Button(sf, text="Textes à leur place d'origine", command=reset_pos).grid(
        row=11, column=2, columnspan=2, sticky="w", pady=(6, 0))

    # ---- aperçu en direct (on y déplace les textes à la souris)
    pvf = ttk.Frame(win)
    pvf.grid(row=0, column=2, rowspan=9, padx=8, pady=8, sticky="n")
    pv = tk.Canvas(pvf, width=480, height=300, bg="#000", highlightthickness=0)
    pv.pack()
    ttk.Label(pvf, text="Glissez les textes à la souris pour les placer.").pack(anchor="w", pady=(4, 0))
    prev = {"job": None, "ph": None, "boxes": {}, "drag": None, "hover": None, "pw": 480, "ph_": 300}

    def preview_size():
        cw, ch = qsl.card_size(bg["img"])
        k = min(480 / cw, 300 / ch)
        return max(40, round(cw * k)), max(40, round(ch * k))

    def current_style():
        style.update(font=v_font.get(), call_size=int(v_size.get()), band_alpha=int(v_alpha.get()),
                     head_h=int(v_hh.get()), band_h=int(v_bh.get()), frames=bool(v_frames.get()),
                     frame_glow=int(v_glow.get()),
                     frame_style=next((k for k, v in fstyles.items() if v == v_fstyle.get()), "dore"))
        return dict(style)

    def build(boxes=None, size=None):
        return qsl.make_card(bg["img"], app.callsign() or "NOCALL", (app.conf.get("locator") or "").strip(),
                             fields["to"].get(), fields["freq"].get(), fields["report"].get(),
                             fields["msg"].get(), fields["utc"].get(), style=current_style(), boxes=boxes,
                             size=size)

    def draw():
        prev["job"] = None
        if not win.winfo_exists():
            return
        boxes = {}
        pw, ph = preview_size()
        prev["pw"], prev["ph_"] = pw, ph
        if int(pv.cget("width")) != pw or int(pv.cget("height")) != ph:
            pv.configure(width=pw, height=ph)
        im = build(boxes, size=(pw, ph))
        prev["boxes"] = boxes
        prev["ph"] = ImageTk.PhotoImage(im)
        pv.delete("all")
        pv.create_image(0, 0, image=prev["ph"], anchor="nw")
        frame()

    def frame():
        """Cadre jaune autour du texte survolé ou déplacé."""
        pv.delete("sel")
        k = (prev["drag"] or {}).get("key") or prev["hover"]
        bx = prev["boxes"].get(k)
        if bx:
            pv.create_rectangle(bx[0] - 3, bx[1] - 3, bx[2] + 3, bx[3] + 3,
                                outline="#ffd400", width=2, dash=(4, 2), tags="sel")

    def refresh(*_, delay=150):
        if prev["job"] is not None:
            win.after_cancel(prev["job"])
        prev["job"] = win.after(delay, draw)

    def hit(e):
        for k in reversed(qsl.BLOCKS):
            bx = prev["boxes"].get(k)
            if bx and bx[0] - 6 <= e.x <= bx[2] + 6 and bx[1] - 6 <= e.y <= bx[3] + 6:
                return k
        return None

    def on_move(e):
        if prev["drag"]:
            return
        k = hit(e)
        if k != prev["hover"]:
            prev["hover"] = k
            pv.configure(cursor="fleur" if k else "")
            frame()

    def on_press(e):
        k = hit(e)
        if k:
            dx, dy = (style.get("pos") or {}).get(k) or (0, 0)
            prev["drag"] = {"key": k, "x": e.x, "y": e.y, "dx": float(dx), "dy": float(dy)}

    def on_drag(e):
        g = prev["drag"]
        if not g:
            return
        pos = dict(style.get("pos") or {})
        pos[g["key"]] = [round(max(-1.0, min(1.0, g["dx"] + (e.x - g["x"]) / prev["pw"])), 4),
                         round(max(-1.0, min(1.0, g["dy"] + (e.y - g["y"]) / prev["ph_"])), 4)]
        style["pos"] = pos
        refresh(delay=30)

    def on_release(e):
        if prev["drag"]:
            prev["drag"] = None
            refresh(delay=10)

    pv.bind("<Motion>", on_move)
    pv.bind("<ButtonPress-1>", on_press)
    pv.bind("<B1-Motion>", on_drag)
    pv.bind("<ButtonRelease-1>", on_release)
    pv.bind("<Leave>", lambda e: (prev.update(hover=None), frame()) if not prev["drag"] else None)
    cbf.bind("<<ComboboxSelected>>", refresh)
    for v in fields.values():
        v.trace_add("write", refresh)

    def pick():
        p = filedialog.askopenfilename(parent=win, filetypes=[
            ("Images", "*.jpg *.jpeg *.png *.bmp *.webp *.gif *.tif *.tiff")])
        if p:
            try:
                with Image.open(p) as im:
                    bg["img"] = im.convert("RGB")
            except Exception as e:
                messagebox.showerror(APP, "Image illisible : %s" % e, parent=win)
                return
            lab_bg.configure(text="Fond : %s" % os.path.basename(p))
            refresh()

    def make():
        app.conf["qsl_freq"] = fields["freq"].get()
        card = build()
        app.conf["qsl_style"] = dict(style)            # gardé pour la prochaine carte
        app.save_conf()
        buf = io.BytesIO()
        card.save(buf, "JPEG", quality=92)
        app.src_bytes = buf.getvalue()
        app.src_img = card
        to = "".join(c for c in fields["to"].get().upper() if c.isalnum()) or "QSL"
        app.src_path = "QSL_%s.jpg" % to
        app._qsl_card, app._qsl_bg = card, bg["img"]  # fond gardé pour la carte suivante
        win.destroy()
        app._update_preview()
        app.tabs.set("TX")
        app.log("Carte QSL créée pour %s : prête à envoyer (bouton ÉMISSION)." % (fields["to"].get() or "—"))

    # ---- modèles de carte (fond + style + place des textes)
    mf = ttk.Frame(win)
    mf.grid(row=7, column=0, columnspan=2, sticky="we", padx=8, pady=(8, 0))
    ttk.Label(mf, text="Modèle").pack(side="left")
    v_model = tk.StringVar(value="")
    cbm = ttk.Combobox(mf, textvariable=v_model, state="readonly", width=18,
                       values=sorted(app.conf.get("qsl_models") or {}))
    cbm.pack(side="left", padx=4)
    models_dir = os.path.join(app.data_dir() if hasattr(app, "data_dir")      # 0.33 : dossier de TxPix
                              else os.path.join(os.path.expanduser("~"), "TxPix"), "qsl_modeles")

    def load_model(*_):
        m = (app.conf.get("qsl_models") or {}).get(v_model.get())
        if not m:
            return
        style.clear()
        style.update(qsl.DEFAULT_STYLE, **(m.get("style") or {}))
        v_font.set(style["font"]); v_size.set(int(style["call_size"])); v_alpha.set(int(style["band_alpha"]))
        v_hh.set(int(style.get("head_h", 100))); v_bh.set(int(style.get("band_h", 100)))
        v_frames.set(bool(style.get("frames"))); v_glow.set(int(style.get("frame_glow", 60)))
        v_fstyle.set(fstyles.get(style.get("frame_style"), fstyles["dore"]))
        for k, sw in swatches.items():
            sw.configure(bg=style[k], activebackground=style[k])
        p = m.get("bg")
        if p and os.path.exists(p):
            try:
                with Image.open(p) as im:
                    bg["img"] = im.convert("RGB")
                lab_bg.configure(text="Fond : %s" % v_model.get())
            except Exception:
                pass
        refresh(delay=10)

    def save_model():
        name = simpledialog.askstring(APP, "Nom du modèle :", parent=win, initialvalue=v_model.get())
        name = (name or "").strip()
        if not name:
            return
        models = dict(app.conf.get("qsl_models") or {})
        entry = {"style": current_style()}
        if bg["img"] is not None:
            safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)[:40] or "modele"
            try:
                os.makedirs(models_dir, exist_ok=True)
                path = os.path.join(models_dir, safe + ".png")
                im = bg["img"].convert("RGB")
                w, h = qsl.card_size(im)
                if im.size != (w, h) and max(im.size) > qsl.MAX_SIDE:
                    im = im.resize((w, h), Image.LANCZOS)
                im.save(path)
                entry["bg"] = path
            except OSError as e:
                messagebox.showerror(APP, str(e), parent=win)
                return
        models[name] = entry
        app.conf["qsl_models"] = models
        app.save_conf()
        cbm.configure(values=sorted(models))
        v_model.set(name)

    def del_model():
        name = v_model.get()
        models = dict(app.conf.get("qsl_models") or {})
        if name not in models or not messagebox.askyesno(APP, "Supprimer le modèle « %s » ?" % name, parent=win):
            return
        p = models.pop(name).get("bg")
        if p and os.path.exists(p) and p.startswith(models_dir) and \
                not any(m.get("bg") == p for m in models.values()):
            try:
                os.remove(p)
            except OSError:
                pass
        app.conf["qsl_models"] = models
        app.save_conf()
        cbm.configure(values=sorted(models))
        v_model.set("")

    cbm.bind("<<ComboboxSelected>>", load_model)
    ttk.Button(mf, text="Enregistrer le modèle…", command=save_model).pack(side="left", padx=4)
    ttk.Button(mf, text="Supprimer", command=del_model).pack(side="left", padx=4)

    bf = ttk.Frame(win)
    bf.grid(row=8, column=0, columnspan=2, pady=8)
    ttk.Button(bf, text="Choisir un fond…", command=pick).pack(side="left", padx=4)
    ttk.Button(bf, text="Créer la carte", command=make).pack(side="left", padx=4)
    refresh(delay=10)
    return win
