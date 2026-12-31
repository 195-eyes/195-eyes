"""Ce qu'un journal permet : ses règles sont lues comme il les a écrites, et le doute le protège."""
import gzip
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
        r = C("Allow: /x\nUser-agent: autre\nUser-Agent: *\nCrawl-delay: 5\nDisallow: /x # raison\n\nUser-agent: seul\nDisallow: /\nUser-agent: *\nDisallow: /y")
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

    def test_un_signal_abime_n_est_pas_une_permission(self):
        for signal in ("ai-train=no\ufffd, search=no", "search=n\ufffd", "s\ufffdarch=no", "search=", "search", "ai-input=non"):
            with self.subTest(signal):
                self.assertFalse(C(f"User-agent: *\nContent-Signal: {signal}\nAllow: /").usage)
        self.assertTrue(C("User-agent: *\nContent-Signal: ai-train=no\ufffd, search=yes\nAllow: /").usage)

    def test_un_refus_ecrit_avec_une_etoile_l_emporte(self):
        for refus in ("*", "/*", "/**"):
            with self.subTest(refus):
                self.assertFalse(C(f"User-agent: *\nAllow: /\nDisallow: {refus}").permet("/rss"))
                self.assertFalse(C(f"User-agent: *\nDisallow: {refus}").permet("/"))
        self.assertTrue(C("User-agent: *\nDisallow: /*\nAllow: /rss").permet("/rss"))

    def test_un_signal_ne_coupe_pas_un_en_tete(self):
        self.assertFalse(C("User-agent: *\nContent-Signal: search=yes\nUser-agent: autre\nDisallow: /").permet("/a"))


    def test_un_fichier_hostile_ne_coute_rien(self):
        debut = time.process_time()
        for ligne in ("User-agent:*\n", "User-agent:x\n", "User-agent:*\nallow:a\n"):
            C(ligne * 18000 + "allow:a\n" * 30000)
        self.assertLess(time.process_time() - debut, 6)

    def test_fautes_courantes(self):
        for texte in ("User-agent: *\nDisallow /", "User agent: *\nDisallow: /", "Useragent: *\nDisallow: /", "USER-AGENT : *\nDisalow: /",
                      "User-agent: *\nDisallow\t/", "User agent *\nDisallow: /", "User_agent: *\nDisallow: /", "User-agent: *\nDisllow: /", "User-agent: *, GPTBot\nDisallow: /"):
            with self.subTest(texte):
                self.assertFalse(C(texte).permet("/rss"))

    def test_une_marque_au_milieu_ne_cache_pas_un_refus(self):
        debut = "User-agent: *\nContent-Signal: search=yes,ai-train=no\nAllow: /\n\nUser-agent: GPTBot\nDisallow: /\n\n\ufeffUser-agent: "
        self.assertTrue(C(debut + "195EyesBot\nDisallow: /").nous_refuse)
        self.assertFalse(C(debut + "*\nDisallow: /rss").permet("/rss"))

    def test_l_hebergeur_ne_parle_pas_a_la_place_du_site(self):
        self.assertFalse(C("User-agent: *\nAllow: /\n\nUser-agent: *\nDisallow: /").permet("/rss"))
        self.assertTrue(C("User-agent: *\nAllow: /\nDisallow: /").permet("/rss"))  # dans un même groupe, la norme : à égalité, la permission

    def test_tout_fermer_par_une_etoile(self):
        self.assertFalse(C("User-agent: *\nAllow: /\n\nUser-agent: *\nDisallow: *").permet("/rss"))

    def test_une_adresse_dans_un_autre_alphabet(self):
        """« /café » mal écrit ferme ce qui commence comme lui, et n'ouvre rien."""
        r = C("User-agent: *\nDisallow: /caf\ufffd\nDisallow: /b\nAllow: /b\ufffd")
        self.assertEqual([r.permet(x) for x in ("/caf%E9", "/caf%C3%A9", "/rss", "/b1")], [False, False, True, False])
        self.assertFalse(C("").permet("/\ud800"))

    def test_un_autre_robot_nomme_nous(self):
        self.assertFalse(C("User-agent: nous\nDisallow: /").nomme)


