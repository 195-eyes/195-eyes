"""Ce que la collecte laisse entrer, et ce qu'elle refuse. Tous les titres sont inventés."""
import gzip
import json
import pathlib
import sys
import tempfile
import time
import unittest
from unittest import mock

RACINE = pathlib.Path(__file__).resolve().parents[2] / "chaine"
sys.path[:0] = [str(RACINE), str(RACINE / "collecte")]
import gal  # noqa: E402
import https  # noqa: E402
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

    def test_adresse_publique_acceptee(self):
        with mock.patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", ("93.184.215.14", 443))]):
            self.assertEqual(reseau.verifier("https://Exemple.test/flux"), "exemple.test")


class Titres(unittest.TestCase):
    def test_nettoyage(self):
        self.assertEqual(titres.propre("  A &amp;amp; B\u202e <b>c</b>\n d\u200b ", 100), "A & B c d")
        self.assertEqual(titres.propre("mot " * 100, 20), "mot mot mot mot mot…")
        self.assertEqual(titres.propre(None, 10), "")

    def test_balises_et_lettres_cachees(self):
        for t in ("<img src=x onerror=alert(1) <b>>", "a <" + "b" * 1500 + ">", "<<<<<<b>>>>>>", "a <" + "b" * 900 + ">", "&lt;script&gt;x", "a < b > c"):
            with self.subTest(t[:30]):
                self.assertFalse(set("<>") & set(titres.propre(t, 2000)))
        # Chaque caractère de contrôle disparaît ; la tabulation et les retours à la ligne deviennent une espace.
        for n in (*range(0x20), *range(0x7F, 0xA0)):
            with self.subTest(n):
                self.assertEqual(titres.propre(f"a{chr(n)}b", 100), "a b" if chr(n) in "\t\n\r" else "ab")
        cache = "".join(chr(0xE0000 + ord(c)) for c in "ordre")
        self.assertEqual(titres.propre(f"a{cache}b\u206ac\u180ed\u3164e\ud83df", 100), "abcdef")

    def test_une_rubrique_qui_nomme_un_pays_reste(self):
        a = [{"site": "x.test", "titre": f"Maroc : titre numéro {n}"} for n in range(3)] + [{"site": "x.test", "titre": f"Autre titre {n}"} for n in range(12)]
        lieux = frozenset({"maroc", "algerie"})
        self.assertEqual(titres.enseignes(a, lieux)["x.test"], set())
        self.assertEqual(titres.sans_enseigne("Accord de gaz Niger - Algérie", "Algérie Exemple", "x.test", set(), lieux), "Accord de gaz Niger - Algérie")
        self.assertEqual(titres.sans_enseigne("Accord de gaz Niger - Algérie Exemple", "Algérie Exemple", "x.test", set(), lieux), "Accord de gaz Niger")

    def test_les_noms_courts_sont_des_lieux(self):
        connus = gal.lieux()
        for n in ("中国", "韩国", "Chine", "China", "Schweiz"):
            with self.subTest(n):
                self.assertIn(titres._cle(n), connus)

    def test_il_reste_toujours_un_titre(self):
        self.assertEqual(titres.sans_enseigne("Pont | Le Journal", "Le Journal", "x.test", set()), "Pont | Le Journal")
        long = "Un pont | Le Journal Exemple du matin et du soir"
        self.assertEqual(titres.sans_enseigne(long, "Journal Exemple", "x.test", set()), long)

    def test_une_enseigne_rare_n_est_pas_apprise(self):
        a = [{"site": "x.test", "titre": f"Titre {n} | Rubrique"} for n in range(3)] + [{"site": "x.test", "titre": f"Titre {n} sans rien"} for n in range(20)]
        self.assertEqual(titres.enseignes(a)["x.test"], set())

    def test_domaine(self):
        self.assertEqual([titres.domaine(x) for x in ("www.Exemple.test", "m.exemple.test", "m.co.uk", "exemple.test.")], ["exemple.test", "exemple.test", "m.co.uk", "exemple.test"])
        depart = time.monotonic()
        self.assertEqual(titres.domaine("\ufdfa" * 100_000), "")
        self.assertLess(time.monotonic() - depart, 0.5)

    def test_le_nom_du_journal_ne_reste_pas(self):
        for avant in ("Un pont ferme | The Jamaica Example", "The Jamaica Example: Un pont ferme".replace(":", " -"), "Un pont ferme - Jamaica Example"):
            with self.subTest(avant):
                self.assertEqual(titres.sans_enseigne(avant, "The Jamaica Example", "jamaicaexample.test", set()), "Un pont ferme")

    def test_une_enseigne_qui_nomme_un_pays(self):
        """« Exemple Maroc » est une partie du nom du média : elle part. « Maroc » tout seul est une rubrique : il reste."""
        lieux = frozenset({"maroc"})
        self.assertEqual(titres.sans_enseigne("Un grand pont ferme | Exemple Maroc", "Exemple Maroc Info", "x.test", set(), lieux), "Un grand pont ferme")
        self.assertEqual(titres.sans_enseigne("Un pont ferme | Maroc", "Exemple Maroc Info", "x.test", set(), lieux), "Un pont ferme | Maroc")

    def test_un_tiret_utile_reste(self):
        t = "Accord Niger - Algérie sur le gaz"
        self.assertEqual(titres.sans_enseigne(t, "Le Journal Exemple", "exemple.test", set()), t)

    def test_enseigne_apprise_par_repetition(self):
        a = [{"site": "x.test", "titre": f"Titre numéro {n} | Nouvelles du Pays"} for n in range(4)]
        self.assertEqual(titres.sans_enseigne("Un pont ferme | Nouvelles du Pays", "", "x.test", titres.enseignes(a)["x.test"]), "Un pont ferme")

    def test_la_rubrique_part_mais_jamais_celui_qui_parle(self):
        """« - CNN », « - СМИ » (« selon les médias ») : les couper ferait d'une affirmation un fait."""
        for avant, apres in (("Un grand pont ferme à Valmer | International", "Un grand pont ferme à Valmer"), ("Un grande ponte chiude - Altre news - Il Giornale Esempio", "Un grande ponte chiude"),
                             ("瓦尔默关闭一座大桥进行维修 | 國際", "瓦尔默关闭一座大桥进行维修"), ("A big bridge closes in Valmer- Example.test", "A big bridge closes in Valmer")):
            self.assertEqual(titres.sans_enseigne(avant, "Il Giornale Esempio", "example.test", set()), apres)
        for t in ("Three drones hit the port - CNN", "Порт закрыт после удара - СМИ", "The bridge was a mistake | Opinion", "Sommet sur les ponts Chine - Afrique", "Verkehr: Ein- und Ausfuhr steigen", "International", "Boote sollen den Hafen verlassen - Welt", "Мост закрыт на ремонт - Вести",
                  "إغلاق الجسر الكبير في فالمر - الأخبار", "Sporting de Valmer - Nacional", "International | Un grand pont ferme à Valmer"):
            self.assertEqual(titres.sans_enseigne(t, "Il Giornale Esempio", "example.test", set()), t)

    def test_liens(self):
        self.assertTrue(titres.adresse("https://www.exemple.test/a?b=1", "exemple.test"))
        # Le même article avec et sans « :443 » n'a qu'une adresse : deux le compteraient deux fois.
        self.assertEqual(titres.adresse("https://www.exemple.test:443/a?b=1", "exemple.test"), "https://www.exemple.test/a?b=1")
        self.assertEqual(titres.adresse("https://www.exemple.test:8443/a", "exemple.test"), "")
        for u in ("http://exemple.test/a", "javascript:alert(1)", "https://exemple.test.pirate.test/a", "https://autre.test/a", 'https://exemple.test/"onclick', "https://u:p@exemple.test/", "https://exemple.test/a\u200bb", "https://exemple.test/a\u202eb", "https://exemple.test/a\x07b"):
            with self.subTest(u):
                self.assertEqual(titres.adresse(u, "exemple.test"), "")

    def test_langues(self):
        self.assertEqual([titres.langue(x) for x in ("iw", "zh-Hant", "un", "FR", "<b>")], ["he", "zh", "", "fr", ""])


