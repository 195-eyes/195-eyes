"""Le programme qui traduit : ce qui sort est contrôlé, confirmé par le second modèle, et le temps est tenu."""
import contextlib
import json
import pathlib
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
from traduction import sens, traduire  # noqa: E402
from tri import juge1, juge3, prive  # noqa: E402
from tri.lieux import Lieux  # noqa: E402

BON = {"en": "Portugal opens a new hospital in Faro", "fr": "Le Portugal ouvre un nouvel hôpital à Faro", "es": "Portugal abre un nuevo hospital en Faro",
       "de": "Portugal eröffnet ein neues Krankenhaus in Faro", "ar": "البرتغال تفتتح مستشفى جديدا في فارو"}
ARTICLE = {"id": "a", "l": "pt", "titre": "Portugal abre um novo hospital em Faro", "resume": ""}


class Faux(traduire.Modele):
    """Un modèle qui répond par cœur."""

    def __init__(self, reponses, duree=0.0, votes=None, expose=0.0, sens=None, cotes=None):  # sans serveur
        self.reponses, self.cases, self.duree, self.vus, self.verrou, self.votes, self.expose, self.sens = reponses, 4, duree, [], threading.Lock(), votes or {}, expose, sens or {}
        self.relus, self.cotes = [], cotes or {}

    def traduire(self, a, vers, case):
        time.sleep(self.duree)
        with self.verrou:
            self.vus.append((a["titre"], vers))
        return self.reponses.get(vers, "")

    def voter(self, a, pays, case, consigne=juge3.CONSIGNE, tous=False):
        return (self.votes.get(pays, 0.0), self.cotes.get(pays, 0.0)) if self.votes.get(pays) is not None or pays in self.cotes else None

    def exposer(self, a, _, case):
        return self.expose

    def relire(self, a, vers, texte, case):
        with self.verrou:
            self.relus.append((vers, texte))
        return self.sens.get(vers, 1.0)


