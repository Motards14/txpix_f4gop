"""TxPix F4GOP - Modem GMSK audio pour la HF (SSB).

Emission  : bits -> filtre gaussien (BT=0,5) -> modulation de frequence h=0,5
            -> sous-porteuse audio (1500 Hz par defaut).
Reception : retour en bande de base (10 echantillons par symbole), detection
            differentielle (non coherente, resiste au fading), CAF, recherche
            du mot de synchro, suivi d'horloge, Viterbi et CRC.
            Tout se fait en flux continu (morceau par morceau).

Une trame = mot de synchro (32 bits) + bloc code (taux 1/2, entrelace).
Une seule vitesse : 250 bauds (environ 260 Hz de large), trame d'environ 5,5 s.
"""
import numpy as np
from dsp import Fir, firwin, maximum_filter1d   # 0.34 : numpy seul (plus de scipy)

import zlib

from fec import (conv_encode, viterbi_decode, interleave, deinterleave, whiten,
                 bytes_to_bits, bits_to_bytes, K, conv_encode3, viterbi_decode3)

CRC_BYTES = 4                 # CRC-32 : evite les fausses trames dans le bruit


def _crc(data):
    return zlib.crc32(data).to_bytes(4, "big")

FS = 12000                    # frequence d'echantillonnage interne (simulation)
FC = 1500.0
BT = 0.5                      # 0,5 : oeil bien plus ouvert en detection differentielle
H = 0.5
SPS_RX = 12                   # echantillons par symbole a la reception (12000 / 250 / 4)

# vitesse -> octets par trame (contenu utile, hors CRC)
BAUD = 250
FRAME_BYTES = {250: 80}       # une trame = une annonce hybride
BAUDS = (250,)

SYNC_WORD = 0x1ACFFC1D        # mot de synchro CCSDS, bonne autocorrelation
SYNC_BITS = np.array([(SYNC_WORD >> (31 - i)) & 1 for i in range(32)], dtype=np.int64)
SYNC_NRZ = 2.0 * SYNC_BITS - 1.0
NSYNC = len(SYNC_BITS)

# TxPix 0.46 : trame courte de 56 octets, code de taux 1/3 (environ 2 dB de mieux dans le bruit
# que la trame de 80 octets au taux 1/2) et son propre mot de synchro, très différent du premier :
# le récepteur sait tout de suite quelle trame il a devant lui. La trame de 80 octets reste émise
# quand le contenu ne tient pas dans 56 (lien très long, texte long) et reste toujours décodée.
FRAME3_BYTES = 56
SYNC3_WORD = 0x2A5D1B61
SYNC3_BITS = np.array([(SYNC3_WORD >> (31 - i)) & 1 for i in range(32)], dtype=np.int64)
SYNC3_NRZ = 2.0 * SYNC3_BITS - 1.0
FRAME_SIZES = (FRAME3_BYTES, 80)

PREAMBLE_SYMBOLS = 24         # bits pseudo-aleatoires apres la trille
TAIL_SYMBOLS = 8


def coded_bits(baud, nb=None):
    nb = nb or FRAME_BYTES[baud]
    rate = 3 if nb == FRAME3_BYTES else 2
    return rate * ((nb + CRC_BYTES) * 8 + K - 1)


def frame_symbols(baud, nb=None):
    return NSYNC + coded_bits(baud, nb)


def frame_seconds(baud, nb=None):
    return frame_symbols(baud, nb) / baud


def net_rate(baud, data_overhead=3):
    """Octets d'image par seconde (hors en-tete de bloc)."""
    return (FRAME_BYTES[baud] - data_overhead) / frame_seconds(baud)


def freq_search_offsets(baud):
    """Decalages essayes en reception : la CAF couvre +-baud/4 (+-62 Hz) ;
    trois canaux decales de baud/2 couvrent +-190 Hz."""
    return [-baud / 2.0, 0.0, baud / 2.0]


# ----------------------------------------------------------------- emission

def _gauss_taps(sps):
    sigma = np.sqrt(np.log(2)) / (2 * np.pi * BT)        # en periodes symbole
    t = np.arange(-2 * sps, 2 * sps + 1) / sps
    g = np.exp(-t ** 2 / (2 * sigma ** 2))
    return g / g.sum()


