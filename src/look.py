"""Apparence de TxPix : ambiances, police, couleur du texte, boutons (comme HFImage).

Les ambiances (palettes) sont celles du style « Moderne » d'HFImage F4GOP, reprises telles
quelles ; « TxPix » garde les couleurs d'origine du programme (sombre ou clair).
"""
import colorsys
import datetime

MODERN = {
    "Vert EasyPal": dict(bg="#e3f5e3", panel="#c8edc8", field="#ffffff", bar="#33d633", bar_fg="#062e06",
                         fg="#0b2a0f", muted="#3f6b45", border="#8fd68f", button="#ffffff", button_fg="#0b2a0f",
                         accent="#1f9e2f", accent_fg="#ffffff", bad="#e53935", dark=False, top="#33d633",
                         top_fg="#062e06", top_muted="#14501c"),
    "Sombre": dict(bg="#1d2127", panel="#242931", field="#1a1e24", bar="#2b313a", bar_fg="#e9edf2",
                   fg="#e3e7ec", muted="#98a3af", border="#363d47", button="#2f3640", button_fg="#e3e7ec",
                   accent="#2fbf71", accent_fg="#ffffff", bad="#ff5d6c", dark=True, top="#15191e"),
    "Clair": dict(bg="#eef1f5", panel="#f8fafc", field="#ffffff", bar="#ffffff", bar_fg="#1c2430",
                  fg="#1c2430", muted="#6b7684", border="#d8dee6", button="#e7ecf2", button_fg="#1c2430",
                  accent="#2f7de1", accent_fg="#ffffff", bad="#e0414f", dark=False, top="#ffffff"),
    "Vert radio": dict(bg="#10231b", panel="#143024", field="#0e1f17", bar="#18382a", bar_fg="#e6f4ec",
                       fg="#e6f4ec", muted="#8fb3a0", border="#1f4434", button="#1b3d2e", button_fg="#e6f4ec",
                       accent="#2fd17a", accent_fg="#06110a", bad="#ff6b6b", dark=True, top="#0a1611"),
    # 1.95 : ambiances de fêtes et de saisons (idée de F4GOP)
    "Halloween": dict(bg="#1a1320", panel="#241a2e", field="#140f19", bar="#2e2138", bar_fg="#ffe9cc",
                      fg="#f3e6d8", muted="#b49ab8", border="#3d2c4a", button="#2e2138", button_fg="#f3e6d8",
                      accent="#ff7a1a", accent_fg="#1a0d00", bad="#ff4d5e", dark=True, top="#120c17",
                      top_fg="#ff9a3d", top_muted="#b49ab8"),
    "Noël": dict(bg="#0f2a1c", panel="#143524", field="#0c2216", bar="#1b4330", bar_fg="#f7f1e1",
                 fg="#f4efe2", muted="#a9c7b2", border="#245a3f", button="#1b4330", button_fg="#f4efe2",
                 accent="#d62d3a", accent_fg="#ffffff", bad="#ff6b6b", dark=True, top="#0a1f14",
                 top_fg="#f2c14e", top_muted="#a9c7b2"),
    "Hiver": dict(bg="#eaf2f9", panel="#f7fbff", field="#ffffff", bar="#cfe2f3", bar_fg="#12324f",
                  fg="#14304a", muted="#5f7a92", border="#c4d7e8", button="#e1edf7", button_fg="#14304a",
                  accent="#2b78c2", accent_fg="#ffffff", bad="#d93b4a", dark=False, top="#2b5f8f",
                  top_fg="#ffffff", top_muted="#cfe2f3"),
    "Printemps": dict(bg="#f3f8ee", panel="#fbfdf8", field="#ffffff", bar="#dcedcc", bar_fg="#24401c",
                      fg="#22351c", muted="#6b7f60", border="#d3e3c4", button="#eaf3e1", button_fg="#22351c",
                      accent="#c2457a", accent_fg="#ffffff", bad="#d93b3b", dark=False, top="#7fb069",
                      top_fg="#16300f", top_muted="#3c5a30"),
    "Été": dict(bg="#fbf5e8", panel="#fffdf7", field="#ffffff", bar="#f3e2bb", bar_fg="#3d2f12",
                fg="#2f2a1f", muted="#7d6f55", border="#ead9b2", button="#f6ecd5", button_fg="#2f2a1f",
                accent="#0b7fa8", accent_fg="#ffffff", bad="#d9433b", dark=False, top="#0b7fa8",
                top_fg="#ffffff", top_muted="#cdeaf4"),
    # 2.05 : « Néon bleu », d'après l'image de la station de M7WUV (boutons clairs, vert pour émettre)
    "Néon bleu": dict(bg="#0a1633", panel="#0e1f47", field="#07102a", bar="#13306e", bar_fg="#eaf4ff",
                      fg="#e3eeff", muted="#8fb0dc", border="#2a64c8", button="#2559b8", button_fg="#eaf4ff",
                      accent="#22c55e", accent_fg="#04220f", bad="#ff4d5e", dark=True, top="#06102a",
                      top_fg="#ffd84a", top_muted="#8fb0dc"),
    # 2.20 (d'après l'image de M7WUV) : violet nuit, liserés magenta, boutons actifs cyan
    "Néon violet": dict(bg="#140a24", panel="#1c0f33", field="#0e0719", bar="#3a1666", bar_fg="#f6ecff",
                        fg="#f2e8ff", muted="#b9a3d6", border="#c026d3", button="#2d1a4d", button_fg="#f2e8ff",
                        accent="#22d3ee", accent_fg="#032a33", bad="#ff4d6d", dark=True, top="#0f0720",
                        top_fg="#ff5fd8", top_muted="#b9a3d6"),
    "Néon vert": dict(bg="#04120a", panel="#071c10", field="#020a05", bar="#0d3a1e", bar_fg="#d8ffe6",
                      fg="#d8ffe6", muted="#7fc79a", border="#22e07a", button="#0f3320", button_fg="#d8ffe6",
                      accent="#39ff88", accent_fg="#022611", bad="#ff4d5e", dark=True, top="#020c06",
                      top_fg="#39ff88", top_muted="#7fc79a"),
    "Néon rouge": dict(bg="#1a070b", panel="#260b12", field="#100407", bar="#4a1020", bar_fg="#ffe8ec",
                       fg="#ffe8ec", muted="#d7a0ad", border="#ff2e63", button="#3a1420", button_fg="#ffe8ec",
                       accent="#ff9f1c", accent_fg="#2b1400", bad="#ff3b3b", dark=True, top="#12050a",
                       top_fg="#ff4f7b", top_muted="#d7a0ad"),
    "Néon ambre": dict(bg="#140e04", panel="#1f1607", field="#0c0802", bar="#3d2a0a", bar_fg="#fff1d6",
                       fg="#fff1d6", muted="#d6b98a", border="#ffb000", button="#33250c", button_fg="#fff1d6",
                       accent="#ffb000", accent_fg="#2a1a00", bad="#ff4d3d", dark=True, top="#0e0903",
                       top_fg="#ffc23d", top_muted="#d6b98a"),
    # 2.22 : trois néons à la fois (liserés / boutons actifs / indicatif et textes forts)
    "Néon trio": dict(bg="#0d0a1f", panel="#150f2e", field="#08061a", bar="#2a1458", bar_fg="#f4ecff",
                      fg="#f1eaff", muted="#b3a6d9", border="#ff2bd6", button="#271a4a", button_fg="#f1eaff",
                      accent="#22e5ff", accent_fg="#03262c", bad="#ff4d5e", dark=True, top="#0a0718",
                      top_fg="#d7ff3a", top_muted="#b3a6d9"),
    "Néon festival": dict(bg="#06121a", panel="#0a1b26", field="#030b10", bar="#123a4f", bar_fg="#e8fbff",
                          fg="#e6f7ff", muted="#93bccc", border="#00e5ff", button="#103040", button_fg="#e6f7ff",
                          accent="#ff8a00", accent_fg="#2b1500", bad="#ff4d5e", dark=True, top="#040d13",
                          top_fg="#39ff88", top_muted="#93bccc"),
    "Néon cyan": dict(bg="#041418", panel="#072027", field="#020b0e", bar="#0b3a45", bar_fg="#e0fbff",
                      fg="#e0fbff", muted="#8cc8d4", border="#00e5ff", button="#0d3440", button_fg="#e0fbff",
                      accent="#ff3ec8", accent_fg="#2a0020", bad="#ff4d5e", dark=True, top="#020d10",
                      top_fg="#00e5ff", top_muted="#8cc8d4"),
}
# « Thème selon la saison » (case, décochée par défaut) : ambiance prise d'office à ces dates
# (mois, jour) de début et de fin, bornes comprises ; Noël passe d'une année à l'autre.
SEASONS = (("Halloween", (10, 20), (10, 31)),
           ("Noël", (12, 1), (1, 6)))


