"""TxPix 0.49.4 : vrai bouton en relief (3D), comme ceux d'HFImage.

CustomTkinter ne sait pas faire de dégradé : ce bouton est dessiné par TxPix (image PIL sur un
Canvas) : dégradé clair en haut -> foncé en bas, reflet sur le bord du haut, liseré, coins arrondis.
Plus clair au survol, enfoncé (dégradé inversé, texte décalé d'un pixel) quand on clique.

Il remplace CTkButton là où TxPix en a besoin (case « Boutons en relief (3D) ») : il accepte les
mêmes réglages utiles (text, fg_color, hover_color, text_color, font, state, command…).
"""
import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk

import look
from lang import tr

SS = 3            # dessin 3 fois plus grand puis réduit : bords lisses
_cache = {}


def _pick(c):
    """Couleur CTk (claire, sombre) -> celle du mode d'affichage en cours."""
    if isinstance(c, (list, tuple)):
        return c[1] if ctk.get_appearance_mode() == "Dark" else c[0]
    return c


def _rgb(hx):
    try:
        return tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5))
    except (TypeError, ValueError, IndexError):
        return (128, 128, 128)


def face(w, h, color, radius, state="normal"):
    """Image du bouton (w x h pixels) : dégradé, reflet, liseré, coins arrondis (fond transparent)."""
    key = (w, h, color, radius, state)
    im = _cache.get(key)
    if im is not None:
        return im
    W, H, R = w * SS, h * SS, max(1, radius * SS)
    if state == "hover":
        color = look.shade(color, 0.12)
    # brillant comme HFImage : moitié haute claire, coupure franche, moitié basse plus foncée vers le bas
    stops = ((0.0, look.shade(color, 0.50)), (0.48, look.shade(color, 0.22)),
             (0.52, color), (1.0, look.shade(color, -0.38)))
    if state == "pressed":
        stops = ((0.0, look.shade(color, -0.38)), (0.5, look.shade(color, -0.10)), (1.0, look.shade(color, 0.15)))
    grad = Image.new("RGB", (1, H))
    for y in range(H):
        f = y / max(1, H - 1)
        for (f0, c0), (f1, c1) in zip(stops, stops[1:]):
            if f0 <= f <= f1:
                a, b = _rgb(c0), _rgb(c1)
                k = (f - f0) / max(1e-6, f1 - f0)
                grad.putpixel((0, y), tuple(round(a[i] + (b[i] - a[i]) * k) for i in range(3)))
                break
    grad = grad.resize((W, H))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), R, fill=255)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(out)
    lw = SS
    if state != "pressed":            # reflet : un trait clair juste sous le bord du haut
        hl = _rgb(look.shade(color, 0.6)) + (150,)
        d.line((R, lw * 2, W - R, lw * 2), fill=hl, width=lw)
    d.rounded_rectangle((0, 0, W - 1, H - 1), R, outline=_rgb(look.shade(color, 0.55)), width=lw)
    im = out.resize((w, h), Image.LANCZOS)
    if len(_cache) > 300:
        _cache.clear()
    _cache[key] = im
    return im


class Btn3D(tk.Canvas):
    """Bouton en relief, utilisable à la place d'un CTkButton dans la grille de TxPix."""

    def __init__(self, master, text="", command=None, width=60, height=24, corner_radius=7, font=None,
                 fg_color=None, hover_color=None, text_color=None, state="normal", **_ignored):
        self._scale = ctk.ScalingTracker.get_widget_scaling(master)
        super().__init__(master, width=round(width * self._scale), height=round(height * self._scale),
                         highlightthickness=0, bd=0, bg=self._master_bg(master), cursor="hand2")
        self._o = dict(text=tr(text), command=command, font=font or ctk.CTkFont(size=11, weight="bold"),
                       fg_color=fg_color or ("#d0d4da", "#2f3640"), hover_color=hover_color,
                       text_color=text_color or ("#111111", "#ffffff"), state=state,
                       corner_radius=corner_radius, border_color=None, border_width=1)
        self._hover = self._down = False
        self._ph = None
        self._text_label = self                   # pour TxPix (_fit_btn_fonts)
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self._set(hover=True))
        self.bind("<Leave>", lambda e: self._set(hover=False, down=False))
        self.bind("<ButtonPress-1>", lambda e: self._set(down=True))
        self.bind("<ButtonRelease-1>", self._release)
        try:
            ctk.AppearanceModeTracker.add(self._mode_changed, self)
        except Exception:
            pass

    @staticmethod
    def _master_bg(master):
        try:
            return tk.Frame.cget(master, "bg")
        except tk.TclError:
            return "#000000"

    def _get_widget_scaling(self):
        return self._scale

    def _mode_changed(self, _mode=None):
        try:
            tk.Canvas.configure(self, bg=self._master_bg(self.master))
            self._draw()
        except tk.TclError:
            pass

    # ------------------------------------------------------------ comme un CTkButton
    def configure(self, cnf=None, **kw):
        kw.update(cnf or {})
        for k in list(kw):
            if k in self._o:
                v = kw.pop(k)
                self._o[k] = tr(v) if k == "text" else v
        for k in ("width", "height"):
            if k in kw:
                kw[k] = round(kw[k] * self._scale)
        if kw:
            kw = {k: v for k, v in kw.items() if k in ("width", "height", "cursor")}
            if kw:
                super().configure(**kw)
        self._draw()

    config = configure

    def cget(self, key):
        if key in self._o:
            return self._o[key]
        return super().cget(key)

    def _set(self, hover=None, down=None):
        if hover is not None:
            self._hover = hover
        if down is not None:
            self._down = down
        self._draw()

    def _release(self, e):
        was = self._down
        self._down = False
        inside = 0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height()
        self._draw()
        if was and inside and self._o["state"] != "disabled" and callable(self._o["command"]):
            self._o["command"]()

    def _font(self):
        f = self._o["font"]
        try:
            return (f.cget("family"), -abs(round(f.cget("size") * self._scale)), f.cget("weight"))
        except Exception:
            return f

    def _draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        o = self._o
        on = o["state"] != "disabled"
        color = _pick(o["fg_color"])
        if self._hover and on and o["hover_color"] and not self._down:
            color = _pick(o["hover_color"])
            state = "normal"
        else:
            state = "pressed" if (self._down and on) else ("hover" if (self._hover and on) else "normal")
        self._ph = ImageTk.PhotoImage(face(w, h, color, round(o["corner_radius"] * self._scale), state))
        self.delete("all")
        self.create_image(0, 0, image=self._ph, anchor="nw")
        fg = _pick(o["text_color"]) if on else look.shade(_pick(o["text_color"]), -0.45)
        dy = 1 if state == "pressed" else 0
        tk.Canvas.create_text(self, w // 2, h // 2 + dy, text=o["text"], fill=fg, font=self._font())