def encode_frame(payload: bytes, baud):
    nb = len(payload)
    if nb not in (FRAME_BYTES[baud], FRAME3_BYTES):
        raise ValueError("une trame contient %d ou %d octets" % (FRAME3_BYTES, FRAME_BYTES[baud]))
    data = payload + _crc(payload)
    bits = whiten(bytes_to_bits(data))
    if nb == FRAME3_BYTES:
        return np.concatenate([SYNC3_BITS, interleave(conv_encode3(bits))])
    coded = interleave(conv_encode(bits))
    return np.concatenate([SYNC_BITS, coded])


TRILL_SYMBOLS = 100           # 0.46 : 0,4 s de « trille » au début (avant : 1,1 s, comme EZ Pix)


def transmission_bits(payloads, baud):
    """Trille (bits alternés) + courte séquence pseudo-aléatoire + trames + queue."""
    prbs = np.random.RandomState(0x4F50).randint(0, 2, PREAMBLE_SYMBOLS + TAIL_SYMBOLS)
    trill = np.arange(TRILL_SYMBOLS) & 1
    parts = [trill, prbs[:PREAMBLE_SYMBOLS]] + [encode_frame(p, baud) for p in payloads]
    parts.append(prbs[PREAMBLE_SYMBOLS:])
    return np.concatenate(parts)


class TxStream:
    """Fabrique le signal audio morceau par morceau (pas besoin de tout
    garder en memoire pour une emission longue). Rapide a toute frequence
    d'echantillonnage : chaque echantillon ne depend que de 6 symboles."""

    def __init__(self, bits, baud, fc=FC, fs=FS, amplitude=0.7):
        self.sps = fs // baud
        self.bits = np.asarray(bits)
        self.nrz = 2.0 * self.bits - 1.0
        self.fs, self.fc, self.amp = fs, fc, amplitude
        self.pulse = np.convolve(np.ones(self.sps), _gauss_taps(self.sps))   # 5*sps
        self.total = len(self.bits) * self.sps
        self.pos = 0
        self.phase = 0.0
        self.ramp = int(0.005 * fs)

    def remaining(self):
        return self.total - self.pos

    def _phase_chunk(self, n):
        n = min(n, self.total - self.pos)
        a, b = self.pos, self.pos + n
        t = np.arange(a, b)
        k0 = t // self.sps
        freq = np.zeros(n)
        for j in range(-3, 3):
            k = k0 + j
            u = t - k * self.sps + 2 * self.sps
            ok = (k >= 0) & (k < len(self.nrz)) & (u >= 0) & (u < len(self.pulse))
            freq[ok] += self.nrz[k[ok]] * self.pulse[u[ok]]
        ph = self.phase + np.cumsum(np.pi * H * freq / self.sps)
        self.phase = ph[-1] % (2 * np.pi)
        env = np.full(n, self.amp)
        r = self.ramp
        if a < r:
            m = t < r
            env[m] *= 0.5 - 0.5 * np.cos(np.pi * t[m] / r)
        if b > self.total - r:
            m = t >= self.total - r
            env[m] *= 0.5 - 0.5 * np.cos(np.pi * (self.total - t[m]) / r)
        self.pos = b
        return t, ph, env

    def read(self, n):
        """Signal audio reel."""
        t, ph, env = self._phase_chunk(n) if self.remaining() > 0 else (None, None, None)
        if t is None:
            return np.zeros(0)
        return env * np.cos(2 * np.pi * self.fc * t / self.fs + ph)

    def read_analytic(self, n):
        """Signal analytique (pour le simulateur de canal)."""
        t, ph, env = self._phase_chunk(n) if self.remaining() > 0 else (None, None, None)
        if t is None:
            return np.zeros(0, complex)
        return env * np.exp(1j * (2 * np.pi * self.fc * t / self.fs + ph))


def modulate(payloads, baud, fc=FC, fs=FS, amplitude=0.7):
    tx = TxStream(transmission_bits(payloads, baud), baud, fc, fs, amplitude)
    return tx.read(tx.total)


# ---------------------------------------------------------------- reception

