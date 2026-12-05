"""TxPix F4GOP - Carte animée des Rx OK (et des stations entendues).

Fond de carte : Natural Earth (domaine public), fichier carte.bin repris d'HFImage F4GOP.
Les liaisons se dessinent l'une après l'autre en arcs depuis ma station, puis un cercle pulse
sur chaque station. Couleurs selon le S/N, comme la carte des stations d'HFImage.
Molette : zoom ; glisser : déplacer ; double-clic : toute la carte.
"""
import json
import math
import os
import sys
import time
import tkinter as tk
import tkinter.font as tkfont
import zlib

import customtkinter as ctk

import hframe
import prefixes

OCEAN, LAND, EDGE, GRID, NAMES = "#0b1622", "#1b2733", "#2f4256", "#15273a", "#4a6078"
TEXT, MUTED, LABEL_BG = "#e4e8ee", "#8f9aa7", "#161c24"
ME_COL = "#3b8ef0"
COLORS = ((5, "#2fbf71", "+5 dB et plus"), (0, "#9be15d", "0 à +4 dB"),
          (-10, "#ffb347", "-10 à -1 dB"), (None, "#ff5d6c", "moins de -10 dB"))
PERIODS = ("Dernière image", "Dernière heure", "Aujourd'hui", "Tout")      # 0.43 : « Dernière image »
STEP, GROW, PULSE = 0.28, 0.75, 1.6           # secondes : écart entre deux arcs, tracé d'un arc, pulsation

_DATA = None


def snr_color(s):
    if s is None:
        return MUTED
    for lim, col, _ in COLORS:
        if lim is None or s >= lim:
            return col
    return COLORS[-1][1]


# 0.46.13 : couleur continue selon le S/N (rouge -10 dB -> orange -> jaune -> vert -> vert vif +25 dB)
SNR_STOPS = ((-10, (255, 90, 60)), (2, (255, 200, 40)), (12, (120, 230, 90)), (25, (40, 230, 160)))


def snr_rgb(s):
    if s is None:
        return (143, 154, 167)
    if s <= SNR_STOPS[0][0]:
        return SNR_STOPS[0][1]
    for (a, ca), (b, cb) in zip(SNR_STOPS, SNR_STOPS[1:]):
        if s <= b:
            f = (s - a) / (b - a)
            return tuple(int(round(ca[i] + (cb[i] - ca[i]) * f)) for i in range(3))
    return SNR_STOPS[-1][1]


def snr_hex(s):
    return "#%02x%02x%02x" % snr_rgb(s)


def dist_km(a, b):
    """Distance orthodromique (km) entre deux (lat, lon)."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    c = math.sin(la1) * math.sin(la2) + math.cos(la1) * math.cos(la2) * math.cos(lo2 - lo1)
    return 6371.0 * math.acos(max(-1.0, min(1.0, c)))


_BASE_CACHE = {}


def base_image(v, W, H, S=1, fast=False, fam_font=None):
    """0.46.13 : fond de carte stylé (PIL) : océan en dégradé, quadrillage discret, terres avec un léger
    relief, halo bleuté des côtes, frontières, lacs, noms des pays. fast : sans flous (pendant un
    déplacement à la souris). Mis en cache pour la même vue."""
    key = (round(v.lon, 4), round(v.my, 4), round(v.ppd, 4), W, H, S, fast)
    if key in _BASE_CACHE:
        return _BASE_CACHE[key]
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    from qsl import _font
    w, h = W * S, H * S
    vv = View(v.lon, v.my, v.ppd * S, w, h)
    g = np.linspace(0.0, 1.0, h)[:, None, None]
    img = (np.array([12, 24, 42]) * (1 - g) + np.array([5, 11, 21]) * g) * np.ones((1, w, 1))
    base = Image.fromarray(img.astype(np.uint8), "RGB")
    d = ImageDraw.Draw(base)
    lo0, la0, lo1, la1 = vv.bbox()
    span = lo1 - lo0
    step = 5 if span < 60 else 10 if span < 140 else 30
    for lon in range(int(math.floor(lo0 / step)) * step, int(lo1) + step, step):
        x = vv.xy(lon, 0)[0]
        d.line([(x, 0), (x, h)], fill=(19, 35, 57), width=S)
    for lat in range(max(-80, int(math.floor(la0 / step)) * step), min(85, int(la1) + step), step):
        y = vv.xy(0, lat)[1]
        d.line([(0, y), (w, y)], fill=(19, 35, 57), width=S)
    data = load_map()
    pad = span * 0.05
    rings = []
    for c in data["countries"]:
        for ring, (x0, y0, x1, y1) in c["rings"]:
            if x1 < lo0 - pad or x0 > lo1 + pad or y1 < la0 - pad or y0 > la1 + pad:
                continue
            rings.append([vv.xy(lon, lat) for lon, lat in ring])
    lakes = [[vv.xy(lon, lat) for lon, lat in ring] for ring, (x0, y0, x1, y1) in data["lakes"]
             if not (x1 < lo0 or x0 > lo1 or y1 < la0 or y0 > la1)]
    land = Image.new("L", (w, h), 0)
    dl = ImageDraw.Draw(land)
    for r in rings:
        if len(r) >= 3:
            dl.polygon(r, fill=255)
    for r in lakes:
        if len(r) >= 3:
            dl.polygon(r, fill=0)
    m = np.asarray(land, np.float32)[..., None] / 255.0
    bb = np.asarray(base, np.float32)
    if fast:
        bb = bb * (1 - m) + np.array([29, 44, 61], np.float32) * m
    else:
        rel = np.asarray(land.filter(ImageFilter.GaussianBlur(12 * S)), np.float32)[..., None] / 255.0
        halo = np.asarray(land.filter(ImageFilter.GaussianBlur(5 * S)), np.float32)[..., None] / 255.0 * 0.35
        bb = bb * (1 - halo) + np.array([40, 90, 130], np.float32) * halo
        landc = np.array([24, 38, 54], np.float32) * (1 - rel) + np.array([35, 53, 71], np.float32) * rel
        bb = bb * (1 - m) + landc * m
    base = Image.fromarray(bb.clip(0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(base)
    for r in rings:
        if len(r) >= 2:
            d.line(r + [r[0]], fill=(66, 94, 120), width=S)
    for r in lakes:
        if len(r) >= 2:
            d.line(r + [r[0]], fill=(66, 94, 120), width=S)
    rank = 3 if span > 40 else 4 if span > 18 else 5
    f = _font(10 * S)
    for c in data["countries"]:
        lb = c["label"]
        if not lb or lb[2] > rank:
            continue
        x, y = vv.xy(lb[0] / 100, lb[1] / 100)
        if 20 * S < x < w - 20 * S and 20 * S < y < h - 40 * S:
            d.text((x, y), c["name"].upper(), fill=(72, 98, 124), font=f, anchor="mm")
    if len(_BASE_CACHE) > 6:
        _BASE_CACHE.clear()
    _BASE_CACHE[key] = base
    return base


def _glow_color(col, target=118.0):
    """0.46.18 : couleur du halo d'un arc dans le GIF, à la même luminosité VISIBLE pour tous les
    arcs sur le fond bleu nuit : un halo jaune (signal faible) ressortait beaucoup plus qu'un halo
    vert-bleu (signal fort), qui se fond dans le bleu : les arcs faibles paraissaient plus gros."""
    rgb = [int(col[k:k + 2], 16) for k in (1, 3, 5)]
    bg = (0.10, 0.16, 0.24)                               # fond (océan / terres), de 0 à 1
    w = (0.299, 0.587, 0.114)
    vis = sum(w[i] * rgb[i] * (1 - bg[i]) for i in range(3)) or 1.0
    k = target / vis
    return "#%02x%02x%02x" % tuple(min(255, int(c * k)) for c in rgb)


def _mix(a, b, f):
    """Mélange de deux couleurs « #rrggbb » (f = 0 : a, f = 1 : b)."""
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def load_map():
    global _DATA
    if _DATA is None:
        here = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        try:
            with open(os.path.join(here, "carte.bin"), "rb") as f:
                raw = json.loads(zlib.decompress(f.read()))
        except (OSError, ValueError, zlib.error):
            raw = {"countries": [], "lakes": []}

        def dec(r):
            x, y = r[0], r[1]
            pts = [(x / 100, y / 100)]
            for i in range(2, len(r), 2):
                x += r[i]
                y += r[i + 1]
                pts.append((x / 100, y / 100))
            return pts

        def bb(pts):
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            return min(xs), min(ys), max(xs), max(ys)
        countries = []
        for c in raw.get("countries", []):
            rings = [dec(r) for r in c["r"]]
            countries.append({"name": c.get("nf") or c.get("n", ""), "label": c.get("l"),
                              "rings": [(r, bb(r)) for r in rings if len(r) > 2]})
        lakes = [dec(r) for r in raw.get("lakes", [])]
        _DATA = {"countries": countries, "lakes": [(r, bb(r)) for r in lakes if len(r) > 2]}
    return _DATA