def season_theme(day):
    """Date (datetime.date) -> ambiance de fête à prendre ce jour-là, ou None."""
    md = (day.month, day.day)
    for name, start, end in SEASONS:
        if (start <= md <= end) if start <= end else (md >= start or md <= end):
            return name
    return None
# 1.63 : ambiance « Personnalisée » : toute la palette tirée d'une seule couleur choisie




def _lum(hx):
    """Luminance relative (WCAG) d'une couleur « #rrggbb »."""
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hx[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def _contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _readable_on(bg, dark="#111111", light="#ffffff"):
    """Texte noir ou blanc : celui qui se lit le mieux sur `bg`."""
    return dark if _contrast(bg, dark) >= _contrast(bg, light) else light



def _hls(hx):
    r, g, b = (int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hls(r, g, b)


def _from_hls(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, max(0, min(1, l)), max(0, min(1, s)))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))




MODERN_CUSTOM = "Personnalisée"
MODERN_CUSTOM_DEFAULT = "#3a8ee6"


def modern_custom(color):
    """Palette du style Moderne tirée d'une seule couleur : barres dans cette couleur, fonds
    très clairs de la même teinte, accent plus foncé, texte noir ou blanc selon le contraste."""
    try:
        h, l, s = _hls(color)
    except (ValueError, IndexError, TypeError):
        color = MODERN_CUSTOM_DEFAULT
        h, l, s = _hls(color)
    st = min(s, 0.55)                                    # fonds : teinte douce
    bar = color
    bar_fg = _readable_on(bar)
    accent = _from_hls(h, min(l, 0.36), max(s, 0.45) if s > 0.05 else 0)
    while _contrast(accent, "#ffffff") < 4.5:            # texte blanc lisible sur l'accent
        ah, al, as_ = _hls(accent)
        accent = _from_hls(ah, al - 0.04, as_)
    fg = _from_hls(h, 0.12, min(s, 0.6))
    return dict(bg=_from_hls(h, 0.94, st), panel=_from_hls(h, 0.87, st), field="#ffffff", bar=bar,
                bar_fg=bar_fg, fg=fg, muted=_from_hls(h, 0.34, min(s, 0.35)),
                border=_from_hls(h, 0.72, st), button="#ffffff", button_fg=fg, accent=accent,
                accent_fg="#ffffff", bad="#e53935", dark=False, top=bar, top_fg=bar_fg,
                top_muted=_from_hls(h, 0.22 if bar_fg != "#ffffff" else 0.85, min(s, 0.5)))




