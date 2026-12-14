"""0.49.7 (KT4JW) : Journal en anglais : ligne DATA auto traduite, « kB », point décimal, « Online: »."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import i18n  # noqa: E402
import lang  # noqa: E402

lang.load_table()


def line(code, txt):
    i18n.set_lang(code)
    try:
        return i18n.units(i18n.tr(txt))
    finally:
        i18n.set_lang("fr")


class JournalLangue(unittest.TestCase):
    def test_data_auto_traduit(self):
        i18n.set_lang("en")
        try:
            t = i18n.tr("DATA auto : %s (%s s).") % (
                i18n.tr("Yaesu FT-991 / FT-991A passé en PKTLSB par Hamlib"), "0,1")
        finally:
            i18n.set_lang("fr")
        self.assertEqual(line("en", t), "DATA auto: Yaesu FT-991 / FT-991A switched to PKTLSB via Hamlib (0.1 s).")

    def test_unites_et_decimales_anglais(self):
        self.assertEqual(line("en", "Image from N4DSS downloaded in 0,2 s (35 ko)"),
                         "Image from N4DSS downloaded in 0.2 s (35 kB)")
        self.assertEqual(line("en", "Online : F4GOP (IN98QR) — 7,058 MHz"), "Online: F4GOP (IN98QR) — 7.058 MHz")
        self.assertEqual(line("en", "Upload (1,25 Mo, 2,2 s)"), "Upload (1.25 MB, 2.2 s)")

    def test_virgule_gardee_en_allemand_et_francais_intact(self):
        self.assertEqual(line("de", "Bild in 0,2 s (35 ko)"), "Bild in 0,2 s (35 kB)")
        t = "En ligne : F4GOP — 7,058 MHz (35 ko)"
        self.assertEqual(line("fr", t), t)

    def test_liens_et_fichiers_intacts(self):
        for t in ("http://www.qsl.net/kt4jw/KT4JW_20261214_113823.jpg",
                  "C:\\Users\\trgan\\Downloads\\TxPix_F4GOP_Windows (2)\\TxPix", "1,5,6 stations"):
            self.assertEqual(line("en", t), t)


if __name__ == "__main__":
    unittest.main()
