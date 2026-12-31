"""Les flux des journaux : on ne lit que ce qui est permis, on n'ouvre jamais un article, on ne croit aucun flux sur parole."""
import datetime
import json
import pathlib
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
import reseau  # noqa: E402
from collecte import flux  # noqa: E402
from registre import Media  # noqa: E402

MIDI = datetime.datetime(2026, 12, 30, 12, tzinfo=datetime.UTC)
M = Media("journal.test", "IS", "Le Journal", True, ("fr",))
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
        self.assertEqual((a["titre"], a["resume"], a["t"], a["site"], a["l"], a["media"]), ("Titre & gras & long", "Un résumé", "2026-12-30T09:00Z", "journal.test", "fr", "Le Journal"))

    def test_atom_et_rdf(self):
        atom = ENTETE + "<feed xmlns='http://www.w3.org/2005/Atom' xml:lang='fr-FR'><entry><title>Un titre assez long</title><link rel='self' href='https://journal.test/x'/><link href='/a?b=1'/><updated>2026-12-30T10:00:00+01:00</updated></entry></feed>"
        a, = lus(atom.encode(), Media("journal.test", "CA", "", True, ("en", "fr")))
        self.assertEqual((a["u"], a["t"], a["l"]), ("https://journal.test/a?b=1", "2026-12-30T09:00Z", "fr"))
        rdf = ENTETE + "<rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#' xmlns='http://purl.org/rss/1.0/' xmlns:dc='http://purl.org/dc/elements/1.1/'><item><title>Un titre assez long</title><link>https://journal.test/a</link><dc:date>2026-12-30T09:00:00Z</dc:date></item></rdf:RDF>"
        self.assertEqual(len(lus(rdf.encode())), 1)

    def test_dates(self):
        for date, garde in (("", 0), ("hier", 0), ("Mon, 21 Dec 2026 09:00:00 +0000", 0), ("Wed, 30 Dec 2026 12:10:00 +0000", 1), ("2026-12-30 09:00", 0), ("Wed, 30 Dec 99999 09:00:00 +0000", 0), ("Mon, 28 Dec 2026 12:00:00 +0000", 1), ("Mon, 28 Dec 2026 11:59:00 +0000", 0)):
            with self.subTest(date):
                r = lus(rss(article(date=date)))
                self.assertEqual(len(r), garde)
                self.assertTrue(all(a["t"] <= "2026-12-30T12:00Z" for a in r))  # jamais une heure à venir

    def test_fuseaux(self):
        for date, heure in (("Wed, 30 Dec 2026 14:50:00 MSK", "11:50"), ("Wed, 30 Dec 2026 14:50:00 +03:00", "11:50"), ("Wed, 30 Dec 2026 14:50:00 GMT+0300", "11:50"), ("Wed, 30 Dec 2026 14:50:00 GMT+3", "11:50"), ("Wed, 30 Dec 2026 14:50:00 UTC+03:00", "11:50"), ("Wed, 30 Dec 2026 07:50:00 -03", "10:50"), ("Wed, 30 Dec 2026 14:50:00 +03", "11:50"), ("Wed, 30 Dec 2026 14:50:00+3", "11:50"), ("2026-12-30T08:50:00-03", "11:50"), ("Wed, 30 Dec 2026 07:50:00 CST", None), ("Wed, 30 Dec 2026 11:50:00 CET", "10:50"),
                            ("Wed, 30 Dec 2026 3:05:09 AM +0000", "03:05"), ("Tue, 29 Dec 2026 9:00 PM GMT", "21:00"), ("2026-12-30T14:50:00+03:00", "11:50"), ("Wed, 30 Dec 2026 11:50:00 GMT", "11:50"),
                            ("Wed, 30 Dec 2026 11:50:00 IST", None), ("Wed, 30 Dec 2026 14:50:00 -03 BRT", None), ("Wed, 30 Dec 2026 14:50:00 +3 GMT", None), ("Wed Dec 30 14:50:00 -03 2026", None), ("Wed, 30 Dec 2026 05:50:00 cst", None), ("Wed, 30 Dec 2026 11:50:00", None), ("Wed, 30 Dec 2026 11:50:00 XYZ", None)):
            with self.subTest(date):
                self.assertEqual([a["t"][11:16] for a in lus(rss(article(date=date)))], [heure] if heure else [])

    def test_le_meme_sigle_n_est_pas_la_meme_heure_partout(self):
        """« CST » : Mexico ou Pékin. Hors d'Amérique, on ne devine pas."""
        x = rss(article(date="Wed, 30 Dec 2026 05:50:00 CST"))
        self.assertEqual([a["t"][11:16] for a in lus(x, Media("journal.test", "MX", "", True, ("fr",)))], ["11:50"])
        self.assertEqual(lus(x, Media("journal.test", "CN", "", True, ("fr",))), [])

    def test_une_horloge_en_avance_se_voit(self):
        """Des articles « du futur » : ceux qui restent portent la même erreur, donc rien n'est gardé."""
        heures = [f"Wed, 30 Dec 2026 {h:02d}:{m:02d}:00 +0000" for h in range(8, 15) for m in (5, 35)]
        for garde in (heures, [*heures[:8], "Wed, 30 Dec 2026 12:11:00 +0000"], [heures[-1]]):
            with self.subTest(garde[-1]), self.assertRaises(reseau.Refus):
                lus(rss(*[article(lien=f"/{n}", date=d) for n, d in enumerate(garde)]))
        self.assertEqual(len(lus(rss(*[article(lien=f"/{n}", date=d) for n, d in enumerate(heures[:9])]))), 9)

    def test_l_adresse_reste_chez_le_journal(self):
        for lien, attendu in (("https://autre.test/a", []), ("javascript:alert(1)", []), ("http://journal.test/a", ["https://journal.test/a"]), ("http://vieux.journal.test/a", []), ("/a", ["https://journal.test/a"]), ("", []), ("https://journal.test/", [])):
            with self.subTest(lien):
                self.assertEqual([a["u"] for a in lus(rss(article(lien=lien)))], attendu)

    def test_langue_de_chaque_titre(self):
        fr, en = "Le gouvernement présente sa réforme des écoles", "The government presents its school reform"
        for titre, annonce, connues, attendu in ((fr, "en-US", ("fr",), "fr"), (fr, "en-US", ("fr", "mg"), "fr"), ("الحكومة تعرض إصلاح المدارس", "en-US", ("ar", "fr"), "ar"), (en, "en", ("fa",), "en"), (fr, "en-US", (), "fr"), ("Le port rouvre", "en-US", (), ""),
                                                 (fr, "fr-FR", (), "fr"), (en, "en-US", ("is",), "en"), (en, "en-US", ("fr",), "en"), (en, "ar", ("ar", "fr"), ""), ("The government presents its school reform to the national assembly this week", "ar", ("ar", "fr"), "en"), ("Ríkisstjórnin kynnir umbætur", "is-IS", (), "is"), ("Правительство представляет реформу", "en-US", ("ru",), "ru"),
                                                 ("Правительство представляет реформу", "en-US", ("kk", "ru"), "ru"), ("Правительство представляет реформу", "ru", ("kk", "ru"), "ru"), ("Правительство представляет реформу", "fr", ("fr",), "")):
            with self.subTest(f"{titre} {annonce} {connues}"):
                self.assertEqual([a["l"] for a in lus(rss(article(titre), langue=annonce), Media("journal.test", "IS", "", True, connues))], [attendu] if attendu else [])

    def test_encodages(self):
        def lire(texte, dit, ecrit, tetes=None):
            brut = f"<?xml version='1.0'{f' encoding={chr(34)}{dit}{chr(34)}' if dit else ''}?><rss><channel>{article(texte)}</channel></rss>".encode(ecrit)
            return [a["titre"] for a in flux.articles_du_flux(brut, M, "https://journal.test/feed/", MIDI, tetes)]
        self.assertEqual(lire("L’Iran répond à Genève", "ISO-8859-1", "cp1252"), ["L’Iran répond à Genève"])
        self.assertEqual(lire("Le président arrive à Genève", "", "cp1252", {"content-type": "text/xml; charset=windows-1252"}), ["Le président arrive à Genève"])
        self.assertEqual(lire("Le président arrive à Genève", "UTF-8", "cp1252"), [])  # abîmé : jamais montré
        self.assertEqual(lire("Le président arrive à Genève", "utf-16", "utf-16"), ["Le président arrive à Genève"])
        for faux in ("idna", "undefined", "unicode_escape", "rot13", "utf-7"):
            self.assertEqual(lire("Le port rouvre à midi", faux, "utf-8"), ["Le port rouvre à midi"])

    def test_la_reparation_ne_touche_pas_ce_qui_est_juste(self):
        brut = rss("<item><title>Un titre&nbsp;assez long</title><link><![CDATA[https://journal.test/a?id=12&lang=fr]]></link><pubDate>Wed, 30 Dec 2026 09:00:00 +0000</pubDate></item>")
        self.assertEqual([(a["u"], a["titre"]) for a in lus(brut)], [("https://journal.test/a?id=12&lang=fr", "Un titre assez long")])

    def test_xml_un_peu_faux(self):
        self.assertEqual(lus(b"\n " + rss(article("Caf&eacute; & cr&egrave;me \x0b en ville")))[0]["titre"], "Café & crème en ville")

    def test_flux_piege_ou_absurde(self):
        for declare in ("<!ATTLIST a b CDATA 'xxxx'>", "<!ELEMENT a ANY>", "<!ENTITY a 'aaaa'>", "<!NOTATION n SYSTEM 'x'>"):
            with self.subTest(declare), self.assertRaises(reseau.Refus):
                lus(f"<!DOCTYPE rss [{declare}]><rss><channel/></rss>".encode())
        ancien = rss(article()).replace(b"<rss", b'<!DOCTYPE rss PUBLIC "-//Netscape Communications//DTD RSS 0.91//EN" "http://my.netscape.com/publish/formats/rss-0.91.dtd"><rss', 1)
        self.assertEqual(len(lus(ancien)), 1)  # un vieux flux honnête nomme sa grammaire, sans rien déclarer
        bombe = b"<?xml version='1.0'?><!DOCTYPE x [<!ENTITY a 'aaaa'>]><rss>&a;</rss>"
        signes = ancien.replace("Un titre".encode(), b"Hausse de &minus;3 % pour le pr&eacute;sident, 3&ndash;1, un titre", 1)
        self.assertIn("Hausse de −3 % pour le président, 3–1", lus(signes)[0]["titre"])  # avec une grammaire nommée, le lecteur efface ces signes sans le dire
        for contenu in (bombe, b"<html><body>404</body></html>", b"", b"{}", b"<rss>" + b"<a>" * 100000):
            with self.subTest(contenu[:30]), self.assertRaises(reseau.Refus):
                lus(contenu)

    def test_un_flux_piege_ne_fait_pas_attendre(self):
        depart = time.monotonic()
        for contenu in (b"<rss>&nbsp;" + b"<![CDATA[" * 600000, b"<rss>" + b"& <![CDATA[a]]>" * 150000):
            with self.assertRaises(reseau.Refus):
                lus(contenu)
        self.assertLess(time.monotonic() - depart, 8)

    def test_piege_cache(self):
        entite = "<!DOCTYPE x [<!ENTITY a 'aaaa'>]><rss><channel><title>&a;</title></channel></rss>"
        for texte in (f"<?xml version='1.0' encoding='UTF-16'?>{entite}".encode("utf-16"), f"<?xml version='1.0'?><!--{'x' * 30000}-->{entite}".encode()):
            with self.assertRaises(reseau.Refus):
                flux.comprendre_flux(texte)

    def test_imbrique_ou_enorme(self):
        profond = b"<rss><channel>" + b"<item>" * 5000 + b"</item>" * 5000 + b"</channel></rss>"
        with self.assertRaises(reseau.Refus):
            flux.comprendre_flux(profond)
        beaucoup = b"<rss><channel>" + b"<item><title>Un titre</title></item>" * 3000 + b"</channel></rss>"
        self.assertEqual(len(flux.comprendre_flux(beaucoup)[1]), flux.ARTICLES)
        with mock.patch.object(flux, "ELEMENTS", 6000), self.assertRaises(reseau.Refus):
            flux.comprendre_flux(beaucoup)
        self.assertLessEqual(flux.ELEMENTS, 200_000)

    def test_encodage_inconnu(self):
        r = flux.comprendre_flux("<?xml version='1.0' encoding='x-invente'?><rss><channel><item><title>Le pont rouvre à midi</title></item></channel></rss>".encode())
        self.assertEqual(r[1][0]["titre"], "Le pont rouvre à midi")

    def test_un_flux_imprevu_n_arrete_pas_les_autres(self):
        m = mock.Mock(reconnu=True, domaine="exemple.test")
        with mock.patch.object(flux, "permis", return_value=""), mock.patch.object(flux, "_lire", side_effect=RuntimeError("imprévu")):
            self.assertEqual(flux.lire_un({"domaine": "exemple.test", "flux": "https://exemple.test/rss"}, mock.Mock(trouver=lambda _: m, langues=lambda m: m.langues), None), ("imprévu : RuntimeError", []))

    def test_un_lien_mal_ecrit_n_arrete_rien(self):
        self.assertEqual(flux._lier("https://journal.test/", "http://[2001:db8/x"), "")
        self.assertEqual(flux._lier("https://journal.test/", "javascript:void(0)"), "")
        self.assertEqual(len(lus(rss(article(lien="http://[2001:db8/x"), article()))), 1)

    def test_doublons(self):
        self.assertEqual(len(lus(rss(article(), article()))), 1)


