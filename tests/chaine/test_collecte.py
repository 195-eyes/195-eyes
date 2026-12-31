"""Ce que la collecte laisse entrer, et ce qu'elle refuse. Tous les titres sont inventés."""
import gzip
import json
import pathlib
import sys
import unittest
from unittest import mock

RACINE = pathlib.Path(__file__).resolve().parents[2] / "chaine"
sys.path[:0] = [str(RACINE), str(RACINE / "collecte")]
import gal  # noqa: E402
import reseau  # noqa: E402
import titres  # noqa: E402


def ligne(**k):
    d = {"date": "2026-12-30T21:46:00Z", "url": "https://www.exemple.test/a", "domain": "exemple.test", "outletName": "Le Journal Exemple",
         "lang": "fr", "title": "Un pont ferme pour travaux", "desc": "Le pont ferme un mois."}
    return json.dumps(d | k).encode()


class Reseau(unittest.TestCase):
    def refuse(self, url, ip=None):
        rep = [(0, 0, 0, "", (ip or "93.184.215.14", 443))]
        with mock.patch("socket.getaddrinfo", return_value=rep), self.assertRaises(reseau.Refus):
            reseau.verifier(url)

    def test_adresses_refusees(self):
        for u in ("http://exemple.test/", "file:///c:/x", "https://a:b@exemple.test/", "https://exemple.test:8443/", "https:///x"):
            with self.subTest(u):
                self.refuse(u)

    def test_adresses_internes_refusees(self):
        for ip in ("127.0.0.1", "10.0.0.8", "192.168.1.1", "169.254.169.254", "::1", "fd00::1", "0.0.0.0"):  # noqa: S104
            with self.subTest(ip):
                self.refuse("https://exemple.test/", ip)

    def test_adresse_changee_entre_temps(self):
        """Le nom menait à une adresse publique, puis la connexion arrive chez nous : rien n'est demandé."""
        prise = mock.Mock()
        prise.getpeername.return_value = ("127.0.0.1", 443)

        def brancher(connexion):
            connexion.sock = prise

        with mock.patch("http.client.HTTPSConnection.connect", brancher):
            with self.assertRaises(reseau.Refus):
                reseau._Connexion("example.org").connect()
        prise.sendall.assert_not_called()

    def test_adresse_publique_acceptee(self):
        with mock.patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", ("93.184.215.14", 443))]):
            self.assertEqual(reseau.verifier("https://Exemple.test/flux"), "exemple.test")


class Titres(unittest.TestCase):
    def test_nettoyage(self):
        self.assertEqual(titres.propre("  A &amp;amp; B\u202e <b>c</b>\n d\u200b ", 100), "A & B c d")
        self.assertEqual(titres.propre("mot " * 100, 20), "mot mot mot mot mot…")
        self.assertEqual(titres.propre(None, 10), "")

    def test_le_nom_du_journal_ne_reste_pas(self):
        for avant in ("Un pont ferme | The Jamaica Example", "The Jamaica Example: Un pont ferme".replace(":", " -"), "Un pont ferme - Jamaica Example"):
            with self.subTest(avant):
                self.assertEqual(titres.sans_enseigne(avant, "The Jamaica Example", "jamaicaexample.test", set()), "Un pont ferme")

    def test_un_tiret_utile_reste(self):
        t = "Accord Niger - Algérie sur le gaz"
        self.assertEqual(titres.sans_enseigne(t, "Le Journal Exemple", "exemple.test", set()), t)

    def test_enseigne_apprise_par_repetition(self):
        a = [{"site": "x.test", "titre": f"Titre numéro {n} | Nouvelles du Pays"} for n in range(4)]
        self.assertEqual(titres.sans_enseigne("Un pont ferme | Nouvelles du Pays", "", "x.test", titres.enseignes(a)["x.test"]), "Un pont ferme")

    def test_liens(self):
        self.assertTrue(titres.adresse("https://www.exemple.test/a?b=1", "exemple.test"))
        for u in ("http://exemple.test/a", "javascript:alert(1)", "https://exemple.test.pirate.test/a", "https://autre.test/a", 'https://exemple.test/"onclick', "https://u:p@exemple.test/"):
            with self.subTest(u):
                self.assertEqual(titres.adresse(u, "exemple.test"), "")

    def test_langues(self):
        self.assertEqual([titres.langue(x) for x in ("iw", "zh-Hant", "un", "FR", "<b>")], ["he", "zh", "", "fr", ""])


class Gal(unittest.TestCase):
    def test_article(self):
        a = gal.article(ligne())
        self.assertEqual((a["site"], a["l"], a["t"], a["u"]), ("exemple.test", "fr", "2026-12-30T21:46Z", "https://www.exemple.test/a"))

    def test_lignes_ecartees(self):
        for mauvaise in (b"{", b"[]", b"null", ligne(title=""), ligne(title=None), ligne(date="hier"), ligne(domain="..")):
            with self.subTest(mauvaise[:30]):
                self.assertIsNone(gal.article(mauvaise))

    def test_archive_piegee(self):
        with self.assertRaises(reseau.Refus):
            gal.ouvrir(gzip.compress(b"0" * 5000), maximum=1000)
        with self.assertRaises(reseau.Refus):
            gal.ouvrir(b"pas une archive")

    def test_un_fichier_absent_n_arrete_rien(self):
        def lire(url, **_):
            if "2146" not in url:
                raise reseau.Refus("réponse 404")
            return gzip.compress(ligne() + b"\n" + ligne(url="https://exemple.test/b") + b"\n" + ligne()), {}
        d = gal.datetime.datetime(2026, 12, 30, 21, 45, tzinfo=gal.datetime.UTC)
        with mock.patch("reseau.lire", lire):
            articles, bilan = gal.collecter(d, d + gal.datetime.timedelta(minutes=5))
        self.assertEqual((len(articles), bilan["fichiers"], bilan["absents"]), (2, 1, 1))

    def test_une_forme_inconnue_arrete_tout(self):
        d = gal.datetime.datetime(2026, 12, 30, 21, 45, tzinfo=gal.datetime.UTC)
        with mock.patch("reseau.lire", lambda *_a, **_k: (gzip.compress(b'{"autre":1}\n' * 9), {})), self.assertRaises(SystemExit):
            gal.collecter(d, d + gal.datetime.timedelta(minutes=5))


if __name__ == "__main__":
    unittest.main()
