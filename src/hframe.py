"""TxPix F4GOP - Trames GMSK de 80 octets (~5,5 s a 250 bauds).

Trame d'annonce d'une image :
    0-1   « GX »  (signature TxPix)
    2     version (2)
    3     options : bit0 lien compresse (zlib), bit1 « https:// » retire, bit2 « http:// » retire
    4-7   taille de l'image (octets)
    8-11  CRC32 de l'image
    12-21 indicatif (10 caracteres)
    22-25 date du depot (secondes UTC) : le nom du fichier en est deduit
    26    type de fichier (0 jpg, 1 png, 2 gif, 3 webp, 4 bmp, 5 tif)
    27    longueur du lien du dossier
    28-75 lien du dossier (le nom du fichier n'est pas emis : INDICATIF_date_heure.ext)
    76-79 locator de l'emetteur (code sur 4 octets, 0 = inconnu ; v0.20)

Trame « Rx OK » (confirmation de reception, renvoyee par la station qui a recu) :
    0-1   « GK »
    2     version (2)
    3     reserve
    4-7   CRC32 de l'image recue
    8-17  indicatif de la station qui a recu
    18-27 indicatif de l'emetteur de l'image
    28    S/N de l'annonce a la reception (dB, signe)
    29-32 locator de la station qui a recu (code sur 4 octets, 0 = inconnu ; v0.20)

Le locator est place dans des octets que les versions precedentes ignorent : les trames
restent lisibles par tous (version 2 inchangee).

Trame « texte » (court message : CQ, 73, texte libre) :
    0-1   « GT »
    2     version (2)
    3     reserve
    4-13  indicatif de l'emetteur
    14    longueur du texte (octets UTF-8)
    15-   texte (65 octets au plus)

TxPix 0.46 : trames courtes de 56 octets (code de taux 1/3, mot de synchro à part), émises dès
que le contenu y tient ; sinon la trame de 80 octets ci-dessus. Indicatif sur 7 octets (10
caractères parmi A-Z 0-9 /).
  Image  : 0 = 0xB1 ; 1 options (bits 0-2 comme ci-dessus, bits 4-6 type de fichier) ; 2-5 taille ;
           6-9 CRC32 ; 10-16 indicatif ; 17-20 date ; 21-24 locator ; 25 longueur du lien ;
           26-55 lien (30 octets au plus)
  Rx OK  : 0 = 0xB2 ; 1-4 CRC32 ; 5-11 qui a reçu ; 12-18 l'émetteur ; 19 S/N ; 20-23 locator
  Texte  : 0 = 0xB3 ; 1-7 indicatif ; 8 longueur ; 9-55 texte (47 octets au plus)
  Long texte (0.46.4), un morceau par trame, 4 au plus : 0 = 0xB4 ; 1-7 indicatif ; 8-9 numéro du
           message ; 10 morceau (4 bits) et nombre de morceaux (4 bits) ; 11 longueur ; 12-55 texte
"""
import time
import zlib

import modem

MAGIC = b"GX"
MAGIC_OK = b"GK"
MAGIC_TXT = b"GT"
TEXT_MAX = 65
VERSION = 2
FRAME = modem.FRAME_BYTES[modem.BAUD]
HDR = 28
LOC_AT = FRAME - 4                       # locator de l'emetteur, a la fin de la trame d'image
URL_MAX = LOC_AT - HDR
EXTS = ["jpg", "png", "gif", "webp", "bmp", "tif"]


FRAME3 = modem.FRAME3_BYTES            # 0.46 : 56 octets
T3_IMG, T3_OK, T3_TXT, T3_PART = 0xB1, 0xB2, 0xB3, 0xB4
PART_MAX = FRAME3 - 12                   # 0.46.4 : 44 octets de texte par morceau
PARTS_MAX = 4
TEXT_LONG_MAX = PART_MAX * PARTS_MAX     # 176 octets
URL3_MAX = FRAME3 - 26
TEXT3_MAX = FRAME3 - 9
_CALLSET = "\0ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/"


# 0.46 : morceaux fréquents des liens, remplacés par un octet (1 à 31 : jamais dans une adresse)
URL_TOKENS = ("www.qsl.net/", "qsl.net/", "hfimage/", "txpix/", ".free.fr/", "www.", ".com/", ".fr/",
              ".net/", ".org/", ".de/", ".co.uk/", "images/", "radio", "ham", "github.io/", ".it/", ".es/")