TXPIX = "TxPix"
AMBIANCES = [TXPIX] + list(MODERN) + [MODERN_CUSTOM]
FONTS = ["(par défaut)", "Segoe UI", "Arial", "Tahoma", "Verdana", "Calibri", "Trebuchet MS",
         "Times New Roman", "Georgia", "Consolas", "Courier New"]
SIZES = [str(p) for p in range(8, 15)]
BASE_SIZE = 10                                   # taille « normale » de TxPix


def ambiance(conf, today=None):
    """Nom de l'ambiance à employer (la saison passe avant le choix, si la case est cochée)."""
    if conf.get("season_theme"):
        s = season_theme(today or datetime.date.today())
        if s:
            return s
    name = conf.get("ambiance") or TXPIX
    return name if name in AMBIANCES else TXPIX


def palette(conf, today=None):
    """-> (nom, dict de la palette) ; None pour les couleurs d'origine de TxPix."""
    name = ambiance(conf, today)
    if name == TXPIX:
        return name, None
    if name == MODERN_CUSTOM:
        return name, modern_custom(conf.get("modern_color") or MODERN_CUSTOM_DEFAULT)
    return name, MODERN[name]


def shade(hx, f):
    """Plus clair (f > 0) ou plus foncé (f < 0)."""
    try:
        r, g, b = (int(hx[i:i + 2], 16) for i in (1, 3, 5))
    except (ValueError, TypeError, IndexError):
        return hx
    t = 255 if f > 0 else 0
    f = abs(f)
    return "#%02x%02x%02x" % tuple(round(v + (t - v) * f) for v in (r, g, b))


def font_delta(conf):
    try:
        return int(conf.get("font_size") or BASE_SIZE) - BASE_SIZE
    except ValueError:
        return 0


def from_hfimage(hc):
    """Réglages d'apparence d'HFImage -> ceux de TxPix (une seule fois, au premier lancement)."""
    out = {}
    fam = hc.get("font_family")
    if fam and fam in FONTS:
        out["font_family"] = fam
    sz = str(hc.get("font_size") or "")
    sz = {"Petite": "8", "Normale": "9", "Grande": "11", "Très grande": "13"}.get(sz, sz)
    if sz in SIZES:
        out["font_size"] = sz
    for k in ("font_bold", "text_color", "season_theme", "round_btn", "btn_3d", "modern_color"):
        if k in hc:
            out[k] = hc[k]
    if hc.get("look_style") == "moderne" and hc.get("modern_theme") in AMBIANCES:
        out["ambiance"] = hc["modern_theme"]
    return out
