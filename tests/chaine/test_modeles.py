"""Un modèle arrive entier et prouvé, ou pas du tout."""
import contextlib
import hashlib
import http.server
import io
import pathlib
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
import modeles  # noqa: E402

BON = bytes(range(256)) * 40


class Serveur(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        corps = self.server.fichiers.get(self.path)
        if corps is None:
            return self.send_error(404)
        a, b = map(int, self.headers["Range"].removeprefix("bytes=").split("-"))
        self.send_response(206)
        self.end_headers()
        self.wfile.write(corps[a:b + 1])

    def log_message(self, *_):
        pass


class Prendre(unittest.TestCase):
    def setUp(self):
        self.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serveur)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d, self.base = pathlib.Path(d.name), f"http://127.0.0.1:{self.s.server_port}"
        self.f = {"nom": "m.gguf", "octets": len(BON), "sha256": hashlib.sha256(BON).hexdigest(), "source": f"{self.base}/origine"}
        self.liste = {"copie": f"{self.base}/copie/", "morceau": 4000}
        self.copie = {f"/copie/m.gguf.{k:02}": BON[k * 4000:(k + 1) * 4000] for k in range(3)}
        for p in (mock.patch.object(modeles, "BLOC", 1000), mock.patch.object(modeles.time, "sleep", lambda _: None)):
            p.start()
            self.addCleanup(p.stop)

    def prendre(self, fichiers):
        self.s.fichiers = fichiers
        with contextlib.redirect_stdout(io.StringIO()):
            return modeles.prendre(self.f, self.d, self.liste)

    def test_l_origine_d_abord(self):
        self.assertEqual(self.prendre({"/origine": BON} | self.copie), "origine")
        self.assertEqual((self.d / "m.gguf").read_bytes(), BON)
        self.assertEqual(self.prendre({}), "déjà là")

    def test_notre_copie_si_l_origine_disparait_ou_change(self):
        for origine in ({}, {"/origine": BON[::-1]}, {"/origine": BON[:-5]}):
            with self.subTest(len(origine)):
                (self.d / "m.gguf").unlink(missing_ok=True)
                self.assertEqual(self.prendre(origine | self.copie), "copie")
                self.assertEqual((self.d / "m.gguf").read_bytes(), BON)

    def test_jamais_un_modele_inconnu(self):
        with self.assertRaises(SystemExit):
            self.prendre({"/origine": BON[::-1]})
        self.assertEqual(list(self.d.iterdir()), [])

    def test_la_liste(self):
        for m in modeles.LISTE["modeles"].values():
            for f in m["fichiers"]:
                self.assertRegex(f["sha256"], "^[0-9a-f]{64}$")
                self.assertLess(modeles.LISTE["morceau"], 2 * 1024 ** 3)
                self.assertRegex(f.get("source", "https://huggingface.co/a/b/resolve/" + "0" * 40 + "/c"), r"^https://huggingface\.co/[\w./-]+/resolve/[0-9a-f]{40}/")


if __name__ == "__main__":
    unittest.main()