def _merc(lat):
    lat = max(-85.0, min(85.0, lat))
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def _unmerc(y):
    return math.degrees(2 * math.atan(math.exp(math.radians(y))) - math.pi / 2)


class View:
    """Projection de Mercator : centre (lon, y Mercator) et échelle (pixels par degré)."""

    def __init__(self, lon, my, ppd, w, h):
        self.lon, self.my, self.ppd, self.w, self.h = lon, my, ppd, w, h

    def xy(self, lon, lat):
        return self.w / 2 + (lon - self.lon) * self.ppd, self.h / 2 - (_merc(lat) - self.my) * self.ppd

    def lonlat(self, x, y):
        return self.lon + (x - self.w / 2) / self.ppd, _unmerc(self.my - (y - self.h / 2) / self.ppd)

    def bbox(self):
        lo0, la1 = self.lonlat(0, 0)
        lo1, la0 = self.lonlat(self.w, self.h)
        return lo0, la0, lo1, la1


def fit(points, w, h, margin=0.18):
    lons = [p[1] for p in points]
    ys = [_merc(p[0]) for p in points]
    sx = max(6.0, (max(lons) - min(lons)) * (1 + 2 * margin))
    sy = max(4.0, (max(ys) - min(ys)) * (1 + 2 * margin))
    ppd = min(w / sx, h / sy)
    return View((min(lons) + max(lons)) / 2, (min(ys) + max(ys)) / 2, ppd, w, h)


def _place_once(items, order, W, H, avoid, gap, top, boxes0):
    """Une passe de placement dans l'ordre donné -> (positions, note : recouvrement puis distance)."""
    boxes = [(x - 8, y - 8, x + 8, y + 8) for x, y in avoid] + list(boxes0)

    def cost(b):                                   # surface recouverte + débord de la carte
        c = 0.0
        for o in boxes:
            ox = min(b[2] + gap, o[2]) - max(b[0] - gap, o[0])
            oy = min(b[3] + gap, o[3]) - max(b[1] - gap, o[1])
            if ox > 0 and oy > 0:
                c += ox * oy
        return c + 50 * (max(0, -b[0]) + max(0, top - b[1]) + max(0, b[2] - W) + max(0, b[3] - H))
    dirs = ((1, 0), (-1, 0), (0, -1), (0, 1), (1, -1), (-1, -1), (1, 1), (-1, 1),
            (2, -1), (-2, -1), (2, 1), (-2, 1), (1, -2), (-1, -2), (1, 2), (-1, 2))
    out = [None] * len(items)
    over = far = 0.0
    for n in order:
        px, py, w, h = items[n]
        best = None
        for dist in (9, 22, 40, 62, 90, 120, 155):
            for dx, dy in dirs:
                m = max(abs(dx), abs(dy))
                k = 0.5 if dx and dy and abs(dx) != abs(dy) else 1.0
                bx = px + dx / m * dist + (0 if dx > 0 else (-w if dx < 0 else -w / 2))
                by = py + dy / m * (dist * 0.6 + (h / 2 if dy else 0)) * k - \
                    (h / 2 if dy == 0 else (h if dy < 0 else 0))
                c = cost((bx, by, bx + w, by + h))
                if best is None or (c, dist) < best[:2]:
                    best = (c, dist, (bx, by))
                if c == 0:
                    break
            if best[0] == 0:
                break
        over += best[0]
        far += best[1]
        bx, by = best[2]
        boxes.append((bx, by, bx + w, by + h))
        out[n] = (bx, by)
    return out, (over, far)


