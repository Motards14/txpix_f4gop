"""Dossier de travail : reprise de l'ancien dossier TxPix sans rien perdre."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import datadir  # noqa: E402


class TestDataDir(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.old = os.path.join(self.d, "TxPix")
        os.makedirs(os.path.join(self.old, "Images reçues"))
        open(os.path.join(self.old, "stations.csv"), "w").write("a")
        open(os.path.join(self.old, "Images reçues", "x.jpg"), "w").write("b")

    def test_move_to_new(self):
        new = os.path.join(self.d, "Documents", "TxPix")
        os.makedirs(new)                                    # vide (test d'écriture)
        how, n = datadir.take_over(self.old, new)
        self.assertEqual((how, n), ("moved", 2))
        self.assertFalse(os.path.exists(self.old))
        self.assertTrue(os.path.isfile(os.path.join(new, "Images reçues", "x.jpg")))

    def test_copy_keeps_existing(self):
        new = os.path.join(self.d, "D", "TxPix")
        os.makedirs(new)
        open(os.path.join(new, "stations.csv"), "w").write("garder")
        how, n = datadir.take_over(self.old, new)
        self.assertEqual((how, n), ("copied", 1))
        self.assertEqual(open(os.path.join(new, "stations.csv")).read(), "garder")

    def test_same_or_inside(self):
        self.assertEqual(datadir.take_over(self.old, self.old), (None, 0))
        self.assertEqual(datadir.take_over(self.old, os.path.join(self.old, "sous")), (None, 0))

    def test_target(self):
        self.assertEqual(os.path.basename(datadir.target_for(os.path.join(self.d, "Radio"))), "TxPix")
        self.assertEqual(datadir.target_for(self.old), os.path.abspath(self.old))


if __name__ == "__main__":
    unittest.main()