class Permissions(unittest.TestCase):
    def test_les_conditions_se_reconnaissent_mot_pour_mot(self):
        for url, texte in (("/a", "Terms & Conditions"), ("/terms-of-use/", ""), ("/mentions-legales.html", ""), ("/شروط-الاستخدام", ""), ("/p", "  Términos y Condiciones "), ("/x", "利用規約"), ("/terms", "Our terms")):
            with self.subTest(url + texte):
                self.assertTrue(flux._conditions("https://journal.test" + url, texte))

    def test_un_article_n_est_jamais_pris_pour_des_conditions(self):
        for url, texte in (("/legal-battle-over-port", "Legal battle over port"), ("/living-conditions", "Living conditions worsen"), ("/operusongvarar-leita", "Óperusöngvarar"), ("/2026/12/new-terms-of-use-law", "New terms of use law"), ("/", ""), ("/2026/12/30/disclaimer", "Disclaimer"),
                            ("/2026/12/30/incendie-au-port", "© Copyright"), ("/scene/disclaimer", "Disclaimer, la nouvelle pièce qui fait salle comble")):
            with self.subTest(url):
                self.assertFalse(flux._conditions("https://journal.test" + url, texte))

    def visite(self, pages, robots_txt="User-agent: *\nAllow: /", tetes=None, renvois=None, vues=frozenset()):
        """Un faux journal : rend le résultat et la liste des adresses demandées. « tetes » : les en-têtes, partout ou page par page."""
        demandes = []

        def lire(url, *_, refuse=None, **__):
            demandes.append(url)
            if url.endswith("/robots.txt"):
                return robots_txt.encode(), {}
            if suite := (renvois or {}).get(url):
                if raison := refuse(suite):
                    raise reseau.Refus(f"renvoi fermé : {raison}")
                url = suite
                demandes.append(url)
            if url not in pages:
                raise reseau.Refus("réponse 404", 404)
            t = tetes or {}
            return pages[url], (t.get(url, {}) if any(k.startswith("https") for k in t) else t) | {":adresse": url}
        with mock.patch.object(reseau, "lire", lire):
            return flux.chercher(M, [], MIDI, vues), demandes

    ACCUEIL = b"""<html><head><link rel="alternate" type="application/rss+xml" href="/flux.xml"><link rel="alternate" type="application/rss+xml" href="/comments/feed"></head>
        <body><a href="/2026/12/un-article">Living conditions</a><a href="/terms">Terms of use</a><script>"robots"</script>Pied de page</body></html>"""
    TERMES = b"<p>You may read our pages. You may not use robots to copy them. Thank you.</p><script>var rss;</script>"
    COMPLET = {"https://journal.test/": ACCUEIL, "https://journal.test/flux.xml": rss(*[article(lien=f"/{i}") for i in range(12)]), "https://journal.test/terms": TERMES}

    def test_visite_complete(self):
        r, demandes = self.visite(self.COMPLET)
        self.assertEqual((r["verdict"], r["flux"]["u"], r["flux"]["articles"]), ("à lire", "https://journal.test/flux.xml", 12))
        self.assertEqual(r["phrases"], ["You may not use robots to copy them."])
        self.assertEqual(r["conditions"], {"https://journal.test/terms": "You may read our pages. You may not use robots to copy them. Thank you."})
        self.assertIn("Pied de page", r["pied"])
        self.assertFalse([d for d in demandes if "article" in d or "comments" in d])

    def test_des_conditions_vues_et_non_lues_valent_un_refus(self):
        lien = b'<a href="/terms">Terms of use</a>'
        for nom, accueil, pages, robots_txt in (
                ("absente", self.ACCUEIL, {}, ""), ("fermée", self.ACCUEIL, {"https://journal.test/terms": self.TERMES}, "User-agent: *\nDisallow: /terms"),
                ("vide", self.ACCUEIL, {"https://journal.test/terms": b"<script>charger()</script>"}, ""), ("chez l'éditeur", self.ACCUEIL.replace(b"/terms", b"https://editeur.test/x"), {}, ""),
                ("la dernière d'une longue liste", self.ACCUEIL.replace(lien, b'<a href="/rss">RSS</a><a href="/impressum">Impressum</a><a href="/copyright">Copyright</a>' + lien),
                 {f"https://journal.test/{x}": self.TERMES for x in ("rss", "impressum", "copyright")}, ""),
                ("trop de pages", self.ACCUEIL.replace(lien, b"".join(b'<a href="/%d/terms">Terms</a>' % i for i in range(9))), {f"https://journal.test/{i}/terms": self.TERMES for i in range(9)}, "")):
            with self.subTest(nom):
                r, _ = self.visite({k: v for k, v in self.COMPLET.items() if k != "https://journal.test/terms"} | {"https://journal.test/": accueil} | pages, robots_txt or "User-agent: *\nAllow: /")
                self.assertTrue(r["verdict"].startswith("conditions non lues"), r["verdict"])
                self.assertIsNone(r["flux"])

    def test_des_conditions_lues_partout_ou_elles_sont(self):
        for nom, lien, page in (("en clair", b"http://journal.test/terms", "https://journal.test/terms"), ("chez l'éditeur", b"https://editeur.test/x", "https://editeur.test/x")):
            with self.subTest(nom):
                r, _ = self.visite(self.COMPLET | {"https://journal.test/": self.ACCUEIL.replace(b"/terms", lien), page: self.TERMES})
                self.assertEqual((r["verdict"], list(r["conditions"])), ("à lire", [page]))
        # L'accueil renvoie vers sa version anglaise : le lien « terms » se lit depuis là.
        r, _ = self.visite({"https://journal.test/en/": self.ACCUEIL.replace(b"/terms", b"terms"), "https://journal.test/en/terms": self.TERMES, "https://journal.test/flux.xml": self.COMPLET["https://journal.test/flux.xml"]},
                           renvois={"https://journal.test/": "https://journal.test/en/"})
        self.assertEqual((r["verdict"], list(r["conditions"])), ("à lire", ["https://journal.test/en/terms"]))

    def test_un_lien_douteux_n_est_ni_ouvert_ni_oublie(self):
        """Peut-être des conditions, peut-être un article : on ne l'ouvre pas, et on n'inscrit pas ce journal avant qu'une personne ait regardé."""
        autres = b"<a href='/a'>A</a>" * 8
        for lien in ("<a href='/usage'>Условия использования материалов<br> агентства «Пример»</a>", "<a href='/usage'>Our terms of use</a>", "<a href='/usage'>Bases y Condiciones</a>", "<a href='/usage'>Reuse &amp; Permission</a>", "<a href='/usage'>Syarat dan Peraturan</a>",
                     "<a href='/usage'>Condiciones generales del acuerdo entre Valmer y Lagora</a>", "<a href='/'>Terms of use</a>", "<a href='#'>Terms &amp; Conditions</a>", "<a href='javascript:ouvrir()'>Mentions légales</a>", "Terms of use",
                     "<a href='/index.php'>Terms of use</a>", "<a href='/en/'>Terms of use</a>", "<a href='/?lang=fr'>Mentions légales</a>", "<a href='/usage'>Our terms\u00a0of <b>use</b></a>", "<a href='/usage'><img src='x.png' alt='Our terms of use'></a>",
                     "<a href='/usage' aria-label='Our terms of use'><svg></svg></a>", "<a href='/usage'><svg aria-label='Our terms of use'></svg></a>", "<a href='/usage'><img src='x.png' title='Our terms of use'></a>", "<a href='/usage' title='Our terms of use'>§</a>", "<a href='/impressum'>Impressum</a> <span>Terms of use</span>"):
            with self.subTest(lien):
                page = self.ACCUEIL.replace(b'<a href="/terms">Terms of use</a>', autres + lien.encode())
                r, demandes = self.visite(self.COMPLET | {"https://journal.test/": page, "https://journal.test/usage": self.TERMES, "https://journal.test/impressum": self.TERMES})
                self.assertTrue(r["verdict"].startswith("conditions à regarder"), r["verdict"])
                self.assertFalse([d for d in demandes if "usage" in d])
                self.assertIsNone(r["flux"])
        # Une personne a regardé : le journal n'est plus arrêté là, et le lien n'est toujours pas ouvert.
        r, demandes = self.visite(self.COMPLET | {"https://journal.test/": page, "https://journal.test/impressum": self.TERMES}, vues=frozenset({"journal.test"}))
        self.assertEqual(r["verdict"], "à lire")

    def test_une_page_pleine_de_liens_ne_fait_pas_attendre(self):
        depart = time.monotonic()
        r, _ = self.visite(self.COMPLET | {"https://journal.test/": self.ACCUEIL + b"<a href=b>" * 400_000})
        self.assertIn("trop de liens", r["verdict"])
        self.assertLess(time.monotonic() - depart, 5)

    def test_une_nouvelle_ne_passe_pas_pour_des_conditions(self):
        for lien in ("<a href='/x'>Living conditions worsen in the port of Valmer after the storm</a>", "<a href='/2026/12/30/x'>Conditions of use of the new port</a>", "<a href='https://policies.google.com/terms'>Terms of Service</a>", "© Copyright 2026"):
            with self.subTest(lien):
                r, _ = self.visite(self.COMPLET | {"https://journal.test/": self.ACCUEIL.replace(b"Pied de page", b"<a href='/a'>A</a>" * 8 + lien.encode())})
                self.assertEqual(r["verdict"], "à lire")

    def test_les_conditions_d_un_outil_ne_sont_pas_celles_du_journal(self):
        r, demandes = self.visite(self.COMPLET | {"https://journal.test/": self.ACCUEIL + b'<a href="https://policies.google.com/terms">Terms of Service</a>'})
        self.assertEqual(r["verdict"], "à lire")
        self.assertFalse([d for d in demandes if "google" in d])

    def test_un_renvoi_vers_un_article_n_est_jamais_suivi(self):
        for depart in ("https://journal.test/", "https://journal.test/terms", "https://journal.test/flux.xml", "https://journal.test/feed/", "https://journal.test/rss.xml"):
            for arrivee in ("https://journal.test/2026/12/30/rss-un-article/", "https://journal.test/une-nouvelle-de-valmer"):
                with self.subTest(depart + arrivee):
                    pages = self.COMPLET | {arrivee: self.TERMES}
                    if "feed" in depart or "rss" in depart:
                        pages = {k: v for k, v in pages.items() if "flux" not in k}
                    r, demandes = self.visite(pages, renvois={depart: arrivee})
                    self.assertNotIn(arrivee, demandes)
                    self.assertIsNone(r["flux"])

    def test_renvois_permis(self):
        for depart, arrivee, sorte, attendu in (
                ("/feed/", "/feed", "flux", True), ("/rss.xml", "/feed/", "flux", True), ("/rss.xml", "/?feed=rss2", "flux", True), ("/feed", "/rss/all-news.xml", "flux", True), ("/rss.xml", "/", "flux", False), ("/rss.xml", "/rss-reader-review", "flux", False), ("/rss.xml", "/rss-chief", "flux", False), ("/rss.xml", "/politik/atomstreit", "flux", False), ("/rss.xml", "/rss2", "flux", True), ("/feed", "/feeds/all.rss", "flux", True),
                ("/", "/fr/", "accueil", True), ("/", "/index.php", "accueil", True), ("/", "/home", "accueil", True), ("/", "/politique/une-loi", "accueil", False),
                ("/terms", "/en/terms-of-use/", "conditions", True), ("/terms", "/", "conditions", False), ("/terms", "/2026/12/30/terms", "conditions", False)):
            with self.subTest(depart + arrivee):
                self.assertEqual(not flux._renvoi("https://journal.test" + depart, "https://www.journal.test" + arrivee, sorte, "journal.test"), attendu)
        self.assertTrue(flux._renvoi("https://journal.test/feed", "https://ailleurs.test/feed", "flux", "journal.test"))

    def test_tout_refus_arrete(self):
        for robots_txt in ("User-agent: *\nDisallow: /", "User-agent: 195EyesBot\nDisallow: /", "User-agent: *\nContent-Signal: ai-input=no"):
            with self.subTest(robots_txt):
                r, demandes = self.visite(self.COMPLET, robots_txt)
                self.assertIsNone(r["flux"])
                self.assertEqual({d.rsplit("/", 1)[-1] for d in demandes}, {"robots.txt"})
        r, _ = self.visite(self.COMPLET, "User-agent: *\nDisallow: /flux")
        self.assertEqual((r["flux"], r["verdict"]), (None, "aucun flux vivant"))

    def test_la_lecture_de_chaque_jour_redemande_la_permission(self):
        def essai(robots_txt="User-agent: *\nAllow: /", tetes=None, tdmrep=None, **plus):
            demandes = []

            def lire(url, *_, **__):
                demandes.append(url)
                if url.endswith("/robots.txt"):
                    return robots_txt.encode(), {}
                if url.endswith("tdmrep.json"):
                    if tdmrep:
                        return tdmrep, {}
                    raise reseau.Refus("réponse 404", 404)
                return rss(article(reste="<description>Un résumé de la nouvelle</description>")), tetes or {}
            with mock.patch.object(reseau, "lire", lire):
                return *flux.lire_un({"domaine": M.domaine, "flux": "https://journal.test/flux.xml"} | plus, mock.Mock(trouver=lambda _: M, langues=lambda m: m.langues), MIDI), "https://journal.test/flux.xml" in demandes
        raison, articles, lu = essai()
        self.assertEqual((raison, len(articles), articles[0]["resume"], lu), ("", 1, "Un résumé de la nouvelle", True))
        self.assertEqual(essai(titre_seul=True)[1][0]["resume"], "")
        for cas in ({"robots_txt": "User-agent: *\nDisallow: /flux"}, {"robots_txt": "User-agent: *\nContent-Signal: ai-input=no"}, {"tdmrep": b'[{"location":"/","tdm-reservation":1}]'}):
            with self.subTest(cas):
                raison, articles, lu = essai(**cas)
                self.assertTrue(raison)
                self.assertEqual((articles, lu), ([], False))  # refusé avant toute demande
        for tetes in ({"tdm-reservation": "1"}, {"x-robots-tag": "noindex, noai"}, {"x-robots-tag": "noai, all"}, {"tdm-reservation": "1, 0"}):
            self.assertEqual(essai(tetes=tetes)[:2], ("réserve", []))

    def test_un_journal_sans_langue_connue_prend_celle_de_son_pays(self):
        m = Media("journal.test", "XX", "", True)
        with mock.patch.object(flux, "permis", lambda *_: ""), mock.patch.object(flux, "_lire", lambda *_: (rss(article("Le port rouvre"), langue="en-US"), {})):
            for siennes, garde in (((), 0), (("fr",), 1)):
                self.assertEqual(len(flux.lire_un({"domaine": m.domaine, "flux": "https://journal.test/f"}, mock.Mock(trouver=lambda _: m, langues=lambda _, siennes=siennes: siennes), MIDI)[1]), garde)

    def test_la_nouvelle_adresse_d_un_flux(self):
        """Le médecin des flux écrit ce qu'il trouve à côté de la liste, dans « flux-sante.json »."""
        with tempfile.TemporaryDirectory() as d:
            liste = pathlib.Path(d) / "flux.json"
            liste.write_text('{"flux": [{"domaine": "a.test", "flux": "https://a.test/1", "titre_seul": true}, {"domaine": "b.test", "flux": "https://b.test/1"}]}', encoding="utf-8")
            self.assertEqual(flux.SANTE, flux.FICHIER.with_name("flux-sante.json"))
            with mock.patch.object(flux, "FICHIER", liste), mock.patch.object(flux, "SANTE", liste.with_name("flux-sante.json")):
                self.assertEqual([x["flux"] for x in flux.a_lire()], ["https://a.test/1", "https://b.test/1"])
                flux.SANTE.write_text('{"a.test": {"flux": "https://a.test/2"}, "b.test": {"muet": "2026-12-01"}, "le": "2026-12-28"}', encoding="utf-8")
                self.assertEqual(flux.a_lire(), [{"domaine": "a.test", "flux": "https://a.test/2", "titre_seul": True}, {"domaine": "b.test", "flux": "https://b.test/1"}])

    def test_chaque_lecture_chez_un_journal_surveille_les_renvois(self):
        """Seuls robots.txt et la réserve de fouille se lisent sans demander : ce sont eux qui disent la permission."""
        sans = []

        def lire(url, *_, refuse=None, **__):
            if url.endswith("/robots.txt"):
                return b"User-agent: *\nDisallow: /*?ferme", {}
            if url.endswith("tdmrep.json"):
                raise reseau.Refus("réponse 404", 404)
            if refuse is None or not refuse("https://journal.test/2026/12/30/x") or refuse(url + "?ferme") == "" or refuse(url):
                sans.append(url)
            return self.COMPLET[url], {}
        with mock.patch.object(reseau, "lire", lire):
            flux.chercher(M, [], MIDI)
            flux.lire_un({"domaine": M.domaine, "flux": "https://journal.test/flux.xml"}, mock.Mock(trouver=lambda d: M, langues=lambda m: m.langues), MIDI)
        self.assertEqual(sans, [])

    def test_reserve_de_fouille(self):
        for balise in (b"<meta name='TDM-Reservation' content='1'>", b"<meta name='robots' content='index, noai'>"):
            r, _ = self.visite(self.COMPLET | {"https://journal.test/": self.ACCUEIL.replace(b"<head>", b"<head>" + balise)})
            self.assertEqual((r["verdict"], r["flux"]), ("réserve dans la page", None))
        for page, verdict in (("", "page"), ("terms", "conditions"), ("flux.xml", "flux")):
            for tete in ({"tdm-reservation": "1"}, {"x-robots-tag": "noai"}):
                r, _ = self.visite(self.COMPLET, tetes={f"https://journal.test/{page}": tete})
                self.assertIn("réserve", r["verdict"])
                self.assertIn(verdict, r["verdict"])
                self.assertIsNone(r["flux"])
        self.assertIn("réserve", self.visite(self.COMPLET | {"https://journal.test/.well-known/tdmrep.json": b'[{"location":"/","tdm-reservation":1}]'})[0]["verdict"])

    def test_une_page_imprevue_n_arrete_pas_la_recherche(self):
        for page in (b"<p>&#" + b"9" * 5000 + b";</p>", b"<meta charset=idna>", b"<meta charset=unicode_escape>\\ud800"):
            r, _ = self.visite(self.COMPLET | {"https://journal.test/": page + self.ACCUEIL})
            json.dumps(r, ensure_ascii=False).encode("utf-8", "replace")
            self.assertTrue(r["verdict"])
        with mock.patch.object(flux, "comprendre_page", side_effect=RuntimeError):
            self.assertEqual(self.visite(self.COMPLET)[0]["verdict"], "imprévu : RuntimeError")

    def test_les_refus_courants_sont_montres(self):
        for phrase in ("禁止复制本站内容。", "Копирование материалов запрещено.", "Nachdruck verboten.", "Any copying, storage or redistribution is prohibited.", "Toute utilisation par une IA est interdite.", "يمنع نسخ المحتوى."):
            self.assertEqual(flux._phrases(phrase), [phrase])
        self.assertIn("You may not crawl this site.", flux._phrases("This may be reproduced. " * 90 + "You may not crawl this site."))


if __name__ == "__main__":
    unittest.main()