def place_labels(items, W, H, avoid=(), gap=3, top=0, boxes0=()):
    """Étiquettes sans chevauchement (repris d'HFImage). items : [(px, py, w, h)] -> [(bx, by)].
    0.46.13 : top : bande réservée en haut (bandeau du GIF) ; boxes0 : zones déjà prises.
    0.46.19 : plus de directions ; si aucune place n'est libre, celle qui recouvre le moins (avant :
    posée sur une autre étiquette) ; plusieurs ordres de placement essayés, on garde le meilleur."""
    if not items:
        return []
    idx = list(range(len(items)))
    cx = sum(i[0] for i in items) / len(items)
    cy = sum(i[1] for i in items) / len(items)
    orders = [idx,
              sorted(idx, key=lambda n: items[n][1]),
              sorted(idx, key=lambda n: items[n][0]),
              sorted(idx, key=lambda n: -items[n][0]),
              sorted(idx, key=lambda n: math.hypot(items[n][0] - cx, items[n][1] - cy)),
              sorted(idx, key=lambda n: -math.hypot(items[n][0] - cx, items[n][1] - cy))]
    best = None
    for o in orders:
        r = _place_once(items, o, W, H, avoid, gap, top, boxes0)
        if best is None or r[1] < best[1]:
            best = r
        if r[1][0] == 0 and r[1][1] <= 20 * len(items):
            break
    return best[0]


