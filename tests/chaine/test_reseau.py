"""Lire Internet sans se laisser piéger : un petit serveur local joue les sites hostiles."""
import gzip
import itertools
import pathlib
import re
import socket
import sys
import threading
import time
import unittest
import zlib
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
import reseau  # noqa: E402

PUBLIQUE = [(0, 0, 0, "", ("93.184.215.14", 443))]


class Nue(socket.socket):
    """Une prise sans chiffrement, qui attend quand même un bonjour (« . ») comme le ferait le vrai."""

    def do_handshake(self):
        while (m := self.recv(1)) != b".":
            if not m:
                raise ConnectionError


class Serveur:
    """Répond ce qu'on lui dit, dans l'ordre, et garde les demandes reçues."""

    def __init__(self, *reponses, bonjour=(b".",)):
        self.reponses, self.demandes, self.bonjour = list(reponses), [], bonjour
        self.prise = socket.create_server(("127.0.0.1", 0))
        threading.Thread(target=self._servir, daemon=True).start()

    def _servir(self):
        for r in self.reponses:
            try:
                c, _ = self.prise.accept()
            except OSError:
                return
            with c:
                recu = b""
                try:
                    for b in self.bonjour:
                        c.sendall(b)
                        time.sleep(0.01 if b != b"." else 0)
                except OSError:
                    continue
                try:
                    while b"\r\n\r\n" not in recu and (m := c.recv(4096)):
                        recu += m
                    # Le corps d'une question peut arriver après ses en-têtes : fermer sans le lire couperait la réponse.
                    tete, _, corps = recu.partition(b"\r\n\r\n")
                    long = re.search(rb"content-length: (\d+)", tete, re.I)
                    while long and len(corps) < int(long[1]) and (m := c.recv(4096)):
                        corps += m
                    self.demandes.append(recu.decode("latin-1"))
                    for morceau in [r] if isinstance(r, bytes) else r:
                        c.sendall(morceau)
                except OSError:
                    pass

    def __enter__(self):
        port = self.prise.getsockname()[1]

        def brancher(*_):
            return socket.create_connection(("127.0.0.1", port), 5)

        def nue(_contexte, prise, **_):
            attente = prise.gettimeout()
            n = Nue(fileno=prise.detach())
            n.settimeout(attente)
            return n

        self.patchs = [mock.patch("reseau._brancher", brancher), mock.patch("ssl.SSLContext.wrap_socket", nue), mock.patch("socket.getaddrinfo", side_effect=self._noms(port))]
        for p in self.patchs:
            p.start()
        return self

    @staticmethod
    def _noms(port):
        vrai = socket.getaddrinfo
        return lambda h, p, *a, **k: vrai(h, p, *a, **k) if p == port else PUBLIQUE

    def __exit__(self, *_):
        for p in self.patchs:
            p.stop()
        self.prise.close()


def reponse(corps=b"bonjour", etat="200 OK", **tetes):
    t = {"Content-Length": len(corps)} | {k.replace("_", "-"): v for k, v in tetes.items()}
    return f"HTTP/1.1 {etat}\r\n".encode() + b"".join(f"{k}: {v}\r\n".encode() for k, v in t.items()) + b"\r\n" + corps