class Gal(unittest.TestCase):
    def test_article(self):
        a = gal.article(ligne())
        self.assertEqual((a["site"], a["l"], a["t"], a["u"]), ("exemple.test", "fr", "2026-12-30T21:46Z", "https://www.exemple.test/a"))

    def test_lignes_ecartees(self):
        for mauvaise in (b"{", b"[]", b"null", ligne(title=""), ligne(title=None), ligne(date="hier"), ligne(date="0001-01-01T00:00:00+14:00"), ligne(domain="..")):
            with self.subTest(mauvaise[:30]):
                self.assertIsNone(gal.article(mauvaise))

    def test_un_site_qui_repond_en_https_passe_en_https(self):
        """Une adresse en clair ne se montre pas, sauf si nous savons que ce site répond aussi en « https »."""
        with mock.patch.object(gal, "chiffres", lambda: frozenset({"www.exemple.test"})):
            for u, attendu in (("http://www.exemple.test/a?b=1", "https://www.exemple.test/a?b=1"), ("http://WWW.exemple.test/a", "https://WWW.exemple.test/a"), ("http://exemple.test/a", ""),
                               ("http://www.exemple.test:8080/a", ""), ("http://x@www.exemple.test/a", ""), ("https://exemple.test/a", "https://exemple.test/a"), ("ftp://www.exemple.test/a", "")):
                with self.subTest(u):
                    self.assertEqual(titres.adresse(gal.chiffrer(u), "exemple.test"), attendu)

    def test_quels_sites_repondent_en_https(self):
        def lire(url, *_, **__):
            if (r := {"b.test": 404, "c.test": 0, "d.test": 503}.get(url.split("/")[2])) is not None:
                raise https.reseau.Refus("non", r)
            return b"", {":clair": "1"} if "e.test" in url else {}
        with mock.patch.object(https.reseau, "lire", lire):
            self.assertEqual([https.repond(f"{x}.test") for x in "abcde"], [True, True, False, False, False])
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "gal.jsonl.gz"
            with gzip.open(f, "wt", encoding="utf-8") as x:
                for u, cle, site in (("", "http://www.lemonde.fr/x", "lemonde.fr"), ("", "http://inconnu.test/x", "inconnu.test"), ("https://www.bbc.com/x", "https://www.bbc.com/x", "bbc.com"), ("", "ftp://bbc.com/x", "bbc.com")):
                    x.write(json.dumps({"u": u, "cle": cle, "site": site}) + "\n")
            self.assertEqual(https.hotes(f, https.Registre()), {"www.lemonde.fr"})

    def test_archive_piegee(self):
        with self.assertRaises(reseau.Refus):
            gal.ouvrir(gzip.compress(b"0" * 5000), maximum=1000)
        with self.assertRaises(reseau.Refus):
            gal.ouvrir(b"pas une archive")

    def test_un_fichier_absent_n_arrete_rien(self):
        def lire(url, **_):
            if "2146" not in url:
                raise reseau.Refus("réponse 404", 404)
            return gzip.compress(ligne() + b"\n" + ligne(url="https://exemple.test/b") + b"\n" + ligne()), {}
        d = gal.datetime.datetime(2026, 12, 30, 21, 45, tzinfo=gal.datetime.UTC)
        with mock.patch("reseau.lire", lire):
            articles, bilan = gal.collecter(d, d + gal.datetime.timedelta(minutes=5))
        self.assertEqual((len(articles), bilan["fichiers"], bilan["absents"], bilan["partiel"]), (2, 1, 1, False))

    def test_une_panne_partielle_se_dit(self):
        """Un fichier sur quatre : on garde et on le dit. Un sur vingt : ce n'est plus une journée de presse."""
        d = gal.datetime.datetime(2026, 12, 30, 0, 0, tzinfo=gal.datetime.UTC)

        def un_sur(n):
            vus = iter(range(10_000))

            def lire(*_a, **_k):
                if next(vus) % n:
                    raise reseau.Refus("réponse 503", 503)
                return gzip.compress(ligne()), {}
            return lire
        with mock.patch("reseau.lire", un_sur(4)):
            self.assertTrue(gal.collecter(d, d + gal.datetime.timedelta(hours=5))[1]["partiel"])
        with mock.patch("reseau.lire", un_sur(20)), self.assertRaises(SystemExit):
            gal.collecter(d, d + gal.datetime.timedelta(hours=5))

    def test_doublons_et_seuil(self):
        """Le premier article lu reste ; à plus de la moitié de lignes écartées, la forme a changé."""
        d = gal.datetime.datetime(2026, 12, 30, 21, 45, tzinfo=gal.datetime.UTC)
        deux = ligne(outletName="Premier") + b"\n" + ligne(outletName="Second")
        with mock.patch("reseau.lire", lambda *_a, **_k: (gzip.compress(deux), {})):
            self.assertEqual([a["media"] for a in gal.collecter(d, d + gal.datetime.timedelta(minutes=2))[0]], ["Premier"])
        mauvais = b"\n".join([ligne()] * 4 + [b"{}"] * 6)
        with mock.patch("reseau.lire", lambda *_a, **_k: (gzip.compress(mauvais), {})), self.assertRaises(SystemExit):
            gal.collecter(d, d + gal.datetime.timedelta(minutes=2))

    def test_une_date_impossible_est_ecartee(self):
        d = gal.datetime.datetime(2026, 12, 30, 21, 45, tzinfo=gal.datetime.UTC)
        with mock.patch("reseau.lire", lambda *_a, **_k: (gzip.compress(ligne() + b"\n" + ligne(date="2099-01-01T00:00:00Z", url="https://exemple.test/b")), {})):
            articles, bilan = gal.collecter(d, d + gal.datetime.timedelta(minutes=5))
        self.assertEqual((len(articles), bilan["ecartees"]), (1, 2))

    def test_une_panne_totale_se_voit(self):
        def lire(*_a, **_k):
            raise reseau.Refus("réponse 403", 403)
        d = gal.datetime.datetime(2026, 12, 30, 21, 45, tzinfo=gal.datetime.UTC)
        with mock.patch("reseau.lire", lire), self.assertRaises(SystemExit):
            gal.collecter(d, d + gal.datetime.timedelta(minutes=5))

    def test_un_quart_d_heure_manque_se_redemande(self):
        """Seuls les quarts demandés se lisent, les plus récents d'abord ; un quart abîmé à moitié n'est pas un quart lu."""
        jour, demandes = gal.datetime.datetime(2026, 12, 30, tzinfo=gal.datetime.UTC), []

        def lire(url, **_):
            demandes.append(h := url.split("/")[-1][8:12])
            if h in ("0516", "0931"):
                raise reseau.Refus("panne", 404 if h == "0516" else 503)
            return gzip.compress(ligne(url=f"https://exemple.test/{h}")), {}
        voulus = [f"2026-12-30T{h}Z" for h in ("05:15", "09:30", "12:00")]
        with mock.patch("reseau.lire", lire):
            articles, bilan = gal.collecter(jour, jour + gal.datetime.timedelta(hours=13), voulus)
        self.assertEqual(demandes, ["1201", "1202", "0931", "0932", "0516", "0517"])
        self.assertEqual((len(articles), bilan["quarts"]), (4, ["2026-12-30T05:15Z", "2026-12-30T12:00Z"]))

    def test_un_gdelt_muet_ne_prend_pas_le_temps_des_flux(self):
        jour, heure = gal.datetime.datetime(2026, 12, 30, tzinfo=gal.datetime.UTC), [0.0]

        def lire(*_a, **_k):
            heure[0] += 130
            return gzip.compress(ligne()), {}
        with mock.patch("reseau.lire", lire), mock.patch.object(gal.time, "monotonic", lambda: heure[0]):
            bilan = gal.collecter(jour, jour + gal.datetime.timedelta(hours=2), gal.quarts.entre(jour, jour + gal.datetime.timedelta(hours=2)))[1]
        self.assertEqual((bilan["fichiers"], bilan["quarts"]), (4, ["2026-12-30T01:30Z", "2026-12-30T01:45Z"]))

    def test_une_adresse_en_http_arrive_jusqu_a_sa_relecture(self):
        xs = gzip.compress(ligne(url="http://www.lemonde.fr/x", domain="lemonde.fr") + b"\n" + ligne())
        with tempfile.TemporaryDirectory() as t, mock.patch("reseau.lire", lambda *_a, **_k: (xs, {})), mock.patch.object(gal, "chiffres", frozenset):
            f = pathlib.Path(t) / "gal.jsonl.gz"
            with mock.patch("sys.argv", ["gal.py", str(f), "202612302145", "202612302150"]):
                gal.principal()
            self.assertEqual(https.hotes(f, https.Registre()), {"www.lemonde.fr"})

    def test_ecriture_entiere_ou_rien(self):
        """Un demi-caractère dans un titre ne coupe pas le fichier, et un fichier partiel ne prend jamais sa place."""
        contenu = gzip.compress(ligne(title="Un pont \ud83d ferme pour travaux") + b"\n" + ligne(url="https://exemple.test/\ud83d"))
        with tempfile.TemporaryDirectory() as d, mock.patch("reseau.lire", lambda *_a, **_k: (contenu, {})):
            f = pathlib.Path(d) / "a.jsonl.gz"
            with mock.patch("sys.argv", ["gal.py", str(f), "202612302145", "202612302150"]):
                gal.principal()
            with gzip.open(f, "rt", encoding="utf-8") as g:
                lus = [json.loads(x) for x in g]
            self.assertEqual({x["titre"] for x in lus}, {"Un pont ferme pour travaux"})
            self.assertEqual({x["u"] for x in lus}, {"https://www.exemple.test/a", ""})  # sans lien sûr, il ne sera jamais montré
            self.assertEqual([x.name for x in pathlib.Path(d).iterdir()], ["a.jsonl.gz"])

    def test_une_forme_inconnue_arrete_tout(self):
        d = gal.datetime.datetime(2026, 12, 30, 21, 45, tzinfo=gal.datetime.UTC)
        with mock.patch("reseau.lire", lambda *_a, **_k: (gzip.compress(b'{"autre":1}\n' * 9), {})), self.assertRaises(SystemExit):
            gal.collecter(d, d + gal.datetime.timedelta(minutes=5))


if __name__ == "__main__":
    unittest.main()