def _arc(x0, y0, x1, y1, n=40):
    """Arc (courbe de Bézier) entre deux points de l'écran."""
    dx, dy = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2 - dy * 0.18, (y0 + y1) / 2 + dx * 0.18
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append(((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1,
                    (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1))
    return pts


class RxOkMap(ctk.CTkToplevel):
    def __init__(self, app, bg=None, font_family=None):
        super().__init__(app, fg_color=bg) if bg else super().__init__(app)
        self.app = app
        self.fam = font_family or "Segoe UI"
        self.title("Carte des Rx OK — TxPix")
        self.transient(app)                       # 0.46.12 : toujours devant TxPix (comme HFImage)
        self.geometry(app.conf.get("map_geom") or "1000x700")
        self.minsize(720, 460)
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=(8, 4))
        ctk.CTkLabel(top, text="Carte des Rx OK", font=ctk.CTkFont(size=15, weight="bold")).pack(side="left")
        self.lb_n = ctk.CTkLabel(top, text="", text_color=MUTED)
        self.lb_n.pack(side="left", padx=10)
        ctk.CTkButton(top, text="Rejouer", width=80, command=self.replay).pack(side="right")
        # 0.38 : la carte animée en GIF, prête à émettre (onglet TX)
        self.btn_gif = ctk.CTkButton(top, text="Coller en TX", width=110, command=self.paste_tx)
        self.btn_gif.pack(side="right", padx=(0, 8))
        from lang import tr
        if not app.conf.get("map_v043"):         # 0.43 : d'origine, seulement qui a décodé la dernière image
            app.conf.update(map_v043=True, map_period="Dernière image", map_online=False, map_heard=False)
        # 0.43.5 : période et cases sur une 2e ligne (plus rien de coupé, même en anglais)
        row2 = ctk.CTkFrame(self, fg_color="transparent")
        row2.pack(fill="x", padx=10, pady=(0, 6))
        self.v_period = ctk.StringVar(value=tr(app.conf.get("map_period", "Dernière image")))
        ctk.CTkSegmentedButton(row2, values=[tr(p) for p in PERIODS], variable=self.v_period,
                               command=lambda v: self._changed()).pack(side="left")
        self.v_heard = tk.BooleanVar(value=bool(app.conf.get("map_heard", False)))
        ctk.CTkCheckBox(row2, text="Stations entendues aussi", variable=self.v_heard,
                        command=self._changed).pack(side="right", padx=(8, 0))
        self.v_online = tk.BooleanVar(value=bool(app.conf.get("map_online", False)))    # 0.35
        ctk.CTkCheckBox(row2, text="Stations en ligne", variable=self.v_online,
                        command=self._changed).pack(side="right", padx=8)
        self.cv = tk.Canvas(self, bg=OCEAN, highlightthickness=0, bd=0)
        self.cv.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.view = None                       # None : vue calculée pour contenir toutes les stations
        self.items = []
        self.t0 = time.time()
        self._job = None
        self._drag = None
        self.cv.bind("<Configure>", lambda e: self._later())
        self.cv.bind("<MouseWheel>", lambda e: self._zoom(e.x, e.y, 1.2 if e.delta > 0 else 1 / 1.2))
        self.cv.bind("<Button-4>", lambda e: self._zoom(e.x, e.y, 1.2))
        self.cv.bind("<Button-5>", lambda e: self._zoom(e.x, e.y, 1 / 1.2))
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._move)
        self.cv.bind("<Double-Button-1>", lambda e: (setattr(self, "view", None), self.layout()))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(120, self.replay)
        self.after(150, self.to_front)
        self._tick()

    def to_front(self):
        """0.38 : au premier plan (sous Windows, une fenêtre secondaire s'ouvre parfois derrière)."""
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
            self.attributes("-topmost", True)
            self.after(400, lambda: self.winfo_exists() and self.attributes("-topmost", False))
        except tk.TclError:
            pass

    # ------------------------------------------------------------ données
    def period(self):
        import lang
        return lang.back(self.v_period.get(), PERIODS)

    def _pos(self, call, loc=None):
        """-> ((lat, lon), approchée ?) d'une station."""
        loc = loc or self.app.locs.get(hframe.file_call(call))
        p = hframe.locator_latlon(loc)
        if p:
            return p, False
        p = prefixes.latlon(call)
        return (p, True) if p else (None, True)

    def last_crc(self):
        """0.43 : CRC de la dernière image envoyée (sinon : celle du dernier Rx OK reçu)."""
        return self.app.current_crc()            # 0.44.7 : même image que la liste Rx OK

    def stations(self):
        now = time.time()
        per = self.period()
        lim = {"Dernière heure": 3600, "Aujourd'hui": 86400}.get(per)
        last = self.last_crc() if per == "Dernière image" else None
        out, seen = [], set()
        for ok in self.app.rxok:                         # du plus récent au plus ancien
            k = hframe.file_call(ok["call"])
            if k in seen or (lim and now - ok["time"] > lim) or (per == "Dernière image" and ok.get("crc") != last):
                continue
            seen.add(k)
            pos, approx = self._pos(ok["call"], ok.get("loc"))
            if pos:
                out.append(dict(call=ok["call"], snr=ok.get("snr"), pos=pos, approx=approx, heard=False))
        if self.v_online.get():                          # 0.35 : stations qui ont TxPix ouvert
            me = hframe.file_call(self.app.callsign() or "#")
            for d in list(getattr(self.app, "online", {}).values()):
                call = str(d.get("call") or "?").upper()
                k = hframe.file_call(call)
                if k in seen or k == me:
                    continue
                seen.add(k)
                pos, approx = self._pos(call, d.get("loc"))
                if pos:
                    out.append(dict(call=call, snr=None, pos=pos, approx=approx, heard=True))
        if self.v_heard.get():
            me = hframe.file_call(self.app.callsign() or "#")
            for call, st in sorted(self.app.stations.items(), key=lambda kv: -kv[1]["time"]):
                k = hframe.file_call(call)
                if k in seen or k == me or (lim and now - st["time"] > lim):
                    continue
                seen.add(k)
                pos, approx = self._pos(call)
                if pos:
                    out.append(dict(call=call, snr=st.get("snr"), pos=pos, approx=approx, heard=True))
        return out

    def my_pos(self):
        p = hframe.locator_latlon(self.app.conf.get("locator"))
        return p or prefixes.latlon(self.app.callsign() or "F") or (46.6, 2.4)

    # ------------------------------------------------------------ dessin
    def _later(self):
        if getattr(self, "_lay", None):
            self.after_cancel(self._lay)
        self._lay = self.after(80, self.layout)

    def _changed(self):
        self.app.conf["map_period"] = self.period()
        self.app.conf["map_heard"] = bool(self.v_heard.get())
        self.app.conf["map_online"] = bool(self.v_online.get())
        self.view = None
        self.replay()

    def replay(self):
        self.t0 = time.time()
        self.layout()

    def layout(self):
        """0.46.13 : nouveau style : fond stylé (image), arcs lumineux colorés selon le S/N, étiquettes
        indicatif + report + prénom + distance, ma station avec son locator, légende en dégradé."""
        cv = self.cv
        W, H = max(50, cv.winfo_width()), max(50, cv.winfo_height())
        st = self.stations()
        me = self.my_pos()
        n_ok = sum(1 for s in st if not s["heard"])
        n_h = len(st) - n_ok
        self.lb_n.configure(text="·  %d station%s%s" % (n_ok, "s" if n_ok > 1 else "",
                                                       ("  ·  %d entendue%s" % (n_h, "s" if n_h > 1 else ""))
                                                       if n_h else ""))
        if self.view is None or (self.view.w, self.view.h) != (W, H):
            if self.view is None:
                f0 = fit([me] + [s["pos"] for s in st], W, H - 34 - 52)     # bandeau en haut, légende en bas
                self.view = View(f0.lon, f0.my + 9 / f0.ppd, f0.ppd, W, H)
            else:
                self.view = View(self.view.lon, self.view.my, self.view.ppd, W, H)
        v = self.view
        cv.delete("all")
        fast = time.time() - getattr(self, "_drag_t", 0) < 0.3
        try:
            from PIL import ImageTk
            self._bg_img = ImageTk.PhotoImage(base_image(v, W, H, 1, fast=fast))
            cv.create_image(0, 0, image=self._bg_img, anchor="nw", tags=("base",))
        except Exception:
            cv.create_rectangle(0, 0, W, H, fill=OCEAN, outline="")
        if fast:                                  # déplacement fini : fond complet un peu après
            if getattr(self, "_fine", None):
                self.after_cancel(self._fine)
            self._fine = self.after(350, self.layout)
        mx, my = v.xy(me[1], me[0])
        f1 = (self.fam, 10, "bold")
        f2 = (self.fam, 8)
        fm1 = tkfont.Font(family=self.fam, size=10, weight="bold")
        fm2 = tkfont.Font(family=self.fam, size=8)
        h1, h2 = fm1.metrics("linespace"), fm2.metrics("linespace")
        names = getattr(self.app, "opnames", {}) or {}
        self.items = []
        boxes = []
        for s in st:
            x, y = v.xy(s["pos"][1], s["pos"][0])
            s["xy"] = (x, y)
            s["km"] = dist_km(me, s["pos"])
            s["rep"] = "?" if s["snr"] is None else "%+d dB" % s["snr"]
            nm = names.get(hframe.file_call(s["call"]), "")
            s["sub"] = ("%s · " % nm if nm else "") + ("~" if s["approx"] else "") + "%d km" % round(s["km"])
            bw = max(fm1.measure(s["call"] + "  " + s["rep"]), fm2.measure(s["sub"])) + 16
            boxes.append((x, y, bw, h1 + h2 + 8))
        call = self.app.callsign() or "?"
        loc = (self.app.conf.get("locator") or "").upper()
        me_txt = call + ("  ·  " + loc if loc else "")
        me_w = fm1.measure(me_txt) + 16
        me_box = (mx - me_w / 2, my + 14, mx + me_w / 2, my + 14 + h1 + 6)
        places = place_labels(boxes, W, H - 34, avoid=[(mx, my)] + [s["xy"] for s in st], top=48,
                              boxes0=[me_box])
        for i, s in enumerate(st):
            col = snr_hex(s["snr"]) if not s["heard"] or s["snr"] is not None else MUTED
            x, y = s["xy"]
            flat = [c for p in _arc(mx, my, x, y) for c in p]
            glow = cv.create_line(*flat[:4], fill=_mix(col, OCEAN, 0.72), width=7, smooth=True,
                                  capstyle="round", tags=("glow", "c" + col),
                                  state="hidden")       # 0.46.18 : pas de halo autour des arcs (F4GOP)
            line = cv.create_line(*flat[:4], fill=col, width=1.4 if s["heard"] else 2.2, smooth=True,
                                  capstyle="round", dash=(4, 4) if s["heard"] else None)
            comet_g = cv.create_oval(0, 0, 0, 0, fill=_mix("#ffffff", OCEAN, 0.55), outline="", state="hidden",
                                     tags=("glow",))
            comet = cv.create_oval(0, 0, 0, 0, fill="#ffffff", outline="", state="hidden")
            ring = cv.create_oval(x - 5, y - 5, x + 5, y + 5, outline=col, width=1.6, state="hidden")
            halo = cv.create_oval(x - 9, y - 9, x + 9, y + 9, fill=_mix(col, OCEAN, 0.6), outline="",
                                  state="hidden", tags=("glow",))
            dot = cv.create_oval(x - 4.5, y - 4.5, x + 4.5, y + 4.5, state="hidden",
                                 fill=OCEAN if s["approx"] else "#ffffff", outline=col, width=2)
            bx, by = places[i]
            bw, bh = boxes[i][2], boxes[i][3]
            lab = []
            ex, ey = min(max(x, bx), bx + bw), min(max(y, by), by + bh)
            if math.hypot(ex - x, ey - y) > 10:
                lab.append(cv.create_line(x, y, ex, ey, fill=_mix(col, OCEAN, 0.45), state="hidden"))
            lab.append(self._round_rect(bx, by, bx + bw, by + bh, 6, fill="#08101c", outline=col, state="hidden"))
            lab.append(cv.create_text(bx + 8, by + 4, text=s["call"], fill="#ffffff", font=f1, anchor="nw",
                                      state="hidden"))
            lab.append(cv.create_text(bx + bw - 8, by + 4, text=s["rep"], fill=col,
                                      font=f1, anchor="ne", state="hidden"))
            lab.append(cv.create_text(bx + 8, by + 4 + h1 + 1, text=s["sub"], fill="#aabed2", font=f2, anchor="nw",
                                      state="hidden"))
            k = 0 if s["heard"] else sum(1 for t in self.items if not t["heard"])
            self.items.append(dict(heard=s["heard"], start=0 if s["heard"] else k * STEP, pts=flat, line=line,
                                   glow=glow, comet=comet, comet_g=comet_g, halo=halo, ring=ring, dot=dot,
                                   lab=lab, col=col, x=x, y=y, shown=False, full=False, call=s["call"],
                                   km=s["km"], snr=s["snr"]))
        for it in self.items:                     # 0.46.19 : étiquettes au-dessus de tous les arcs et points
            for i in it["lab"]:
                cv.tag_raise(i)
        # ma station : point bleu qui pulse, « F4GOP · IN98QR »
        self._me_ring = cv.create_oval(mx - 8, my - 8, mx + 8, my + 8, outline=ME_COL, width=2)
        cv.create_oval(mx - 12, my - 12, mx + 12, my + 12, fill=_mix(ME_COL, OCEAN, 0.55), outline="",
                       tags=("glow",))
        cv.create_oval(mx - 6, my - 6, mx + 6, my + 6, fill="#ffffff", outline=ME_COL, width=2)
        lx, ly, lx2, ly2 = me_box
        self._round_rect(lx, ly, lx2, ly2, 6, fill="#2878e6", outline="#2878e6")
        cv.create_text(mx, (ly + ly2) / 2, text=me_txt, fill="#ffffff", font=f1)
        self._mx, self._my = mx, my
        self._legend(W, H)
        if not st:
            cv.create_text(W / 2, H / 2 - 40, fill=MUTED, font=(self.fam, 12),
                           text="Aucun Rx OK pour cette période.\nIls arrivent quand une station "
                                "confirme la réception de vos images.", justify="center")
        self._tick(once=True)

    def _round_rect(self, x0, y0, x1, y1, r, **kw):
        """Rectangle aux coins arrondis (polygone lissé)."""
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
               x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        return self.cv.create_polygon(pts, smooth=True, **kw)

    def _legend(self, W, H):
        """0.46.13 : bas de la carte : échelle des S/N en dégradé, symboles, crédit du fond de carte."""
        cv = self.cv
        y = H - 16
        cv.create_rectangle(0, H - 32, W, H, fill="#060c16", outline="")
        x = 12
        t = cv.create_text(x, y, text="S/N", fill=MUTED, anchor="w", font=(self.fam, 9, "bold"))
        x = cv.bbox(t)[2] + 8
        cv.create_text(x, y, text="-10", fill=MUTED, anchor="w", font=(self.fam, 8))
        x += 22
        for k in range(120):
            cv.create_line(x + k, y - 5, x + k, y + 5, fill=snr_hex(-10 + 35 * k / 119))
        x += 124
        t = cv.create_text(x, y, text="+25 dB", fill=MUTED, anchor="w", font=(self.fam, 8))
        x = cv.bbox(t)[2] + 18
        cv.create_oval(x, y - 5, x + 10, y + 5, outline=MUTED, width=2)
        t = cv.create_text(x + 16, y, text="position d'après le préfixe", fill=MUTED, anchor="w", font=(self.fam, 9))
        x = cv.bbox(t)[2] + 16
        cv.create_line(x, y, x + 16, y, fill=MUTED, dash=(4, 4), width=1.4)
        t = cv.create_text(x + 22, y, text="entendue, sans Rx OK", fill=MUTED, anchor="w", font=(self.fam, 9))
        credit = cv.create_text(W - 10, y, text="Fond de carte : Natural Earth", fill="#5a6878", anchor="e",
                                font=(self.fam, 9))
        if cv.bbox(credit)[0] < cv.bbox(t)[2] + 12:          # fenêtre étroite : en haut à droite
            cv.coords(credit, W - 10, 12)

    # ------------------------------------------------------------ animation
    def _tick(self, once=False):
        if not self.winfo_exists():
            return
        # 0.44.10 : fenêtre réduite ou cachée : rien n'est redessiné (on revérifie 2 fois par seconde)
        if not once and (self.state() in ("iconic", "withdrawn") or not self.winfo_viewable()):
            self._job = self.after(500, self._tick)
            return
        t_cost = time.perf_counter()
        cv = self.cv
        el = time.time() - self.t0
        growing = False
        for it in self.items:
            k = 1.0 if it["heard"] else (el - it["start"]) / GROW
            if k <= 0:
                continue
            if not it["full"] or not it["shown"]:
                growing = True
            if not it["full"]:
                n = len(it["pts"]) // 2
                m = max(2, min(n, int(round(n * min(1.0, k)))))
                cv.coords(it["line"], *it["pts"][:2 * m])
                cv.coords(it["glow"], *it["pts"][:2 * m])
                it["full"] = m >= n
                if not it["heard"]:               # 0.46.13 : comète en tête de l'arc pendant le tracé
                    hx, hy = it["pts"][2 * m - 2], it["pts"][2 * m - 1]
                    st_c = "hidden" if it["full"] else "normal"
                    cv.coords(it["comet"], hx - 3, hy - 3, hx + 3, hy + 3)
                    cv.coords(it["comet_g"], hx - 8, hy - 8, hx + 8, hy + 8)
                    cv.itemconfigure(it["comet"], state=st_c)
                    cv.itemconfigure(it["comet_g"], state=st_c)
            if k >= 1 and not it["shown"]:
                it["shown"] = True
                for i in [it["halo"], it["dot"], it["ring"]] + it["lab"]:
                    if it["heard"] and i == it["halo"]:
                        continue
                    cv.itemconfigure(i, state="normal")
                cv.tag_raise(it["dot"])
                for t2 in self.items:             # étiquettes toujours au-dessus des arcs
                    if t2["shown"]:
                        for i in t2["lab"]:
                            cv.tag_raise(i)
            if it["shown"] and not it["heard"]:
                ph = ((el - it["start"] - GROW) % PULSE) / PULSE
                r = 5 + 12 * ph
                cv.coords(it["ring"], it["x"] - r, it["y"] - r, it["x"] + r, it["y"] + r)
                cv.itemconfigure(it["ring"], outline=_mix(it["col"], OCEAN, ph))
        ring = getattr(self, "_me_ring", None)     # 0.46.13 : ma station pulse
        if ring is not None:
            ph = (el % PULSE) / PULSE
            r = 8 + 22 * ph
            try:
                cv.coords(ring, self._mx - r, self._my - r, self._mx + r, self._my + r)
                cv.itemconfigure(ring, outline=_mix(ME_COL, OCEAN, ph))
            except tk.TclError:
                pass
        bg = getattr(self.app, "_bg_cost", None)
        if bg is not None:                        # 0.44.10 : compté par « Mesurer la vitesse »
            bg["Carte des Rx OK"] = bg.get("Carte des Rx OK", 0.0) + time.perf_counter() - t_cost
        if not once:
            # 0.44.10 : 25 images/s pendant le tracé, puis 8 images/s pour les ondes autour des stations
            self._job = self.after(40 if growing else 125, self._tick)

    # ------------------------------------------------------------ GIF animé pour l'émission (0.38)
    def paste_tx(self):
        """Fabrique le GIF animé de la carte (même vue, même animation) et le met dans l'onglet TX."""
        app = self.app
        if getattr(app, "tx_busy", False):
            return
        self.btn_gif.configure(state="disabled", text="GIF…")
        self.update_idletasks()
        try:
            path = self.make_gif()
        except Exception as e:
            import traceback
            app.log("Carte en GIF impossible : %s" % e)
            app.log(traceback.format_exc().splitlines()[-1])
            path = None
        finally:
            try:
                self.btn_gif.configure(state="normal", text="Coller en TX")
            except tk.TclError:
                pass
        if path:
            app.log("Carte des Rx OK en GIF animé : %s (%d ko)" % (os.path.basename(path), os.path.getsize(path) // 1024))
            app.load_image(path)
            try:                                  # 0.46.12 : la carte reste devant ; TxPix sur l'onglet TX
                app.tabs.set("TX")
                app._tab_changed()
            except Exception:
                pass
            try:
                self.btn_gif.configure(text="Collé ✓")
                self.after(2000, lambda: self.winfo_exists() and self.btn_gif.configure(text="Coller en TX"))
                self.lift()
            except tk.TclError:
                pass

    def make_gif(self, path=None, scale=2):
        """-> chemin du GIF. 0.46.13 : fond stylé, arcs avec un vrai halo lumineux (flou), bandeau avec
        le logo, la fréquence, l'heure UTC et le meilleur DX. Dessiné deux fois plus grand puis réduit."""
        from PIL import Image, ImageDraw, ImageFilter, ImageChops
        cv = self.cv
        self.update_idletasks()
        self.t0 = time.time()                     # 0.46.13 : l'animation repart de zéro dans le GIF
        self.layout()
        W, H = max(50, cv.winfo_width()), max(50, cv.winfo_height())
        anim = [it["line"] for it in self.items]
        first = min(anim) if anim else 10 ** 9
        ids = [i for i in cv.find_all() if i >= first and cv.type(i) != "image"]
        S = scale
        base = base_image(self.view, W, H, S).copy()
        n_ok = sum(1 for it in self.items if not it["heard"])
        last = max([it["start"] for it in self.items if not it["heard"]] or [0.0])
        total = last + GROW + PULSE
        nfr = int(min(48, max(12, total / 0.12)))
        dt = total / nfr
        frames = []
        for k in range(nfr + 1):
            self.t0 = time.time() - k * dt
            self._tick(once=True)
            vis = [i for i in ids if cv.itemcget(i, "state") != "hidden"]
            glow_ids = [i for i in vis if "glow" in cv.gettags(i)]
            other = [i for i in vis if "glow" not in cv.gettags(i)]
            gl = Image.new("RGB", base.size, (0, 0, 0))
            self._render(ImageDraw.Draw(gl), glow_ids, S, boost=2.4)
            sm = gl.resize((gl.width // 4, gl.height // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.3 * S / 2))
            im = ImageChops.screen(base, sm.resize(gl.size, Image.BILINEAR))
            d = ImageDraw.Draw(im)
            self._render(d, other, S)
            self._banner(im, W * S, S, n_ok)
            frames.append(im.resize((W, H), Image.LANCZOS))
        self.replay()
        pal = self._gif_palette(frames[-1], Image, ImageDraw)
        pf = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
        dur = [int(dt * 1000)] * len(pf)
        dur[-1] = 3000                                    # dernière image : 3 s, puis on recommence
        # 0.46.15 / 0.46.17 : la carte complète en tête (2 s), puis l'animation : partout où le GIF
        # n'est pas animé (vignettes, aperçus), on voit toute la carte et non une carte vide
        pf.insert(0, pf[-1].copy())
        dur.insert(0, 2000)
        if path is None:
            d = self.app.map_dir() if hasattr(self.app, "map_dir") else os.path.expanduser("~")   # 0.44.11
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, "carte_rxok_%s.gif" % time.strftime("%Y%m%d_%H%M%S"))
        pf[0].save(path, save_all=True, append_images=pf[1:], duration=dur, loop=0, optimize=True,
                   disposal=1)
        return path

    def _gif_palette(self, last, Image, ImageDraw):
        """0.46.18 : palette du GIF (255 couleurs) : la dernière image, plus les dégradés de chaque halo
        (du fond à la couleur de l'arc) et l'échelle des S/N. Sans eux, les nuances faibles d'un halo
        pouvaient disparaître selon la carte : certains arcs paraissaient fins, d'autres gros."""
        cols = sorted({it["col"] for it in self.items if not it["heard"]})
        bgs = [(12, 24, 42), (30, 46, 64), (6, 12, 22)]
        rows = 60 + 24 * (len(cols) + 1)
        sample = Image.new("RGB", (last.width, last.height + rows))
        sample.paste(last, (0, 0))
        d = ImageDraw.Draw(sample)
        y = last.height
        for x in range(last.width):
            d.line([(x, y), (x, y + 60)], fill=snr_rgb(-10 + 35 * x / max(1, last.width - 1)))
        y += 60
        for c in cols:
            g = [int(v, 16) for v in (_glow_color(c)[1:3], _glow_color(c)[3:5], _glow_color(c)[5:7])]
            a = [int(c[k:k + 2], 16) for k in (1, 3, 5)]
            for x in range(last.width):
                f = x / max(1, last.width - 1)
                b = bgs[(x * 3) // last.width]
                top = g if f < 0.5 else a
                ff = min(1.0, f * 2) if f < 0.5 else (f - 0.5) * 2
                src = b if f < 0.5 else g
                col = tuple(int(src[i] + (top[i] - src[i]) * ff) for i in range(3))
                d.line([(x, y), (x, y + 24)], fill=col)
            y += 24
        return sample.quantize(colors=255, method=Image.Quantize.MEDIANCUT)

    @staticmethod
    def _palette():
        """Palette fixe : les couleurs de la carte et leurs mélanges avec les fonds (bords lissés,
        anneaux qui pâlissent). Une palette calculée sur l'image perdait les petites taches de couleur
        (arcs, points) au profit des fonds sombres."""
        from PIL import Image

        def rgb(h):
            h = h.lstrip("#")
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
        fg = [c for _, c, _ in COLORS] + [ME_COL, TEXT, MUTED, NAMES, "#ffffff", EDGE, GRID]
        bgs = [OCEAN, LAND, LABEL_BG, "#0b1220"]
        cols = [rgb(c) for c in fg + bgs]
        for c in fg:
            for b in bgs:
                for f in (0.2, 0.4, 0.6, 0.8):
                    x, y = rgb(c), rgb(b)
                    cols.append(tuple(round(x[i] * f + y[i] * (1 - f)) for i in range(3)))
        cols = list(dict.fromkeys(cols))[:256]
        flat = [v for c in cols for v in c] + [0] * (768 - 3 * len(cols))
        p = Image.new("P", (1, 1))
        p.putpalette(flat)
        return p

    def _banner(self, im, w, S, n_ok):
        """0.46.13 : bandeau du GIF : logo TxPix, « Rx OK · F4GOP · 7,058 MHz », date et heure UTC ;
        à droite : nombre de stations et meilleur DX."""
        from PIL import Image, ImageDraw
        from qsl import _font
        h = 44 * S
        top = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        dt_ = ImageDraw.Draw(top)
        for y in range(h):
            dt_.line([(0, y), (w, y)], fill=(6, 12, 22, int(240 - 60 * y / h)))
        x0 = 14 * S
        try:
            here = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
            lg = Image.open(os.path.join(here, "logo_txpix.png")).convert("RGBA")
            lg = lg.resize((int(lg.width * 34 * S / lg.height), 34 * S), Image.LANCZOS)
            top.alpha_composite(lg, (10 * S, 5 * S))
            x0 = 10 * S + lg.width + 10 * S
        except Exception:
            pass
        rgba = im.convert("RGBA")
        rgba.alpha_composite(top, (0, 0))
        im.paste(rgba.convert("RGB"))
        d = ImageDraw.Draw(im)
        call = self.app.callsign() or "?"
        try:
            mhz = self.app.v_dial.get()
        except Exception:
            mhz = self.app.conf.get("dial", "")
        d.text((x0, 9 * S), "Rx OK  ·  %s  ·  %s MHz" % (call, mhz), fill="#ffffff", font=_font(16 * S, True))
        d.text((x0, 29 * S), time.strftime("%d/%m/%Y  %H:%M UTC", time.gmtime()), fill=(150, 175, 200),
               font=_font(11 * S))
        ok = [it for it in self.items if not it["heard"]]
        from lang import tr
        right = tr("{0} stations" if n_ok > 1 else "{0} station").format(n_ok)
        if ok:
            best = max(ok, key=lambda it: it["km"])
            right += "   ·   %s : %s  %d km" % (tr("meilleur DX"), best["call"], round(best["km"]))
        d.text((w - 14 * S, 22 * S), right, fill=(120, 230, 160), font=_font(13 * S, True), anchor="rm")

    def _render(self, d, ids, S, boost=1.0):
        """Dessine des éléments du Canvas avec PIL (lignes, ovales, polygones, rectangles, textes)."""
        from qsl import _font
        cv = self.cv
        try:
            pts_per_px = float(cv.tk.call("tk", "scaling"))
        except (tk.TclError, ValueError):
            pts_per_px = 1.33
        fonts = {}

        def col(v, item=None):
            if not v:
                return None
            if boost != 1.0 and item is not None:
                for tg in cv.gettags(item):
                    if tg.startswith("c#") and len(tg) == 8:
                        return _glow_color(tg[1:])
            if boost != 1.0 and v.startswith("#") and len(v) == 7:     # couche lumineuse : plus vive
                return "#%02x%02x%02x" % tuple(min(255, int(int(v[k:k + 2], 16) * boost)) for k in (1, 3, 5))
            return v

        for i in ids:
            try:
                if cv.itemcget(i, "state") == "hidden":
                    continue
                t = cv.type(i)
                c = [v * S for v in cv.coords(i)]
            except tk.TclError:
                continue
            if not c:
                continue
            if t == "line":
                w = max(1, int(round(float(cv.itemcget(i, "width") or 1) * S)))
                fill = col(cv.itemcget(i, "fill"), i)
                pts = list(zip(c[0::2], c[1::2]))
                if cv.itemcget(i, "dash"):
                    self._dashed(d, pts, fill, w, 4 * S)
                else:
                    d.line(pts, fill=fill, width=w, joint="curve")
            elif t in ("oval", "rectangle"):
                w = int(round(float(cv.itemcget(i, "width") or 1) * S))
                box = (min(c[0], c[2]), min(c[1], c[3]), max(c[0], c[2]), max(c[1], c[3]))
                fn = d.ellipse if t == "oval" else d.rectangle
                fn(box, fill=col(cv.itemcget(i, "fill")), outline=col(cv.itemcget(i, "outline")), width=w)
            elif t == "polygon" and len(c) >= 6:
                d.polygon(list(zip(c[0::2], c[1::2])), fill=col(cv.itemcget(i, "fill")),
                          outline=col(cv.itemcget(i, "outline")))
            elif t == "text":
                txt = cv.itemcget(i, "text")
                if not txt:
                    continue
                fd = cv.itemcget(i, "font")
                if fd not in fonts:
                    try:
                        a = tkfont.Font(font=fd).actual()
                        size, bold = abs(int(a.get("size") or 10)), a.get("weight") == "bold"
                    except tk.TclError:
                        size, bold = 10, False
                    fonts[fd] = _font(max(6, int(round(size * pts_per_px * S))), bold)
                anc = {"center": "mm", "w": "lm", "e": "rm", "n": "mt", "s": "mb", "nw": "lt", "ne": "rt",
                       "sw": "lb", "se": "rb"}.get(cv.itemcget(i, "anchor"), "mm")
                fill = cv.itemcget(i, "fill") or "#ffffff"
                fnt = fonts[fd]
                try:                              # 0.46.13 : même largeur que dans la fenêtre (polices différentes)
                    bb = cv.bbox(i)
                    wtk = (bb[2] - bb[0] - 2) * S
                    wpil = d.textlength(txt, font=fnt) if "\n" not in txt else 0
                    if wpil > wtk > 0:
                        size = max(6, int(fnt.size * wtk / wpil))
                        key = (fd, size)
                        if key not in fonts:
                            fonts[key] = _font(size, getattr(fnt, "_bold", False) or "bold" in fd)
                        fnt = fonts[key]
                except (tk.TclError, TypeError, AttributeError):
                    pass
                if "\n" in txt:
                    d.multiline_text((c[0], c[1]), txt, fill=fill, font=fnt, anchor="mm", align="center")
                else:
                    d.text((c[0], c[1]), txt, fill=fill, font=fnt, anchor=anc)

    @staticmethod
    def _dashed(d, pts, fill, w, step):
        on, left = True, step
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            seg = math.hypot(x1 - x0, y1 - y0)
            pos = 0.0
            while pos < seg:
                l = min(left, seg - pos)
                if on:
                    a, b = pos / seg, (pos + l) / seg
                    d.line([(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a), (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b)],
                           fill=fill, width=w)
                pos += l
                left -= l
                if left <= 0:
                    on, left = not on, step

    # ------------------------------------------------------------ souris
    def _zoom(self, x, y, f):
        if self.view is None:
            return
        v = self.view
        lon, lat = v.lonlat(x, y)
        ppd = max(2.0, min(400.0, v.ppd * f))
        nv = View(v.lon, v.my, ppd, v.w, v.h)
        nx, ny = nv.xy(lon, lat)                         # le point sous la souris ne bouge pas
        nv.lon += (nx - x) / ppd
        nv.my -= (ny - y) / ppd
        self.view = nv
        self._drag_t = time.time()                # 0.46.13 : fond simplifié pendant le zoom
        self._later()

    def _press(self, e):
        self._drag = (e.x, e.y)

    def _move(self, e):
        if self._drag is None or self.view is None:
            return
        dx, dy = e.x - self._drag[0], e.y - self._drag[1]
        self._drag = (e.x, e.y)
        self.view.lon -= dx / self.view.ppd
        self.view.my += dy / self.view.ppd
        self._drag_t = time.time()                # 0.46.13 : fond simplifié pendant le déplacement
        self._later()

    def close(self):
        """0.44.3 : la fenêtre est cachée (pas détruite) : elle se rouvre tout de suite.
        L'animation est arrêtée tant qu'elle est cachée."""
        try:
            self.app.conf["map_geom"] = self.geometry()
            self.app.save_conf()
        except Exception:
            pass
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        self.withdraw()

    def show(self):
        """0.44.3 : réouverture d'une fenêtre cachée."""
        self.deiconify()
        if self._job is None:
            self._tick()
        self.to_front()
        self.replay()