class Lecture(unittest.TestCase):
    def test_un_fichier_illisible_ferme_tout(self):
        refus = "User-agent: *\nDisallow: /"
        for contenu, permis, lu in ((refus.encode("utf-16"), False, True), (gzip.compress(refus.encode()), False, True), (gzip.compress(b"a" * robots.TAILLE * 3), False, False),
                                    (b"\x1f\x8bcasse", False, False), (gzip.compress(b"User-agent: *\n") + gzip.compress(b"Disallow: /"), False, False), (refus.encode("utf-16-le"), False, False), (b"\xff\xd8\xe0" * 50, False, False),
                                    ("# caf\u00e9\nUser-agent: *\nDisallow: /a".encode("latin-1"), True, True), (b"", True, True)):
            with self.subTest(contenu[:20]), mock.patch.object(robots.reseau, "lire", return_value=(contenu, {})):
                r = robots.regles("exemple.test")
                self.assertEqual((r.permet("/rss"), r.lu), (permis, lu))

    def test_un_fichier_n_est_jamais_un_article(self):
        """Le site renvoie « tdmrep.json » ou « robots.txt » vers un article qu'il nous interdit : nous n'y allons pas."""
        for f, fichier, ferme in ((lambda: robots.reserve_du_site("exemple.test", "/feed"), "tdmrep.json", False), (lambda: not robots.regles("exemple.test").lu, "robots.txt", True)):
            demandes = []

            def lire(url, maximum, *_, refuse, vers, demandes=demandes, **__):
                self.assertLessEqual(maximum, 4 * 1024 * 1024)
                demandes.append(url)
                if raison := refuse(vers):
                    raise reseau.Refus(f"renvoi fermé : {raison}")
                demandes.append(vers)
                return b"[]" if "tdmrep" in vers else b"", {}
            with self.subTest(fichier):
                with mock.patch.object(robots.reseau, "lire", lambda *x, lire=lire, **y: lire(*x, vers="https://exemple.test/2026/12/30/un-article", **y)):
                    self.assertEqual(f(), ferme)
                self.assertEqual(len(demandes), 1)
                with mock.patch.object(robots.reseau, "lire", lambda *x, lire=lire, fichier=fichier, **y: lire(*x, vers=f"https://www.exemple.test/{fichier}", **y)):
                    self.assertFalse(f())
                self.assertEqual(len(demandes), 3)

    def test_ou_mene_le_renvoi_d_une_reserve(self):
        """Un fichier de réserve se lit où qu'il soit ; l'accueil, une page perdue ou un article disent qu'il n'y en a pas ; le reste ferme le site."""
        for chemin, attendu in (("/.well-known/tdmrep.json/", ""), ("/tdmrep", ""), ("/tdm-policy/", ""), ("/api/tdm?format=json", ""), ("/api?x=tdm", ""), ("/wp-content/uploads/2026/05/reserve.json", ""), ("/", robots.ABSENT), ("/fr/", robots.ABSENT),
                                ("/404", robots.ABSENT), ("/page-not-found", robots.ABSENT), ("/2026/12/30/un-article", robots.ABSENT), ("/2026/12/30/tdm-un-article", "une autre page"), ("/droits/fouille", "une autre page")):
            with self.subTest(chemin):
                self.assertEqual(robots._autre_reserve("https://exemple.test" + chemin), attendu)

                def lire(url, *_, refuse, chemin=chemin, **__):
                    if raison := refuse("https://exemple.test" + chemin):
                        raise reseau.Refus(f"renvoi fermé : {raison}")
                    return b'[{"location":"/","tdm-reservation":1}]', {}
                with mock.patch.object(robots.reseau, "lire", lire):
                    self.assertEqual(robots.reserve_du_site("exemple.test", "/rss"), attendu != robots.ABSENT)

    def test_une_reserve_rangee_ailleurs_se_lit(self):
        for dit, garde in ((b'[{"location":"/","tdm-reservation":1}]', True), (b'[{"location":"/","tdm-reservation":0}]', False)):
            def lire(url, *_, refuse, dit=dit, **__):
                self.assertEqual(refuse("https://exemple.test/tdm/policy.json"), "")
                return dit, {}
            with self.subTest(dit), mock.patch.object(robots.reseau, "lire", lire):
                self.assertEqual(robots.reserve_du_site("exemple.test", "/feed"), garde)

    def test_la_taille_demandee_est_celle_que_l_on_controle(self):
        with mock.patch.object(robots.reseau, "lire", return_value=(b"", {})) as lire:
            robots.regles("exemple.test")
        self.assertEqual(lire.call_args[0][1], robots.TAILLE)
        self.assertGreaterEqual(robots.TAILLE, 500 * 1024)  # la norme demande de lire 500 Kio au moins

    def reponse(self, code):
        with mock.patch.object(robots.reseau, "lire", side_effect=reseau.Refus("x", code)):
            return robots.regles("exemple.test")

    def test_absent_ouvre_et_tout_autre_refus_ferme(self):
        self.assertEqual([self.reponse(c).permet("/") for c in (404, 410, 401, 403, 429, 500, 0)], [True, True, False, False, False, False, False])
        self.assertFalse(self.reponse(0).nous_refuse)  # un site en panne n'a pas demandé à disparaître


