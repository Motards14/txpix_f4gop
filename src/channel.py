"""TxPix F4GOP - Simulateur de canal HF (modele de Watterson, ITU-R F.1487).

Deux trajets de meme puissance, chacun avec un fading de Rayleigh
(etalement Doppler gaussien) et un retard entre les trajets.
Le SNR est donne dans 2500 Hz, comme pour FT8 / WSJT-X.
"""
import numpy as np
from dsp import hilbert, stretch           # 0.34 : numpy seul (plus de scipy)

FS = 12000

# nom : (retard entre trajets en ms, etalement Doppler en Hz)
CHANNELS = {
    "AWGN": None,
    "Bon (ITU Good)": (0.5, 0.1),
    "Moyen (ITU Moderate)": (1.0, 0.5),
    "Mauvais (ITU Poor)": (2.0, 1.0),
    "NVIS": (7.0, 1.0),
}


def _fading_gain(n, spread_hz, rng):
    """Gain complexe de Rayleigh, puissance moyenne 1, spectre Doppler gaussien."""
    fs_low = 50.0
    sigma_f = spread_hz / 2.0                      # spread = 2 sigma
    sigma_t = 1.0 / (2 * np.pi * sigma_f) * fs_low
    t = np.arange(-int(4 * sigma_t) - 1, int(4 * sigma_t) + 2)
    n_low = int(n / FS * fs_low) + 200 + 2 * len(t)
    w = (rng.standard_normal(n_low) + 1j * rng.standard_normal(n_low)) / np.sqrt(2)
    g = np.exp(-t ** 2 / (2 * sigma_t ** 2))
    g /= np.sqrt(np.sum(g ** 2))
    w = np.convolve(w, g, mode="same")
    x_old = np.arange(n_low) / fs_low
    x_new = np.arange(n) / FS + 2.0                # on saute le debut
    return np.interp(x_new, x_old, w.real) + 1j * np.interp(x_new, x_old, w.imag)


def apply_channel(audio, snr_db, channel="AWGN", freq_offset=0.0, clock_ppm=0.0, seed=None):
    rng = np.random.default_rng(seed)
    x = np.asarray(audio, dtype=np.float64)

    # ecart d'horloge entre les deux cartes son
    if clock_ppm:
        up = 100000
        down = int(round(up * (1 + clock_ppm * 1e-6)))
        x = stretch(x, down / up)

    a = hilbert(x)
    n = len(a)
    params = CHANNELS[channel]
    if params is not None:
        delay_ms, spread = params
        dly = int(round(delay_ms * 1e-3 * FS))
        a2 = np.concatenate([np.zeros(dly, complex), a[:n - dly]])
        g1 = _fading_gain(n, spread, rng)
        g2 = _fading_gain(n, spread, rng)
        a = (g1 * a + g2 * a2) / np.sqrt(2)

    if freq_offset:
        a = a * np.exp(2j * np.pi * freq_offset * np.arange(n) / FS)

    y = a.real
    # puissance du signal mesuree sur la partie active (signal emis)
    active = np.abs(audio) > 1e-6
    p_sig = np.mean(np.asarray(audio)[active] ** 2)
    p_noise_2500 = p_sig / 10 ** (snr_db / 10)
    sigma2 = p_noise_2500 * (FS / 2) / 2500.0
    # du silence avant/apres pour simuler une vraie reception
    pad = np.zeros(int(0.7 * FS))
    y = np.concatenate([pad, y, pad])
    return y + rng.standard_normal(len(y)) * np.sqrt(sigma2)


class ChannelStream:
    """Meme canal, mais morceau par morceau (pour simuler une longue emission).
    Entree : signal analytique (TxStream.read_analytic). Sortie : audio reel bruite."""

    def __init__(self, snr_db, channel="AWGN", freq_offset=0.0, sig_power=0.245,
                 duration_s=60.0, seed=None):
        self.rng = np.random.default_rng(seed)
        self.params = CHANNELS[channel]
        self.fo = freq_offset
        self.n = 0
        p_noise_2500 = sig_power / 10 ** (snr_db / 10)
        self.sigma = np.sqrt(p_noise_2500 * (FS / 2) / 2500.0)
        if self.params is not None:
            delay_ms, spread = self.params
            self.dly = int(round(delay_ms * 1e-3 * FS))
            self.hist = np.zeros(self.dly, complex)
            n = int((duration_s + 5) * FS)
            self.g = [_fading_lowrate(n, spread, self.rng) for _ in range(2)]

    def noise(self, n):
        return self.rng.standard_normal(n) * self.sigma

    def process(self, a):
        n = len(a)
        t = np.arange(self.n, self.n + n)
        if self.params is not None:
            both = np.concatenate([self.hist, a])
            a2 = both[:n]
            self.hist = both[n:] if self.dly else self.hist
            g1, g2 = (np.interp(t / FS + 2.0, x, w.real) + 1j * np.interp(t / FS + 2.0, x, w.imag)
                      for x, w in self.g)
            a = (g1 * a + g2 * a2) / np.sqrt(2)
        if self.fo:
            a = a * np.exp(2j * np.pi * self.fo * t / FS)
        self.n += n
        return a.real + self.noise(n)


def _fading_lowrate(n, spread_hz, rng):
    fs_low = 50.0
    sigma_f = spread_hz / 2.0
    sigma_t = 1.0 / (2 * np.pi * sigma_f) * fs_low
    t = np.arange(-int(4 * sigma_t) - 1, int(4 * sigma_t) + 2)
    n_low = int(n / FS * fs_low) + 200 + 2 * len(t)
    w = (rng.standard_normal(n_low) + 1j * rng.standard_normal(n_low)) / np.sqrt(2)
    g = np.exp(-t ** 2 / (2 * sigma_t ** 2))
    g /= np.sqrt(np.sum(g ** 2))
    w = np.convolve(w, g, mode="same")
    return np.arange(n_low) / fs_low, w
