"""Ce qu'un journal permet : ses règles sont lues comme il les a écrites, et le doute le protège."""
import pathlib
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
import reseau  # noqa: E402
import robots  # noqa: E402

C = robots.comprendre


class Regles(unittest.TestCase):
    def test_la_plus_longue_l_emporte(self):
        r = C("User-agent: *\nDisallow: /a\nAllow: /a/rss\nDisallow: /a/rss/prive")
        self.assertEqual([r.permet(x) for x in ("/", "/a", "/a/rss.xml", "/a/rss/prive/1")], [True, False, True, False])

    def test_a_egalite_la_permission(self):
        self.assertTrue(C("User-agent: *\nDisallow: /rss\nAllow: /rss").permet("/rss"))

    def test_motifs(self):
        for motif, chemin, oui in (("/*.xml$", "/a/b.xml", True), ("/*.xml$", "/a/b.xml?x", False), ("/a*b", "/a1b2", True), ("/a*b", "/a1c", False), ("/$", "/", True), ("/$", "/a", False),
                                   ("/*?", "/a?b", True), ("/a$", "/a", True), ("*/feed", "/x/feed/", True), ("/x*x$", "/x", False), ("/caf%c3%a9", "/café", True), ("/%61", "/a", True), ("/a%2fb", "/a/b", False)):
            with self.subTest(motif, chemin=chemin):
                self.assertEqual(C(f"User-agent: *\nDisallow: {motif}").permet(chemin), not oui)

    def test_un_motif_piege_ne_coute_rien(self):
        debut = time.perf_counter()
        C("User-agent: *\nDisallow: /" + "a*" * 5000 + "b$").permet("/" + "a" * 5000)
        self.assertLess(time.perf_counter() - debut, 1)

    def test_groupes(self):
        r = C("Disallow: /\nUser-agent: autre\nUser-Agent: *\nCrawl-delay: 5\nDisallow: /x # raison\n\nUser-agent: seul\nDisallow: /\nUser-agent: *\nDisallow: /y")
        self.assertEqual([r.permet(x) for x in ("/", "/x", "/y")], [True, False, False])
        self.assertFalse(r.nomme)

    def test_un_disallow_vide_n_interdit_rien(self):
        self.assertTrue(C("User-agent: *\nDisallow:").permet("/a"))

    def test_nous_par_notre_nom(self):
        for nom in ("195EyesBot", "195eyesbot/1.0", "195 Eyes", "195-eyes.com"):
            with self.subTest(nom):
                r = C(f"User-agent: *\nAllow: /\n\nUser-agent: {nom}\nDisallow: /")
                self.assertTrue(r.nomme and r.nous_refuse and not r.permet("/rss"))
        r = C("User-agent: *\nDisallow: /\n\nUser-agent: 195EyesBot\nAllow: /")
        self.assertTrue(r.permet("/rss") and not r.nous_refuse)
        self.assertFalse(C("User-agent: *\nDisallow: /").nous_refuse)
        self.assertFalse(C("User-agent: 1950EyesBot\nDisallow: /").nomme)

    def test_signaux_d_usage(self):
        self.assertFalse(C("User-agent: *\nContent-Signal: search=yes, ai-input=no\nAllow: /").usage)
        self.assertFalse(C("User-Agent: *\nContent-signal: search = no").usage)
        self.assertTrue(C("User-agent: *\nContent-Signal: search=yes, ai-train=no\nAllow: /").usage)
        self.assertTrue(C("User-agent: autre\nContent-Signal: search=no\nAllow: /\nUser-agent: *\nAllow: /").usage)

    def test_un_signal_ne_coupe_pas_un_en_tete(self):
        self.assertFalse(C("User-agent: *\nContent-Signal: search=yes\nUser-agent: autre\nDisallow: /").permet("/a"))


class Lecture(unittest.TestCase):
    def reponse(self, code):
        with mock.patch.object(robots.reseau, "lire", side_effect=reseau.Refus("x", code)):
            return robots.regles("exemple.test")

    def test_absent_ouvre_et_tout_autre_refus_ferme(self):
        self.assertEqual([self.reponse(c).permet("/") for c in (404, 410, 401, 403, 429, 500, 0)], [True, True, False, False, False, False, False])
        self.assertFalse(self.reponse(0).nous_refuse)  # un site en panne n'a pas demandé à disparaître


class Reserve(unittest.TestCase):
    def test_tdmrep(self):
        for texte, reserve in (('[{"location":"/","tdm-reservation":1}]', True), ('[{"location":"/","tdm-reservation":0}]', False), ('[{"location":"/images/*","tdm-reservation":1}]', False),
                               ('[{"location":"*","tdm-reservation":"1"}]', True), ("[]", False), ('{"tdm-reservation":0}', True), ("<!doctype html>", False), ("[{", True), ("[1]", True), ("[" * 200000, True)):
            with self.subTest(texte[:50]):
                self.assertEqual(robots.reserve(texte, "/rss"), reserve)

    def test_lecture(self):
        for code, reserve in ((404, False), (403, False), (500, True), (0, True)):
            with self.subTest(code), mock.patch.object(robots.reseau, "lire", side_effect=reseau.Refus("x", code)):
                self.assertEqual(robots.reserve_du_site("exemple.test", "/rss"), reserve)


if __name__ == "__main__":
    unittest.main()