class Reserve(unittest.TestCase):
    def test_tdmrep(self):
        for texte, reserve in (('[{"location":"/","tdm-reservation":1}]', True), ('[{"location":"/","tdm-reservation":0}]', False), ('[{"location":"/images/*","tdm-reservation":1}]', False),
                               ('[{"location":"*","tdm-reservation":"1"}]', True), ("[]", False), ('{"tdm-reservation":0}', True), ("<!doctype html>", False), ("[{", True), ("[1]", True), ("[" * 200000, True), ('[{"location":"\\ud800","tdm-reservation":1}]', True), ("\ufeff<!doctype html>", False),
                               ('[{"location":null,"tdm-reservation":1}]', True), ('[{"location":["/"],"tdm-reservation":1}]', True)):
            with self.subTest(texte[:50]):
                self.assertEqual(robots.reserve(texte, "/rss"), reserve)

    def test_lecture(self):
        for code, reserve in ((404, False), (403, False), (500, True), (0, True)):
            with self.subTest(code), mock.patch.object(robots.reseau, "lire", side_effect=reseau.Refus("x", code)):
                self.assertEqual(robots.reserve_du_site("exemple.test", "/rss"), reserve)


class Fautes(unittest.TestCase):
    """Un refus mal écrit reste un refus ; une permission mal écrite n'en est pas une."""

    def test_refus_mal_ecrits(self):
        for agent in ("User-agent: Mozilla/5.0 (compatible; 195EyesBot/1.0)", 'User-agent: "*"', "User-agent:: *", "User-agents: *", "User-agent: *;", "User_agent = *"):
            with self.subTest(agent):
                self.assertFalse(robots.comprendre(f"{agent}\nDisallow: /").permet("/rss"))
        for refus in ("Disallow = /", "Disallow:: /", "Disallow; /", "Disalllow: /", "Disallowed: /", 'Disallow: "/"', "Disallow: https://site.test/", "Disallow: /a, /rss", "Disallow: /a /rss", "Disallow: rss"):
            with self.subTest(refus):
                self.assertFalse(robots.comprendre(f"User-agent: *\n{refus}").permet("/rss"))
        self.assertFalse(robots.comprendre("User-agent: *\nAllow: /*\n\nUser-agent: *\nDisallow: /").permet("/rss"))

    def test_permissions_mal_ecrites(self):
        self.assertFalse(robots.comprendre("User-agent: *\nDisallow: /\nAllows: /rss").permet("/rss"))
        self.assertFalse(robots.comprendre("User-agent: *\nDisallow: /\nAllow: rss").permet("/rss"))

    def test_un_autre_mot_ne_ferme_rien(self):
        self.assertTrue(robots.comprendre("Discover: /\nUser-agent: *\nCrawl-delay: 5\nDisallow:").permet("/rss"))

    def test_signal_du_nouveau_mot(self):
        self.assertFalse(robots.comprendre("User-agent: *\nContent-Usage: search=n").usage)
        self.assertTrue(robots.comprendre("User-agent: *\nContent-Usage: train-ai=n, search=y").usage)

    def test_sans_deux_points(self):
        for agent in ("User-agent 195EyesBot", "User agent *", "Useragent *", "User-agent: * GPTBot", "User-agent: *bot", "User-agent: all",
                      "User-agent *, GPTBot", "User-agent * GPTBot", "User agent GPTBot, *", "User-agent GPTBot 195EyesBot"):
            with self.subTest(agent):
                self.assertFalse(robots.comprendre(f"{agent}\nDisallow: /").permet("/rss"))
        self.assertFalse(robots.comprendre("User-agent: *\nDisallow rss").permet("/rss"))
        self.assertFalse(robots.comprendre("User-agent: *\nDisallow: /a\nAgents below are blocked\nDisallow: /").permet("/rss"))
        self.assertTrue(robots.comprendre("User-agent GPTBot\nDisallow: /\n\nUser-agent: *\nDisallow: /admin").permet("/rss"))

    def test_retours_a_la_ligne_perdus(self):
        for texte in ("User-agent: * Disallow: /", "User-agent: *Disallow: /", "User-agent: *\\nDisallow: /", "User-agent: *<br>Disallow: /", "User-agent: *\nDisallow: / Allow: /rss"):
            with self.subTest(texte):
                self.assertFalse(robots.comprendre(texte).permet("/rss"))

    def test_refus_avant_tout_nom(self):
        self.assertFalse(robots.comprendre("Disallow: /").permet("/rss"))
        self.assertFalse(robots.comprendre("Allow: /rss\nDisallow: /").permet("/rss"))
        self.assertFalse(robots.comprendre("Disallow: /\nUser-agent: *\nAllow: /").permet("/rss"))
        self.assertTrue(robots.comprendre("Disallow: /admin\nUser-agent: *\nAllow: /").permet("/rss"))

    def test_permission_pour_une_autre_adresse(self):
        self.assertFalse(robots.comprendre("User-agent: *\nDisallow: /\nAllow: https://autre.test/rss").permet("/rss"))

    def test_lignes_geantes(self):
        """Un fichier piégé ne bloque pas la machine, et ne donne aucune permission."""
        debut = time.process_time()
        for ligne in ("a" + " " * 400_000 + "b", "Disallow: " + " ," * 200_000 + "b", "dis" + "a" * 400_000 + ": /", "User-agent " * 40_000, "*" * 400_000 + "disallow"):
            robots.comprendre(f"User-agent: *\n{ligne}\nDisallow:").permet("/rss")
        self.assertLess(time.process_time() - debut, 6)
        self.assertFalse(robots.comprendre("User-agent: *\nDisallow: /" + "a" * 5000).permet("/rss"))

    def test_toutes_les_facons_de_tout_refuser(self):
        """Seize mille façons d'écrire « personne n'entre » : aucune ne donne une permission."""
        noms = ("*", "'*'", "*, GPTBot", "GPTBot, *", "* GPTBot", "195EyesBot", "195eyesbot/1.0", "GPTBot,195EyesBot", "all")
        refus = ("Disallow", "DISALLOW", "Disalow", "Dissallow", "Disallowed", "Dis-allow", "Dis allow", "Disalllow", "Diallow")
        chemins = ("/", "/*", "*", "'/'", "/ # tout", "/, /a", "/ /a", "https://x.test/", "//", "//x.test/")
        ouvertes = [t for a in ("User-agent", "Useragent", "User agent", "User-agents") for s in (": ", " : ", " ", "=", "::") for n in noms for d in refus for v in chemins
                    if C(t := f"{a}{s}{n}\n{d}{s}{v}").permet("/rss")]
        self.assertEqual(ouvertes, [])

    def test_signaux_mal_ecrits(self):
        for signal in ("ai-train=no; search=no", "ai-train=no search=no", "search: no", "ai_input=no", "search = no", "search=no,ai-train=yes", "ai input=no"):
            with self.subTest(signal):
                self.assertFalse(C(f"User-agent: *\nContent-Signal: {signal}").usage)
        self.assertTrue(C("User-agent: *\nContent-Signal: ai-train=no; search=yes, ai-input=yes").usage)

    def test_permission_coupee(self):
        for permission in ("Allow: /<lang>/about", "Allow: /<br>", "<p>Allow: /</p>"):
            self.assertFalse(C(f"User-agent: *\nDisallow: /\n{permission}").permet("/rss"), permission)

    def test_robot_entre_chevrons(self):
        self.assertFalse(C("User-agent: *\nDisallow: /\n\nUser-agent: <AutreRobot>\nAllow: /rss").permet("/rss"))

    def test_en_tete_ou_remarque(self):
        for remarque in ("Robots: noindex", "Crawler: slow", "Bots: blocked", "Block agent: yes", "Agent: AutreRobot"):
            for debut in ("User-agent: *", "User-agent: 195EyesBot"):
                self.assertFalse(C(f"{debut}\nDisallow: /admin\n{remarque}\nDisallow: /").permet("/rss"), remarque)
                self.assertFalse(C(f"{debut}\nDisallow: /rss\n{remarque}\nAllow: /").permet("/rss"), remarque)
                self.assertTrue(C(f"{debut}\nDisallow: /admin\n{remarque}\nAllow: /").permet("/rss"), remarque)

    def test_autres_refus_mal_ecrits(self):
        for texte in ("User-agent:\nDisallow: /", "Sitemap: https://x.test/s.xmlUser-agent: *\nDisallow: /", "User-agent: *\nDisallow: /a\nUseragents below:\nDisallow: /",
                      "User-agent: *\nDisallow: /a\nAgent list\nDisallow: /", "User-agent: *\nDisallow:\n/"):
            with self.subTest(texte):
                self.assertFalse(C(texte).permet("/rss"))
        for refus in ("Desallow: /", "Dsallow: /", "isallow: /", "Disallow/", "Disallow: all", "Disallow: .*", "Disallow: /.*", "Disallow: ./", "Disallow: *.*",
                      "Disal: /", "Not allow: /", "Disallow：/", "Disallow: \\", "Disallow: ^/.*$", "Disallow: /*/", "Disallow: %2F", "<pre>Disallow: /</pre>"):
            with self.subTest(refus):
                self.assertFalse(C(f"User-agent: *\n{refus}").permet("/rss"))

    def test_un_en_tete_abrege_ouvre_un_groupe(self):
        for mot in ("Agent", "Agents", "Robot", "Bots", "Crawler", "AGENT ", "Web-agent"):
            with self.subTest(mot):
                self.assertFalse(robots.comprendre(f"User-agent: GPTBot\nDisallow: /a\n\n{mot}: *\nDisallow: /\n").permet("/rss"))
        self.assertTrue(robots.comprendre("User-agent: GPTBot\nDisallow: /\n\nAgent: Autre\nDisallow: /\n").permet("/rss"))

    def test_une_reserve_se_lit_sans_detour(self):
        for chemin in ("/feed/", "//feed/", "/a/%2e%2e/feed/", "/a/../feed/"):
            self.assertTrue(robots.reserve('[{"location":"/feed/","tdm-reservation":1}]', chemin), chemin)

    def test_un_detour_ne_passe_pas(self):
        r = C("User-agent: *\nDisallow: /feed")
        for chemin in ("//feed/", "/a/../feed/", "/a/%2e%2e/feed/", "/./feed"):
            with self.subTest(chemin):
                self.assertFalse(r.permet(chemin))
        self.assertTrue(r.permet("/a/b/../flux?x=../feed"))


if __name__ == "__main__":
    unittest.main()