class Downconverter:
    """Audio 12 kHz -> bande de base complexe a 10 echantillons/symbole,
    avec etat : on peut lui donner le signal par morceaux."""

    def __init__(self, baud, fc):
        self.dec = FS // (SPS_RX * baud)
        self.fc = fc
        self.ph = 0.0
        # anti-repliement avant décimation (0.34 : FIR ; avant : Butterworth d'ordre 6 à 600 Hz)
        self.aa = Fir(firwin(61, min(0.45 * FS / self.dec, 2.8 * baud), FS), complex)
        self.taps = firwin(8 * SPS_RX + 1, 0.6 * baud, SPS_RX * baud)
        self.mf = Fir(self.taps, complex)
        self.phase_idx = 0                         # position dans la decimation

    def process(self, audio):
        w = 2 * np.pi * self.fc / FS
        ph = self.ph + w * np.arange(len(audio))
        self.ph = (self.ph + w * len(audio)) % (2 * np.pi)
        z = 2.0 * audio * np.exp(-1j * ph)
        if self.dec > 1:
            start = (-self.phase_idx) % self.dec
            z = self.aa.process(z, self.dec, start)
            self.phase_idx = (self.phase_idx + len(audio)) % self.dec
        return self.mf.process(z)


def _afc_phase(d):
    """Rotation par symbole due au decalage de frequence (donnees +-pi/2 retirees)."""
    return np.angle(-np.sum(d ** 2 / (np.abs(d) + 1e-12))) / 2


def _decode_soft(soft, baud, nb=None):
    nb = nb or FRAME_BYTES[baud]
    coded = soft[NSYNC:]
    coded = np.clip(coded / (np.mean(np.abs(coded)) + 1e-12), -4, 4)
    if nb == FRAME3_BYTES:
        bits = viterbi_decode3(deinterleave(coded))
    else:
        bits = viterbi_decode(deinterleave(coded))
    data = bits_to_bytes(whiten(bits))
    payload, rx_crc = data[:nb], data[nb:nb + CRC_BYTES]
    return payload if _crc(payload) == rx_crc else None


def _sample_with_tracking(d, n0, nsym, phi, both=False, idx_out=None):
    """Valeurs souples d'une trame en suivant l'horloge (fenetres de 64 symboles).
    both=True : aussi la version remise à niveau fenêtre par fenêtre (celle d'avant 0.45.1)."""
    sps = SPS_RX
    rot = np.exp(-1j * phi)
    out = np.empty(nsym)
    win = np.empty(nsym)
    offset = 0
    for k0 in range(0, nsym, 64):
        k = np.arange(k0, min(k0 + 64, nsym))
        if k0 > 0:
            e = {}
            for delta in (-1, 0, 1):
                idx = (n0 + k * sps + offset + delta).clip(0, len(d) - 1)
                e[delta] = np.sum(np.abs((d[idx] * rot).imag))
            best = max(e, key=e.get)
            if best != 0 and e[best] > 1.03 * e[0]:
                offset += best
        idx = (n0 + k * sps + offset).clip(0, len(d) - 1)
        if idx_out is not None:
            idx_out.append(idx)
        v = d[idx] * rot
        out[k] = v.imag
        win[k] = v.imag / (np.mean(np.abs(v)) + 1e-12)
    # TxPix 0.45.1 : une seule échelle pour toute la trame (avant : remise à niveau toutes les
    # 64 symboles). Dans un creux de fading, les bits noyés gardent leur faible poids au lieu de
    # compter autant que les bons. Banc, canal ITU Moyen à 0 dB : 15 -> 22 trames sur 30.
    out = out / (np.mean(np.abs(out)) + 1e-12)
    return (out, win) if both else out


class _Channel:
    """Un canal de reception, centre sur fc + decalage."""

    def __init__(self, baud, fc):
        self.baud = baud
        self.dc = Downconverter(baud, fc)
        self.buf = np.zeros(0, complex)
        self.base = 0             # indice absolu du premier echantillon de buf
        self.searched = 0         # indice absolu jusqu'ou la synchro a ete cherchee
        self.flen = max(frame_symbols(baud, n) for n in FRAME_SIZES) * SPS_RX
        self.failed = []          # 0.45.1 : copies ratées récentes (position absolue, soft)


# TxPix 0.44.7 : part minimale du mot de synchro reconnue avant un décodage complet
SYNC_MIN = 0.78          # 0.46 : 25 bits sur 32 (avant 24) : 2,5 fois moins d'essais dans le bruit
# mot de synchro presque parfait : une vraie trame est là (bruit seul : 0,88 au plus sur le banc)
SYNC_STRONG = 0.94
# 0.49.6 : « annonce entendue mais pas décodée » : synchro presque parfaite (bruit seul : 0 en 10 min ;
# 0,88 donnait 1 à 3 fausses alertes en 5 min)
SYNC_MISSED = SYNC_STRONG

