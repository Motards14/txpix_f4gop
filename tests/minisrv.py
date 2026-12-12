"""Petits serveurs FTP et HTTP locaux pour les essais de la chaîne hybride (0.48.11).

Juste ce que ftplib utilise pour TxPix : USER, PASS, TYPE, CWD, MKD, PWD, PASV, STOR, NLST, DELE, QUIT.
Tout reste sur 127.0.0.1, dans un dossier temporaire. Le serveur HTTP sert ce même dossier : c'est
le « lien public » des essais.
"""
import functools
import http.server
import os
import socket
import socketserver
import threading


class _FtpHandler(socketserver.StreamRequestHandler):
    def send(self, line):
        self.wfile.write((line + "\r\n").encode("utf-8"))
        self.wfile.flush()

    def _pasv(self):
        ls = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        ls.bind(("127.0.0.1", 0))
        ls.listen(1)
        ls.settimeout(10)
        p = ls.getsockname()[1]
        self.send("227 Entering Passive Mode (127,0,0,1,%d,%d)" % (p // 256, p % 256))
        return ls

    def handle(self):
        srv = self.server
        root = srv.root
        cwd = root
        user = None
        logged = False
        ls = None
        self.send("220 essai TxPix")
        while True:
            raw = self.rfile.readline()
            if not raw:
                return
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            cmd, _, arg = line.partition(" ")
            cmd = cmd.upper()
            srv.commands.append(cmd)
            if cmd == "USER":
                user = arg
                self.send("331 mot de passe ?")
            elif cmd == "PASS":
                if user == srv.user and arg == srv.password:   # majuscules / minuscules comptent
                    logged = True
                    self.send("230 connecté")
                else:
                    self.send("530 Login incorrect.")
            elif cmd == "QUIT":
                self.send("221 au revoir")
                return
            elif not logged:
                self.send("530 Please login.")
            elif cmd == "TYPE":
                self.send("200 ok")
            elif cmd == "PWD":
                self.send('257 "/%s"' % os.path.relpath(cwd, root).replace("\\", "/").strip("."))
            elif cmd == "CWD":
                d = os.path.normpath(os.path.join(cwd, arg))
                if os.path.isdir(d) and d.startswith(root):
                    cwd = d
                    self.send("250 ok")
                else:
                    self.send("550 dossier absent")
            elif cmd == "MKD":
                d = os.path.normpath(os.path.join(cwd, arg))
                os.makedirs(d, exist_ok=True)
                self.send('257 "%s" créé' % arg)
            elif cmd == "PASV":
                ls = self._pasv()
            elif cmd == "STOR":
                if srv.refuse_stor:
                    if ls is not None:
                        ls.close()
                    self.send("553 refusé")
                    continue
                self.send("150 envoi")
                conn, _ = ls.accept()
                with conn, open(os.path.join(cwd, os.path.basename(arg)), "wb") as fh:
                    while True:
                        b = conn.recv(65536)
                        if not b:
                            break
                        fh.write(b)
                ls.close()
                self.send("226 reçu")
            elif cmd == "NLST":
                self.send("150 liste")
                conn, _ = ls.accept()
                with conn:
                    names = sorted(os.listdir(os.fsencode(cwd))) + list(srv.extra_names)
                    conn.sendall(b"".join(n + b"\r\n" for n in names))
                ls.close()
                self.send("226 fini")
            elif cmd == "DELE":
                try:
                    os.remove(os.path.join(cwd, os.path.basename(arg)))
                    self.send("250 effacé")
                except OSError:
                    self.send("550 absent")
            else:
                self.send("502 non pris en charge")


class _Ftp(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True


class Servers:
    """with Servers(root) as s: s.ftp_cfg(dossier) -> réglage hybride de TxPix vers ces serveurs."""

    def __init__(self, root, user="F4gop", password="Secret1"):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)
        self.ftp = _Ftp(("127.0.0.1", 0), _FtpHandler)
        self.ftp.root, self.ftp.user, self.ftp.password = self.root, user, password
        self.ftp.commands, self.ftp.refuse_stor = [], False
        self.ftp.extra_names = []     # noms bruts ajoutés à la liste (ex. Latin-1, impossibles sous Windows)
        h = functools.partial(_QuietHttp, directory=self.root)
        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
        self.http.daemon_threads = True
        self.http.ranges = True
        self.http.handle_error = lambda *a: None          # client qui coupe tôt (vérification rapide)

    def __enter__(self):
        for s in (self.ftp, self.http):
            threading.Thread(target=s.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a):
        for s in (self.ftp, self.http):
            s.shutdown()
            s.server_close()

    def ftp_cfg(self, directory="txpix", user=None, password=None):
        return {"host": "127.0.0.1", "port": self.ftp.server_address[1],
                "user": self.ftp.user if user is None else user,
                "password": self.ftp.password if password is None else password,
                "dir": directory, "tls": False,
                "url": "http://127.0.0.1:%d/%s/" % (self.http.server_address[1], directory)}


class _QuietHttp(http.server.SimpleHTTPRequestHandler):
    """Avec « Range » (bytes=a-b ou bytes=-n) quand server.ranges est vrai, comme la plupart des hébergeurs."""

    def log_message(self, *a):
        pass

    def do_GET(self):
        rng = self.headers.get("Range", "")
        if not getattr(self.server, "ranges", False) or not rng.startswith("bytes="):
            return super().do_GET()
        path = self.translate_path(self.path)
        if not os.path.isfile(path):
            return super().do_GET()
        with open(path, "rb") as fh:
            data = fh.read()
        a, _, b = rng[6:].partition("-")
        n = len(data)
        if a == "":
            start, end = max(0, n - int(b)), n - 1
        else:
            start, end = int(a), min(n - 1, int(b) if b else n - 1)
        part = data[start:end + 1]
        self.send_response(206)
        self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, n))
        self.send_header("Content-Length", str(len(part)))
        self.end_headers()
        self.wfile.write(part)
