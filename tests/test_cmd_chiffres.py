"""TxPix 0.49.17 : commande CAT personnalisée mal recopiée « 000000018 » (9 chiffres) : FT-897D
resté en émission (rapport de G8IC). TxPix doit le signaler avant l'essai et à l'enregistrement."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import radio  # noqa: E402


class TestCmdChiffres(unittest.TestCase):
    def test_g8ic(self):
        bad = radio.cmd_problems({"cmd_ptt_on": "0000000008", "cmd_ptt_off": "000000018"})
        self.assertEqual(bad, [("cmd_ptt_off", "000000018", 9)])
        msg = radio.cmd_problem_text(bad)
        self.assertIn("PTT arrêt", msg)
        self.assertIn("9", msg)

    def test_bonnes_commandes(self):
        for cmd in ("00 00 00 00 88", "0000000088", "FEFE94E01C0000FD", "0xFE 0xFE", "TX1;", "RX;",
                    "TX0;\\r", "\\$FEFE5EE01C0001FD\\$FEFE5EE01C0000FD\\", "00 00 00 00 08|00 00 00 00 88", ""):
            self.assertEqual(radio.cmd_problems({"cmd_ptt_off": cmd}), [], cmd)

    def test_easypal_et_separateur(self):
        bad = radio.cmd_problems({"cmd_init1": "\\$FEFE5EE01C0001F\\", "cmd_exit1": "0000000008|00 00 0"})
        self.assertEqual([b[0] for b in bad], ["cmd_init1", "cmd_exit1"])

    def test_traductions(self):
        import i18n_txpix
        fr = {r[0] for r in i18n_txpix.ROWS}
        self.assertIn("« %s » : %s a %d chiffres. Il faut un nombre pair de chiffres (2 par octet), "
                      "par exemple 00 00 00 00 88.", fr)
        self.assertIn("Le poste risque de rester en émission. Enregistrer quand même ?", fr)
        self.assertIn("Corrigez la commande avant l'essai, sinon le poste risque de rester en émission.", fr)


if __name__ == "__main__":
    unittest.main()