# TxPix 0.44.5 : temps passé dans chaque partie du décodeur (« Mesurer la vitesse »)
import time as _time
PROF = {"mélange": 0.0, "recherche": 0.0, "essais": 0.0, "n_essais": 0, "n_trames": 0}


class StreamDemod:
    """Demodulateur en flux : feed(audio 12 kHz) -> liste de trames decodees.

    Chaque trame : dict(payload, time (s), freq_offset (Hz), corr)."""

    def __init__(self, baud, fc=FC, threshold=0.2):
        self.baud, self.fc, self.threshold = baud, fc, threshold
        self.chans = [(off, _Channel(baud, fc + off)) for off in freq_search_offsets(baud)]
        self.recent = []          # (temps, payload) pour eliminer les doublons
        self.last_sync = 0.0
        self.last_strong = 0.0    # TxPix 0.44.7 : dernier mot de synchro presque parfait
        # TxPix 0.49.6 : vraies trames (synchro forte) non décodées : (heure, position en s dans le flux)
        self.missed = []

    def feed(self, audio):
        if not len(audio):                        # 0.42 : morceau vide (coupe-QRM) : rien à faire
            return []
        found = []
        for off, ch in self.chans:
            t = _time.perf_counter()
            ch.buf = np.concatenate([ch.buf, ch.dc.process(np.asarray(audio, float))])
            PROF["mélange"] += _time.perf_counter() - t
            found += self._search(ch, off)
        found.sort(key=lambda r: r["time"])
        if self.missed and found:                 # 0.49.6 : la même trame décodée sur un autre canal
            tol = 8.0 / self.baud
            self.missed = [m for m in self.missed if all(abs(r["time"] - m[1]) > tol for r in found)]
        out = []
        for r in found:
            if any(abs(r["time"] - t) < 1.0 and r["payload"] == p for t, p in self.recent):
                continue
            self.recent.append((r["time"], r["payload"]))
            out.append(r)
        self.recent = self.recent[-50:]
        return out

    def flush(self, seconds=None):
        """Fin de reception : pousse du silence pour vider les filtres."""
        n = int((seconds or 1.0 + 20.0 / self.baud) * FS)
        return self.feed(np.zeros(n))

    def _combine(self, ch, pos, soft, nb):
        """TxPix 0.45.1 : annonce répétée (2× ou 3×) dont aucune copie ne passe seule : les copies
        sont émises l'une après l'autre, exactement une trame d'écart ; on additionne leurs valeurs
        souples (la précédente, puis les deux précédentes) avant le décodage.
        Banc, bruit seul à -7 dB : 0 -> 16 annonces sur 20 en 2×, 0 -> 20 en 3×."""
        step = frame_symbols(self.baud, nb) * SPS_RX
        tol = 2 * SPS_RX
        prev = [(pos - p, sf) for p, sf, n in ch.failed if n == nb and pos - p > step - tol]
        one = [sf for dp, sf in prev if abs(dp - step) <= tol]
        two = [sf for dp, sf in prev if abs(dp - 2 * step) <= 2 * tol]
        payload = None
        for sf in one:
            payload = _decode_soft(soft + sf, self.baud, nb)
            if payload is not None:
                break
        if payload is None and one and two:
            payload = _decode_soft(soft + one[0] + two[0], self.baud, nb)
        if payload is not None:
            PROF["n_combinées"] = PROF.get("n_combinées", 0) + 1
        ch.failed = [(p, sf, n) for p, sf, n in ch.failed if pos - p < 2 * step + 4 * tol][-60:] + [(pos, soft, nb)]
        return payload

    def _search(self, ch, off):
        t_search = _time.perf_counter()
        sps, flen = SPS_RX, ch.flen
        span = NSYNC * sps
        buf = ch.buf
        last_start = ch.base + len(buf) - flen - 2 * sps     # derniere position decodable
        if last_start <= ch.searched:
            return []
        d = np.zeros(len(buf), complex)
        d[sps:] = buf[sps:] * np.conj(buf[:-sps])
        lo = max(ch.searched - ch.base, sps)
        hi = last_start - ch.base
        phi_c = _afc_phase(d[lo: hi + flen])
        s = (d * np.exp(-1j * phi_c)).imag
        L = hi - lo + 1
        # 0.46 : les deux mots de synchro (trame courte de 56 octets, trame de 80 octets)
        cands = []
        for nb, ref in ((FRAME3_BYTES, SYNC3_NRZ), (FRAME_BYTES[self.baud], SYNC_NRZ)):
            num = np.zeros(L)
            den = np.zeros(L)
            for k in range(NSYNC):
                seg = s[lo + k * sps: lo + k * sps + L]
                num += ref[k] * seg
                den += np.abs(seg)
            corr = num / (den + 1e-9)
            if len(corr) and corr.max() > 0.6:    # mot de synchro vu (voyant « Sync »)
                import time as _t
                self.last_sync = _t.time()
            locmax = corr == maximum_filter1d(corr, size=16 * sps + 1)
            cand = np.where(locmax & (corr > self.threshold))[0]
            cand = cand[np.argsort(-corr[cand])][: 4 * (L // flen + 1)]
            cands += [(float(corr[c]), int(c), nb, ref) for c in cand]
        cands.sort(key=lambda t: -t[0])
        results, taken = [], []
        t_try = _time.perf_counter()
        PROF["recherche"] += t_try - t_search
        for cval, c, nb, ref in cands:
            n0 = lo + c
            fl = frame_symbols(self.baud, nb) * sps
            if any(abs(n0 - p) < fl - 8 * sps for p in taken):
                continue
            phi = _afc_phase(d[n0:n0 + fl])
            # TxPix 0.44.7 : le mot de synchro d'abord (32 symboles, sans suivi d'horloge : identique
            # au début de la trame complète) ; décodage complet seulement s'il ressemble au bon.
            # Banc : même sensibilité de -8 à -4 dB, 15 fois moins de décodages dans le bruit.
            sync = _sample_with_tracking(d, n0, NSYNC, phi)
            agree = np.mean(np.sign(sync) == ref)
            if agree >= SYNC_STRONG:
                self.last_strong = _time.time()  # vraie trame très probable (« Attendre fréquence libre »)
            if agree < SYNC_MIN:
                continue
            PROF["n_essais"] += 1
            _time.sleep(0)                        # 0.46.7 : l'affichage passe entre deux essais
            idxs = []
            soft, win = _sample_with_tracking(d, n0, frame_symbols(self.baud, nb), phi, both=True, idx_out=idxs)
            payload = _decode_soft(soft, self.baud, nb)
            if payload is None:                   # 0.45.1 : l'ancienne échelle, un peu meilleure
                payload = _decode_soft(win, self.baud, nb)  # parfois dans le bruit sans fading
            if payload is None:
                payload = self._combine(ch, ch.base + n0, soft, nb)
            if payload is None:
                if agree >= SYNC_MISSED:          # 0.49.6 : vraie trame entendue mais pas décodée
                    self.missed = self.missed[-20:] + [(_time.time(), (ch.base + n0) / (SPS_RX * self.baud))]
                continue
            PROF["n_trames"] += 1
            taken.append(n0)
            # 0.46.9 : écart de fréquence précis : on connaît maintenant les bits émis
            try:
                ii = np.concatenate(idxs)[:frame_symbols(self.baud, nb)]
                sgn = 2.0 * encode_frame(payload, self.baud)[:len(ii)] - 1.0
                phi = float(np.angle(np.sum(d[ii] * (-1j) * sgn)))
            except Exception:
                pass
            results.append({
                "payload": payload,
                "time": (ch.base + n0) / (SPS_RX * self.baud),
                "freq_offset": off + phi * self.baud / (2 * np.pi),
                "corr": cval,
                "seconds": frame_seconds(self.baud, nb),
            })
        PROF["essais"] += _time.perf_counter() - t_try
        ch.searched = last_start + 1
        # on garde une trame + marge pour la recherche suivante
        keep = flen + span + 4 * sps
        if len(buf) > keep:
            cut = len(buf) - keep
            ch.buf = buf[cut:]
            ch.base += cut
        return results


def demodulate(audio, baud, fc=FC, chunk_s=1.0):
    """Decodage d'un enregistrement complet (passe par le flux)."""
    sd = StreamDemod(baud, fc)
    out = []
    step = int(chunk_s * FS)
    for i in range(0, len(audio), step):
        out += sd.feed(audio[i:i + step])
    out += sd.flush()
    return out
