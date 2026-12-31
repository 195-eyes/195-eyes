"""Les flux des journaux : on ne lit que ce qui est permis, on n'ouvre jamais un article, on ne croit aucun flux sur parole."""
import datetime
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
import reseau  # noqa: E402
from collecte import flux  # noqa: E402
from registre import Media  # noqa: E402

MIDI = datetime.datetime(2026, 12, 30, 12, tzinfo=datetime.UTC)
M = Media("journal.test", "IS", "Le Journal", True, ("is",))
ENTETE = '<?xml version="1.0" encoding="UTF-8"?>'


def rss(*articles, langue="is"):
    return f"{ENTETE}<rss version='2.0'><channel><title>x</title><language>{langue}</language>{''.join(articles)}</channel></rss>".encode()


def article(titre="Un titre assez long", lien="https://journal.test/a", date="Wed, 30 Dec 2026 09:00:00 +0000", reste=""):
    return f"<item><title>{titre}</title><link>{lien}</link>{f'<pubDate>{date}</pubDate>' if date else ''}{reste}</item>"


def lus(contenu, m=M, adresse="https://journal.test/feed/"):
    return flux.articles_du_flux(contenu, m, adresse, MIDI)


class Contenu(unittest.TestCase):
    def test_rss(self):
        a, = lus(rss(article("Titre &amp;amp; <![CDATA[<b>gras</b> & long]]>", reste="<description>Un &lt;b&gt;résumé&lt;/b&gt;</description>")))
        self.assertEqual((a["titre"], a["resume"], a["t"], a["site"], a["l"], a["media"]), ("Titre & gras & long", "Un résumé", "2026-12-30T09:00Z", "journal.test", "is", "Le Journal"))

    def test_atom_et_rdf(self):
        atom = ENTETE + "<feed xmlns='http://www.w3.org/2005/Atom' xml:lang='fr-FR'><entry><title>Un titre assez long</title><link rel='self' href='https://journal.test/x'/><link href='/a?b=1'/><updated>2026-12-30T10:00:00+01:00</updated></entry></feed>"
        a, = lus(atom.encode(), Media("journal.test", "CA", "", True, ("en", "fr")))
        self.assertEqual((a["u"], a["t"], a["l"]), ("https://journal.test/a?b=1", "2026-12-30T09:00Z", "fr"))
        rdf = ENTETE + "<rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#' xmlns='http://purl.org/rss/1.0/' xmlns:dc='http://purl.org/dc/elements/1.1/'><item><title>Un titre assez long</title><link>https://journal.test/a</link><dc:date>2026-12-30T09:00:00Z</dc:date></item></rdf:RDF>"
        self.assertEqual(len(lus(rdf.encode())), 1)

    def test_dates(self):
        for date, garde in (("", 0), ("hier", 0), ("Mon, 21 Dec 2026 09:00:00 +0000", 0), ("Wed, 30 Dec 2026 13:00:00 +0000", 1), ("Fri, 01 Jan 2027 13:00:00 +0000", 0), ("2026-12-30 09:00", 1), ("Wed, 30 Dec 99999 09:00:00 +0000", 0)):
            with self.subTest(date):
                r = lus(rss(article(date=date)))
                self.assertEqual(len(r), garde)
                self.assertTrue(all(a["t"] <= "2026-12-30T12:00Z" for a in r))  # jamais une heure à venir

    def test_l_adresse_reste_chez_le_journal(self):
        for lien, attendu in (("https://autre.test/a", []), ("javascript:alert(1)", []), ("http://journal.test/a", ["https://journal.test/a"]), ("http://vieux.journal.test/a", []), ("/a", ["https://journal.test/a"]), ("", []), ("https://journal.test/", [])):
            with self.subTest(lien):
                self.assertEqual([a["u"] for a in lus(rss(article(lien=lien)))], attendu)

    def test_langue_annoncee_par_defaut(self):
        self.assertEqual(lus(rss(article(), langue="en-US"))[0]["l"], "is")
        self.assertEqual(lus(rss(article(), langue="en-US"), Media("journal.test", "IS", "", True, ("is", "en")))[0]["l"], "en")
        self.assertEqual(lus(rss(article(), langue="is-IS"), Media("journal.test", "IS", "", True))[0]["l"], "is")

    def test_xml_un_peu_faux(self):
        self.assertEqual(lus(b"\n " + rss(article("Caf&eacute; & cr&egrave;me \x0b en ville")))[0]["titre"], "Café & crème en ville")

    def test_flux_piege_ou_absurde(self):
        bombe = b"<?xml version='1.0'?><!DOCTYPE x [<!ENTITY a 'aaaa'>]><rss>&a;</rss>"
        for contenu in (bombe, b"<html><body>404</body></html>", b"", b"{}", b"<rss>" + b"<a>" * 100000):
            with self.subTest(contenu[:30]), self.assertRaises(reseau.Refus):
                lus(contenu)

    def test_un_lien_mal_ecrit_n_arrete_rien(self):
        self.assertEqual(flux._lier("https://journal.test/", "http://[2001:db8/x"), "")
        self.assertEqual(flux._lier("https://journal.test/", "javascript:void(0)"), "")
        self.assertEqual(len(lus(rss(article(lien="http://[2001:db8/x"), article()))), 1)

    def test_doublons(self):
        self.assertEqual(len(lus(rss(article(), article()))), 1)


