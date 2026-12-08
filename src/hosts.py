"""TxPix 0.48.11 : fiches d'hébergeurs pour le serveur hybride.

L'OM choisit son hébergeur : TxPix remplit le serveur FTP, le dossier et le lien public.
Il ne reste que l'identifiant et le mot de passe (et, pour un site à soi, son adresse).
{user} : identifiant FTP (en minuscules dans le lien) ; {site} : adresse du site (sans http://).
"""
import re

OTHER = "Autre (réglage à la main)"

PRESETS = [
    {"name": "QSL.net", "host": "ftp.qsl.net", "root": "", "url": "https://www.qsl.net/{user}/{path}",
     "needs": "user",
     "note": "Gratuit, réservé aux radioamateurs. Identifiant : celui reçu à l'inscription (souvent "
             "l'indicatif, en minuscules)."},
    {"name": "Free (Pages Perso)", "host": "ftpperso.free.fr", "root": "", "url": "http://{user}.free.fr/{path}",
     "needs": "user",
     "note": "Identifiant : l'adresse mail Free sans « @free.fr ». Les Pages Perso doivent être activées dans "
             "l'espace abonné Free."},
    {"name": "Hébergement cPanel (o2switch, Hostinger, Bluehost, GoDaddy…)", "host": "ftp.{site}",
     "root": "public_html", "url": "https://{site}/{path}", "needs": "site",
     "note": "Indiquez l'adresse de votre site (ex. f4gop.fr). Le serveur FTP est le plus souvent « ftp. » + "
             "cette adresse ; sinon, recopiez celui de votre espace client."},
    {"name": "OVH (hébergement web)", "host": None, "root": "www", "url": "https://{site}/{path}",
     "needs": "site",
     "note": "Serveur FTP : celui de votre espace client OVH (ftp.clusterXXX.hosting.ovh.net). Indiquez "
             "l'adresse de votre site (ex. f4gop.fr)."},
    {"name": "InfinityFree", "host": "ftpupload.net", "root": "htdocs", "url": "https://{site}/{path}",
     "needs": "site", "warn": True,
     "note": "DÉCONSEILLÉ : sa protection anti-robots empêche les autres TxPix de télécharger vos images "
             "(seuls les navigateurs passent). Choisissez un autre hébergeur."},
]


def names():
    return [OTHER] + [p["name"] for p in PRESETS]


def get(name):
    for p in PRESETS:
        if p["name"] == name:
            return p
    return None


def clean_site(site):
    """« https://www.F4GOP.fr/ » -> « www.f4gop.fr »."""
    s = (site or "").strip().lower()
    s = re.sub(r"^[a-z]+://", "", s)
    return s.split("/", 1)[0].strip()


def fill(name, user="", site="", directory=None):
    """-> {host, dir, url} pour cet hébergeur (host None : à recopier de l'espace client), ou None.
    directory : dossier FTP déjà choisi (sinon « txpix » dans le dossier du site)."""
    p = get(name)
    if p is None:
        return None
    u = (user or "").strip().lower()
    s = clean_site(site)
    bare = s[4:] if s.startswith("www.") else s
    root = p["root"]
    d = (directory or "").strip().strip("/") or ((root + "/" if root else "") + "txpix")
    path = d[len(root):].strip("/") if root and (d == root or d.startswith(root + "/")) else d
    path = (path + "/") if path else ""

    def sub(t):
        if t is None:
            return None
        if ("{user}" in t and not u) or ("{site}" in t and not s):
            return ""
        return t.replace("{user}", u).replace("{site}", bare if t.startswith("ftp.") else s).replace("{path}", path)
    return {"host": sub(p["host"]), "dir": d, "url": sub(p["url"])}


def guess(host, url=""):
    """Hébergeur reconnu d'après un réglage déjà fait (pour afficher le bon choix), sinon OTHER."""
    h = (host or "").strip().lower()
    if h.endswith("qsl.net"):
        return "QSL.net"
    if h == "ftpperso.free.fr":
        return "Free (Pages Perso)"
    if h.endswith("hosting.ovh.net"):
        return "OVH (hébergement web)"
    if h in ("ftpupload.net", "ftp.epizy.com", "ftp.infinityfree.com"):
        return "InfinityFree"
    return OTHER


def site_of(url):
    """Adresse du site tirée du lien public (pour pré-remplir le champ « Adresse de votre site »)."""
    m = re.match(r"https?://([^/]+)/", (url or "").strip().lower())
    return m.group(1) if m else ""


# ------------------------------------------------------------------ choix dans les fenêtres de réglage
def picker(parent, v, width=420):
    """Cadre « Mon hébergeur » : liste + adresse du site + conseil. v : variables host, user, dir, url
    (celles de la fenêtre Serveur hybride ou de l'assistant). -> le cadre (à placer par l'appelant)."""
    import customtkinter as ctk
    from lang import tr
    muted, warn = ("#6b7684", "#8f9aa7"), ("#c62828", "#ff6b6b")
    f = ctk.CTkFrame(parent, fg_color="transparent")
    disp = {tr(n): n for n in names()}
    start = guess(v["host"].get(), v["url"].get())
    v_host = ctk.StringVar(value=tr(start))
    v_site = ctk.StringVar(value=site_of(v["url"].get()) if start != "QSL.net" else "")
    ctk.CTkLabel(f, text=tr("Mon hébergeur"), text_color=muted).grid(row=0, column=0, sticky="w", pady=4)
    ctk.CTkOptionMenu(f, variable=v_host, values=list(disp), width=width,
                      command=lambda _=None: apply(True)).grid(row=0, column=1, sticky="w", padx=12, pady=4)
    lb_site = ctk.CTkLabel(f, text=tr("Adresse de votre site"), text_color=muted)
    en_site = ctk.CTkEntry(f, textvariable=v_site, width=220, placeholder_text="f4gop.fr")
    note = ctk.CTkLabel(f, text="", justify="left", anchor="w", wraplength=width + 140, text_color=muted)
    note.grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 4))
    busy = [False]

    def apply(chosen=False, init=False):
        if busy[0]:
            return
        name = disp.get(v_host.get(), OTHER)
        p = get(name)
        if p is None:
            lb_site.grid_remove()
            en_site.grid_remove()
            note.configure(text=tr("Recopiez les réglages donnés par votre hébergeur.") if chosen else
                           tr("Choisissez votre hébergeur dans la liste : TxPix remplit le serveur, le dossier et "
                              "le lien public."), text_color=muted)
            return
        if p["needs"] == "site":
            lb_site.grid(row=1, column=0, sticky="w", pady=4)
            en_site.grid(row=1, column=1, sticky="w", padx=12, pady=4)
        else:
            lb_site.grid_remove()
            en_site.grid_remove()
        note.configure(text=("⚠ " if p.get("warn") else "") + tr(p["note"]),
                       text_color=warn if p.get("warn") else muted)
        if init:                                  # à l'ouverture : on ne touche à rien
            return
        r = fill(name, v["user"].get(), v_site.get(), None if chosen else v["dir"].get())
        busy[0] = True
        try:
            if r["host"] is not None and (r["host"] or chosen):
                v["host"].set(r["host"])
            if chosen:
                v["dir"].set(r["dir"])
            if r["url"] or chosen:
                v["url"].set(r["url"])
            if "port" in v and chosen:
                v["port"].set("21")
        finally:
            busy[0] = False

    v["user"].trace_add("write", lambda *a: apply())
    v["dir"].trace_add("write", lambda *a: apply())
    v_site.trace_add("write", lambda *a: apply())
    apply(init=True)
    return f
