"""TxPix F4GOP - coupe-QRM de réception (0.37, principe repris d'HFImage, réglé pour la trame GMSK).

Devant le démodulateur, sur le son à 12 kHz :
1. efface tout ce qui est hors de la bande où TxPix cherche ses trames (centre ± 400 Hz :
   260 Hz de trame + ± 190 Hz de rattrapage de fréquence) : BLU voisine, signaux forts à côté ;
2. dans la bande, efface les raies étroites qui dépassent nettement le spectre autour d'elles
   (porteuses, CW, RTTY, « birdies »). Le spectre d'une trame GMSK est une bosse lisse sans raie :
   il n'est pas touché. La trille du début (bits alternés) fait des raies : elle peut être
   effacée, sans effet sur le décodage (la synchro se fait sur le mot de synchro qui suit).

Traitement par blocs (transformée de Fourier glissante, fenêtre de 43 ms), retard fixe ~0,4 s.
numpy seul.
"""
import numpy as np

FS = 12000
N, HOP = 512, 128               # 23,4 Hz par raie, 10,7 ms
HALF_BAND = 400.0               # Hz de part et d'autre du centre
THR_DB = 8.0                    # raie : plus de 8 dB au-dessus de ses « épaules »
SMOOTH = 12                     # trames (~0,13 s) pour lisser la puissance par raie
SHOULDER = 3                    # « épaules » d'une raie : ± 3 raies (± 70 Hz)
MAX_LINES = 8                   # raies traitées au plus par bloc
LINE_AVG = 0.06                 # s : lissage de l'amplitude d'une raie fixe (porteuse, birdie)
LINE_FAST = 0.025               # s : raie manipulée (CW, RTTY) : suivi plus rapide
KEYED = 0.35                    # variation d'amplitude au-delà de laquelle la raie est « manipulée »
_W = np.hanning(N)
_NORM = np.sum(_W ** 2) / HOP


def _box(a, size, axis):
    """Moyenne glissante centrée, bords répétés."""
    pad = [(0, 0)] * a.ndim
    pad[axis] = (size // 2, size - 1 - size // 2)
    ap = np.pad(a, pad, mode="edge")
    c = np.cumsum(ap, axis=axis)
    c = np.concatenate([np.zeros_like(np.take(c, [0], axis=axis)), c], axis=axis)
    n = a.shape[axis]
    return (np.take(c, np.arange(size, size + n), axis=axis) - np.take(c, np.arange(0, n), axis=axis)) / size


def _dilate(b, rt, rf):
    out = b.copy()
    for d in range(1, rt + 1):
        out[d:] |= b[:-d]
        out[:-d] |= b[d:]
    b2 = out.copy()
    for d in range(1, rf + 1):
        out[:, d:] |= b2[:, :-d]
        out[:, :-d] |= b2[:, d:]
    return out


def _reference(P):
    """Niveau de référence de chaque raie : le plus fort de ses deux « épaules », à ± SHOULDER
    raies (± 70 Hz). Une porteuse tombe de plus de 30 dB à cette distance ; la bosse d'une trame
    GMSK, de quelques dB seulement : seules les raies vraiment étroites sont effacées."""
    pad = np.pad(P, ((0, 0), (SHOULDER, SHOULDER)), mode="edge")
    nb = P.shape[1]
    return np.maximum(pad[:, :nb], pad[:, 2 * SHOULDER:2 * SHOULDER + nb])


def _lines(x, fc, fs, thr_db):
    """Raies étroites dans la bande : fréquences (Hz, précises à ~1 Hz) des pics qui dépassent
    leurs « épaules » de plus de thr_db dans le spectre moyen du bloc."""
    pad = np.concatenate([np.zeros(N // 2), x, np.zeros(N // 2)])
    frames = np.lib.stride_tricks.sliding_window_view(pad, N)[::HOP] * _W
    P = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    f = np.fft.rfftfreq(N, 1 / fs)
    inb = np.where(np.abs(f - fc) <= HALF_BAND)[0]
    Pm = P[:, inb].mean(axis=0)
    ref = _reference(Pm[None, :])[0]
    loc = np.r_[False, (Pm[1:-1] >= Pm[:-2]) & (Pm[1:-1] >= Pm[2:]), False]
    cand = np.where(loc & (Pm > ref * 10 ** (thr_db / 10)))[0]
    cand = cand[np.argsort(-Pm[cand])][:MAX_LINES]
    if not len(cand):
        return []
    # fréquence fine : spectre du bloc entier, complété de zéros
    nf = 1 << int(np.ceil(np.log2(len(x) * 4)))
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)), nf))
    ff = np.fft.rfftfreq(nf, 1 / fs)
    out = []
    for k in cand:
        f0 = f[inb][k]
        w = np.where(np.abs(ff - f0) <= fs / N)[0]
        m = w[np.argmax(X[w])]
        if 0 < m < len(X) - 1:
            a, b, c = np.log(X[m - 1:m + 2] + 1e-12)
            d = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else 0.0
            out.append(ff[m] + d * (ff[1] - ff[0]))
        else:
            out.append(ff[m])
    return out


