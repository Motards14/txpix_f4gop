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


def place_labels(items, W, H, avoid=(), gap=3):
    """Étiquettes sans chevauchement (repris d'HFImage). items : [(px, py, w, h)] -> [(bx, by)]."""
    boxes = [(x - 8, y - 8, x + 8, y + 8) for x, y in avoid]
    out = []

    def free(b):
        return (b[0] >= 0 and b[1] >= 0 and b[2] <= W and b[3] <= H and
                all(b[2] + gap < o[0] or b[0] - gap > o[2] or b[3] + gap < o[1] or b[1] - gap > o[3]
                    for o in boxes))
    for px, py, w, h in items:
        pos = None
        for dist in (9, 22, 40, 62, 90, 120):
            for dx, dy in ((1, 0), (-1, 0), (0, -1), (0, 1), (1, -1), (-1, -1), (1, 1), (-1, 1)):
                bx = px + dx * dist + (0 if dx > 0 else (-w if dx < 0 else -w / 2))
                by = py + dy * (dist * 0.6 + (h / 2 if dy else 0)) - (h / 2 if dy == 0 else (h if dy < 0 else 0))
                if free((bx, by, bx + w, by + h)):
                    pos = (bx, by)
                    break
            if pos:
                break
        if pos is None:
            pos = (px + 9, py - h / 2)
        boxes.append((pos[0], pos[1], pos[0] + w, pos[1] + h))
        out.append(pos)
    return out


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
                self.view = fit([me] + [s["pos"] for s in st], W, H)
            else:
                self.view = View(self.view.lon, self.view.my, self.view.ppd, W, H)
        v = self.view
        cv.delete("all")
        self._draw_base(v, W, H)
        mx, my = v.xy(me[1], me[0])
        fnt = (self.fam, 10, "bold")
        fm = tkfont.Font(family=self.fam, size=10, weight="bold")
        th = fm.metrics("linespace") + 4
        self.items = []
        boxes = []
        for s in st:
            x, y = v.xy(s["pos"][1], s["pos"][0])
            s["xy"] = (x, y)
            s["text"] = "%s %s" % (s["call"], "?" if s["snr"] is None else "%+d" % s["snr"])
            boxes.append((x, y, fm.measure(s["text"]) + 12, th))
        places = place_labels(boxes, W, H - 30, avoid=[(mx, my)] + [s["xy"] for s in st])
        for i, s in enumerate(st):
            col = snr_color(s["snr"])
            x, y = s["xy"]
            pts = _arc(mx, my, x, y)
            flat = [c for p in pts for c in p]
            line = cv.create_line(*flat[:4], fill=col, width=1.4 if s["heard"] else 2.2, smooth=True,
                                  capstyle="round", dash=(4, 4) if s["heard"] else None)
            ring = cv.create_oval(x - 5, y - 5, x + 5, y + 5, outline=col, width=1.6, state="hidden")
            dot = cv.create_oval(x - 4.5, y - 4.5, x + 4.5, y + 4.5, state="hidden",
                                 fill=OCEAN if s["approx"] else col, outline=col, width=2)
            bx, by = places[i]
            bw, bh = boxes[i][2], boxes[i][3]
            lab = []
            if abs(bx + bw / 2 - x) > bw / 2 + 12 or abs(by + bh / 2 - y) > bh / 2 + 12:
                lab.append(cv.create_line(x, y, bx + bw / 2, by + bh / 2, fill=_mix(col, OCEAN, 0.5),
                                          state="hidden"))
            lab.append(cv.create_rectangle(bx, by, bx + bw, by + bh, fill=LABEL_BG, outline=col,
                                           state="hidden"))
            lab.append(cv.create_text(bx + bw / 2, by + bh / 2, text=s["text"], fill=TEXT, font=fnt,
                                      state="hidden"))
            k = 0 if s["heard"] else sum(1 for t in self.items if not t["heard"])
            self.items.append(dict(heard=s["heard"], start=0 if s["heard"] else k * STEP, pts=flat, line=line,
                                   ring=ring, dot=dot, lab=lab, col=col, x=x, y=y, shown=False, full=False))
        cv.create_oval(mx - 7, my - 7, mx + 7, my + 7, fill=ME_COL, outline=TEXT, width=2)
        call = self.app.callsign() or "?"
        tw = fm.measure(call) + 12
        lx, ly = mx - tw - 10, my + 9
        cv.create_rectangle(lx, ly, lx + tw, ly + th, fill=ME_COL, outline=ME_COL)
        cv.create_text(lx + tw / 2, ly + th / 2, text=call, fill="#ffffff", font=fnt)
        self._legend(W, H)
        if not st:
            cv.create_text(W / 2, H / 2 - 40, fill=MUTED, font=(self.fam, 12),
                           text="Aucun Rx OK pour cette période.\nIls arrivent quand une station "
                                "confirme la réception de vos images.", justify="center")
        self._tick(once=True)

    def _draw_base(self, v, W, H):
        cv = self.cv
        lo0, la0, lo1, la1 = v.bbox()
        span = lo1 - lo0
        step = 5 if span < 60 else 10 if span < 140 else 30
        for lon in range(int(math.floor(lo0 / step)) * step, int(lo1) + step, step):
            x = v.xy(lon, 0)[0]
            cv.create_line(x, 0, x, H, fill=GRID)
        for lat in range(max(-80, int(math.floor(la0 / step)) * step), min(85, int(la1) + step), step):
            y = v.xy(0, lat)[1]
            cv.create_line(0, y, W, y, fill=GRID)
        data = load_map()
        pad = span * 0.05
        for c in data["countries"]:
            for ring, (x0, y0, x1, y1) in c["rings"]:
                if x1 < lo0 - pad or x0 > lo1 + pad or y1 < la0 - pad or y0 > la1 + pad:
                    continue
                cv.create_polygon([c for lon, lat in ring for c in v.xy(lon, lat)], fill=LAND, outline=EDGE)
        for ring, (x0, y0, x1, y1) in data["lakes"]:
            if x1 < lo0 or x0 > lo1 or y1 < la0 or y0 > la1:
                continue
            cv.create_polygon([c for lon, lat in ring for c in v.xy(lon, lat)], fill=OCEAN, outline=EDGE)
        rank = 3 if span > 40 else 4 if span > 18 else 5
        for c in data["countries"]:
            lb = c["label"]
            if not lb or lb[2] > rank:
                continue
            x, y = v.xy(lb[0] / 100, lb[1] / 100)
            if 20 < x < W - 20 and 20 < y < H - 40:
                cv.create_text(x, y, text=c["name"].upper(), fill=NAMES, font=(self.fam, 9))

    def _legend(self, W, H):
        cv = self.cv
        x, y = 12, H - 16
        cv.create_rectangle(0, H - 32, W, H, fill=OCEAN, outline="")
        for lim, col, txt in COLORS:
            cv.create_line(x, y, x + 16, y, fill=col, width=3, capstyle="round")
            t = cv.create_text(x + 22, y, text=txt, fill=MUTED, anchor="w", font=(self.fam, 9))
            x = cv.bbox(t)[2] + 16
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
                it["full"] = m >= n
            if k >= 1 and not it["shown"]:
                it["shown"] = True
                for i in [it["dot"], it["ring"]] + it["lab"]:
                    cv.itemconfigure(i, state="normal")
                cv.tag_raise(it["dot"])
                for i in it["lab"]:
                    cv.tag_raise(i)
            if it["shown"] and not it["heard"]:
                ph = ((el - it["start"] - GROW) % PULSE) / PULSE
                r = 5 + 12 * ph
                cv.coords(it["ring"], it["x"] - r, it["y"] - r, it["x"] + r, it["y"] + r)
                cv.itemconfigure(it["ring"], outline=_mix(it["col"], OCEAN, ph))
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
        """-> chemin du GIF. Les dessins de la carte (Canvas) sont refaits avec PIL, image par image,
        en rejouant l'animation (arcs l'un après l'autre, points qui pulsent), dessinés deux fois
        plus grands puis réduits pour des traits lisses."""
        from PIL import Image, ImageDraw
        cv = self.cv
        self.update_idletasks()
        self.layout()
        W, H = max(50, cv.winfo_width()), max(50, cv.winfo_height())
        anim = [it["line"] for it in self.items]
        first = min(anim) if anim else 10 ** 9
        ids = cv.find_all()
        base_ids = [i for i in ids if i < first]
        top_ids = [i for i in ids if i >= first]
        S = scale
        base = Image.new("RGB", (W * S, H * S), OCEAN)
        self._render(ImageDraw.Draw(base), base_ids, S)
        n_ok = sum(1 for it in self.items if not it["heard"])
        last = max([it["start"] for it in self.items if not it["heard"]] or [0.0])
        total = last + GROW + PULSE
        nfr = int(min(60, max(12, total / 0.12)))
        dt = total / nfr
        call = self.app.callsign() or "?"
        title = "Rx OK  —  %s  —  %s  —  %d station%s" % (call, time.strftime("%d/%m/%Y"), n_ok,
                                                       "s" if n_ok > 1 else "")
        frames = []
        for k in range(nfr + 1):
            self.t0 = time.time() - k * dt
            self._tick(once=True)
            im = base.copy()
            d = ImageDraw.Draw(im)
            self._render(d, top_ids, S)
            self._banner(d, W * S, title, S)
            frames.append(im.resize((W, H), Image.LANCZOS))
        self.replay()
        pal = self._palette()
        pf = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
        dur = [int(dt * 1000)] * len(pf)
        dur[-1] = 3000                                    # dernière image : 3 s, puis on recommence
        if path is None:
            d = self.app.map_dir() if hasattr(self.app, "map_dir") else os.path.expanduser("~")   # 0.44.11
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, "carte_rxok_%s.gif" % time.strftime("%Y%m%d_%H%M%S"))
        pf[0].save(path, save_all=True, append_images=pf[1:], duration=dur, loop=0, optimize=True,
                   disposal=1)
        return path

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

    def _banner(self, d, w, title, S):
        from qsl import _font
        f = _font(int(15 * S), bold=True)
        h = int(30 * S)
        d.rectangle((0, 0, w, h), fill="#0b1220")
        d.text((12 * S, h // 2), title, fill="#ffffff", font=f, anchor="lm")
        d.text((w - 12 * S, h // 2), "TxPix F4GOP", fill=ME_COL, font=_font(int(12 * S), bold=True), anchor="rm")

    def _render(self, d, ids, S):
        """Dessine des éléments du Canvas avec PIL (lignes, ovales, polygones, rectangles, textes)."""
        from qsl import _font
        cv = self.cv
        try:
            pts_per_px = float(cv.tk.call("tk", "scaling"))
        except (tk.TclError, ValueError):
            pts_per_px = 1.33
        fonts = {}

        def col(v):
            return v if v else None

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
                fill = cv.itemcget(i, "fill")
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
                anc = {"center": "mm", "w": "lm", "e": "rm", "n": "mt", "s": "mb"}.get(cv.itemcget(i, "anchor"), "mm")
                fill = cv.itemcget(i, "fill") or "#ffffff"
                if "\n" in txt:
                    d.multiline_text((c[0], c[1]), txt, fill=fill, font=fonts[fd], anchor="mm", align="center")
                else:
                    d.text((c[0], c[1]), txt, fill=fill, font=fonts[fd], anchor=anc)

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
