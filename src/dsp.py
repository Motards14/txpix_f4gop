"""TxPix F4GOP - petits outils de traitement du signal, en numpy seul (0.34).

Remplacent scipy (46 Mo, long à charger, surtout sous Windows) : TxPix n'en utilisait que
quelques filtres. Mêmes résultats que scipy là où c'est indiqué (firwin, filtre FIR à états,
hilbert, maximum_filter1d) ; les filtres d'anti-repliement (avant : Butterworth) sont des FIR.
"""
import struct
import wave

import numpy as np


def firwin(numtaps, cutoff, fs):
    """Passe-bas FIR à fenêtre de Hamming, gain 1 en continu (= scipy.signal.firwin par défaut)."""
    m = np.arange(numtaps) - (numtaps - 1) / 2.0
    f = 2.0 * cutoff / fs
    h = f * np.sinc(f * m) * np.hamming(numtaps)
    return h / h.sum()


class Fir:
    """Filtre FIR à états (le signal peut arriver par morceaux), = lfilter(taps, 1, x, zi)."""

    def __init__(self, taps, dtype=float):
        self.taps = np.asarray(taps, dtype=float)
        self.hist = np.zeros(len(self.taps) - 1, dtype)

    def process(self, x, step=1, phase=0):
        """Filtre x ; avec step > 1, ne calcule qu'une sortie sur `step` (décimation), à partir de
        l'indice `phase` de ce morceau. -> sorties filtrées."""
        x = np.asarray(x)
        if not len(x):                            # 0.42 : morceau vide -> rien (l'état ne bouge pas)
            return np.zeros(0, self.hist.dtype)
        buf = np.concatenate([self.hist, x.astype(self.hist.dtype, copy=False)])
        nt = len(self.taps)
        if nt > 1:
            self.hist = buf[len(buf) - (nt - 1):].copy()
        if step == 1:
            return _conv_valid(buf, self.taps)
        idx = np.arange(phase, len(x), step)
        if not len(idx):
            return np.zeros(0, self.hist.dtype)
        # sortie n = somme_k taps[k] * buf[n + nt - 1 - k]
        win = np.lib.stride_tricks.sliding_window_view(buf, nt)[idx]
        return win @ self.taps[::-1]


def _conv_valid(buf, taps):
    if len(buf) < len(taps):                      # np.convolve inverserait les deux : jamais
        return np.zeros(0, buf.dtype)
    if np.iscomplexobj(buf):
        return np.convolve(buf.real, taps, "valid") + 1j * np.convolve(buf.imag, taps, "valid")
    return np.convolve(buf, taps, "valid")


def hilbert(x):
    """Signal analytique (= scipy.signal.hilbert)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    X = np.fft.fft(x)
    h = np.zeros(n)
    if n % 2 == 0:
        h[0] = h[n // 2] = 1
        h[1:n // 2] = 2
    else:
        h[0] = 1
        h[1:(n + 1) // 2] = 2
    return np.fft.ifft(X * h)


def maximum_filter1d(x, size):
    """Maximum glissant centré, bords en miroir (= scipy.ndimage.maximum_filter1d, mode « reflect »).
    Algorithme de van Herk / Gil-Werman : coût indépendant de la taille de la fenêtre."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n == 0 or size <= 1:
        return x.copy()
    h = size // 2
    left, right = h, size - 1 - h
    p = np.pad(x, (left, right), mode="symmetric")
    m = len(p)
    nb = -(-m // size)
    q = np.full(nb * size, -np.inf)
    q[:m] = p
    blocks = q.reshape(nb, size)
    pre = np.maximum.accumulate(blocks, axis=1).ravel()
    suf = np.maximum.accumulate(blocks[:, ::-1], axis=1)[:, ::-1].ravel()
    i = np.arange(n)
    return np.maximum(suf[i], pre[i + size - 1])


def resample(x, fs_in, fs_out):
    """Change la fréquence d'échantillonnage (méthode par FFT, pour les fichiers WAV)."""
    x = np.asarray(x, dtype=float)
    if fs_in == fs_out or not len(x):
        return x.copy()
    n = len(x)
    n_out = int(round(n * float(fs_out) / fs_in))
    X = np.fft.rfft(x)
    k = n_out // 2 + 1
    Y = np.zeros(k, complex)
    m = min(k, len(X))
    Y[:m] = X[:m]
    if n_out < n and n_out % 2 == 0:
        Y[-1] = Y[-1].real
    return np.fft.irfft(Y, n_out) * (n_out / n)


def stretch(x, ratio):
    """Rééchantillonnage d'un rapport quelconque proche de 1 (écart d'horloge simulé) :
    suréchantillonnage x4 par FFT puis interpolation linéaire (erreur < -60 dB)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    up = 4
    xu = resample(x, 1, up)
    n_out = int(n / ratio)
    t = np.arange(n_out) * ratio * up
    return np.interp(t, np.arange(len(xu)), xu)


# ---------------------------------------------------------------------- WAV

def read_wav(path):
    """-> (fs, données) ; PCM 8 / 16 / 24 / 32 bits et flottant 32 / 64 bits, mono ou stéréo
    (tableau 2D pour plusieurs voies), comme scipy.io.wavfile.read."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("fichier WAV illisible")
    pos, fmt, raw = 12, None, None
    while pos + 8 <= len(data):
        cid, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if cid == b"fmt ":
            tag, ch, fs, _, _, bits = struct.unpack("<HHIIHH", body[:16])
            if tag == 0xFFFE and len(body) >= 26:          # WAVE_FORMAT_EXTENSIBLE
                tag = struct.unpack("<H", body[24:26])[0]
            fmt = (tag, ch, fs, bits)
        elif cid == b"data":
            raw = body
        pos += 8 + size + (size & 1)
    if fmt is None or raw is None:
        raise ValueError("fichier WAV incomplet")
    tag, ch, fs, bits = fmt
    w = bits // 8
    raw = raw[:len(raw) - len(raw) % (w * ch)]
    if tag == 3:
        x = np.frombuffer(raw, "<f4" if bits == 32 else "<f8")
    elif tag == 1 and bits == 8:
        x = np.frombuffer(raw, np.uint8).astype(np.int16) - 128
    elif tag == 1 and bits == 16:
        x = np.frombuffer(raw, "<i2")
    elif tag == 1 and bits == 24:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        x = (b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16))
        x = np.where(x >= 1 << 23, x - (1 << 24), x)
    elif tag == 1 and bits == 32:
        x = np.frombuffer(raw, "<i4")
    else:
        raise ValueError("format WAV non pris en charge (%d bits, code %d)" % (bits, tag))
    if ch > 1:
        x = x.reshape(-1, ch)
    return fs, x


def write_wav(path, fs, x):
    """Écrit un WAV mono 16 bits (x : int16, ou flottant entre -1 et 1)."""
    x = np.asarray(x)
    if x.dtype != np.int16:
        x = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(fs))
        w.writeframes(x.astype("<i2").tobytes())
