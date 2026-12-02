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
    # retour arriere depuis l'etat 0 (queue)
    s = 0
    bits = np.empty(nsteps, dtype=np.int64)
    for t in range(nsteps - 1, -1, -1):
        bits[t] = s >> (K - 2)
        s = int(_PRED[s, int(dec[t, s])])
    return bits[: nsteps - (K - 1)]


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