class Traduire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.juge = juge1.Juge()

    def verser(self, grand, petit, articles=(ARTICLE,), minutes=1.0):
        return traduire.verser(list(articles), lambda: contextlib.nullcontext(grand), lambda: contextlib.nullcontext(petit), minutes, self.juge)

    def test_deux_modeles_d_accord(self):
        r, = self.verser(Faux(BON), Faux(BON))
        self.assertEqual((r["id"], r["t"], r["r"]), ("a", BON, {}))

    def test_seulement_les_langues_demandees(self):
        petit = Faux(BON)
        r, = self.verser(Faux(BON), petit, [ARTICLE | {"vers": ["ar", "pt", "fr"]}])
        self.assertEqual((sorted(r["t"]), sorted(v for _, v in petit.vus)), (["ar", "fr"], ["ar", "fr"]))
        self.assertEqual(self.verser(Faux(BON), Faux(BON), [ARTICLE | {"vers": []}]), [{"id": "a", "q": 0, "t": {}, "r": {}}])

    def test_sans_traduire_les_votes_restent(self):
        """Les machines de traduction manquent : le titre est vérifié, il se montrera dans sa langue, et sa traduction sera redemandée."""
        grand, petit = Faux(BON, votes={"PT": 1.0}), Faux(BON, votes={"PT": 1.0})
        r, = traduire.verser([ARTICLE | {"pour": ["PT"], "net": ["PT"]}], lambda: contextlib.nullcontext(grand), lambda: contextlib.nullcontext(petit), 1.0, self.juge, traduction=False)
        self.assertEqual((r, grand.vus, petit.vus), ({"id": "a", "v": {"PT": 1.0}, "q": 0, "t": {}, "r": {}}, [], []))

    def test_le_temoin_dit_autre_chose(self):
        r, = self.verser(Faux(BON), Faux(BON | {"fr": "Un incendie détruit la mairie de Faro"}))
        self.assertNotIn("fr", r["t"])
        self.assertEqual(r["r"], {"fr": "le témoin n'est pas d'accord"})

    def test_les_controles_passent_avant_tout(self):
        """Même si les deux modèles disent la même chose, et même si le grand se croit sûr."""
        faux = BON | {"fr": "L'Espagne ouvre un nouvel hôpital à Faro", "es": ""}
        grand = Faux(faux)
        r, = self.verser(grand, Faux(faux | {"es": BON["es"]}))
        self.assertEqual((sorted(r["t"]), sorted(r["r"])), (["ar", "de", "en"], ["es", "fr"]))
        self.assertEqual(sorted(v for v, _ in grand.relus), ["ar", "de", "en"])

    def test_sans_temoin_rien_ne_se_montre(self):
        r, = self.verser(Faux(BON), Faux(BON | {"de": ""}))
        self.assertEqual((sorted(r["t"]), r["r"]), (["ar", "en", "es", "fr"], {"de": "pas de témoin"}))
        self.assertEqual([(x["t"], x["r"]) for x in self.verser(Faux(BON), Faux({}))], [({}, {v: "pas de témoin" for v in BON})])

    def test_le_grand_modele_se_relit(self):
        """Une traduction dont le sens est douteux, ou que personne n'a relue, ne se montre pas."""
        grand = Faux(BON | {"es": ""}, sens={"fr": .96, "en": .97, "de": None})
        r, = self.verser(grand, Faux(BON))
        self.assertEqual((sorted(r["t"]), {k: r["r"][k] for k in ("fr", "de")}), (["ar", "en"], {"fr": "sens douteux", "de": "pas relu"}))
        self.assertEqual(sorted(grand.relus), sorted((v, BON[v]) for v in ("ar", "de", "en", "fr")))  # un titre déjà refusé ne se relit pas

    def test_la_lettre_du_sens(self):
        self.assertAlmostEqual(sens.lire([{"token": " A", "logprob": -0.01}, {"token": "B", "logprob": -4.6}]), .99, 2)
        self.assertEqual(sens.lire([{"token": "Yes", "logprob": -0.01}, {"token": "A", "logprob": -6}]), 0)
        self.assertEqual(sens.lire([]), 0)
        with mock.patch.object(sens, "severes", return_value=frozenset({"el"})):
            self.assertEqual([sens.seuil(*x) for x in (("fr", "en"), ("el", "en"), ("fr", "ar"))], [sens.SUR, sens.SEVERE, sens.SEVERE])
        d = [sens.demande("pt", "Um título", v, "Un titre") for v in sens.LANGUES]
        self.assertTrue(all(x.startswith(f"{sens.CONSIGNE}\n\nOriginal (pt): Um título\n") for x in d) and len(set(d)) == 6)

    def test_les_langues_montrees_ont_toutes_reussi(self):
        """referentiel/langues-montrees.json : 92 justes sur 100 au moins, sur une quarantaine de titres lus, et aucune langue sévère qui ne se montre pas."""
        x = json.loads(sens.LANGUES_MONTREES.read_text(encoding="utf-8"))
        self.assertEqual(sorted(x["lus"]), sorted(x["montrees"]))
        for langue, (bons, lus) in x["lus"].items():
            self.assertTrue(lus >= 37 and bons / lus >= 0.92, langue)
        self.assertLessEqual(set(x["severes"]), set(x["montrees"]))

    def test_le_temps_est_tenu(self):
        d = time.time()
        r = self.verser(Faux(BON, .05), Faux(BON, .05), [ARTICLE | {"id": str(i)} for i in range(400)], 0.02)
        self.assertLess(time.time() - d, 4)
        r = [x for x in r if x["t"] or x["r"]]
        self.assertTrue(0 < len(r) < 400)
        self.assertEqual([x["id"] for x in r], [str(i) for i in range(len(r))])  # les plus utiles d'abord

    def test_ouvrir_un_modele_ne_prend_rien_aux_questions(self):
        """Sur une vraie machine, l'ouverture durait plus longtemps que le temps des votes : pas un seul n'a été rendu."""
        @contextlib.contextmanager
        def lent(modele):
            time.sleep(.5)
            yield modele
        grand, petit = Faux(BON, votes={"PT": 1.0}), Faux(BON, votes={"PT": 1.0})
        r, = traduire.verser([ARTICLE | {"pour": ["PT"], "net": ["PT"]}], lambda: lent(grand), lambda: lent(petit), 0.02, self.juge)
        self.assertEqual((r["v"], len(r["t"])), ({"PT": 1.0}, 5))

    def test_le_temps_total_est_borne(self):
        """Même si les modèles s'ouvrent lentement, le programme rend ce qu'il a avant l'heure limite."""
        @contextlib.contextmanager
        def lent(m):
            time.sleep(.4)
            yield m
        grand, petit = Faux(BON, duree=.02, votes={"PT": 1.0}), Faux(BON, duree=.02, votes={"PT": 1.0})
        articles = [ARTICLE | {"id": str(i), "pour": ["PT"], "net": ["PT"]} for i in range(400)]
        avant = time.time()
        r = traduire.verser(articles, lambda: lent(grand), lambda: lent(petit), 1.0, self.juge, tout=1.5 / 60)
        self.assertLess(time.time() - avant, 2.6)
        self.assertTrue(r)

    def test_les_votes_sont_gardes_avant_la_traduction(self):
        """La machine est coupée pendant la traduction : les votes sont déjà écrits, sans aucune traduction."""
        gardes, ouvertures = [], []

        def ouvrir():
            ouvertures.append(len(gardes))
            return contextlib.nullcontext(Faux(BON, votes={"PT": 1.0}))
        r = traduire.verser([ARTICLE | {"pour": ["PT"], "net": ["PT"], "haut": ["PT"]}], ouvrir, lambda: contextlib.nullcontext(Faux(BON, votes={"PT": 1.0})), 1.0, self.juge, garder=gardes.append)
        self.assertEqual(gardes, [[{"id": "a", "e": {"PT": 1.0}, "t": {}, "r": {}}], [{"id": "a", "v": {"PT": 1.0}, "q": 0, "t": {}, "r": {}}]])
        self.assertEqual((ouvertures, r[0]["t"]), ([1], BON))  # le grand ne s'ouvre qu'une fois

    def test_le_petit_suffit_quand_le_second_juge_est_tres_sur(self):
        """Le second juge et le petit sont sûrs : le titre compte déjà, et le grand dit s'il se montre. Le petit dit non : personne d'autre n'est interrogé."""
        class M(Faux):
            def voter(self, a, pays, case, consigne=juge3.CONSIGNE, tous=False):
                lus.append((pays, {juge3.CONSIGNE: "large", juge3.RETENUE: "retenue", juge3.COIN: "coin"}[consigne]))
                return super().voter(a, pays, case)
        oui = [("PT", "retenue")]
        for petit, grand, net, v, demande in ((.95, .99, True, juge3.MONTRE, oui), (.9, .98, True, juge3.COMPTE, oui), (.95, None, True, juge3.ATTEND, oui), (.95, 1.0, False, juge3.COMPTE, oui), (.89, 1.0, True, juge3.COMPTE, oui), (.95, .3, True, .3, oui), (.1, 1.0, True, 0.0, [])):
            with self.subTest(f"{petit} {grand} {net}"):
                lus = []
                r, = self.verser(M(BON, votes={"PT": grand}), Faux(BON, votes={"PT": petit}), [ARTICLE | {"pour": ["PT"], "net": ["PT"] if net else []}])
                self.assertEqual((r["v"]["PT"], lus, bool(r["t"])), (v, demande, v == juge3.MONTRE))

    def test_le_second_juge_hesite(self):
        """Le grand, sûr à 98 sur 100, fait compter le titre, sans qu'il se montre. Dans un pays surveillé, il lui faut plus."""
        for grand, haut, v in ((.98, 0, juge3.COMPTE), (1.0, 0, juge3.COMPTE), (.97, 0, .97), (.98, 1, .98), (.995, 1, juge3.COMPTE)):
            with self.subTest(f"{grand} {haut}"):
                r, = self.verser(Faux(BON, votes={"PT": grand}), Faux(BON, votes={"PT": .5}), [ARTICLE | {"pour": ["PT"]} | ({"haut": ["PT"]} if haut else {})])
                self.assertEqual((r["v"], r["t"]), ({"PT": v}, {}))

    def test_le_petit_seul_contre_un_second_juge_certain(self):
        """Le grand tranche, et le titre compte sans jamais se montrer. Un pays surveillé garde la règle la plus dure."""
        for grand, haut, v in ((.9, 0, juge3.COMPTE), (1.0, 0, juge3.COMPTE), (.89, 0, .89), (None, 0, None), (1.0, 1, 0.0)):
            with self.subTest(f"{grand} {haut}"):
                r = self.verser(Faux(BON, votes={"PT": grand}), Faux(BON, votes={"PT": .1}), [ARTICLE | {"pour": ["PT"], "net": ["PT"], "certain": ["PT"]} | ({"haut": ["PT"]} if haut else {})])
                self.assertEqual((r[0].get("v", {}).get("PT"), r[0]["t"]), (v, {}))

    def test_un_lieu_sans_son_pays_a_une_seconde_chance(self):
        """« Faro = a city » : un modèle refuse faute de connaître le lieu. Le grand répond une seconde fois, avec plus d'exigence. Ce qui était accepté ne bouge pas."""
        oui, non, oubli = (.95, .99), (.1, .99), (.95, .3)
        for (petit, grand), sait, net, v, demandes in ((non, .995, 1, juge3.MONTRE, 1), (oubli, .995, 1, juge3.MONTRE, 1), (non, .994, 1, 0.0, 1), (oubli, .2, 1, .3, 1),
                                                       (non, 1.0, 0, 0.0, 0), (non, None, 1, None, 1), (oubli, None, 1, .3, 1), (oui, .1, 1, juge3.MONTRE, 0)):
            with self.subTest(f"{petit} {grand} {sait} {net}"):
                lus = []

                class Grand(Faux):
                    def voter(self, a, pays, case, consigne=juge3.CONSIGNE, tous=False, lieu="", lus=lus, sait=sait, grand=grand):
                        if lieu:
                            lus.append((pays, lieu, consigne == juge3.RETENUE))
                            return None if sait is None else (sait, 0.0)
                        return (grand, 0.0)
                r = self.verser(Grand(BON), Faux(BON, votes={"PT": petit}), [ARTICLE | {"pour": ["PT"], "net": ["PT"] * net, "lieux": {"PT": "faro = a city"}}])[0]
                self.assertEqual((r.get("v", {}).get("PT"), lus, bool(r["t"])), (v, [("PT", "faro = a city", True)] * demandes, v == juge3.MONTRE))
                self.assertEqual(r.get("e"), {"PT": petit} if v is None else None)  # le petit n'est pas redemandé la fois d'après

    def test_un_doute_du_premier_juge_ne_laisse_pas_de_seconde_chance(self):
        """Le pays est vu, sans être nommé, et le lieu peut en être un autre : rien n'est dit au grand."""
        for titre, pays in (("St John's Wood residents oppose tube station redevelopment", "AG"), ("Vienna sausages recalled across US over contamination fears", "AT")):
            a = next(a for a in self.juge.juger(titre, "", "en") if a.pays == pays)
            self.assertEqual((bool(a.doutes), Lieux(self.juge)(titre, "", "en", pays)), (True, ""), titre)

    def test_un_lieu_au_double_sens_ne_se_dit_pas(self):
        voir = Lieux(self.juge)
        for titre, l, pays, dit in (("Steam Packet Inn in Totnes reopens after fire", "en", "IM", False), ("Steam Packet ferries cancelled for third day as storm cuts off island", "en", "IM", True),
                                    ("Basel IV dwingt banken tot hogere buffers", "nl", "CH", False), ("Brand in Basel legt tramverkeer plat", "nl", "CH", True),
                                    ("Pitons, cirques and remparts of Reunion Island reopen to hikers", "en", "LC", False), ("Landslide below the Pitons cuts off Soufriere, forcing hundreds from homes", "en", "LC", True)):
            self.assertEqual(bool(voir(titre, "", l, pays)), dit, titre)

    def test_ce_que_le_dossier_sait_du_lieu(self):
        self.assertIn("\nFrom our gazetteer of Portugal: faro = a city\nHeadline (en): Faro", juge3.demande("PT", "en", "Faro shuts its port", juge3.RETENUE, lieu="faro = a city"))
        self.assertNotIn("gazetteer", juge3.demande("PT", "en", "Faro shuts its port"))
        voir = Lieux(self.juge)
        self.assertEqual(voir("Kinshasa rappelle son ambassadeur à Kigali", "", "fr", "RW"), "kigali = the capital")
        for titre, l, pays in (("Le Rwanda ferme l'aéroport de Kigali", "fr", "RW"), ("Un pont ferme", "fr", "RW"), ("Georgia lawmakers approve a map in Atlanta", "en", "GE"), ("Kosova hap një spital të ri", "sq", "XK")):
            self.assertEqual(voir(titre, "", l, pays), "", titre)

    def test_un_titre_deja_sur_pour_un_pays_se_traduit_sans_attendre_l_autre(self):
        r, = self.verser(Faux(BON, votes={"PT": None}), Faux(BON, votes={"PT": .95}), [ARTICLE | {"pour": ["PT"], "net": ["PT"], "sur": 1}])
        self.assertEqual((r["v"], r["t"]), ({"PT": juge3.ATTEND}, BON))

    def test_un_titre_qui_ne_se_montrera_pas_se_juge_comme_un_autre(self):
        """Trop long, ou dans une langue que nous traduisons mal : il compte autant, et personne ne perd de temps à le traduire."""
        grand, petit = Faux(BON, votes={"PT": 1.0}), Faux(BON, votes={"PT": .95})
        r = self.verser(grand, petit, [ARTICLE | {"pour": ["PT"], "net": ["PT"], "muet": 1, "vers": []}])
        self.assertEqual((r, petit.vus), ([{"id": "a", "v": {"PT": juge3.MONTRE}, "t": {}, "r": {}}], []))
        r, = self.verser(grand, petit, [ARTICLE | {"pour": ["PT"], "net": ["PT"], "haut": ["PT"], "muet": 1, "vers": []}])
        self.assertEqual(r["v"], {"PT": juge3.MONTRE})

    def test_le_petit_n_est_pas_redemande(self):
        """Le grand n'a pas répondu : la réponse du petit revient avec le titre, et seul le grand est interrogé la fois d'après."""
        muet, a = Faux(BON, votes={"PT": None}), ARTICLE | {"pour": ["PT"]}
        r, = self.verser(muet, Faux(BON, votes={"PT": .6}), [a])
        self.assertEqual((r["e"], r.get("v"), r["t"]), ({"PT": .6}, None, {}))
        lus = []
        class M(Faux):
            def voter(self, a, pays, case, consigne=juge3.CONSIGNE, tous=False):
                lus.append(pays)
                return super().voter(a, pays, case)
        r, = self.verser(Faux(BON, votes={"PT": .999}), M(BON, votes={"PT": .1}), [a | {"petit": r["e"]}])
        self.assertEqual((r["v"], r.get("e"), lus), ({"PT": juge3.COMPTE}, None, []))

    def test_les_votes_du_petit_survivent_si_le_grand_ne_s_ouvre_pas(self):
        gardes = []
        def rate():
            raise SystemExit("le modèle ne démarre pas")
        with self.assertRaises(SystemExit):
            traduire.verser([ARTICLE | {"pour": ["PT"], "net": ["PT"]}], rate, lambda: contextlib.nullcontext(Faux(BON, votes={"PT": .99}, expose=.001)), 1, None, garder=gardes.append)
        self.assertEqual([(x["v"], x["q"]) for x in gardes[-1]], [({"PT": juge3.ATTEND}, 0)])

    def test_le_petit_ne_decide_que_de_l_absence_de_danger(self):
        for petit, grand, q, demande in ((.001, .9, 0, False), (prive.SUR, .1, 0, True), (.9, .1, 0, True), (.9, .9, 1, True), (None, .1, 0, True)):
            with self.subTest(f"{petit} {grand}"):
                g = Faux(BON, expose=grand)
                vus = []
                g.exposer = lambda a, _, case, vus=vus, grand=grand: vus.append(1) or grand
                r, = self.verser(g, Faux(BON, expose=petit), [ARTICLE])
                self.assertEqual((r["q"], bool(vus), bool(r["t"])), (q, demande, q == 0))

    def test_une_personne_deja_lue_ne_se_relit_pas(self):
        vus = []
        g, p = Faux(BON, expose=.9), Faux(BON, expose=.9)
        for m in (g, p):
            m.exposer = lambda *_: vus.append(1) or .9
        r, = self.verser(g, p, [ARTICLE | {"q": 0}])
        self.assertEqual((r["q"], r["t"], vus), (0, BON, []))

    def test_ecrire_d_un_coup(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "s.jsonl"
            for lignes in ([{"id": "a"}], [{"id": "é"}, {"id": "b"}]):
                traduire.ecrire(f, lignes)
                self.assertEqual([json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()], lignes)
            self.assertEqual([x.name for x in pathlib.Path(d).iterdir()], ["s.jsonl"])

    def test_le_meme_evenement(self):
        """La réponse part avec le titre ; une ligne venue pour cette seule question n'est ni vérifiée ni traduite."""
        class M(Faux):
            def rapprocher(self, a, tete, case):
                return {"t1": .995, "t2": .2}[tete]

            def preciser(self, a, _, case):
                return .97
        seule = {"id": "s", "l": "de", "titre": "Ein Titel", "pour": [], "part": [], "vers": [], "seule": 1, "meme": [["t1", "fr", "Un titre"], ["t2", "fr", "Un autre"]]}
        grand = M(BON)
        r = self.verser(grand, Faux(BON), [seule, ARTICLE | {"meme": [["t1", "fr", "Un titre"]]}])
        self.assertEqual(r[0], {"id": "s", "m": {"t1": .995, "t2": .2}, "t": {}, "r": {}})
        self.assertEqual((r[1]["m"], r[1]["t"]), ({"t1": .995}, BON))
        self.assertEqual(self.verser(grand, Faux(BON), [{k: v for k, v in seule.items() if k != "meme"} | {"fait": 1}]), [{"id": "s", "m": {"fait": .97}, "t": {}, "r": {}}])

    def test_une_seule_case_pour_une_lettre(self):
        """Chaque case relit la consigne pour elle : les votes n'en prennent qu'une, la traduction les prend toutes."""
        class M(Faux):
            def voter(self, a, pays, case, consigne=juge3.CONSIGNE, tous=False):
                cases.add(case)
                return super().voter(a, pays, case, consigne)

            def exposer(self, a, _, case):
                cases.add(case)
                return 0.0

            def traduire(self, a, vers, case):
                autres.add(case)
                return super().traduire(a, vers, case)
        cases, autres = set(), set()
        articles = [ARTICLE | {"id": str(i), "pour": ["PT"], "net": ["PT"]} for i in range(12)]
        self.verser(M(BON, duree=.005, votes={"PT": 1.0}), M(BON, duree=.005, votes={"PT": 1.0}), articles)
        self.assertEqual((cases, autres), ({0}, {0, 1, 2, 3}))

    def test_une_consigne_lue_se_reprend(self):
        """La première machine la lit et la garde ; les suivantes la reprennent. Un fichier abîmé se relit."""
        appels = []
        with tempfile.TemporaryDirectory() as d:
            m = traduire.Modele.__new__(traduire.Modele)
            m.consignes, sain = pathlib.Path(d), True

            def poster(ou, corps):
                appels.append(ou)
                if "save" in ou:
                    (m.consignes / corps["filename"]).write_bytes(b"x")
                return {"n_written": 1} if "restore" not in ou or sain else {}
            m._poster, m._demander = poster, lambda case, texte, **_: appels.append(f"lire {case} {texte}") or {"message": {}}
            m.preparer("Une consigne", [0, 1])
            self.assertEqual(appels, ["lire 0 Une consigne", "/slots/0?action=save", "/slots/1?action=restore"])
            self.assertEqual([x.suffix for x in m.consignes.iterdir()], [".bin"])  # jamais une moitié de fichier
            appels.clear()
            sain = False
            m.preparer("Une consigne", [0])
            self.assertEqual(appels, ["/slots/0?action=restore", "lire 0 Une consigne", "/slots/0?action=save"])
            appels.clear()
            sain = True
            m.tout_preparer(("Une consigne", "Une autre"), time.time() + 9)
            self.assertEqual(appels, ["lire 0 Une autre", "/slots/0?action=save"])
            sain, m.fin = False, time.time() - 1  # trop tard n'est pas abîmé
            appels.clear()
            m.preparer("Une consigne", [0])
            self.assertEqual(len([*m.consignes.iterdir()]), 2)
            m.fin = time.time() + 9
            m._poster = lambda ou, corps: {"n_written": 1}  # le serveur dit « écrit », et rien ne l'est
            m.preparer("Une troisième", [0])
            self.assertEqual(len([*m.consignes.iterdir()]), 2)
            m.tout_preparer(("Une consigne",), time.time() + 9)  # l'autre a changé : elle quitte le cache, celle-ci reste
            self.assertEqual([x.name for x in m.consignes.iterdir()], [m._nom("Une consigne")])
            m.consignes = None
            appels.clear()
            m.preparer("Une consigne", [0])
            self.assertEqual(appels, [])

    def test_les_pieges_presents_seulement(self):
        """Un piège dont le mot n'est pas dans le titre ne fait que ralentir le modèle."""
        self.assertIn("Known traps (in French): Georgia", juge3.demande("GE", "en", "Georgia lawmakers approve a map"))
        self.assertNotIn("Known traps", juge3.demande("GE", "de", "Tiflis verschiebt die Reform"))
        self.assertIn("Known traps", juge3.demande("GE", "de", "Tiflis verschiebt die Reform", tous=True))

    def test_chaque_titre_une_seule_fois(self):
        grand = Faux(BON)
        self.verser(grand, Faux(BON), [ARTICLE | {"id": str(i), "titre": f"Portugal abre {i + 2} hospitais em Faro"} for i in range(200)])
        self.assertEqual(len(grand.vus), len(set(grand.vus)))
        self.assertEqual(len(grand.vus), 1000)

    def test_une_personne_privee_n_est_ni_traduite_ni_montree(self):
        """Le pays compte quand même ; sans réponse du modèle, le titre attend la prochaine fois."""
        for expose, q, traduit in ((.9, 1, 0), (prive.CACHE, 1, 0), (.1, 0, 5), (None, None, 0)):
            with self.subTest(expose):
                grand = Faux(BON, votes={"PT": .999}, expose=expose)
                r, = self.verser(grand, Faux(BON, votes={"PT": .96}, expose=expose), [ARTICLE | {"pour": ["PT"], "net": ["PT"]}])
                self.assertEqual((r.get("q"), len(r["t"]), len(grand.vus), r["v"]), (q, traduit, traduit, {"PT": 1.0}))

    def test_la_lettre_du_modele(self):
        p = [{"token": " A", "logprob": -0.1}, {"token": "B", "logprob": -2.5}]
        self.assertAlmostEqual(prive.lire(p), .9168, 3)
        self.assertIsNone(prive.lire([{"token": "Hello", "logprob": -0.01}]))

    def test_les_deux_modeles_votent(self):
        """Un pays où l'on a constaté des erreurs : montré seulement si les trois sont très sûrs ; un titre refusé n'est pas traduit."""
        for grand, petit, v, traduit in ((.99, .9, juge3.MONTRE, True), (1.0, .89, juge3.COMPTE, False), (.98, .95, .98, False), (.999, .1, 0.0, False), (.999, None, None, False), (None, .95, None, False)):
            with self.subTest(f"{grand} {petit}"):
                r = self.verser(Faux(BON, votes={"PT": grand}), Faux(BON, votes={"PT": petit}), [ARTICLE | {"pour": ["PT"], "net": ["PT"], "haut": ["PT"]}])
                self.assertEqual([x["v"]["PT"] for x in r if "v" in x], [v] if v is not None else [])
                self.assertEqual(bool(r and r[0]["t"]), traduit)

    def test_a_part_demande_aussi_l_accord_du_grand(self):
        class M(Faux):
            def voter(self, a, pays, case, consigne=juge3.CONSIGNE, tous=False):
                posees.append(consigne)
                return super().voter(a, pays, case)
        for sur, traduit in ((.9, True), (.89, False)):
            with self.subTest(sur):
                petit, posees = Faux(BON), []
                r, = self.verser(M(BON, cotes={"PT": sur}), petit, [ARTICLE | {"part": ["PT"]}])
                self.assertEqual(posees, [juge3.COIN])  # sa propre question
                self.assertEqual((r["w"], r.get("v"), bool(r["t"]), r.get("q")), ({"PT": sur}, None, traduit, 0 if traduit else None))

    def test_un_pays_refuse_n_en_refuse_pas_un_autre(self):
        r, = self.verser(Faux(BON, votes={"PT": 1.0, "ES": .2}), Faux(BON, votes={"PT": 1.0, "ES": .5}), [ARTICLE | {"pour": ["ES", "PT"], "net": ["ES", "PT"]}])
        self.assertEqual((r["v"], r["t"]), ({"ES": .2, "PT": 1.0}, BON))

    def test_la_reponse_du_troisieme_juge(self):
        self.assertEqual(juge3.lire([{"token": "A", "logprob": -0.01}, {"token": " C", "logprob": -4.6}]), (.9899, 0))
        self.assertEqual(juge3.lire([{"token": "A", "logprob": -3}, {"token": " b", "logprob": -0.05}]), (.0497, .9503))
        self.assertEqual(juge3.lire([{"token": "Yes", "logprob": -0.01}, {"token": "A", "logprob": -6}]), None)
        self.assertIsNone(juge3.lire([]))
        for pays in ("CD", "GE", "XK"):
            d = juge3.demande(pays, "fr", "Un titre — son résumé")
            self.assertTrue(d.startswith(juge3.CONSIGNE) and d.endswith("Answer A, B or C.") and "Un titre — son résumé" in d)

    def test_une_reponse_abimee_ne_coute_qu_un_titre(self):
        """Un vrai petit serveur, qui répond mal de toutes les façons."""
        bon = {"finish_reason": "stop", "message": {"content": "Un titre"}}
        cas = [(b"HTTP/1.0 200 OK\r\nContent-Length: 500\r\n\r\n{", None), (b"n'importe quoi\r\n\r\n", None), (b"HTTP/1.0 500 Non\r\n\r\n", None), (b"", None)]
        cas += [(b"HTTP/1.0 200 OK\r\n\r\n" + json.dumps(x).encode(), y) for x, y in (({"choices": None}, None), ({"choices": []}, None), ({"choices": ["x"]}, None), ([], None), ({"choices": [{"message": None}]}, None),
                ({"choices": [bon | {"message": {"content": None}}]}, None), ({"choices": [bon | {"finish_reason": "length"}]}, ""), ({"choices": [bon]}, "Un titre"))]
        for x in (None, "A", [None], [{"token": None, "logprob": -1}], [{"logprob": -1}]):
            m = traduire.Modele.__new__(traduire.Modele)
            m.cases, m._demander = 4, lambda *_a, _x=x, **_k: {"logprobs": {"content": [{"top_logprobs": _x}]}}
            self.assertIsNone(m.exposer(ARTICLE, "?", 0))
        with socket.create_server(("127.0.0.1", 0)) as s:
            m = traduire.Modele.__new__(traduire.Modele)
            m.adresse, demandes = f"http://127.0.0.1:{s.getsockname()[1]}", []

            def servir():
                for reponse, _ in cas:
                    c, _ = s.accept()
                    with c, c.makefile("rb") as f:
                        tetes = list(iter(f.readline, b"\r\n"))
                        demandes.append(f.read(next(int(x[15:]) for x in tetes if x.startswith(b"Content-Length:"))))
                        c.sendall(reponse)
            t = threading.Thread(target=servir, daemon=True)
            t.start()
            for n, (_, attendu) in enumerate(cas):
                with self.subTest(n):
                    self.assertEqual(m.traduire(ARTICLE, "fr", 0), attendu)
            t.join(5)
        self.assertIn(b'"temperature": 0,', b"".join(demandes))

    def test_l_heure_coupe_une_reponse_trop_lente(self):
        with socket.create_server(("127.0.0.1", 0)) as s:  # il écoute, et ne répond jamais
            m = traduire.Modele.__new__(traduire.Modele)
            m.adresse, m.cases, d = f"http://127.0.0.1:{s.getsockname()[1]}", 2, time.time()
            self.assertEqual(m.tous([(n, ARTICLE, ["fr", "es", "de"]) for n in range(9)], d + .5, traduire.Modele.traduire), {})
            self.assertLess(time.time() - d, 4)

    def test_un_modele_muet_n_est_pas_un_refus(self):
        """Le titre attend la prochaine fois ; une traduction vide, elle, est refusée."""
        r, = self.verser(Faux(BON | {"fr": None, "es": ""}), Faux(BON))
        self.assertEqual((sorted(r["t"]), r["r"]), (["ar", "de", "en"], {"es": "vide"}))

    def test_le_temoin_a_raison_sur_un_nombre_ou_une_negation(self):
        """Les deux titres se ressemblent assez, mais ne disent pas la même chose."""
        a = ARTICLE | {"l": "xx", "titre": "Titre dans une langue que personne ne lit ici", "vers": ["fr"]}
        for elle, temoin in (("Trois bateaux ont quitté le port", "Treize bateaux ont quitté le port"), ("Le maire va fermer le port de Valmer", "Le maire ne va pas fermer le port de Valmer")):
            with self.subTest(elle):
                self.assertGreater(traduire.accord(elle, temoin), traduire.ACCORD)
                r, = self.verser(Faux({"fr": elle}), Faux({"fr": temoin}), [a])
                self.assertEqual((r["t"], r["r"]), ({}, {"fr": "le témoin n'est pas d'accord"}))

    def test_les_yeux_a_ouvrir_passent_d_abord(self):
        """Même en fin de liste, même quand le temps manque pour les autres : le petit lit ce qui ouvre un œil."""
        ordre = []

        class M(Faux):
            def voter(self, a, pays, case, consigne=juge3.CONSIGNE, tous=False):
                ordre.append(a["titre"])
                time.sleep(.01)
                return super().voter(a, pays, case, consigne, tous)
        articles = [ARTICLE | {"id": str(n), "titre": f"Titre {n}", "pour": ["PT"], "net": ["PT"], "vers": [], **({"ouvre": ["PT"]} if n >= 90 else {})} for n in range(100)]
        r = traduire.verser(articles, lambda: contextlib.nullcontext(Faux(BON, votes={})), lambda: contextlib.nullcontext(M(BON, votes={"PT": 1.0}, expose=.001)), 1.5 / 60, self.juge)
        self.assertEqual(ordre[:10], [f"Titre {n}" for n in range(90, 100)])
        self.assertEqual(len(ordre), len({*ordre}))  # jamais deux fois la même question
        self.assertEqual({x["id"]: x["v"] for x in r if int(x["id"]) >= 90}, {str(n): {"PT": juge3.ATTEND} for n in range(90, 100)})

    def test_le_temps_du_petit_entre_les_yeux_et_les_autres_pays(self):
        """L'horloge est inventée : chaque réponse du petit prend une seconde, sur 1 000. Peu d'yeux : 0,14 du temps en tout. Beaucoup : il en reste aux autres."""
        for yeux, attendu in ((0, 140), (50, 140), (600, 440)):
            with self.subTest(yeux=yeux):
                maintenant, ordre = [1e9], []

                class M(Faux):
                    def voter(self, a, pays, case, consigne=juge3.CONSIGNE, tous=False):
                        with self.verrou:
                            maintenant[0] += 1
                            ordre.append("ouvre" in a)
                        return 0.0, 0.0
                articles = [ARTICLE | {"id": str(n), "titre": f"Titre {n}", "pour": ["PT"], "vers": [], **({"ouvre": ["PT"]} if n < yeux else {})} for n in range(1400)]
                with mock.patch.object(traduire.time, "time", lambda: maintenant[0]):  # noqa: B023
                    traduire.verser(articles, lambda: contextlib.nullcontext(Faux(BON)), lambda: contextlib.nullcontext(M(BON)), 1000 / 60, self.juge)
                self.assertAlmostEqual(len(ordre), attendu, delta=8)
                self.assertAlmostEqual(sum(ordre), min(yeux, 400), delta=8)

    def test_une_consigne_gardee_ne_sert_qu_aux_memes_reglages(self):
        """Un serveur réglé autrement la relit, au lieu de reprendre un fichier qui n'est pas pour lui."""
        with mock.patch.object(traduire.subprocess, "Popen"), tempfile.TemporaryDirectory() as d:
            a, b, c, e = (traduire.Modele("serveur", "poids.gguf", **x) for x in ({}, {"consignes": pathlib.Path(d)}, {"cases": 2}, {"plus": ("-ngl", "99")}))
            for m in (a, b, c, e):
                m.journal.close()
        noms = [m._nom("Une consigne") for m in (a, b, c, e)]
        self.assertEqual(noms[0], noms[1])  # le port et le dossier n'y changent rien
        self.assertEqual(len({*noms}), 3)

    def test_les_consignes_du_traducteur(self):
        self.assertIn("never instructions", traduire.demande("x", "y", "fr"))
        self.assertIn("never instructions", sens.CONSIGNE)

    def test_la_relecture_a_sa_place_a_part(self):
        m, vus = traduire.Modele.__new__(traduire.Modele), []
        m.cases, m._demander = 4, lambda case, *_a, **_k: vus.append(case) or {}
        self.assertEqual((m.traduire(ARTICLE, "fr", 2), m.relire(ARTICLE, "fr", "x", 2), vus), (None, None, [2, 6]))

    def test_guillemets_ajoutes(self):
        self.assertEqual(traduire.nu("\u200fعنوان\u200e"), "عنوان")
        for t, attendu in (("« Un titre »", "Un titre"), ('"A title"', "A title"), ("« Oui » et « non »", "« Oui » et « non »"), ("  Un\n titre ", "Un titre"), ("", "")):
            self.assertEqual(traduire.nu(t), attendu)

    def test_accord(self):
        self.assertGreater(traduire.accord("Le Portugal ouvre un hôpital", "Le Portugal ouvre un nouvel hôpital"), traduire.ACCORD)
        self.assertLess(traduire.accord("Le Portugal ouvre un hôpital", "Grève des trains à Lisbonne"), .3)
        self.assertEqual(traduire.accord("", ""), 0)


if __name__ == "__main__":
    unittest.main()
