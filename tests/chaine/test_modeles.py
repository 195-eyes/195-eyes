"""Un modèle arrive entier et prouvé, ou pas du tout."""
import contextlib
import errno
import hashlib
import http.server
import io
import pathlib
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
import modeles  # noqa: E402

BON = bytes(range(256)) * 40


class Serveur(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        corps = self.server.fichiers.get(self.path)
        self.server.vues.append(self.path)
        if corps is None:
            return self.send_error(404)
        a, b = map(int, self.headers["Range"].removeprefix("bytes=").split("-"))
        if callable(corps):
            with contextlib.suppress(OSError):
                corps(self, a, b)
            return None
        self.send_response(206)
        self.end_headers()
        self.wfile.write(corps[a:b + 1])
        return None

    def log_message(self, *_):
        pass


def goutte(h, a, b):
    """Un octet de temps en temps : la connexion vit, et rien n'arrive. L'horloge de l'essai saute après le premier."""
    h.send_response(206)
    h.end_headers()
    vues = h.server.vues
    for x in BON[a:b + 1]:
        h.wfile.write(bytes([x]))
        h.wfile.flush()
        if h.server.vues is not vues:
            return  # l'essai suivant a commencé : son horloge n'est pas la nôtre
        h.server.heure = 1000.0
        threading.Event().wait(0.05)


def morceaux_coupes(h, a, b):
    h.send_response(206)
    h.send_header("Transfer-Encoding", "chunked")
    h.end_headers()
    h.wfile.write(b"3e8\r\n" + BON[a:a + 100])


def illisible(h, a, b):
    h.wfile.write(b"bonjour\r\n\r\n")


def ailleurs(h, a, b):
    h.send_response(302)
    h.send_header("Location", "http://127.0.0.1:port/")
    h.end_headers()


def tout_d_un_coup(h, a, b):
    """Ce serveur ignore « Range », et chaque morceau recevrait le début du fichier."""
    h.send_response(200)
    h.end_headers()
    h.wfile.write(BON[a:b + 1])


def court(h, a, b):
    h.send_response(206)
    h.end_headers()
    h.wfile.write(BON[a:b])


def sans_fin(h, a, b):
    h.send_response(206)
    h.end_headers()
    while True:
        h.wfile.write(BON)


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
        self.s.fichiers, self.s.vues, self.s.heure = fichiers, [], 0.0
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

    def test_chaque_panne_mene_a_notre_copie(self):
        for panne in (goutte, morceaux_coupes, illisible, ailleurs, tout_d_un_coup, court, sans_fin):
            with self.subTest(panne.__name__), mock.patch.object(modeles.time, "monotonic", lambda: self.s.heure):
                (self.d / "m.gguf").unlink(missing_ok=True)
                debut = time.perf_counter()
                self.assertEqual(self.prendre({"/origine": panne} | self.copie), "copie")
                self.assertEqual([x.name for x in self.d.iterdir()], ["m.gguf"])
                self.assertLess(time.perf_counter() - debut, 10)

    def test_une_panne_passagere_se_reprend(self):
        pannes = [court, illisible, morceaux_coupes]

        def capricieux(h, a, b):
            if pannes:
                return pannes.pop()(h, a, b)
            h.send_response(206)
            h.end_headers()
            return h.wfile.write(BON[a:b + 1])
        self.assertEqual(self.prendre({"/origine": capricieux}), "origine")
        self.assertEqual((self.d / "m.gguf").read_bytes(), BON)

    def test_un_fichier_abime_sur_place_se_reprend(self):
        (self.d / "m.gguf").write_bytes(BON[::-1])
        self.assertEqual(self.prendre({"/origine": BON}), "origine")
        self.assertEqual((self.d / "m.gguf").read_bytes(), BON)

    def test_plus_de_place(self):
        def plein(*_):
            raise OSError(errno.ENOSPC, "plein")
        with mock.patch.object(modeles, "_bloc", plein), self.assertRaisesRegex(SystemExit, "plus de place"):
            self.prendre({"/origine": BON} | self.copie)
        self.assertEqual(list(self.d.iterdir()), [])

    def test_couper_puis_reprendre(self):
        (self.d / "un").mkdir()
        (self.d / "un/autre-nom.gguf").write_bytes(BON)
        sans_origine = {k: v for k, v in self.f.items() if k != "source"}
        with mock.patch.object(modeles, "LISTE", self.liste | {"modeles": {"m": {"fichiers": [sans_origine]}, "autre": {"fichiers": []}}}), contextlib.redirect_stdout(io.StringIO()):
            modeles.couper(self.d / "un", self.d / "copie")
            modeles.couper(self.d / "un", self.d / "rien", ["autre"])  # seulement ceux que l'on nomme
            self.assertEqual(list((self.d / "rien").iterdir()), [])
            for k in range(len(self.copie) + 1):  # un par un, puis plus rien
                with mock.patch.object(sys, "argv", ["modeles.py", "couper", str(self.d / "un"), str(self.d / f"m{k}"), f"m:{k}"]):
                    modeles.principal()
                self.assertEqual({f"/copie/{x.name}": x.read_bytes() for x in (self.d / f"m{k}").iterdir()}, {n: b for n, b in self.copie.items() if n.endswith(f".{k:02}")})
            (self.d / "faux").mkdir()
            (self.d / "faux/m.gguf").write_bytes(BON[::-1])
            with self.assertRaisesRegex(SystemExit, "le bon fichier"):
                modeles.couper(self.d / "faux", self.d / "rien")
            self.assertEqual(list((self.d / "rien").iterdir()), [])
        morceaux = {f"/copie/{x.name}": x.read_bytes() for x in (self.d / "copie").iterdir()}
        self.assertEqual(morceaux, self.copie)
        self.f, self.d = sans_origine, self.d / "deux"
        self.assertEqual(self.prendre(morceaux), "copie")
        self.assertEqual((self.d / "m.gguf").read_bytes(), BON)

    def test_jamais_un_modele_inconnu(self):
        with self.assertRaises(SystemExit):
            self.prendre({"/origine": BON[::-1]})
        self.assertEqual(list(self.d.iterdir()), [])

    def test_la_liste(self):
        noms = [f.get("copie", f["nom"]) for m in modeles.LISTE["modeles"].values() for f in m["fichiers"]]
        self.assertEqual(len(noms), len(set(noms)))  # notre copie range tout au même endroit
        for m in modeles.LISTE["modeles"].values():
            for f in m["fichiers"]:
                self.assertRegex(f["sha256"], "^[0-9a-f]{64}$")
                self.assertLess(modeles.LISTE["morceau"], 2 * 1024 ** 3)
                self.assertRegex(f.get("source", "https://huggingface.co/a/b/resolve/" + "0" * 40 + "/c"), r"^https://huggingface\.co/[\w./-]+/resolve/[0-9a-f]{40}/")


if __name__ == "__main__":
    unittest.main()