def _pack_url3(url):
    """Lien -> (octets, options) pour la trame courte : https:// / http:// retirés (bits 1-2),
    morceaux fréquents en un octet (bit 3), puis deflate si plus court (bit 0)."""
    flags = 0
    u = url.strip()
    if u.lower().startswith("https://"):
        u, flags = u[8:], 2
    elif u.lower().startswith("http://"):
        u, flags = u[7:], 4
    raw = u.encode("utf-8")
    tok = raw
    for i, t in enumerate(URL_TOKENS):
        tok = tok.replace(t.encode(), bytes([i + 1]))
    if len(tok) < len(raw):
        raw, flags = tok, flags | 8
    z = zlib.compress(raw, 9)[2:-4]
    if len(z) < len(raw):
        raw, flags = z, flags | 1
    return raw, flags


def _unpack_url3(raw, flags):
    if flags & 1:
        raw = zlib.decompress(raw, -15)
    if flags & 8:
        for i, t in enumerate(URL_TOKENS):
            raw = raw.replace(bytes([i + 1]), t.encode())
    base = raw.decode("utf-8", "replace")
    if flags & 2:
        base = "https://" + base
    elif flags & 4:
        base = "http://" + base
    return base


def pack_call7(call):
    """Indicatif (10 caractères au plus, A-Z 0-9 /) -> 7 octets."""
    c = "".join(ch for ch in (call or "").upper().strip() if ch in _CALLSET[1:])[:10]
    v = 0
    for ch in c.ljust(10, "\0"):
        v = v * len(_CALLSET) + _CALLSET.index(ch)
    return v.to_bytes(7, "big")


def unpack_call7(raw):
    v = int.from_bytes(raw, "big")
    out = []
    for _ in range(10):
        v, r = divmod(v, len(_CALLSET))
        out.append(_CALLSET[r])
    return "".join(reversed(out)).rstrip("\0").replace("\0", "")


class FrameError(ValueError):
    pass


def valid_locator(loc):
    loc = (loc or "").strip().upper()
    if len(loc) not in (4, 6):
        return ""
    ok = ("A" <= loc[0] <= "R" and "A" <= loc[1] <= "R" and loc[2:4].isdigit() and
          (len(loc) == 4 or ("A" <= loc[4] <= "X" and "A" <= loc[5] <= "X")))
    return loc if ok else ""


def pack_locator(loc):
    """Locator (4 ou 6 caracteres) -> 4 octets (0 = inconnu)."""
    loc = valid_locator(loc)
    if not loc:
        return b"\0\0\0\0"
    a, b = ord(loc[0]) - 65, ord(loc[1]) - 65
    c, d = int(loc[2]), int(loc[3])
    e, f = (ord(loc[4]) - 65, ord(loc[5]) - 65) if len(loc) == 6 else (24, 24)   # 24 : pas de sous-carre
    v = ((((a * 18 + b) * 10 + c) * 10 + d) * 25 + e) * 25 + f
    return (v + 1).to_bytes(4, "big")


def unpack_locator(raw):
    v = int.from_bytes(raw, "big")
    if v == 0 or v > 18 * 18 * 100 * 625:
        return ""
    v -= 1
    v, f = divmod(v, 25)
    v, e = divmod(v, 25)
    v, d = divmod(v, 10)
    v, c = divmod(v, 10)
    a, b = divmod(v, 18)
    loc = chr(65 + a) + chr(65 + b) + str(c) + str(d)
    if e < 24 and f < 24:
        loc += chr(65 + e) + chr(65 + f)
    return valid_locator(loc)


def locator_latlon(loc):
    """Locator -> (lat, lon) du centre du carre, ou None."""
    loc = valid_locator(loc)
    if not loc:
        return None
    lon = (ord(loc[0]) - 65) * 20 - 180 + int(loc[2]) * 2
    lat = (ord(loc[1]) - 65) * 10 - 90 + int(loc[3])
    if len(loc) == 6:
        lon += (ord(loc[4]) - 65) * 5 / 60 + 2.5 / 60
        lat += (ord(loc[5]) - 65) * 2.5 / 60 + 1.25 / 60
    else:
        lon, lat = lon + 1, lat + 0.5
    return lat, lon


def frame_call(callsign):
    """0.49.8 (N9RYT/WAYNE) : l'indicatif tel que l'annonce le transporte (A-Z 0-9 /, 10 caractères)."""
    return "".join(ch for ch in (callsign or "").upper().strip() if ch in _CALLSET[1:])[:10]


def file_call(callsign):
    """Indicatif tel qu'il apparait dans le nom du fichier (lettres et chiffres)."""
    return "".join(c for c in callsign.upper() if c.isalnum()) or "NOCALL"


def file_name(callsign, stamp, ext):
    return "%s_%s.%s" % (file_call(callsign), time.strftime("%Y%m%d_%H%M%S", time.gmtime(stamp)), ext)


