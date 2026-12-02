"""TxPix F4GOP - Image du correspondant, logo et bulles de texte sur l'image émise.

Repris d'HFImage F4GOP (mêmes fonctions, mêmes réglages, mêmes fenêtres) :
  - jusqu'à 8 images incrustées : images reçues des correspondants ou images du PC (logo PNG
    à fond transparent compris), placées à la souris, taille, forme, rotation, perspective ;
  - bulles de texte façon BD (parole, pensée, cri, cartouche, texte, néon, bandeau défilant),
    émoticônes Twemoji (CC-BY 4.0), émoticônes animées et bandeau défilant -> GIF animé.
Modules d'HFImage utilisés : trafic.py (incrustations), bubbles.py (bulles), imgfmt.py (GIF).
"""
import io
import json
import os
import re
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps, ImageTk

import bubbles
import trafic
from i18n import tr

APP = "TxPix"
PIP_MAX_N = 8
PIP_CORNERS = ("haut-droite", "haut-gauche", "bas-droite", "bas-gauche")
PIP_EDGES = ((0.5, 0.03), (0.5, 0.97), (0.03, 0.5), (0.97, 0.5))
PIP_KEEP_KEYS = ("path", "call", "snr", "local", "logo", "opa", "cap", "corner", "size", "pos", "scale",
                 "rot", "tilt", "shape")
PIP_LOCAL_TYPES = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff")
DEFAULT_PHRASES = ("Bonjour de {MOI}", "Bonsoir de {MOI}", "Merci pour l'image ! 73 de {MOI}",
                   "Image bien reçue 5/5", "Bon week-end à tous !", "{MOI} — {PRENOM} — {LOC}")
SAVED_BUBBLE_KEYS = ("text", "style", "size", "bg", "fg", "anim", "speed", "cx", "cy", "tx", "ty", "k")
SAVED_BUBBLES_MAX = 30
GIF_MAX_BYTES = 2_000_000

# réglages repris d'HFImage au premier lancement
HFIMAGE_KEYS = ("pip_on", "logo_on", "pip_report", "pip_corner", "pip_size", "pip_pos", "pip_scale", "pip_rot",
                "pip_tilt", "pip_shape", "pip_more", "pip_keep", "pip_local", "bub_phrases", "bub_saved",
                "bub_last", "bub_banner_cy", "opname")


def import_hfimage(conf, hc):
    """Copie une seule fois les réglages d'incrustation et de bulles d'HFImage."""
    if conf.get("deco_done"):
        return
    conf["deco_done"] = True
    for k in HFIMAGE_KEYS:
        if k in hc and k not in conf:
            conf[k] = hc[k]