class Permissions(unittest.TestCase):
    def test_les_conditions_se_reconnaissent_mot_pour_mot(self):
        for url, texte in (("/a", "Terms & Conditions"), ("/terms-of-use/", ""), ("/mentions-legales.html", ""), ("/شروط-الاستخدام", ""), ("/p", "  Términos y Condiciones "), ("/x", "利用規約")):
            with self.subTest(url + texte):
                self.assertTrue(flux._conditions("https://journal.test" + url, texte))

    def test_un_article_n_est_jamais_pris_pour_des_conditions(self):
        for url, texte in (("/legal-battle-over-port", "Legal battle over port"), ("/living-conditions", "Living conditions worsen"), ("/operusongvarar-leita", "Óperusöngvarar"), ("/2026/12/new-terms-of-use-law", "New terms of use law"), ("/", "")):
            with self.subTest(url):
                self.assertFalse(flux._conditions("https://journal.test" + url, texte))

    def visite(self, pages, robots_txt="User-agent: *\nAllow: /", tetes=None):
        """Un faux journal : rend le résultat et la liste des adresses demandées."""
        demandes = []

        def lire(url, *_, **__):
            demandes.append(url)
            if url.endswith("/robots.txt"):
                return robots_txt.encode(), {}
            if url not in pages:
                raise reseau.Refus("réponse 404", 404)
            return pages[url], tetes or {}
        with mock.patch.object(reseau, "lire", lire):
            return flux.chercher(M, [], MIDI), demandes

    ACCUEIL = b"""<html><head><link rel="alternate" type="application/rss+xml" href="/flux.xml"><link rel="alternate" type="application/rss+xml" href="/comments/feed"></head>
        <body><a href="/2026/12/un-article">Living conditions</a><a href="/terms">Terms of use</a><script>"robots"</script></body></html>"""

    def test_visite_complete(self):
        r, demandes = self.visite({"https://journal.test/": self.ACCUEIL, "https://journal.test/flux.xml": rss(*[article(lien=f"/{i}") for i in range(12)]),
                                   "https://journal.test/terms": b"<p>You may read our pages. You may not use robots to copy them. Thank you.</p><script>var rss;</script>"})
        self.assertEqual((r["verdict"], r["flux"]["u"], r["flux"]["articles"]), ("à lire", "https://journal.test/flux.xml", 12))
        self.assertEqual(r["phrases"], ["You may not use robots to copy them."])
        self.assertFalse([d for d in demandes if "article" in d or "comments" in d])

    def test_tout_refus_arrete(self):
        pages = {"https://journal.test/": self.ACCUEIL, "https://journal.test/flux.xml": rss(article())}
        for robots_txt in ("User-agent: *\nDisallow: /", "User-agent: 195EyesBot\nDisallow: /", "User-agent: *\nContent-Signal: ai-input=no"):
            with self.subTest(robots_txt):
                r, demandes = self.visite(pages, robots_txt)
                self.assertIsNone(r["flux"])
                self.assertEqual({d.rsplit("/", 1)[-1] for d in demandes}, {"robots.txt"})
        r, _ = self.visite(pages, "User-agent: *\nDisallow: /flux")
        self.assertEqual((r["flux"], r["verdict"]), (None, "aucun flux vivant"))

    def test_chaque_lecture_chez_un_journal_surveille_les_renvois(self):
        """Seuls robots.txt et la réserve de fouille se lisent sans demander : ce sont eux qui disent la permission."""
        sans = []

        def lire(url, *_, refuse=None, **__):
            if url.endswith("/robots.txt"):
                return b"User-agent: *\nDisallow: /ferme", {}
            if url.endswith("tdmrep.json"):
                raise reseau.Refus("réponse 404", 404)
            if refuse is None or refuse("https://journal.test/ferme/x") != "robots.txt" or refuse("https://journal.test/ouvert"):
                sans.append(url)
            return {"https://journal.test/": self.ACCUEIL, "https://journal.test/flux.xml": rss(article())}.get(url, b"<p>rien</p>"), {}
        with mock.patch.object(reseau, "lire", lire):
            flux.chercher(M, [], MIDI)
            G = mock.Mock(trouver=lambda d: M)
            flux.lire_un({"domaine": M.domaine, "flux": "https://journal.test/flux.xml"}, G, MIDI)
        self.assertEqual(sans, [])

    def test_reserve_de_fouille(self):
        for page in (self.ACCUEIL.replace(b"<head>", b"<head><meta name='TDM-Reservation' content='1'>"),):
            self.assertIn("réserve", self.visite({"https://journal.test/": page})[0]["verdict"])
        self.assertIn("réserve", self.visite({"https://journal.test/": self.ACCUEIL}, tetes={"tdm-reservation": "1"})[0]["verdict"])
        self.assertIn("réserve", self.visite({"https://journal.test/": self.ACCUEIL, "https://journal.test/.well-known/tdmrep.json": b'[{"location":"/","tdm-reservation":1}]'})[0]["verdict"])


if __name__ == "__main__":
    unittest.main()
