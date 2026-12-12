"""Sites des stations : une nouvelle image remplace bien l'ancienne vignette (F4EEH, 0.49.3)."""
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import sites  # noqa: E402
from PIL import Image  # noqa: E402


def jpeg(color):
    b = io.BytesIO()
    Image.new("RGB", (400, 300), color).save(b, "JPEG")
    return b.getvalue()


class Sites(unittest.TestCase):
    def test_nouvelle_image_nouvelle_vignette(self):
        url = "https://exemple.org/f4eeh/txpix1"
        got = {}

        class App:
            def ui(self, fn, u, c):
                got["c"] = c
        w = sites.SitesWindow.__new__(sites.SitesWindow)
        w.app, w.cache, w._closing = App(), {}, False
        old = sites.fetch
        try:
            sites.fetch = lambda u, e="", l="": (jpeg("red"), "a", "")
            w._load(url)
            w.cache[url] = got["c"]
            self.assertGreater(w._thumb(w.cache[url], 120, 90).getpixel((60, 45))[0], 200)   # rouge
            sites.fetch = lambda u, e="", l="": (jpeg("blue"), "b", "")
            w._load(url)
            w.cache[url] = got["c"]
            px = w._thumb(w.cache[url], 120, 90).getpixel((60, 45))                        # même taille
            self.assertGreater(px[2], 200)
            self.assertLess(px[0], 60)
        finally:
            sites.fetch = old


if __name__ == "__main__":
    unittest.main()