def _pack_url(url):
    flags = 0
    u = url.strip()
    if u.lower().startswith("https://"):
        u, flags = u[8:], 2
    elif u.lower().startswith("http://"):
        u, flags = u[7:], 4
    raw = u.encode("utf-8")
    z = zlib.compress(raw, 9)[2:-4]                  # flux deflate brut, sans en-tete
    if len(z) < len(raw):
        raw, flags = z, flags | 1
    return raw, flags


def url_fits(base_url):
    return len(_pack_url(base_url)[0]) <= URL_MAX


def encode(callsign: str, size: int, crc: int, base_url: str, stamp: int, ext: str, loc: str = "") -> bytes:
    e = EXTS.index(ext) if ext in EXTS else 0
    raw3, flags3 = _pack_url3(base_url.rstrip("/") + "/")
    if len(raw3) <= URL3_MAX and size < 1 << 32:          # 0.46 : trame courte
        raw, flags = raw3, flags3
        body = (bytes([T3_IMG, flags | (e << 4)]) + size.to_bytes(4, "big") +
                (crc & 0xFFFFFFFF).to_bytes(4, "big") + pack_call7(callsign) + int(stamp).to_bytes(4, "big") +
                pack_locator(loc) + bytes([len(raw)]) + raw)
        return body.ljust(FRAME3, b"\0")
    raw, flags = _pack_url(base_url.rstrip("/") + "/")
    if len(raw) > URL_MAX:
        raise FrameError("lien du dossier trop long pour la trame (%d octets, maximum %d) : "
                         "raccourcir le dossier sur le serveur" % (len(raw), URL_MAX))
    call = callsign.upper().strip().encode("ascii", "replace")[:10].ljust(10, b"\0")
    e = EXTS.index(ext) if ext in EXTS else 0
    body = (MAGIC + bytes([VERSION, flags]) + size.to_bytes(4, "big") +
            (crc & 0xFFFFFFFF).to_bytes(4, "big") + call + int(stamp).to_bytes(4, "big") +
            bytes([e, len(raw)]) + raw)
    return body.ljust(LOC_AT, b"\0") + pack_locator(loc)


def _call10(c):
    return c.upper().strip().encode("ascii", "replace")[:10].ljust(10, b"\0")


def encode_rxok(my_call: str, to_call: str, crc: int, snr, loc: str = "") -> bytes:
    s = 0 if snr is None else max(-60, min(60, int(round(snr))))
    if True:                                             # 0.46 : toujours en trame courte
        body = (bytes([T3_OK]) + (crc & 0xFFFFFFFF).to_bytes(4, "big") + pack_call7(my_call) +
                pack_call7(to_call) + (s & 0xFF).to_bytes(1, "big") + pack_locator(loc))
        return body.ljust(FRAME3, b"\0")
    body = (MAGIC_OK + bytes([VERSION, 0]) + (crc & 0xFFFFFFFF).to_bytes(4, "big") +
            _call10(my_call) + _call10(to_call) + (s & 0xFF).to_bytes(1, "big") + pack_locator(loc))
    return body.ljust(FRAME, b"\0")


def encode_text(my_call: str, text: str) -> bytes:
    raw = text.strip().encode("utf-8")[:TEXT_MAX]
    while raw:                                   # pas de caractere coupe en deux
        try:
            raw.decode("utf-8")
            break
        except UnicodeDecodeError:
            raw = raw[:-1]
    if len(raw) <= TEXT3_MAX:                            # 0.46 : trame courte
        body = bytes([T3_TXT]) + pack_call7(my_call) + bytes([len(raw)]) + raw
        return body.ljust(FRAME3, b"\0")
    body = MAGIC_TXT + bytes([VERSION, 0]) + _call10(my_call) + bytes([len(raw)]) + raw
    return body.ljust(FRAME, b"\0")


def _utf8_chunks(raw, size):
    """Coupe en morceaux de « size » octets au plus, jamais au milieu d'une lettre accentuée."""
    out = []
    while raw:
        k = min(size, len(raw))
        while k < len(raw) and (raw[k] & 0xC0) == 0x80:     # octet de suite UTF-8 : on recule
            k -= 1
        out.append(raw[:k])
        raw = raw[k:]
    return out


