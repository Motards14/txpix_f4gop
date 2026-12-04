"""TxPix F4GOP - Correction d'erreurs.

Code convolutif K=7, taux 1/2 (polynomes 171/133 octal, standard NASA),
decodage de Viterbi a decision souple, entrelacement pseudo-aleatoire,
blanchiment des donnees et CRC-16.
"""
import numpy as np

K = 7
NSTATES = 1 << (K - 1)          # 64 etats
G1, G2 = 0o171, 0o133


def _parity(x):
    return bin(x).count("1") & 1


# Tables : pour chaque etat suivant ns, ses deux predecesseurs et les bits emis
_PRED = np.zeros((NSTATES, 2), dtype=np.int64)
_OUT = np.zeros((NSTATES, 2, 2), dtype=np.float64)   # +1/-1 attendus
for ns in range(NSTATES):
    b = ns >> (K - 2)
    for j in range(2):
        p = ((ns << 1) & (NSTATES - 1)) | j
        reg = (b << (K - 1)) | p
        _PRED[ns, j] = p
        _OUT[ns, j, 0] = 1.0 if _parity(reg & G1) else -1.0
        _OUT[ns, j, 1] = 1.0 if _parity(reg & G2) else -1.0


def conv_encode(bits):
    """bits: tableau de 0/1. Ajoute K-1 bits de queue (retour a l'etat 0)."""
    bits = np.concatenate([np.asarray(bits, dtype=np.int64), np.zeros(K - 1, np.int64)])
    out = np.empty(2 * len(bits), dtype=np.int64)
    s = 0
    for i, b in enumerate(bits):
        reg = (int(b) << (K - 1)) | s
        out[2 * i] = _parity(reg & G1)
        out[2 * i + 1] = _parity(reg & G2)
        s = reg >> 1
    return out


def viterbi_decode(soft):
    """soft: valeurs souples (positif = bit 1), longueur 2*(n+K-1).
    Retourne les n bits d'information.
    0.23 : metriques de branche calculees d'un coup et normalisation espacee (environ 2 fois plus
    rapide, memes decisions)."""
    soft = np.asarray(soft, dtype=np.float64).reshape(-1, 2)
    nsteps = len(soft)
    bm0 = soft @ _OUT[:, 0, :].T                  # (pas, etats) : metrique si le predecesseur 0
    bm1 = soft @ _OUT[:, 1, :].T
    pm = np.full(NSTATES, -1e9)
    pm[0] = 0.0
    dec = np.empty((nsteps, NSTATES), dtype=bool)
    p0, p1 = _PRED[:, 0], _PRED[:, 1]
    for t in range(nsteps):
        c0 = pm[p0] + bm0[t]
        c1 = pm[p1] + bm1[t]
        ch = c1 > c0
        dec[t] = ch
        pm = np.maximum(c0, c1)
        if t & 31 == 31:
            pm -= pm.max()
            if t & 255 == 255:
                _yield()                 # 0.46.7 : laisse passer l'affichage (Windows)
    # retour arriere depuis l'etat 0 (queue)
    s = 0
    bits = np.empty(nsteps, dtype=np.int64)
    for t in range(nsteps - 1, -1, -1):
        bits[t] = s >> (K - 2)
        s = int(_PRED[s, int(dec[t, s])])
    return bits[: nsteps - (K - 1)]


# ------------------------------------------------- TxPix 0.46 : code de taux 1/3 (trame courte)
G3 = (0o171, 0o133, 0o165)       # K=7, taux 1/3 (les deux polynomes NASA + 165)
_OUT3 = np.zeros((NSTATES, 2, 3), dtype=np.float64)
for _ns in range(NSTATES):
    _b = _ns >> (K - 2)
    for _j in range(2):
        _reg = (_b << (K - 1)) | (((_ns << 1) & (NSTATES - 1)) | _j)
        for _g in range(3):
            _OUT3[_ns, _j, _g] = 1.0 if _parity(_reg & G3[_g]) else -1.0


def conv_encode3(bits):
    """Taux 1/3 : 3 bits codés par bit (plus les K-1 bits de queue)."""
    bits = np.concatenate([np.asarray(bits, dtype=np.int64), np.zeros(K - 1, np.int64)])
    out = np.empty(3 * len(bits), dtype=np.int64)
    s = 0
    for i, b in enumerate(bits):
        reg = (int(b) << (K - 1)) | s
        for g in range(3):
            out[3 * i + g] = _parity(reg & G3[g])
        s = reg >> 1
    return out


def viterbi_decode3(soft):
    """Comme viterbi_decode, pour le taux 1/3 (longueur 3*(n+K-1))."""
    soft = np.asarray(soft, dtype=np.float64).reshape(-1, 3)
    nsteps = len(soft)
    bm0 = soft @ _OUT3[:, 0, :].T
    bm1 = soft @ _OUT3[:, 1, :].T
    pm = np.full(NSTATES, -1e9)
    pm[0] = 0.0
    dec = np.empty((nsteps, NSTATES), dtype=bool)
    p0, p1 = _PRED[:, 0], _PRED[:, 1]
    for t in range(nsteps):
        c0 = pm[p0] + bm0[t]
        c1 = pm[p1] + bm1[t]
        dec[t] = c1 > c0
        pm = np.maximum(c0, c1)
        if t & 31 == 31:
            pm -= pm.max()
            if t & 255 == 255:
                _yield()                 # 0.46.7 : laisse passer l'affichage (Windows)
    s = 0
    bits = np.empty(nsteps, dtype=np.int64)
    for t in range(nsteps - 1, -1, -1):
        bits[t] = s >> (K - 2)
        s = int(_PRED[s, int(dec[t, s])])
    return bits[: nsteps - (K - 1)]


import time as _time


def _yield():
    """0.46.7 : rend la main aux autres fils (affichage) pendant un long décodage ; sous Windows,
    un fil de calcul peut sinon garder Python plusieurs dizaines de ms."""
    _time.sleep(0)


_perm_cache = {}


def interleave_perm(n, seed=0x46344750):   # "F4GP"
    if n not in _perm_cache:
        _perm_cache[n] = np.random.RandomState(seed & 0xFFFFFFFF).permutation(n)
    return _perm_cache[n]


def interleave(x):
    return np.asarray(x)[interleave_perm(len(x))]


def deinterleave(x):
    x = np.asarray(x)
    out = np.empty_like(x)
    out[interleave_perm(len(x))] = x
    return out


_white_cache = {}


def whiten(bits):
    n = len(bits)
    if n not in _white_cache:
        _white_cache[n] = np.random.RandomState(0x5A5A).randint(0, 2, n)
    return np.asarray(bits) ^ _white_cache[n]


def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


def bytes_to_bits(data: bytes):
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8)).astype(np.int64)


def bits_to_bytes(bits):
    return np.packbits(np.asarray(bits, dtype=np.uint8)).tobytes()
