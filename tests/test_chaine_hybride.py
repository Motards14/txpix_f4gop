"""0.48.11 : la chaîne hybride complète, de bout en bout, sur de vrais serveurs FTP et HTTP locaux.

Émission : image -> dépôt FTP -> vérification du lien public -> trame d'annonce -> son GMSK.
Canal    : bruit blanc, S/N +3 dB dans 2500 Hz.
Réception: décimation -> décodeur -> trame -> téléchargement par le lien -> taille et CRC32 vérifiés.
Puis le Rx OK revient par la même voie radio. Et les erreurs que les OM rencontrent vraiment :
majuscules dans l'identifiant, lien public faux, lien radio vers une adresse locale, image altérée.
"""
import io
import os
import shutil
import sys
import tempfile
import time
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)
for k in ("no_proxy", "NO_PROXY"):                 # les serveurs d'essai sont sur 127.0.0.1
    os.environ[k] = "127.0.0.1,localhost"

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import hframe  # noqa: E402
import hybrid  # noqa: E402
import modem  # noqa: E402
import report  # noqa: E402
from minisrv import Servers  # noqa: E402
from test_chaine_rx import FS_CARD, chaine  # noqa: E402


def image_jpeg(seed=1, size=(640, 480)):
    rng = np.random.default_rng(seed)
    a = (rng.random((size[1] // 8, size[0] // 8, 3)) * 255).astype(np.uint8)
    im = Image.fromarray(a).resize(size)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    return buf.getvalue()


def radio(payloads, snr_db=3.0, seed=7):
    """Trames -> son 48 kHz -> bruit (S/N dans 2500 Hz) -> décodeur de TxPix -> trames reçues."""
    tx = modem.TxStream(modem.transmission_bits(list(payloads), modem.BAUD), modem.BAUD, 1500.0, fs=FS_CARD,
                        amplitude=0.3)
    sig = np.asarray(tx.read(tx.remaining())).ravel()
    ps = np.mean(sig[np.abs(sig) > 1e-6] ** 2)
    sigma = np.sqrt(ps / 10 ** (snr_db / 10) * (FS_CARD / 2) / 2500)
    x = np.concatenate([np.zeros(FS_CARD), sig, np.zeros(3 * FS_CARD)])
    x = x + np.random.default_rng(seed).normal(0, sigma, len(x))
    return chaine(x, True)


class TestChaineHybride(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="txpix_essai_")
        self.srv = Servers(self.dir).__enter__()
        self.cfg = self.srv.ftp_cfg("txpix")

    def tearDown(self):
        self.srv.__exit__()
        shutil.rmtree(self.dir, ignore_errors=True)

    # ------------------------------------------------------------------ le chemin normal
    def test_image_de_bout_en_bout(self):
        data = image_jpeg()
        stamp = 1765200000
        name = hframe.file_name("F4GOP", stamp, "jpg")
        seen = []
        hybrid.upload(self.cfg, name, data, progress=seen.append, keep=10, call="F4GOP")
        self.assertAlmostEqual(seen[-1], 1.0)                                   # avancement jusqu'à 100 %
        url, base = hybrid.verify_public(self.cfg, name, data)
        self.assertEqual(base, self.cfg["url"])
        payload = hframe.encode("F4GOP", len(data), zlib.crc32(data), base, stamp, "jpg", "IN98QR")

        got = radio([payload])                                                  # sur l'air, S/N +3 dB
        self.assertIn(payload, got)
        fr = hframe.decode(payload)
        self.assertEqual((fr["type"], fr["callsign"], fr["loc"]), ("image", "F4GOP", "IN98QR"))
        self.assertEqual(fr["url"], url)

        back = hybrid.download(fr["url"], fr["size"], fr["crc"])               # chez le correspondant
        self.assertEqual(back, data)

        ok = hframe.encode_rxok("W3WVG", "F4GOP", fr["crc"], -7, "EN92AA")       # le Rx OK revient
        rx = [hframe.decode(p) for p in radio([ok], seed=11)]
        self.assertTrue(any(r.get("type") == "rxok" and r["crc"] == zlib.crc32(data) and r["snr"] == -7
                            for r in rx), rx)

    def test_gif_anime_et_png(self):
        for ext in ("gif", "png"):
            im = Image.new("RGB", (320, 200), (30, 90, 200))
            buf = io.BytesIO()
            im.save(buf, ext.upper())
            data = buf.getvalue()
            name = hframe.file_name("F4GOP", 1765200100, ext)
            hybrid.upload(self.cfg, name, data)
            url, base = hybrid.verify_public(self.cfg, name, data)
            fr = hframe.decode(hframe.encode("F4GOP", len(data), zlib.crc32(data), base, 1765200100, ext))
            self.assertTrue(fr["url"].endswith("." + ext))
            self.assertEqual(hybrid.download(fr["url"], fr["size"], fr["crc"]), data)

    def test_message_texte_sur_l_air(self):
        p = hframe.encode_text("F4GOP", "CQ de F4GOP, essai TxPix")
        rx = [hframe.decode(x) for x in radio([p], seed=3)]
        self.assertTrue(any(r.get("type") == "text" and "essai TxPix" in r.get("text", "") for r in rx), rx)

    # ------------------------------------------------------------------ le ménage sur le serveur
    def test_menage_garde_les_dernieres(self):
        other = os.path.join(self.dir, "txpix")
        os.makedirs(other, exist_ok=True)
        with open(os.path.join(other, "index.html"), "w") as fh:               # fichier du site : jamais touché
            fh.write("site")
        for k in range(5):
            hybrid.upload(self.cfg, hframe.file_name("F4GOP", 1765200000 + k, "jpg"), b"x" * (100 + k),
                          keep=3, call="F4GOP")
        left = sorted(os.listdir(other))
        self.assertIn("index.html", left)
        mine = [n for n in left if n.startswith("F4GOP_")]
        self.assertEqual(len(mine), 3)
        self.assertEqual(mine[-1], hframe.file_name("F4GOP", 1765200004, "jpg"))

    # ------------------------------------------------------------------ les erreurs des OM
    def test_nom_de_fichier_accentue_sur_le_serveur(self):
        """0.48.23 : un fichier au nom accentué en Latin-1 (« été.jpg ») dans le dossier du serveur faisait
        échouer l'envoi après 100 % : 'utf-8' codec can't decode byte 0xe9 (ménage, liste NLST)."""
        d = os.path.join(self.dir, "txpix")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(os.fsencode(d), b"photo \xe9t\xe9.jpg"), "wb") as fh:
            fh.write(b"x")
        for k in range(3):
            hybrid.upload(self.cfg, hframe.file_name("F4GOP", 1765200700 + k, "jpg"), b"y" * 50, keep=2,
                          call="F4GOP")
        left = os.listdir(os.fsencode(d))
        self.assertIn(b"photo \xe9t\xe9.jpg", left)              # jamais touché
        self.assertEqual(len([n for n in left if n.startswith(b"F4GOP_")]), 2)

    def test_identifiant_majuscules(self):
        bad = self.srv.ftp_cfg("txpix", user="f4gop")                          # « F4gop » attendu
        with self.assertRaises(RuntimeError) as e:
            hybrid.upload(bad, "F4GOP_20261208_120000.jpg", b"abc")
        self.assertIn("majuscules", str(e.exception))

    def test_lien_public_vers_la_racine_corrige(self):
        root = dict(self.cfg, url=self.cfg["url"].rsplit("txpix/", 1)[0])       # lien sans le dossier
        data = image_jpeg(2)
        name = hframe.file_name("F4GOP", 1765200200, "jpg")
        hybrid.upload(root, name, data)
        url, base = hybrid.verify_public(root, name, data)
        self.assertEqual(base, self.cfg["url"])                                 # TxPix trouve le bon lien

    def test_lien_public_faux(self):
        bad = dict(self.cfg, url=self.cfg["url"].replace("/txpix/", "/autre/"))
        name = hframe.file_name("F4GOP", 1765200300, "jpg")
        hybrid.upload(bad, name, b"image")
        sleep = hybrid.time.sleep
        hybrid.time.sleep = lambda s: None
        try:
            with self.assertRaises(RuntimeError) as e:
                hybrid.verify_public(bad, name, b"image")
        finally:
            hybrid.time.sleep = sleep
        self.assertIn("Lien public", str(e.exception))

    def test_lien_radio_local_refuse(self):
        """Un lien reçu par radio ne doit jamais faire contacter le réseau de la maison."""
        data = b"image"
        name = hframe.file_name("F4GOP", 1765200400, "jpg")
        hybrid.upload(self.cfg, name, data)
        with self.assertRaises(hybrid.Refused):
            hybrid.download(self.cfg["url"] + name, len(data), zlib.crc32(data), from_air=True)

    def test_image_alteree_refusee(self):
        data = image_jpeg(3)
        name = hframe.file_name("F4GOP", 1765200500, "jpg")
        hybrid.upload(self.cfg, name, data)
        with self.assertRaises(RuntimeError) as e:
            hybrid.download(self.cfg["url"] + name, len(data), zlib.crc32(data) ^ 1)
        self.assertIn("CRC32", str(e.exception))
        with self.assertRaises(RuntimeError):
            hybrid.download(self.cfg["url"] + "absente.jpg", len(data), zlib.crc32(data))

    def _big(self, seed=5):
        rng = np.random.default_rng(seed)
        return bytes(rng.integers(0, 256, 2_500_000, dtype=np.uint8))     # 2,5 Mo, comme la photo de F4GOP

    def test_verification_rapide_grosse_image(self):
        """0.48.18 : une grosse image n'est plus retéléchargée en entier pour vérifier le lien."""
        data = self._big()
        name = hframe.file_name("F4GOP", 1765200600, "jpg")
        hybrid.upload(self.cfg, name, data)
        for ranges in (True, False):                      # hébergeur avec et sans « Range »
            self.srv.http.ranges = ranges
            url, base = hybrid.verify_public(self.cfg, name, data)
            self.assertEqual(base, self.cfg["url"])
        self.srv.http.ranges = True
        # même taille, fin différente (dépôt abîmé) : vu grâce à la fin du fichier
        bad = data[:-10] + b"x" * 10
        with open(os.path.join(self.dir, "txpix", name), "wb") as fh:
            fh.write(bad)
        with self.assertRaises(RuntimeError):
            hybrid.quick_check(self.cfg["url"] + name, data)
        # fichier tronqué : vu grâce à la taille totale, avec et sans « Range »
        with open(os.path.join(self.dir, "txpix", name), "wb") as fh:
            fh.write(data[:1_000_000])
        for ranges in (True, False):
            self.srv.http.ranges = ranges
            with self.assertRaises(RuntimeError):
                hybrid.quick_check(self.cfg["url"] + name, data)
        # page web à la place de l'image
        with open(os.path.join(self.dir, "txpix", name), "wb") as fh:
            fh.write(b"<html><body>404</body></html>" + b" " * 300000)
        with self.assertRaises(RuntimeError) as e:
            hybrid.quick_check(self.cfg["url"] + name, data)
        self.assertIn("page web", str(e.exception))

    def test_hebergeur_anti_robots(self):
        """InfinityFree & co : page JavaScript au lieu de l'image -> message clair."""
        os.makedirs(os.path.join(self.dir, "txpix"), exist_ok=True)
        page = b'<html><body><script src="/aes.js"></script><script>document.cookie="__test=abc"</script></body></html>'
        with open(os.path.join(self.dir, "txpix", "F4GOP_20261208_120000.jpg"), "wb") as fh:
            fh.write(page)
        with self.assertRaises(RuntimeError) as e:
            hybrid.download(self.cfg["url"] + "F4GOP_20261208_120000.jpg", 5000, 1)
        self.assertIn("anti-robots", str(e.exception))

    def test_depot_refuse_par_le_serveur(self):
        self.srv.ftp.refuse_stor = True
        t0 = time.time()
        with self.assertRaises(RuntimeError) as e:
            hybrid.upload(self.cfg, "F4GOP_20261208_120000.jpg", b"abc")
        self.assertIn("envoi FTP impossible", str(e.exception))
        self.assertLess(time.time() - t0, 10)                                   # pas de nouvel essai inutile


class TestHebergeurs(unittest.TestCase):
    def test_fiches(self):
        import hosts
        self.assertEqual(hosts.fill("QSL.net", "F4GOP"),
                         {"host": "ftp.qsl.net", "dir": "txpix", "url": "https://www.qsl.net/f4gop/txpix/"})
        r = hosts.fill(hosts.PRESETS[2]["name"], "u", "https://www.F4GOP.fr/")
        self.assertEqual((r["host"], r["dir"], r["url"]),
                         ("ftp.f4gop.fr", "public_html/txpix", "https://www.f4gop.fr/txpix/"))
        self.assertEqual(hosts.fill("QSL.net", "f4gop", "", "hfimage")["url"], "https://www.qsl.net/f4gop/hfimage/")
        self.assertIsNone(hosts.fill("OVH (hébergement web)", "x", "f4gop.fr")["host"])
        self.assertEqual(hosts.guess("ftp.qsl.net"), "QSL.net")
        self.assertEqual(hosts.guess("ftp.example.com"), hosts.OTHER)
        for p in hosts.PRESETS:                       # chaque lien tient dans la trame radio
            r = hosts.fill(p["name"], "f4gop", "f4gop-radio.fr")
            self.assertTrue(hframe.url_fits(r["url"]), r["url"])


class TestRapport(unittest.TestCase):
    def test_aucun_mot_de_passe(self):
        conf = {"callsign": "F4GOP", "web_pass": "abc", "hyb": {"user": "F4gop", "pass": "xyz", "host": "h"},
                "radio": {"tci_password": "p", "rig": "TS-990"}, "list": [{"api_key_": "k"}], "vide_pass": ""}
        c = report.clean(conf)
        txt = repr(c)
        for secret in ("abc", "xyz", "'p'", "'k'"):
            self.assertNotIn(secret, txt)
        self.assertEqual(c["hyb"]["user"], "F4gop")                             # l'identifiant reste
        self.assertEqual(c["radio"]["rig"], "TS-990")

    def test_zip(self):
        d = tempfile.mkdtemp()
        try:
            with open(os.path.join(d, "TxPix_journal.txt"), "w", encoding="utf-8") as fh:
                fh.write("journal")
            path, files = report.build({"version": "0.48.11", "call": "F4GOP"}, {"hyb": {"pass": "xyz"}}, d, d)
            self.assertIn("TxPix_journal.txt", files)
            import zipfile
            with zipfile.ZipFile(path) as z:
                self.assertNotIn(b"xyz", b"".join(z.read(n) for n in z.namelist()))
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
