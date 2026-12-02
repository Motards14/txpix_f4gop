import sys, time
import os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
import numpy as np
import modem, channel, hframe, qrmfilter
FS = modem.FS; FC = 1500.0
T = int(sys.argv[1]) if len(sys.argv) > 1 else 20
rng0 = np.random.default_rng(7)

def tone(n, f, ph=0): return np.cos(2*np.pi*f*np.arange(n)/FS + ph)
def keyed(n, rate, rng):
    k = np.repeat(rng.integers(0, 2, n // int(FS/rate) + 2), int(FS/rate))[:n].astype(float)
    return np.convolve(k, np.ones(60)/60, 'same')
def rtty(n, f1, f2, rng):
    sym = int(FS/45.45); b = np.repeat(rng.integers(0, 2, n//sym+2), sym)[:n]
    fr = np.where(b, f2, f1); return np.cos(2*np.pi*np.cumsum(fr)/FS)
def ssb(n, lo, hi, rng):
    X = np.fft.rfft(rng.normal(size=n)); f = np.fft.rfftfreq(n, 1/FS)
    X[(f < lo) | (f > hi)] = 0; y = np.fft.irfft(X, n)
    env = np.convolve(np.abs(rng.normal(size=n)), np.ones(2400)/2400, 'same')   # syllabes
    return y * env
def scale(q, sig, db):
    ps = np.mean(sig[np.abs(sig) > 1e-6]**2); pq = np.mean(q**2)
    return q * np.sqrt(ps / pq * 10**(db/10))

SCEN = [
 ("aucun QRM", lambda n, r: np.zeros(n), 0),
 ("porteuse dans la bande, même niveau", lambda n, r: tone(n, FC+37), 0),
 ("porteuse dans la bande, +10 dB", lambda n, r: tone(n, FC+37), 10),
 ("deux « birdies » +6 dB", lambda n, r: tone(n, FC-150)+tone(n, FC+120, 1), 6),
 ("CW manipulée +6 dB", lambda n, r: tone(n, FC-80)*keyed(n, 16, r), 6),
 ("RTTY (170 Hz) même niveau", lambda n, r: rtty(n, FC+40, FC+210, r), 0),
 ("BLU juste à côté +20 dB", lambda n, r: ssb(n, FC+330, FC+2700, r), 20),
]

def decode(y, filt):
    if filt:
        q = qrmfilter.QrmFilter(FC); y = np.concatenate([q.process(y), q.flush()])
    return modem.demodulate(y, 250, FC)

for chan, snr in (("AWGN", 3), ("Moyen (ITU Moderate)", 9)):
    print("=== %s, S/N %+d dB, %d essais ===" % (chan, snr, T), flush=True)
    for name, gen, db in SCEN:
        ok = [0, 0]
        for t in range(T):
            r = np.random.default_rng(1000 + t)
            pl = hframe.encode("F4GOP", 1000 + t, t * 977, "https://ex.org/x/", 1764680000 + t, "jpg", "IN98QR")
            a = modem.modulate([pl], 250, FC)
            a = np.concatenate([np.zeros(4 * FS), a, np.zeros(FS)])   # le QRM est là avant la trame
            foff = r.uniform(-120, 120)
            y = channel.apply_channel(a, snr, chan, freq_offset=foff, seed=t)
            q = gen(len(y), r)
            if db is not None and np.any(q): y = y + scale(q, a, db)
            for i, filt in enumerate((False, True)):
                ok[i] += any(f["payload"] == pl for f in decode(y, filt))
        print("  %-38s sans filtre %3d %%   avec filtre %3d %%" % (name, 100*ok[0]//T, 100*ok[1]//T), flush=True)
