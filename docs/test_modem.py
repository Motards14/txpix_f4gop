"""TxPix F4GOP - Banc d'essai du modem : % de trames recues selon le SNR
(dans 2500 Hz) pour chaque vitesse et chaque type de canal HF."""
import sys
import time
import numpy as np
import modem
import channel

NFRAMES = int(sys.argv[1]) if len(sys.argv) > 1 else 10
BAUDS = [int(b) for b in sys.argv[2].split(",")] if len(sys.argv) > 2 else modem.BAUDS
SNRS = list(range(-12, 16, 3))


def run(baud, chan, snr, seed):
    rng = np.random.default_rng(seed)
    pls = [rng.integers(0, 256, modem.FRAME_BYTES[baud], dtype=np.uint8).tobytes()
           for _ in range(NFRAMES)]
    a = modem.modulate(pls, baud)
    fo = rng.uniform(-100, 100)
    y = channel.apply_channel(a, snr, chan, freq_offset=fo,
                              clock_ppm=rng.uniform(-80, 80), seed=seed + 1)
    got = {r["payload"] for r in modem.demodulate(y, baud)}
    return sum(p in got for p in pls) / NFRAMES


if __name__ == "__main__":
    t0 = time.time()
    print("%d trames par point ; decalage de frequence aleatoire +-100 Hz" % NFRAMES)
    for baud in BAUDS:
        print("\n=== %d bauds  (trame %.1f s, %d octets, debit image %.1f octets/s) ==="
              % (baud, modem.frame_seconds(baud), modem.FRAME_BYTES[baud], modem.net_rate(baud)))
        print("%-22s" % "SNR (dB/2500 Hz)" + "".join("%5d" % s for s in SNRS))
        for chan in channel.CHANNELS:
            row = [run(baud, chan, snr, 100000 + 1000 * snr + baud) for snr in SNRS]
            print("%-22s" % chan + "".join("%5.0f" % (100 * r) for r in row), flush=True)
    print("\n(%% de trames decodees, CRC bon)  duree %.0f s" % (time.time() - t0))