class Deco:
    """Incrustations et bulles de l'image TX (état gardé par l'application)."""

    def __init__(self, app):
        self.app = app
        self.pips = []
        self.bubbles = []
        self.keep_bubbles = tk.BooleanVar(value=False)
        self._thumbs = {}
        self._photos = {}
        self._keep_load()

    @property
    def conf(self):
        return self.app.conf

    def save(self):
        self._keep_save()
        self.app.save_conf()

    # ------------------------------------------------------------ incrustations
    def caption(self, p):
        if p.get("cap"):
            return str(p["cap"])
        if p.get("local"):
            return ""
        rep = p.get("snr")
        cap = tr("de") + " %s" % (p.get("call") or "?")
        if rep is not None and self.conf.get("pip_report", True):
            cap += "  —  %+.0f dB" % rep
        return cap

    def slot_layout(self, i):
        if i == 0:
            return {"corner": self.conf.get("pip_corner", "haut-droite"), "size": self.conf.get("pip_size", "moyenne"),
                    "pos": self.conf.get("pip_pos"), "scale": self.conf.get("pip_scale"),
                    "rot": self.conf.get("pip_rot", 0), "tilt": self.conf.get("pip_tilt", 0),
                    "shape": self.conf.get("pip_shape", "rect")}
        more = self.conf.get("pip_more") or []
        if i - 1 < len(more) and isinstance(more[i - 1], dict):
            d = more[i - 1]
            return {"corner": d.get("corner", "haut-gauche"), "size": d.get("size", "petite"),
                    "pos": d.get("pos"), "scale": d.get("scale"), "rot": d.get("rot", 0), "tilt": d.get("tilt", 0),
                    "shape": d.get("shape", "rect")}
        others = self.pips[:i]
        used = {p.get("corner") for p in others if not p.get("pos")}
        corner = next((c for c in PIP_CORNERS if c not in used), None)
        if corner is None:
            taken = {tuple(round(float(v), 2) for v in p["pos"]) for p in others
                     if isinstance(p.get("pos"), (list, tuple)) and len(p["pos"]) == 2}
            pos = next((e for e in PIP_EDGES if e not in taken), PIP_EDGES[i % len(PIP_EDGES)])
            return {"corner": PIP_CORNERS[i % 4], "size": "petite", "pos": list(pos), "scale": None, "rot": 0,
                    "tilt": 0, "shape": "rect"}
        return {"corner": corner, "size": "petite", "pos": None, "scale": None, "rot": 0, "tilt": 0, "shape": "rect"}

    def _keep_load(self):
        """Au lancement : logos et images du PC incrustés à la dernière fermeture."""
        for d in self.conf.get("pip_keep") or []:
            if isinstance(d, dict) and d.get("path") and os.path.exists(str(d["path"])) \
                    and len(self.pips) < PIP_MAX_N:
                self.pips.append({k: d.get(k) for k in PIP_KEEP_KEYS if k in d})

    def _keep_save(self):
        self.conf["pip_keep"] = [{k: p.get(k) for k in PIP_KEEP_KEYS if k in p}
                                 for p in self.pips if p.get("local") or p.get("logo")]

    def save_layouts(self):
        for i, p in enumerate(self.pips):
            lay = {k: p.get(k) for k in ("corner", "size", "pos", "scale", "rot", "tilt", "shape")}
            if i == 0:
                self.conf.update(pip_corner=lay["corner"], pip_size=lay["size"], pip_pos=lay["pos"],
                                 pip_scale=lay["scale"], pip_rot=lay["rot"] or 0, pip_tilt=lay["tilt"] or 0,
                                 pip_shape=lay["shape"] or "rect")
            else:
                more = list(self.conf.get("pip_more") or [])
                while len(more) < i:
                    more.append({})
                more[i - 1] = lay
                self.conf["pip_more"] = more[:PIP_MAX_N - 1]
        self.conf["pip_more"] = (self.conf.get("pip_more") or [])[:max(0, len(self.pips) - 1)]

    def new_pip(self, cand, i=None):
        i = len(self.pips) if i is None else i
        if i >= len(PIP_CORNERS):
            for p in self.pips:
                if not p.get("pos") and not p.get("scale") and p.get("size") in ("moyenne", "grande"):
                    p["size"] = "petite"
        return dict(cand, **self.slot_layout(i))

    def thumb(self, path):
        if path not in self._thumbs:
            t = Image.open(path)
            try:
                t.seek(0)
            except (AttributeError, EOFError):
                pass
            t = ImageOps.exif_transpose(t)            # photo de téléphone « couchée » : remise droite
            t = t.convert("RGBA" if trafic.has_alpha(t) else "RGB")
            t.thumbnail((1600, 1600))
            self._thumbs[path] = t
            for k in [k for k in self._thumbs if k not in {p["path"] for p in self.pips} | {path}]:
                del self._thumbs[k]
        return self._thumbs[path]

    @staticmethod
    def mine(p):
        return bool(p.get("logo") or p.get("local"))

    def visible(self, p):
        if self.mine(p):
            return bool(self.conf.get("logo_on", True))
        return bool(self.conf.get("pip_on"))

    def shown(self):
        return [p for p in self.pips if self.visible(p)]

    def compose(self, base, all_=False):
        """base + images incrustées -> (image, [rectangle ou None par incrustation])."""
        im, rects = base, []
        for p in self.pips:
            if not all_ and not self.visible(p):
                rects.append(None)
                continue
            try:
                th = self.thumb(p["path"])
                cap = self.caption(p)
                logo = bool(p.get("logo"))
                shape = p.get("shape") or "rect"
                rects.append(trafic.pip_layout(im.size, th.size, "" if logo else cap, p.get("corner", "haut-droite"),
                                               p.get("size", "moyenne"), p.get("pos"), p.get("scale"), logo,
                                               shape)[:4])
                im = trafic.pip(im, th, cap, p.get("corner", "haut-droite"), p.get("size", "moyenne"),
                                p.get("pos"), p.get("scale"), p.get("rot") or 0, p.get("tilt") or 0,
                                logo, p.get("opa", 1.0), shape)
            except Exception as e:
                self.app.log("Image du correspondant illisible : %s" % e)
                rects.append(None)
        return im, rects

    def key(self):
        """Tout ce qui change l'image émise (pour le cache de préparation)."""
        return json.dumps([[{k: p.get(k) for k in PIP_KEEP_KEYS} for p in self.shown()],
                           [self.caption(p) for p in self.shown()], self.text_bubbles()], sort_keys=True)

    def text_bubbles(self):
        return [b for b in self.bubbles if (b.get("text") or "").strip()]

    def candidates(self, rx_dir):
        """Dernières images reçues et images du PC : [(libellé, {path, call, snr, local})]."""
        out = []
        for path in self.app._list_images(rx_dir)[:30]:
            name = os.path.basename(path)
            call = name.split("_")[0]
            snr = self.app.snr_of.get(name)
            lab = "%s  %s" % (call, time.strftime("%d/%m %H:%M", time.localtime(os.path.getmtime(path))))
            out.append((lab, {"path": path, "call": call, "snr": snr, "local": False}))
        for p in self.conf.get("pip_local") or []:
            if isinstance(p, str) and os.path.exists(p):
                out.append((self.local_label(p), {"path": p, "call": "", "snr": None, "local": True}))
        return out

    @staticmethod
    def local_label(path):
        return "📁 " + os.path.basename(path)

    def remember_local(self, path):
        lst = [p for p in (self.conf.get("pip_local") or []) if isinstance(p, str) and p != path]
        self.conf["pip_local"] = [path] + lst[:9]

    def set_pip(self, path, add=False):
        """Galerie : « Répondre avec cette image » (remplace) ou « Ajouter à mon image TX »."""
        name = os.path.basename(path)
        cand = {"path": path, "call": name.split("_")[0], "snr": self.app.snr_of.get(name)}
        if add and any(p["path"] == path for p in self.pips):
            pass
        elif add and len(self.pips) >= PIP_MAX_N:
            messagebox.showinfo(APP, tr("8 images au maximum dans l'image TX. Retirez-en une dans "
                                        "« Image du correspondant… »."))
            return
        elif add:
            self.pips.append(self.new_pip(cand))
        else:
            mine = [p for p in self.pips if self.mine(p)]            # logo gardé
            self.pips = [self.new_pip(cand, 0)] + mine[:PIP_MAX_N - 1]
        self.conf["pip_on"] = True
        self.app.v_pipon.set(True)
        self.save()
        self.app.tabs.set("TX")
        if self.app.src_img is None:
            messagebox.showinfo(APP, "Ouvrez maintenant votre image : celle du correspondant y sera incrustée.")
        self.app._update_preview()

    def new_image(self):
        """Nouvelle image : bulles effacées, sauf « Garder les bulles pour les images suivantes »."""
        if not self.keep_bubbles.get():
            self.bubbles = []

    # ------------------------------------------------------------ phrases et bulles enregistrées
    def phrases(self):
        lst = self.conf.get("bub_phrases")
        if isinstance(lst, list):
            return [str(p) for p in lst if str(p).strip()]
        return [tr(p) for p in DEFAULT_PHRASES]

    def saved_bubbles(self):
        lst = self.conf.get("bub_saved")
        if not isinstance(lst, list):
            return []
        return [d for d in lst if isinstance(d, dict) and str(d.get("text") or "").strip()]

    def save_bubble(self, b):
        if not b or not str(b.get("text") or "").strip():
            return False
        d = {k: b[k] for k in SAVED_BUBBLE_KEYS if k in b}
        lst = [x for x in self.saved_bubbles()
               if not (x.get("text") == d["text"] and x.get("style", "parole") == d.get("style", "parole"))]
        self.conf["bub_saved"] = (lst + [d])[-SAVED_BUBBLES_MAX:]
        self.save()
        self.app.log(tr("Bulle enregistrée (texte, style, couleurs et place) :") + " " + d["text"].replace("\n", " "))
        return True

    def saved_bubble_new(self, d):
        b = bubbles.new(self.phrase_fill(d.get("text", "")))
        b.update({k: d[k] for k in SAVED_BUBBLE_KEYS if k in d and k != "text"})
        return b

    def saved_bubble_label(self, d):
        lab = "★ " + self.phrase_fill(d.get("text", "")).replace("\n", " ")
        return lab if len(lab) <= 50 else lab[:48] + "…"

    def phrase_fill(self, p):
        call = self.app.callsign() or ""
        name = str(self.conf.get("opname") or "")
        loc = str(self.conf.get("locator") or "").strip().upper()
        out = str(p)
        for keys, val in ((("{MOI}", "{CALL}"), call), (("{PRENOM}", "{NAME}"), name), (("{LOC}",), loc)):
            for k in keys:
                out = out.replace(k, val).replace(k.lower(), val)
        if "—" in out:
            out = " — ".join(x.strip() for x in out.split("—") if x.strip())
        return re.sub(r"  +", " ", out).strip()

    def banner_cy(self):
        try:
            return min(1.0, max(0.0, float(self.conf.get("bub_banner_cy", 0.9))))
        except (TypeError, ValueError):
            return 0.9

    def remember_banner(self):
        ban = [b for b in self.bubbles if b.get("style") == "bandeau" and (b.get("text") or "").strip()]
        if ban:
            self.conf["bub_banner_cy"] = round(float(ban[-1].get("cy", 0.9)), 4)

    def phrases_edit(self, parent):
        w = tk.Toplevel(parent)
        w.title(tr("Phrases des bulles"))
        w.transient(parent)
        f = ttk.Frame(w, padding=10)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text=tr("Une phrase par ligne. {MOI} = votre indicatif, {PRENOM} = votre prénom, "
                             "{LOC} = votre locator."), wraplength=420, justify="left").pack(anchor="w")
        t = tk.Text(f, width=48, height=12, font=("TkDefaultFont", 10), wrap="none")
        t.pack(fill="both", expand=True, pady=6)
        t.insert("1.0", "\n".join(self.phrases()))
        saved = list(self.saved_bubbles())
        ttk.Label(f, text=tr("Bulles enregistrées (texte, style, couleurs et place) :")).pack(anchor="w")
        sf = ttk.Frame(f)
        sf.pack(fill="x", pady=(2, 6))
        lb = tk.Listbox(sf, height=5, font=("TkDefaultFont", 10), exportselection=False)
        lb.pack(side="left", fill="x", expand=True)
        for d in saved:
            lb.insert("end", self.saved_bubble_label(d))

        def remove_saved():
            i = lb.curselection()
            if i:
                del saved[i[0]]
                lb.delete(i[0])
        ttk.Button(sf, text=tr("Retirer"), command=remove_saved).pack(side="left", padx=(6, 0), anchor="n")
        bf = ttk.Frame(f)
        bf.pack(fill="x")

        def save():
            self.conf["bub_phrases"] = [x.strip() for x in t.get("1.0", "end").splitlines() if x.strip()]
            self.conf["bub_saved"] = saved
            self.save()
            w.destroy()

        def reset():
            t.delete("1.0", "end")
            t.insert("1.0", "\n".join(tr(p) for p in DEFAULT_PHRASES))
        ttk.Button(bf, text=tr("Liste de départ"), command=reset).pack(side="left")
        ttk.Button(bf, text="OK", command=save).pack(side="right")
        ttk.Button(bf, text=tr("Annuler"), command=w.destroy).pack(side="right", padx=6)

    # ------------------------------------------------------------ fenêtre « Bulles de texte »
    def bubble_dialog(self):
        app = self.app
        w = getattr(self, "_bub_win", None)
        if w is not None and w.winfo_exists():
            w.lift()
            return
        if app.src_img is None:
            messagebox.showinfo(APP, "Ouvrez d'abord une image (bouton « Image… »).")
            return
        app._style_ttk()
        w = self._bub_win = tk.Toplevel(app)
        w.title(tr("Bulles de texte"))
        w.transient(app)
        f = ttk.Frame(w, padding=10)
        f.pack(fill="both", expand=True)
        styles = {"parole": tr("Parole"), "pensée": tr("Pensée"), "cri": tr("Cri"), "cartouche": tr("Cartouche"),
                  "texte": tr("Texte seul (sans bulle)"), "néon": tr("Néon (texte lumineux)"),
                  "bandeau": tr("Bandeau défilant")}
        speeds = {"lente": tr("Lente"), "moyenne": tr("Moyenne"), "rapide": tr("Rapide")}
        sizes = {"petite": tr("Petite"), "moyenne": tr("Moyenne"), "grande": tr("Grande")}
        sel = [len(self.bubbles) - 1 if self.bubbles else None]
        geo = {}
        busy = [False]

        left = ttk.Frame(f)
        left.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        ttk.Label(left, text="Bulles").pack(anchor="w")
        lb = tk.Listbox(left, height=5, width=30, exportselection=False)
        lb.pack(fill="x")
        bb = ttk.Frame(left)
        bb.pack(fill="x", pady=(4, 8))
        tf = ttk.Frame(left)
        tf.pack(fill="x")
        ttk.Label(tf, text="Texte").pack(side="left")
        mb = ttk.Menubutton(tf, text=tr("Phrases") + " ▾")
        mb.pack(side="right")
        pmenu = tk.Menu(mb, tearoff=0)
        mb["menu"] = pmenu
        txt = tk.Text(left, width=30, height=4, wrap="word", font=("TkDefaultFont", 10))
        txt.pack(fill="x")

        def use_phrase(p):
            if cur() is None:
                add()
            txt.delete("1.0", "end")
            txt.insert("1.0", self.phrase_fill(p))
            txt.focus_set()

        def save_phrase():
            t = txt.get("1.0", "end").strip()
            if not t:
                return
            lst = self.phrases()
            if t not in lst:
                self.conf["bub_phrases"] = lst + [t]
                self.save()
                app.log(tr("Phrase enregistrée pour les bulles :") + " %s" % t)

        def use_saved(d):
            b, nb = cur(), self.saved_bubble_new(d)
            fresh = tr("73 de") + " %s !" % (app.callsign() or "F4GOP")
            if b is not None and (txt.get("1.0", "end").strip() in ("", fresh)):
                self.bubbles[sel[0]] = nb
            else:
                self.bubbles.append(nb)
                sel[0] = len(self.bubbles) - 1
            refresh_list()
            load_fields()
            preview()

        def save_bubble():
            b = cur()
            if b is not None:
                b["text"] = txt.get("1.0", "end").rstrip("\n")
                self.save_bubble(b)

        def fill_menu():
            pmenu.delete(0, "end")
            saved = self.saved_bubbles()
            for d in saved:
                pmenu.add_command(label=self.saved_bubble_label(d), command=lambda d=d: use_saved(d))
            if saved:
                pmenu.add_separator()
            for p in self.phrases():
                label = self.phrase_fill(p).replace("\n", " ")
                pmenu.add_command(label=label if len(label) <= 50 else label[:48] + "…",
                                  command=lambda p=p: use_phrase(p))
            pmenu.add_separator()
            pmenu.add_command(label=tr("Enregistrer cette phrase"), command=save_phrase)
            pmenu.add_command(label=tr("Enregistrer cette bulle (avec son style)"), command=save_bubble,
                              state="normal" if cur() is not None else "disabled")
            pmenu.add_command(label=tr("Modifier la liste…"), command=lambda: self.phrases_edit(w))
        pmenu.configure(postcommand=fill_menu)
        emo = tk.Frame(left)
        emo.pack(anchor="w", pady=(4, 0))
        geo["emo"] = []
        for k, ch in enumerate(bubbles.EMOJI):
            im = bubbles.emoji_image(ch, 22)
            if im is None:
                continue
            ph = ImageTk.PhotoImage(im)
            geo["emo"].append(ph)
            btn = tk.Button(emo, image=ph, relief="flat", bd=0, padx=1, pady=1, cursor="hand2",
                            command=lambda c=ch: (txt.insert("insert", (" " if txt.get("insert-1c", "insert")
                                                                        not in ("", " ", "\n") else "") + c),
                                                  txt.focus_set()))
            btn.grid(row=k // 10, column=k % 10)
        v_anim = tk.BooleanVar(value=False)
        ttk.Checkbutton(left, text="Émoticônes animées (GIF animé)", variable=v_anim,
                        command=lambda: changed()).pack(anchor="w", pady=(4, 0))
        ttk.Label(left, text="Style").pack(anchor="w", pady=(6, 0))
        v_style = tk.StringVar()
        ttk.Combobox(left, textvariable=v_style, values=list(styles.values()), state="readonly",
                     width=16).pack(anchor="w")
        ttk.Label(left, text="Vitesse du défilement").pack(anchor="w", pady=(6, 0))
        v_speed = tk.StringVar(value=speeds["moyenne"])
        cb_speed = ttk.Combobox(left, textvariable=v_speed, values=list(speeds.values()), state="readonly", width=16)
        cb_speed.pack(anchor="w")
        ttk.Label(left, text="Taille du texte").pack(anchor="w", pady=(6, 0))
        v_size = tk.StringVar()
        ttk.Combobox(left, textvariable=v_size, values=list(sizes.values()), state="readonly",
                     width=16).pack(anchor="w")
        cf = ttk.Frame(left)
        cf.pack(anchor="w", pady=(8, 0))
        sw_bg = tk.Label(cf, width=3, relief="solid", bd=1)
        sw_fg = tk.Label(cf, width=3, relief="solid", bd=1)
        ttk.Label(left, text="Glissez la bulle à la souris ; le rond rouge est la pointe.",
                  wraplength=190, justify="left").pack(anchor="w", pady=(10, 0))
        ttk.Label(left, text="Le bandeau se glisse vers le haut ou vers le bas : placez-le où vous voulez.",
                  wraplength=190, justify="left").pack(anchor="w", pady=(4, 0))

        cv = tk.Canvas(f, width=640, height=480, bg="#222", highlightthickness=0)
        cv.grid(row=0, column=1)

        def cur():
            i = sel[0]
            return self.bubbles[i] if i is not None and 0 <= i < len(self.bubbles) else None

        def base_small():
            im = app.tx_base() or app.src_img
            k = min(640 / im.width, 480 / im.height)
            size = (max(1, int(im.width * k)), max(1, int(im.height * k)))
            if geo.get("src") is not im or geo.get("size") != size:
                geo.update(src=im, size=size, small=im.convert("RGB").resize(size, Image.LANCZOS),
                           off=((640 - size[0]) // 2, (480 - size[1]) // 2))
            return geo["small"]

        def preview():
            small = base_small()
            ck = geo.get("clock") if bubbles.has_anim(self.bubbles) else None
            pic = bubbles.draw(small, self.bubbles, clock_ms=ck)
            geo["ph"] = ImageTk.PhotoImage(pic)
            cv.delete("all")
            ox, oy = geo["off"]
            cv.create_image(ox, oy, image=geo["ph"], anchor="nw")
            b = cur()
            if b is not None and (b.get("text") or "").strip():
                W, H = geo["size"]
                g = bubbles.layout(W, H, b)
                x0, y0, x1, y1 = g["box"]
                cv.create_rectangle(ox + x0, oy + y0, ox + x1, oy + y1, outline="#ffd400", dash=(4, 3))
                if b.get("style") not in bubbles.NO_TAIL:
                    tx, ty = ox + b["tx"] * W, oy + b["ty"] * H
                    cv.create_oval(tx - 6, ty - 6, tx + 6, ty + 6, fill="#e02020", outline="white")

        def refresh_list():
            lb.delete(0, "end")
            for b in self.bubbles:
                t = " ".join((b.get("text") or "").split()) or tr("(vide)")
                lb.insert("end", t if len(t) <= 30 else t[:28] + "…")
            if sel[0] is not None and sel[0] < len(self.bubbles):
                lb.selection_clear(0, "end")
                lb.selection_set(sel[0])

        def load_fields():
            b = cur()
            busy[0] = True
            txt.delete("1.0", "end")
            if b is not None:
                txt.insert("1.0", b.get("text", ""))
                v_style.set(styles.get(b.get("style"), styles["parole"]))
                v_size.set(sizes.get(b.get("size"), sizes["moyenne"]))
                sw_bg.configure(bg=b.get("bg", "#ffffff"))
                sw_fg.configure(bg=b.get("fg", "#000000"))
                v_anim.set(bool(b.get("anim")))
                v_speed.set(speeds.get(b.get("speed"), speeds["moyenne"]))
            cb_speed.configure(state="readonly" if b is not None and b.get("style") == "bandeau" else "disabled")
            busy[0] = False

        def changed(*_):
            if busy[0]:
                return
            b = cur()
            if b is None:
                return
            b["text"] = txt.get("1.0", "end").rstrip("\n")
            old_style = b.get("style")
            b["style"] = next((k for k, v in styles.items() if v == v_style.get()), "parole")
            if b["style"] == "texte" and old_style != "texte" and b.get("bg", "#ffffff").lower() == "#ffffff" \
                    and b.get("fg", "#000000").lower() == "#000000":
                b["fg"], b["bg"] = "#ffffff", "#000000"
                sw_bg.configure(bg=b["bg"])
                sw_fg.configure(bg=b["fg"])
            if b["style"] == "néon" and old_style != "néon" and b.get("fg", "#000000").lower() in ("#000000", "#ffffff"):
                b["fg"] = "#ff3ec8"
                sw_fg.configure(bg=b["fg"])
            if b["style"] == "bandeau" and old_style != "bandeau":
                b["cy"] = self.banner_cy()
                if b.get("bg", "#ffffff").lower() in ("#ffffff", "#000000"):
                    b["bg"], b["fg"] = "#0a1432", "#ffd75a"
                    sw_bg.configure(bg=b["bg"])
                    sw_fg.configure(bg=b["fg"])
            b["speed"] = next((k for k, v in speeds.items() if v == v_speed.get()), "moyenne")
            cb_speed.configure(state="readonly" if b["style"] == "bandeau" else "disabled")
            b["size"] = next((k for k, v in sizes.items() if v == v_size.get()), "moyenne")
            b["anim"] = bool(v_anim.get())
            refresh_list()
            preview()

        def add():
            n = len(self.bubbles)
            b = bubbles.new(tr("73 de") + " %s !" % (app.callsign() or "F4GOP"),
                            cy=0.2 + 0.18 * (n % 4), cx=0.3 + 0.2 * (n % 2))
            last = cur() or self.conf.get("bub_last") or {}
            b.update({k: last[k] for k in ("style", "size", "bg", "fg", "anim", "speed") if k in last})
            if b.get("style") == "bandeau":
                b["cy"] = self.banner_cy()
            self.bubbles.append(b)
            sel[0] = len(self.bubbles) - 1
            refresh_list()
            load_fields()
            preview()
            txt.focus_set()
            txt.tag_add("sel", "1.0", "end")

        def remove():
            if cur() is None:
                return
            del self.bubbles[sel[0]]
            sel[0] = (len(self.bubbles) - 1) if self.bubbles else None
            refresh_list()
            load_fields()
            preview()

        def pick(which):
            from tkinter import colorchooser
            b = cur()
            if b is None:
                return
            c = colorchooser.askcolor(color=b.get(which), parent=w)[1]
            if c:
                b[which] = c
                load_fields()
                preview()

        ttk.Button(bb, text="Ajouter", command=add).pack(side="left")
        ttk.Button(bb, text="Supprimer", command=remove).pack(side="left", padx=4)
        ttk.Label(cf, text="Fond").pack(side="left")
        sw_bg.pack(side="left", padx=(4, 12))
        ttk.Label(cf, text="Texte").pack(side="left")
        sw_fg.pack(side="left", padx=4)
        sw_bg.bind("<Button-1>", lambda e: pick("bg"))
        sw_fg.bind("<Button-1>", lambda e: pick("fg"))

        def to_frac(e):
            ox, oy = geo["off"]
            W, H = geo["size"]
            return min(1.0, max(0.0, (e.x - ox) / W)), min(1.0, max(0.0, (e.y - oy) / H))

        def press(e):
            if "size" not in geo:
                return
            ox, oy = geo["off"]
            W, H = geo["size"]
            h = bubbles.hit(W, H, self.bubbles, e.x - ox, e.y - oy, grab=10)
            if h is None:
                geo.pop("grab", None)
                return
            sel[0], part = h
            refresh_list()
            load_fields()
            b = cur()
            fx, fy = to_frac(e)
            geo["grab"] = (part, fx - (b["tx"] if part == "pointe" else b["cx"]),
                           fy - (b["ty"] if part == "pointe" else b["cy"]))
            preview()

        def drag(e):
            g = geo.get("grab")
            b = cur()
            if not g or b is None:
                return
            fx, fy = to_frac(e)
            if g[0] == "pointe":
                b["tx"], b["ty"] = fx - g[1], fy - g[2]
            else:
                nx, ny = fx - g[1], fy - g[2]
                b["tx"] += nx - b["cx"]
                b["ty"] += ny - b["cy"]
                b["cx"], b["cy"] = nx, ny
            preview()

        def right(e):
            ox, oy = geo.get("off", (0, 0))
            W, H = geo.get("size", (1, 1))
            h = bubbles.hit(W, H, self.bubbles, e.x - ox, e.y - oy)
            if h is not None:
                sel[0] = h[0]
                remove()

        cv.bind("<ButtonPress-1>", press)
        cv.bind("<B1-Motion>", drag)
        cv.bind("<ButtonRelease-1>", lambda e: geo.pop("grab", None))
        cv.bind("<Button-3>", right)
        lb.bind("<<ListboxSelect>>", lambda e: (sel.__setitem__(0, lb.curselection()[0]) if lb.curselection()
                                                else None, load_fields(), preview()))
        txt.bind("<<Modified>>", lambda e: (txt.edit_modified(False), changed()))
        v_style.trace_add("write", changed)
        v_size.trace_add("write", changed)
        v_speed.trace_add("write", changed)

        def close():
            self.bubbles[:] = [b for b in self.bubbles if (b.get("text") or "").strip()]
            if self.bubbles:
                last = self.bubbles[-1]
                self.conf["bub_last"] = {k: last[k] for k in ("style", "size", "bg", "fg", "anim", "speed")
                                         if k in last}
                self.remember_banner()
                self.save()
            w.destroy()
            app._update_preview()

        bot = ttk.Frame(f)
        bot.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Button(bot, text="Tout effacer", command=lambda: (self.bubbles.clear(), sel.__setitem__(0, None),
                                                              refresh_list(), load_fields(), preview())
                   ).pack(side="left")
        ttk.Checkbutton(bot, text="Garder les bulles pour les images suivantes",
                        variable=self.keep_bubbles).pack(side="left", padx=(12, 0))
        ttk.Button(bot, text="OK", command=close).pack(side="right")
        w.protocol("WM_DELETE_WINDOW", close)
        if not self.bubbles:
            add()
        else:
            refresh_list()
            load_fields()
            preview()

        def tick(k=0):
            if not w.winfo_exists():
                return
            if bubbles.has_anim(self.bubbles) and not geo.get("grab"):
                geo["clock"] = k * bubbles.ANIM_MS
                preview()
            w.after(bubbles.ANIM_MS, tick, k + 1)
        tick()

    # ------------------------------------------------------------ fenêtre « Image du correspondant »
    def pip_dialog(self, rx_dir):
        app = self.app
        w = getattr(self, "_pip_win", None)
        if w is not None and w.winfo_exists():
            w.lift()
            return
        app._style_ttk()
        w = self._pip_win = tk.Toplevel(app)
        w.title("Image du correspondant")
        w.transient(app)
        w.resizable(False, False)
        f = ttk.Frame(w, padding=12)
        f.pack(fill="both", expand=True)
        cands = self.candidates(rx_dir)
        known = {p["path"] for _, p in cands}
        for p in self.pips:
            if p["path"] not in known and os.path.exists(p["path"]):
                lab = (self.local_label(p["path"]) if p.get("local")
                       else "%s  (%s)" % (p.get("call") or "?", os.path.basename(p["path"])))
                cands.append((lab, dict({k: p.get(k) for k in ("path", "call", "snr")}, local=bool(p.get("local")))))
        labels = [c[0] for c in cands]
        if not self.pips and cands and not cands[0][1].get("local"):
            self.pips = [self.new_pip(cands[0][1], 0)]
        corners = {"haut-droite": tr("En haut à droite"), "haut-gauche": tr("En haut à gauche"),
                   "bas-droite": tr("En bas à droite"), "bas-gauche": tr("En bas à gauche"),
                   "libre": tr("Libre (à la souris)")}
        sizes = {"petite": tr("Petite"), "moyenne": tr("Moyenne"), "grande": tr("Grande"),
                 "libre": tr("Libre (molette)")}
        v_img, v_c, v_s = tk.StringVar(), tk.StringVar(), tk.StringVar()
        v_rep = tk.BooleanVar(value=bool(self.conf.get("pip_report", True)))
        v_on = tk.BooleanVar(value=bool(self.conf.get("pip_on")))
        sel = [0]
        busy = [False]
        geo = {}

        ttk.Checkbutton(f, text="Incruster les images des correspondants dans mon image", variable=v_on).grid(
            row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(f, text="Images incrustées").grid(row=1, column=0, sticky="nw", pady=2)
        lf = ttk.Frame(f)
        lf.grid(row=1, column=1, sticky="w", padx=6, pady=2)
        lb = tk.Listbox(lf, height=PIP_MAX_N, width=36, exportselection=False, activestyle="none")
        lb.pack(side="left")
        bf = ttk.Frame(lf)
        bf.pack(side="left", padx=(6, 0), anchor="n")
        b_add = ttk.Button(bf, text="Ajouter une image", command=lambda: add())
        b_add.pack(fill="x")
        b_del = ttk.Button(bf, text="Retirer", command=lambda: remove())
        b_del.pack(fill="x", pady=(4, 0))
        b_pc = ttk.Button(bf, text="Image du PC…", command=lambda: add_pc())
        b_pc.pack(fill="x", pady=(4, 0))
        ttk.Label(f, text="Image reçue").grid(row=2, column=0, sticky="w", pady=2)
        cb_img = ttk.Combobox(f, textvariable=v_img, values=labels, width=34, state="readonly")
        cb_img.grid(row=2, column=1, sticky="w", padx=6)
        ttk.Label(f, text="Position").grid(row=3, column=0, sticky="w", pady=2)
        cb_c = ttk.Combobox(f, textvariable=v_c, values=list(corners.values()), width=20, state="readonly")
        cb_c.grid(row=3, column=1, sticky="w", padx=6)
        ttk.Label(f, text="Taille").grid(row=4, column=0, sticky="w", pady=2)
        sz_f = ttk.Frame(f)
        sz_f.grid(row=4, column=1, sticky="w", padx=6)
        cb_s = ttk.Combobox(sz_f, textvariable=v_s, values=list(sizes.values()), width=18, state="readonly")
        cb_s.pack(side="left")
        shapes = {"rect": tr("Rectangle"), "arrondi": tr("Coins arrondis"), "rond": tr("Rond"), "ovale": tr("Ovale")}
        v_shape = tk.StringVar(value=shapes["rect"])
        ttk.Label(sz_f, text="Forme").pack(side="left", padx=(12, 4))
        cb_shape = ttk.Combobox(sz_f, textvariable=v_shape, values=list(shapes.values()), width=14, state="readonly")
        cb_shape.pack(side="left")
        ttk.Checkbutton(f, text="Afficher le report (dB)", variable=v_rep).grid(row=5, column=1, sticky="w", padx=6)
        v_cap = tk.StringVar()
        ttk.Label(f, text="Légende").grid(row=6, column=0, sticky="w", pady=2)
        cf_ = ttk.Frame(f)
        cf_.grid(row=6, column=1, sticky="w", padx=6)
        e_cap = ttk.Entry(cf_, textvariable=v_cap, width=30)
        e_cap.pack(side="left")
        ttk.Label(cf_, text="(vide : automatique)").pack(side="left", padx=4)
        v_rot, v_tilt = tk.DoubleVar(value=0), tk.DoubleVar(value=0)
        v_logo, v_opa = tk.BooleanVar(value=False), tk.DoubleVar(value=100)
        lgf = ttk.Frame(f)
        lgf.grid(row=7, column=1, sticky="w", padx=6)
        ck_logo = ttk.Checkbutton(lgf, text="Logo (sans cadre, transparence gardée)", variable=v_logo)
        ck_logo.pack(side="left")
        ttk.Label(lgf, text="Opacité").pack(side="left", padx=(12, 4))
        sc_opa = ttk.Scale(lgf, from_=20, to=100, variable=v_opa, length=110)
        sc_opa.pack(side="left")
        lb_opa = ttk.Label(lgf, text="100 %", width=6)
        lb_opa.pack(side="left", padx=4)
        ttk.Label(f, text="Rotation").grid(row=8, column=0, sticky="w", pady=2)
        rf = ttk.Frame(f)
        rf.grid(row=8, column=1, sticky="w", padx=6)
        sc_rot = ttk.Scale(rf, from_=-trafic.PIP_ROT_MAX, to=trafic.PIP_ROT_MAX, variable=v_rot, length=200)
        sc_rot.pack(side="left")
        lb_rot = ttk.Label(rf, text="0°", width=5)
        lb_rot.pack(side="left", padx=4)
        ttk.Button(rf, text="Remettre droit", command=lambda: straight()).pack(side="left", padx=(6, 0))
        ttk.Label(f, text="Perspective").grid(row=9, column=0, sticky="w", pady=2)
        tf_ = ttk.Frame(f)
        tf_.grid(row=9, column=1, sticky="w", padx=6)
        sc_tilt = ttk.Scale(tf_, from_=-100, to=100, variable=v_tilt, length=200)
        sc_tilt.pack(side="left")
        lb_tilt = ttk.Label(tf_, text="0", width=5)
        lb_tilt.pack(side="left", padx=4)
        cv = tk.Canvas(f, bg="black", width=480, height=360, highlightthickness=0, cursor="fleur")
        cv.grid(row=10, column=0, columnspan=2, pady=(10, 0))
        ttk.Label(f, text="Souris : cliquez sur une image pour la choisir, faites-la glisser pour la placer, "
                          "molette pour l'agrandir ou la réduire, Maj + molette pour la tourner.",
                  wraplength=480, justify="left").grid(row=11, column=0, columnspan=2, sticky="w", pady=(4, 0))

        def label_of(p):
            return next((l for l, c in cands if c["path"] == p["path"]), p.get("call") or "?")

        def refresh_list():
            busy[0] = True
            try:
                lb.delete(0, "end")
                for i, p in enumerate(self.pips, 1):
                    lb.insert("end", "%d.  %s" % (i, label_of(p)))
                if self.pips:
                    sel[0] = min(sel[0], len(self.pips) - 1)
                    lb.selection_clear(0, "end")
                    lb.selection_set(sel[0])
                    p = self.pips[sel[0]]
                    v_img.set(label_of(p))
                    v_c.set(corners["libre"] if p.get("pos") else corners.get(p.get("corner"), corners["haut-droite"]))
                    v_s.set(sizes["libre"] if p.get("scale") else sizes.get(p.get("size"), sizes["moyenne"]))
                    v_cap.set(p.get("cap") or "")
                    v_shape.set(shapes.get(p.get("shape") or "rect", shapes["rect"]))
                    v_logo.set(bool(p.get("logo")))
                    v_opa.set(round(float(p.get("opa", 1.0)) * 100))
                    v_rot.set(float(p.get("rot") or 0))
                    v_tilt.set(round(float(p.get("tilt") or 0) * 100))
                lb_opa.configure(text="%d %%" % round(v_opa.get()))
                ck_logo.state(["!disabled"] if self.pips else ["disabled"])
                sc_opa.state(["!disabled"] if self.pips and v_logo.get() else ["disabled"])
                lb_rot.configure(text="%+d°" % round(v_rot.get()) if round(v_rot.get()) else "0°")
                lb_tilt.configure(text="%+d" % round(v_tilt.get()) if round(v_tilt.get()) else "0")
                for s_ in (sc_rot, sc_tilt):
                    s_.state(["!disabled"] if self.pips else ["disabled"])
                st = "readonly" if self.pips else "disabled"
                for c in (cb_img, cb_c, cb_s, cb_shape):
                    c.configure(state=st)
                e_cap.state(["!disabled"] if self.pips else ["disabled"])
                b_pc.state(["!disabled"] if len(self.pips) < PIP_MAX_N else ["disabled"])
                cb_img.configure(values=labels)
                b_add.state(["!disabled"] if len(self.pips) < PIP_MAX_N and cands else ["disabled"])
                b_del.state(["!disabled"] if self.pips else ["disabled"])
            finally:
                busy[0] = False

        def store():
            self.conf.update(pip_on=bool(v_on.get()), pip_report=bool(v_rep.get()))
            if self.pips:
                p = self.pips[sel[0]]
                if v_img.get() in labels:
                    p.update(cands[labels.index(v_img.get())][1])
                p["cap"] = v_cap.get().strip() or None
                p["shape"] = next((k for k, n in shapes.items() if n == v_shape.get()), "rect")
                p["logo"] = bool(v_logo.get())
                p["opa"] = round(v_opa.get()) / 100
                lb_opa.configure(text="%d %%" % round(v_opa.get()))
                sc_opa.state(["!disabled"] if p["logo"] else ["disabled"])
                ck = next((k for k, n in corners.items() if n == v_c.get()), "haut-droite")
                sk = next((k for k, n in sizes.items() if n == v_s.get()), "moyenne")
                if ck == "libre":
                    if not p.get("pos"):
                        p["pos"] = [1.0, 0.0]
                else:
                    p["corner"], p["pos"] = ck, None
                if sk == "libre":
                    if not p.get("scale"):
                        p["scale"] = trafic.PIP_SCALE.get(p.get("size", "moyenne"), 0.34)
                else:
                    p["size"], p["scale"] = sk, None
                p["rot"] = int(round(v_rot.get()))
                p["tilt"] = round(v_tilt.get()) / 100
                lb_rot.configure(text="%+d°" % p["rot"] if p["rot"] else "0°")
                lb_tilt.configure(text="%+d" % round(p["tilt"] * 100) if p["tilt"] else "0")
                self.save_layouts()
            app.v_pipon.set(bool(v_on.get()))
            self.save()

        def preview(*_):
            if busy[0]:
                return
            store()
            real = app.src_img
            if real is None:
                real = geo.setdefault("blank", Image.new("RGB", (640, 480), (40, 90, 140)))
            if geo.get("src_id") != id(real):
                small = real.convert("RGB")
                small.thumbnail((960, 720))
                geo["src_id"], geo["small"] = id(real), small
            im, geo["rects"] = self.compose(geo["small"], all_=True)
            geo["size"] = im.size
            im = im.copy()
            im.thumbnail((480, 360))
            k = geo["k"] = im.width / geo["size"][0]
            ox, oy = geo["off"] = ((480 - im.width) // 2, (360 - im.height) // 2)
            self._photos["pip"] = ImageTk.PhotoImage(im)
            cv.delete("all")
            cv.create_image(ox, oy, image=self._photos["pip"], anchor="nw")
            r = cur_rect()
            if r and len(self.pips) > 1:
                x, y, W, H = r
                cv.create_rectangle(ox + x * k - 2, oy + y * k - 2, ox + (x + W) * k + 1, oy + (y + H) * k + 1,
                                    outline="#ffcc00", width=2, dash=(4, 2))

        def select(i):
            if 0 <= i < len(self.pips) and i != sel[0]:
                sel[0] = i
                refresh_list()
                preview()

        def add():
            if len(self.pips) >= PIP_MAX_N or not cands:
                return
            used = {p["path"] for p in self.pips}
            cand = next((c for _, c in cands if c["path"] not in used), cands[0][1])
            self.pips.append(self.new_pip(cand))
            sel[0] = len(self.pips) - 1
            if not cand.get("local"):
                v_on.set(True)
            refresh_list()
            preview()

        def add_pc():
            if len(self.pips) >= PIP_MAX_N:
                messagebox.showinfo(APP, tr("8 images au maximum dans l'image TX. Retirez-en une dans "
                                            "« Image du correspondant… »."), parent=w)
                return
            types = " ".join("*" + e for e in PIP_LOCAL_TYPES)
            path = filedialog.askopenfilename(parent=w, title=tr("Image à incruster"),
                                              filetypes=[(tr("Images"), types), (tr("Tous les fichiers"), "*.*")])
            if not path:
                return
            try:
                self.thumb(path)
            except Exception as e:
                messagebox.showerror(APP, tr("Image illisible :") + " %s" % e, parent=w)
                return
            self.remember_local(path)
            cand = {"path": path, "call": "", "snr": None, "local": True}
            lab = self.local_label(path)
            if path not in [c["path"] for _, c in cands]:
                cands.append((lab, cand))
                labels.append(lab)
            logo = self.thumb(path).mode == "RGBA"
            self.pips.append(dict(self.new_pip(cand), cap=None, logo=logo, opa=1.0))
            sel[0] = len(self.pips) - 1
            self.conf["logo_on"] = True
            app.v_logoon.set(True)
            refresh_list()
            preview()

        def remove():
            if not self.pips:
                return
            del self.pips[sel[0]]
            sel[0] = max(0, sel[0] - 1)
            self.save_layouts()
            refresh_list()
            preview()

        def set_free(pos=None, scale=None):
            p = self.pips[sel[0]]
            busy[0] = True
            try:
                if pos is not None:
                    p["pos"] = [round(min(1.0, max(0.0, v)), 4) for v in pos]
                    v_c.set(corners["libre"])
                if scale is not None:
                    p["scale"] = round(scale, 4)
                    v_s.set(sizes["libre"])
            finally:
                busy[0] = False
            preview()

        def cur_rect():
            rs = geo.get("rects") or []
            return rs[sel[0]] if self.pips and sel[0] < len(rs) and geo.get("k") else None

        def hit(e):
            k, (ox, oy) = geo.get("k"), geo.get("off", (0, 0))
            if not k:
                return None
            ix, iy = (e.x - ox) / k, (e.y - oy) / k
            for i in range(len(geo.get("rects") or []) - 1, -1, -1):
                r = geo["rects"][i]
                if r and r[0] <= ix <= r[0] + r[2] and r[1] <= iy <= r[1] + r[3]:
                    return i
            return None

        def pos_for(x, y, W, H):
            iw, ih = geo["size"]
            return (x / (iw - W) if iw > W else 0.0, y / (ih - H) if ih > H else 0.0)

        def press(e):
            i = hit(e)
            if i is not None:
                select(i)
            r = cur_rect()
            if not r:
                return
            k, (ox, oy) = geo["k"], geo["off"]
            ix, iy = (e.x - ox) / k, (e.y - oy) / k
            x, y, W, H = r
            geo["grab"] = (ix - x, iy - y) if i is not None else (W / 2, H / 2)
            drag(e)

        def drag(e):
            r = cur_rect()
            if not r or "grab" not in geo:
                return
            k, (ox, oy) = geo["k"], geo["off"]
            x, y, W, H = r
            gx, gy = geo["grab"]
            set_free(pos=pos_for((e.x - ox) / k - gx, (e.y - oy) / k - gy, W, H))

        def wheel(e, step):
            i = hit(e)
            if i is not None:
                select(i)
            r = cur_rect()
            if not r:
                return
            p = self.pips[sel[0]]
            x, y, W, H = r
            cx, cy = x + W / 2, y + H / 2
            cur = p.get("scale") or trafic.PIP_SCALE.get(p.get("size", "moyenne"), 0.34)
            new = min(trafic.PIP_MAX, max(trafic.PIP_MIN, cur * (1.1 if step > 0 else 1 / 1.1)))
            nW, nH = W * new / cur, H * new / cur
            set_free(pos=pos_for(cx - nW / 2, cy - nH / 2, nW, nH), scale=new)

        def straight():
            busy[0] = True
            v_rot.set(0)
            v_tilt.set(0)
            busy[0] = False
            preview()

        def turn(e, step):
            i = hit(e)
            if i is not None:
                select(i)
            if not self.pips:
                return
            busy[0] = True
            v_rot.set(max(-trafic.PIP_ROT_MAX, min(trafic.PIP_ROT_MAX, round(v_rot.get()) + 3 * step)))
            busy[0] = False
            preview()

        def on_list(_e):
            s = lb.curselection()
            if s:
                select(s[0])

        lb.bind("<<ListboxSelect>>", on_list)
        cv.bind("<ButtonPress-1>", press)
        cv.bind("<B1-Motion>", drag)
        cv.bind("<ButtonRelease-1>", lambda e: geo.pop("grab", None))
        cv.bind("<MouseWheel>", lambda e: wheel(e, 1 if e.delta > 0 else -1))
        cv.bind("<Button-4>", lambda e: wheel(e, 1))
        cv.bind("<Button-5>", lambda e: wheel(e, -1))
        cv.bind("<Shift-MouseWheel>", lambda e: turn(e, 1 if e.delta > 0 else -1))
        cv.bind("<Shift-Button-4>", lambda e: turn(e, 1))
        cv.bind("<Shift-Button-5>", lambda e: turn(e, -1))

        def changed(*_):
            if not busy[0]:
                w.after_idle(lambda: (preview(), refresh_list()))

        for var in (v_img, v_c, v_s, v_rep, v_on, v_rot, v_tilt, v_cap, v_logo, v_opa, v_shape):
            var.trace_add("write", changed)

        def ok():
            store()
            w.destroy()
            app._update_preview()
        ttk.Button(f, text="OK", command=ok).grid(row=12, column=1, sticky="e", pady=(10, 0))
        w.protocol("WM_DELETE_WINDOW", ok)
        refresh_list()
        preview()
