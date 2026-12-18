"""Mise à jour automatique : numéros de version, archives refusées, remplacement du programme."""
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import updater  # noqa: E402


class TestVersions(unittest.TestCase):
    def test_newer(self):
        self.assertTrue(updater.newer("v0.34", "0.33"))
        self.assertTrue(updater.newer("0.33.1", "0.33"))
        self.assertFalse(updater.newer("v0.33", "0.33"))
        self.assertFalse(updater.newer("v0.9", "0.33"))
        self.assertFalse(updater.newer("abc", "0.33"))

    def test_only_github(self):
        os.environ.pop("TXPIX_UPDATE_URL", None)
        with self.assertRaises(ValueError):
            updater._download_once({"url": "https://example.org/x.zip", "version": "9.9"}, lambda f: None)


class TestArchives(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def _zip(self, names):
        p = os.path.join(self.d, "a.zip")
        with zipfile.ZipFile(p, "w") as z:
            for n in names:
                z.writestr(n, "x")
        return p

    def _tar(self, names, link=None):
        p = os.path.join(self.d, "a.tar.gz")
        with tarfile.open(p, "w:gz") as t:
            for n in names:
                i = tarfile.TarInfo(n)
                i.size = 1
                t.addfile(i, io.BytesIO(b"x"))
            if link:
                i = tarfile.TarInfo(link[0])
                i.type = tarfile.SYMTYPE
                i.linkname = link[1]
                t.addfile(i)
        return p

    def test_good(self):
        out = os.path.join(self.d, "o1")
        updater.extract(self._zip(["TxPix_F4GOP/TxPix_F4GOP.exe", "TxPix_F4GOP/_internal/a.dll"]), out)
        self.assertTrue(os.path.isfile(os.path.join(out, "TxPix_F4GOP", "_internal", "a.dll")))

    def test_refused(self):
        for names in (["../evil.txt"], ["TxPix_F4GOP/../../evil.txt"], ["Autre/x.exe"], ["/etc/x"],
                      ["C:/Windows/x.dll"]):
            with self.assertRaises(ValueError):
                updater.extract(self._zip(names), os.path.join(self.d, "o2"))
            with self.assertRaises(ValueError):
                updater.extract(self._tar(names), os.path.join(self.d, "o3"))

    def test_bad_link(self):
        with self.assertRaises(Exception):
            updater.extract(self._tar(["TxPix_F4GOP/TxPix_F4GOP"], ("TxPix_F4GOP/l", "/etc/passwd")),
                            os.path.join(self.d, "o4"))


class TestInstall(unittest.TestCase):
    """Le script de remplacement attend la fermeture du programme, recopie, puis relance."""

    def test_replace(self):
        d = tempfile.mkdtemp()
        app, new = os.path.join(d, "app"), os.path.join(d, "new")
        for base in (app, new):
            os.makedirs(os.path.join(base, "_internal"))
        open(os.path.join(app, "_internal", "ancien.txt"), "w").write("ancien")
        open(os.path.join(new, "_internal", "nouveau.txt"), "w").write("nouveau")
        mark = os.path.join(d, "relance.txt")
        if updater.WIN:
            # nouvel « exe » : une copie de cmd.exe qui ne fait rien de dangereux une fois lancée sans argument
            import shutil
            shutil.copy(os.path.join(os.environ["SystemRoot"], "System32", "where.exe"),
                        os.path.join(new, updater.EXE))
            shutil.copy(os.path.join(new, updater.EXE), os.path.join(app, updater.EXE))
        else:
            with open(os.path.join(new, updater.EXE), "w") as f:
                f.write("#!/bin/sh\necho relance > '%s'\n" % mark)
            os.chmod(os.path.join(new, updater.EXE), 0o755)
            open(os.path.join(app, updater.EXE), "w").write("ancien")
        waiter = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(3)"])
        updater.install(new, pid=waiter.pid, app=app)
        waiter.wait()
        for _ in range(60):
            if os.path.exists(os.path.join(updater.work_dir(), "update_ok.txt")) or \
                    os.path.exists(os.path.join(updater.work_dir(), "update_failed.txt")):
                break
            time.sleep(0.5)
        time.sleep(1)
        self.assertTrue(os.path.exists(os.path.join(updater.work_dir(), "update_ok.txt")))
        self.assertEqual(os.listdir(os.path.join(app, "_internal")), ["nouveau.txt"])
        if not updater.WIN:
            self.assertTrue(os.path.exists(mark))
        self.assertEqual(updater.cleanup(), "ok")


class TestScriptSansCodage(unittest.TestCase):
    """0.49.11 (G8IC) : « Update failed : unknown encoding: ascii ». Le script de remplacement doit
    s'écrire même si Python ne peut pas charger le module encodings.ascii à ce moment-là."""

    def test_encodings_ascii_introuvable(self):
        import importlib.abc
        from unittest import mock

        class Bloque(importlib.abc.MetaPathFinder):
            def find_spec(self, name, path, target=None):
                if name == "encodings.ascii":
                    raise ImportError("bloqué pour l'essai")

        gardé = sys.modules.pop("encodings.ascii", None)
        bloque = Bloque()
        sys.meta_path.insert(0, bloque)
        try:
            for win, nom, fin in ((True, "maj_txpix.bat", b"\r\n"), (False, "maj_txpix.sh", b"\n")):
                with mock.patch.object(updater, "WIN", win), mock.patch.object(updater.subprocess, "Popen"), \
                        mock.patch.object(updater.os, "chmod"):
                    updater.install("nouveau", pid=1, app="app")
                with open(os.path.join(updater.work_dir(), nom), "rb") as f:
                    data = f.read()
                self.assertIn(b"TxPix F4GOP", data)
                self.assertTrue(data.endswith(fin))
                if win:
                    self.assertNotIn(b"\r\r", data)
                    self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        finally:
            sys.meta_path.remove(bloque)
            if gardé is not None:
                sys.modules["encodings.ascii"] = gardé


if __name__ == "__main__":
    unittest.main()