def clean(x, fc, fs=FS, thr_db=None, known=None):
    """Filtre un bloc complet -> (bloc de même longueur, nombre de raies effacées).
    1. raies étroites (porteuses, CW, tonalités RTTY, birdies) : chacune est mesurée (fréquence,
       puis amplitude et phase qui suivent la manipulation, lissées sur 60 ms) et soustraite :
       la trame GMSK ne perd qu'une tranche de ~10 Hz autour de la raie ;
    2. tout ce qui est hors de la bande (centre ± 400 Hz) est effacé."""
    x = np.asarray(x, dtype=np.float64).copy()
    thr = THR_DB if thr_db is None else thr_db
    found = _lines(x, fc, fs, thr)
    # known : raies confirmées par le flux (vues dans plusieurs blocs) ; sans flux, celles du bloc
    lines = (list(found) if known is None else list(known))[:MAX_LINES]
    if lines:
        t = np.arange(len(x)) / fs

        def box(z, L):
            c = np.concatenate([[0], np.cumsum(z)])
            h = L // 2
            i = np.arange(len(z))
            lo, hi = np.clip(i - h, 0, len(z)), np.clip(i - h + L, 0, len(z))
            return (c[hi] - c[lo]) / L

        def smooth(z, sec):                       # moyenne glissante deux fois (triangle)
            L = max(3, int(sec * fs))
            return box(box(z, L), L)
        q = len(x) // 4
        for f0 in lines:
            ph = np.exp(-2j * np.pi * f0 * t)
            z = x * ph
            lp = smooth(z, LINE_AVG)
            e = np.abs(lp[q:-q])
            if e.mean() > 0 and e.std() / e.mean() > KEYED:      # raie manipulée (CW, RTTY) : suivi rapide
                lp = smooth(z, LINE_FAST)
            x -= 2.0 * (lp * np.conj(ph)).real
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / fs)
    d = np.abs(f - fc)
    g = np.clip((HALF_BAND + 50.0 - d) / 50.0, 0.0, 1.0)        # bord adouci sur 50 Hz
    return np.fft.irfft(X * g, len(x)), found


class QrmFilter:
    """Version en flux : on donne des morceaux, on récupère des morceaux (retard fixe CTX + BLOCK)."""
    BLOCK, CTX = 3072, 1536

    KEEP = 20                     # blocs (~5 s) pendant lesquels une raie installée reste soustraite
    LONG = 8                      # blocs (~2 s, plus que la trille de 1,1 s) : au-delà, la raie est « installée »
    CONFIRM = 2                   # une raie doit être vue dans 2 blocs de suite avant d'être soustraite
                                  # (le bruit fait parfois une fausse raie, jamais deux fois au même endroit)

    def __init__(self, fc):
        self.fc = float(fc)
        self.buf = np.zeros(self.CTX)
        self.n = 0
        self.known = {}           # raie confirmée -> (dernier bloc où elle a été vue, premier bloc)
        self.cand = {}            # raie vue dans le bloc précédent -> nombre de blocs de suite
        self.seen = set()         # raies vues depuis le début (arrondies, pour le Journal)

    def process(self, x):
        self.buf = np.concatenate([self.buf, np.asarray(x, dtype=np.float64)])
        out = []
        need = self.CTX + self.BLOCK + self.CTX
        while len(self.buf) >= need:
            self.n += 1
            blk = self.buf[:need]
            found = _lines(blk, self.fc, FS, THR_DB)
            cand = {}
            for f in found:
                prev = [k for k in self.cand if abs(k - f) <= 3.0]
                cand[f] = 1 + max([self.cand[k] for k in prev] or [0])
                if cand[f] >= self.CONFIRM:
                    first = self.n
                    for k in [k for k in self.known if abs(k - f) <= 3.0]:
                        first = min(first, self.known.pop(k)[1])
                    self.known[f] = (self.n, first)
                    self.seen.add(int(round(f)))
            self.cand = cand
            # une raie installée depuis longtemps (QRM) reste soustraite un moment si le signal la
            # masque ; une raie brève (la trille du début de NOTRE trame : une porteuse de 1,1 s)
            # est lâchée dès qu'elle disparaît, pour ne pas creuser le centre de la trame qui suit
            self.known = {f: (b, a) for f, (b, a) in self.known.items()
                          if self.n - b <= (self.KEEP if b - a >= self.LONG else 0)}
            y, _ = clean(blk, self.fc, known=list(self.known))
            out.append(y[self.CTX:self.CTX + self.BLOCK])
            self.buf = self.buf[self.BLOCK:]
        return np.concatenate(out) if out else np.zeros(0)

    def flush(self):
        """Pousse du silence pour sortir ce qui reste dans le filtre."""
        return self.process(np.zeros(self.BLOCK + 2 * self.CTX))