def encode_text_parts(my_call: str, text: str) -> list:
    """0.46.4 : un message -> liste de trames. 65 octets au plus : une trame (comme avant) ;
    au-delà : 2 à 4 morceaux de 44 octets (176 octets au plus, la fin est coupée au-delà)."""
    raw = text.strip().encode("utf-8")
    if len(raw) <= TEXT_MAX:
        return [encode_text(my_call, text)]
    chunks = _utf8_chunks(raw, PART_MAX)[:PARTS_MAX]
    full = b"".join(chunks)
    mid = zlib.crc32(file_call(my_call).encode() + b"|" + full) & 0xFFFF
    out = []
    for i, ch in enumerate(chunks):
        body = (bytes([T3_PART]) + pack_call7(my_call) + mid.to_bytes(2, "big") +
                bytes([(i << 4) | len(chunks), len(ch)]) + ch)
        out.append(body.ljust(FRAME3, b"\0"))
    return out


def text_of_parts(parts: list) -> str:
    """Texte complet d'une liste de trames (celui qui part vraiment)."""
    d = [decode(p) for p in parts]
    if d[0]["type"] == "text":
        return d[0]["text"]
    return b"".join(x["chunk"] for x in d).decode("utf-8", "replace")


def _decode3(p):
    t = p[0]
    if t == T3_PART:
        n = min(p[11], PART_MAX)
        return {"type": "textpart", "from": unpack_call7(p[1:8]), "id": int.from_bytes(p[8:10], "big"),
                "idx": p[10] >> 4, "n": max(1, p[10] & 0x0F), "chunk": bytes(p[12:12 + n])}
    if t == T3_TXT:
        n = min(p[8], TEXT3_MAX)
        return {"type": "text", "from": unpack_call7(p[1:8]), "text": p[9:9 + n].decode("utf-8", "replace")}
    if t == T3_OK:
        sn = p[19] - 256 if p[19] > 127 else p[19]
        return {"type": "rxok", "crc": int.from_bytes(p[1:5], "big"), "from": unpack_call7(p[5:12]),
                "to": unpack_call7(p[12:19]), "snr": sn, "loc": unpack_locator(p[20:24])}
    if t != T3_IMG:
        raise FrameError("trame inconnue")
    flags = p[1] & 0x0F
    e = (p[1] >> 4) & 0x07
    n = min(p[25], URL3_MAX)
    base = _unpack_url3(p[26:26 + n], flags)
    call = unpack_call7(p[10:17])
    stamp = int.from_bytes(p[17:21], "big")
    ext = EXTS[e] if e < len(EXTS) else "jpg"
    name = file_name(call, stamp, ext)
    return {"type": "image", "size": int.from_bytes(p[2:6], "big"), "crc": int.from_bytes(p[6:10], "big"),
            "callsign": call, "stamp": stamp, "name": name, "url": base + name, "loc": unpack_locator(p[21:25])}


def decode(payload: bytes) -> dict:
    if len(payload) == FRAME3:                           # 0.46 : trame courte
        return _decode3(payload)
    if payload[:2] == MAGIC_TXT:
        if payload[2] != VERSION:
            raise FrameError("version de trame %d (mettre TxPix a jour)" % payload[2])
        n = min(payload[14], TEXT_MAX)
        return {"type": "text", "from": payload[4:14].rstrip(b"\0").decode("ascii", "replace"),
                "text": payload[15:15 + n].decode("utf-8", "replace")}
    if payload[:2] == MAGIC_OK:
        if payload[2] != VERSION:
            raise FrameError("version de trame %d (mettre TxPix a jour)" % payload[2])
        s = payload[28] - 256 if payload[28] > 127 else payload[28]
        return {"type": "rxok", "crc": int.from_bytes(payload[4:8], "big"),
                "from": payload[8:18].rstrip(b"\0").decode("ascii", "replace"),
                "to": payload[18:28].rstrip(b"\0").decode("ascii", "replace"), "snr": s,
                "loc": unpack_locator(payload[29:33])}
    if payload[:2] != MAGIC:
        raise FrameError("trame inconnue")
    if payload[2] != VERSION:
        raise FrameError("version de trame %d (mettre TxPix a jour)" % payload[2])
    flags = payload[3]
    n = payload[27]
    raw = payload[HDR:HDR + n]
    if flags & 1:
        raw = zlib.decompress(raw, -15)
    base = raw.decode("utf-8", "replace")
    if flags & 2:
        base = "https://" + base
    elif flags & 4:
        base = "http://" + base
    call = payload[12:22].rstrip(b"\0").decode("ascii", "replace")
    stamp = int.from_bytes(payload[22:26], "big")
    ext = EXTS[payload[26]] if payload[26] < len(EXTS) else "jpg"
    name = file_name(call, stamp, ext)
    return {"type": "image", "size": int.from_bytes(payload[4:8], "big"),
            "crc": int.from_bytes(payload[8:12], "big"),
            "callsign": call, "stamp": stamp, "name": name,
            "url": base + name, "loc": unpack_locator(payload[LOC_AT:LOC_AT + 4]) if HDR + n <= LOC_AT else ""}