class Lire(unittest.TestCase):
    def setUp(self):
        self.attentes = []
        for p in (mock.patch("reseau.attendre", self.attentes.append), mock.patch("reseau._publique", lambda a: a != "10.0.0.1")):
            p.start()
            self.addCleanup(p.stop)

    def refuse(self, *reponses, url="https://exemple.test/a", **k):
        with Serveur(*reponses) as s, self.assertRaises(reseau.Refus) as r:
            reseau.lire(url, essais=1, **k)
        return s, r.exception

    def test_lecture_simple(self):
        with Serveur(reponse(ETag="x")) as s:
            contenu, tetes = reseau.lire("https://exemple.test/a%20b?c=é", essais=1)
        self.assertEqual((contenu, tetes["etag"]), (b"bonjour", "x"))
        self.assertIn("GET /a%20b?c=%C3%A9 HTTP/1.1", s.demandes[0])
        self.assertIn("195EyesBot", s.demandes[0])

    def test_un_en_tete_repete_garde_toutes_ses_valeurs(self):
        double = reponse().replace(b"\r\n\r\n", b"\r\nX-Robots-Tag: noai\r\nX-Robots-Tag: all\r\nLocation: /a\r\nLocation: /b\r\n\r\n", 1)
        with Serveur(double):
            _, tetes = reseau.lire("https://exemple.test/a", essais=1)
        self.assertEqual((tetes["x-robots-tag"], tetes["location"]), ("noai, all", "/a"))

    def test_une_page_serree_malgre_nous(self):
        nu = zlib.compressobj(wbits=-15)
        for forme, serre in (("", b"bonjour"), ("identity", b"bonjour"), ("gzip", gzip.compress(b"bonjour")), ("Deflate", zlib.compress(b"bonjour")), ("deflate", nu.compress(b"bonjour") + nu.flush())):
            with self.subTest(forme):
                self.assertEqual(reseau.ouvrir(serre, {"content-encoding": forme}, 100), b"bonjour")
        for forme, serre, raison in (("br", b"bonjour", "inconnue"), ("gzip", b"bonjour", "illisible"), ("gzip", gzip.compress(b"bonjour")[:-9], "illisible"), ("gzip", gzip.compress(b"bon") + gzip.compress(b"jour"), "illisible"), ("gzip", gzip.compress(b"0" * 10**6), "trop lourd")):
            with self.subTest(raison), self.assertRaises(reseau.Refus) as r:
                reseau.ouvrir(serre, {"content-encoding": forme}, 100)
            self.assertIn(raison, str(r.exception))

    def test_l_adresse_demandee_est_la_bonne(self):
        """Une double barre, un accent écrit tel quel et une espace dans un renvoi ne changent pas l'adresse."""
        cas = (("//flux/a.xml", None, "GET //flux/a.xml HTTP"), ("/a", "/caf\u00e9", "GET /caf%C3%A9 HTTP"), ("/a", "/un titre?x=1 2", "GET /un%20titre?x=1%202 HTTP"))
        for depart, renvoi, attendu in cas:
            with self.subTest(attendu), Serveur(*([reponse(etat="302 Found", Location=renvoi)] if renvoi else []), reponse(b"ici")) as s:
                self.assertEqual(reseau.lire(f"https://exemple.test{depart}", essais=1)[0], b"ici")
                self.assertIn(attendu, s.demandes[-1])

    def test_renvoi_suivi_et_compte_dans_l_attente(self):
        with Serveur(reponse(etat="301 Moved", Location="https://autre.test/b"), reponse(b"ici")):
            self.assertEqual(reseau.lire("https://exemple.test/a", essais=1)[0], b"ici")
        self.assertEqual(self.attentes, ["exemple.test", "autre.test"])

    def test_renvoi_vers_une_adresse_interdite(self):
        for lieu in ("http://exemple.test:80/", "http://u:p@exemple.test/", "file:///c:/x", "https://exemple.test:22/", "//u:p@exemple.test/"):
            with self.subTest(lieu):
                s, _ = self.refuse(reponse(etat="302 Found", Location=lieu), reponse(b"secret"))
                self.assertEqual(len(s.demandes), 1)

    def test_un_renvoi_ferme_n_est_jamais_demande(self):
        """« /rss » est permis, mais le site renvoie vers « /feed/ », qui ne l'est pas."""
        with Serveur(reponse(etat="301 Moved", Location="/feed/"), reponse(b"ici")) as s, self.assertRaises(reseau.Refus) as e:
            reseau.lire("https://exemple.test/rss", essais=2, refuse=lambda u: "robots.txt" if "/feed" in u else "")
        self.assertEqual((len(s.demandes), str(e.exception)), (1, "renvoi fermé : robots.txt"))
        with Serveur(reponse(etat="301 Moved", Location="/b"), reponse(b"ici")):
            self.assertEqual(reseau.lire("https://exemple.test/rss", essais=1, refuse=lambda u: "")[0], b"ici")

    def test_renvoi_en_clair_relu_en_chiffre(self):
        with Serveur(reponse(etat="302 Found", Location="http://autre.test/b"), reponse(b"ici")), mock.patch("reseau.verifier", side_effect=reseau.verifier) as v:
            self.assertEqual(reseau.lire("https://exemple.test/a", essais=1)[0], b"ici")
        self.assertEqual({x.args[0] for x in v.call_args_list}, {"https://exemple.test/a", "https://autre.test/b"})

    def test_question_envoyee(self):
        with Serveur(reponse(b"ici")) as s:
            self.assertEqual(reseau.lire("https://exemple.test/q", essais=1, donnees=b"a=1", entetes={"Accept": "text/csv"})[0], b"ici")
        self.assertTrue(s.demandes[0].startswith("POST /q HTTP/1.1"))
        self.assertEqual(s.demandes[0].lower().count("accept:"), 1)
        s, e = self.refuse(reponse(etat="302 Found", Location="/b"), reponse(b"secret"), donnees=b"a=1")
        self.assertEqual((len(s.demandes), e.code), (1, 302))  # une question ne part jamais ailleurs que là où elle était adressée

    def test_renvoi_vers_une_adresse_interne(self):
        noms = {"exemple.test": PUBLIQUE, "interne.test": [(0, 0, 0, "", ("10.0.0.1", 443))]}
        s = Serveur(reponse(etat="302 Found", Location="https://interne.test/"), reponse(b"secret"))
        with s:
            brancher = socket.getaddrinfo
            with mock.patch("socket.getaddrinfo", lambda h, p, *a, **k: noms[h] if h in noms else brancher(h, p, *a, **k)), self.assertRaises(reseau.Refus):
                reseau.lire("https://exemple.test/", essais=1)
        self.assertEqual(len(s.demandes), 1)

    def test_le_nom_est_verifie_a_chaque_connexion(self):
        with Serveur(reponse()), mock.patch("reseau.verifier", wraps=reseau.verifier) as v:
            reseau.lire("https://exemple.test/a", essais=1)
        self.assertEqual(v.call_count, 2)  # avant l'attente, puis juste avant de se connecter

    def test_renvois_sans_fin(self):
        s, _ = self.refuse(*[reponse(etat="302 Found", Location="/encore")] * 9)
        self.assertEqual(len(s.demandes), reseau.RENVOIS + 1)

    def test_trop_lourd(self):
        self.refuse(reponse(b"x" * 5000), maximum=1000)

    def test_le_corps_d_un_renvoi_n_est_pas_lu(self):
        with Serveur(reponse(b"x" * 5000, etat="302 Found", Location="/b"), reponse(b"ici")):
            self.assertEqual(reseau.lire("https://exemple.test/a", maximum=10, essais=1)[0], b"ici")

    def test_reponse_coupee(self):
        self.refuse(b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\n\r\n" + b"x" * 400)

    def test_reponse_absurde(self):
        self.refuse(b"n'importe quoi\r\n\r\n")

    def test_goutte_a_goutte(self):
        """Un octet de temps en temps, dans les en-têtes puis dans le corps : coupé à l'heure dite."""
        def gouttes(debut, octet):
            yield debut
            while True:
                yield octet
                time.sleep(0.02)
        for debut, octet in ((b"HTTP/1.1 200 OK\r\nX: ", b"y"), (b"HTTP/1.1 200 OK\r\n\r\n", b"x"), (b"HTTP/1.1 200 OK\r\nContent-Length: 99999\r\n\r\n", b"x"), (b"HTTP/1.1 200 OK\r\n\r\n", b"x" * 70000)):
            with self.subTest(debut):
                depart = time.monotonic()
                self.refuse(gouttes(debut, octet), delai=0.15)
                self.assertLess(time.monotonic() - depart, 1.5)

    def test_chiffrement_au_compte_gouttes(self):
        """Le site fait durer la poignée de main : la minuterie la coupe aussi, même si elle a sonné avant."""
        for retard in (0.0, 0.4):
            with self.subTest(retard), Serveur(reponse(), bonjour=itertools.repeat(b"?")) as s:
                vrai, appels = reseau._brancher, []
                with mock.patch("reseau._brancher", lambda *a, r=retard: (time.sleep(r), appels.append(a), vrai(*a))[2]), self.assertRaises(OSError):
                    depart = time.monotonic()
                    reseau._demander("https://exemple.test/a", {}, 1000, 5, depart + 0.2)
                self.assertLess(time.monotonic() - depart, 1.5)
                self.assertEqual((s.demandes, len(appels)), ([], 1))

    def test_l_heure_est_relue_apres_l_attente(self):
        with Serveur(reponse()) as s, mock.patch("reseau.attendre", lambda _s: time.sleep(0.2)), mock.patch("reseau._demander") as demander, self.assertRaises(reseau.Refus):
            reseau.lire("https://exemple.test/a", essais=1, delai=0.05)
        self.assertEqual((s.demandes, demander.call_count), ([], 0))

    def test_l_heure_passee_ne_passe_pas_pour_une_fin(self):
        """Sans longueur annoncée, une coupure ressemble à une fin normale : seule l'heure les distingue."""
        for corps in (b"moitie", b""):
            with self.subTest(corps), Serveur(b"HTTP/1.1 200 OK\r\n\r\n" + corps), mock.patch("reseau._couper"), self.assertRaises(TimeoutError):
                reseau._demander("https://exemple.test/a", {}, 1000, 5, time.monotonic() - 1)

    def test_le_code_absent_se_distingue(self):
        self.assertEqual(self.refuse(reponse(etat="404 Not Found"))[1].code, 404)
        self.assertEqual(self.refuse(reponse(etat="403 Forbidden"))[1].code, 403)

    def test_un_refus_n_est_pas_redemande(self):
        with Serveur(reponse(etat="403 Forbidden"), reponse()) as s, self.assertRaises(reseau.Refus):
            reseau.lire("https://exemple.test/a")
        self.assertEqual(len(s.demandes), 1)

    def test_une_panne_est_redemandee(self):
        with Serveur(reponse(etat="503 Service Unavailable"), reponse(b"ici")), mock.patch("time.sleep"):
            self.assertEqual(reseau.lire("https://exemple.test/a")[0], b"ici")


class Adresses(unittest.TestCase):
    def test_la_connexion_reelle_est_controlee(self):
        """Le nom menait à une adresse publique, puis la connexion arrive chez nous : rien n'est demandé."""
        with Serveur(reponse(b"secret")) as s, mock.patch("reseau.attendre"), self.assertRaises(reseau.Refus):
            reseau.lire("https://exemple.test/", essais=1)
        self.assertEqual([d for d in s.demandes if d], [])

    def test_des_adresses_muettes_ne_bloquent_pas(self):
        """Cent adresses qui ne répondent pas : trois essais au plus, et jamais au-delà de l'heure."""
        horloge, attentes = [100.0], []

        class Muette:
            def __init__(self, *_):
                pass

            def settimeout(self, d):
                self.d = d

            def connect(self, _):
                attentes.append(self.d)
                horloge[0] += self.d
                raise TimeoutError

            def close(self):
                pass

        with mock.patch("socket.getaddrinfo", return_value=PUBLIQUE * 100), mock.patch("socket.socket", Muette), mock.patch("time.monotonic", lambda: horloge[0]):
            with self.assertRaises(TimeoutError):
                reseau._brancher("exemple.test", 443, 40, 1000)
            self.assertEqual(attentes, [40, 40, 40])
            attentes.clear()
            with self.assertRaises(TimeoutError):
                reseau._brancher("exemple.test", 443, 40, horloge[0] + 50)
            self.assertEqual(attentes, [40, 10])

    def test_une_adresse_interne_n_est_pas_jointe(self):
        interne = [(0, 0, 0, "", ("10.0.0.1", 443))]
        with mock.patch("socket.getaddrinfo", return_value=interne), mock.patch("socket.socket") as prise, self.assertRaises(reseau.Refus):
            reseau._brancher("exemple.test", 443, 1, time.monotonic() + 5)
        prise.assert_not_called()

    def test_adresses(self):
        for ip in ("127.0.0.1", "::ffff:127.0.0.1", "::ffff:169.254.169.254", "64:ff9b::a9fe:a9fe", "::127.0.0.1", "2002:7f00:1::", "2001:0:5ef5:79fd::1", "fe80::1%1", "fec0::1", "::ffff:0:7f00:1", "224.0.0.1", "100.64.0.1"):
            with self.subTest(ip):
                self.assertFalse(reseau._publique(ip))
        # Certaines versions de Python jugent publique une adresse IPv4 écrite en IPv6 : on lit celle de dedans.
        with mock.patch("ipaddress.IPv6Address.is_global", True):
            self.assertFalse(reseau._publique("::ffff:127.0.0.1"))
            self.assertFalse(reseau._publique("2001:0:5ef5:79fd::1"))
        for ip in ("93.184.215.14", "2606:4700::1111", "::ffff:93.184.215.14"):
            with self.subTest(ip):
                self.assertTrue(reseau._publique(ip))

    def test_adresse_illisible(self):
        for u in ("https://exemple.test:abc/", "https://[::1", "https://exemple.test/\r\nX: y", "https://93.184.215.14/", "https://[::ffff:a00:1:22]/"):
            with self.subTest(u), mock.patch("socket.getaddrinfo", return_value=PUBLIQUE), self.assertRaises(reseau.Refus):
                reseau.verifier(u)

    def test_une_demande_par_seconde(self):
        dodos = []
        with mock.patch.dict(reseau._prochain, clear=True), mock.patch("time.monotonic", return_value=100.0), mock.patch("time.sleep", dodos.append):
            for s in ("a.test", "a.test", "b.test", "a.test"):
                reseau.attendre(s)
            for s in ("www.exemple.kg", "ru.exemple.kg"):
                reseau.attendre(s)
        self.assertEqual(dodos, [0, 1, 0, 2, 0, 1])

    def test_les_sous_domaines_attendent_ensemble(self):
        for hote, attendu in (("ru.exemple.kg", "exemple.kg"), ("exemple.kg", "exemple.kg"), ("www.exemple.com.au", "exemple.com.au"), ("exemple.com.au", "exemple.com.au"), ("www.journal.com", "journal.com"), ("localhost", "localhost"), ("dvb.no", "dvb.no"), ("autre.dvb.no", "dvb.no"), ("a.exemple.co.uk", "exemple.co.uk")):
            self.assertEqual(reseau._famille(hote), attendu)

    def test_l_heure_passee_pendant_la_connexion(self):
        """La minuterie a sonné avant que la prise existe : on ne commence pas la poignée de main."""
        c = reseau._Connexion("exemple.org", 443, timeout=1)
        c._context, c.expire = mock.Mock(), True
        prise = mock.Mock()
        prise.getpeername.return_value = ("93.184.216.34", 443)
        with mock.patch.object(reseau, "_brancher", return_value=prise), self.assertRaises(TimeoutError):
            c.connect()
        c._context.wrap_socket.return_value.do_handshake.assert_not_called()


if __name__ == "__main__":
    unittest.main()
