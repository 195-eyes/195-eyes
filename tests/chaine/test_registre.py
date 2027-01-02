"""Le registre des médias : compter tout, n'afficher que les reconnus, ne jamais lire un site exclu."""
import json
import pathlib
import re
import sys
import tempfile
import unittest
import urllib.parse

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "chaine"))
import registre  # noqa: E402

PAYS = {p["code"] for p in json.loads((RACINE / "referentiel/pays.json").read_text(encoding="utf-8"))["pays"]}


class Petit(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        r = pathlib.Path(d.name)
        (r / "medias.json").write_text(registre.compacter([{"domaine": "journal.test", "pays": "FR", "nom": "Le Journal", "reconnu": True, "langues": ["fr"], "listes": ["a", "b"], "flux": None}]), encoding="utf-8")
        (r / "inscrits.json").write_text('{"MA": "local.test autre.test"}', encoding="utf-8")
        (r / "exclus.json").write_text('{"sites": [{"domaine": "faux.journal.test"}, {"domaine": "local.test"}]}', encoding="utf-8")
        self.dossier, self.r = r, registre.Registre(r)

    def test_reconnu_et_inscrit(self):
        self.assertEqual((self.r.trouver("journal.test").reconnu, self.r.trouver("journal.test").langues), (True, ("fr",)))
        self.assertEqual((self.r.trouver("autre.test").reconnu, self.r.trouver("autre.test").pays), (False, "MA"))

    def test_sans_langue_connue_celle_de_la_presse_du_pays(self):
        self.r.medias |= {f"m{n}.test": registre.Media(f"m{n}.test", "MA", langues=("ar", "fr") if n else ("es",)) for n in range(11)}
        self.r._du_pays = self.r._langues_par_pays()
        self.assertEqual(self.r.langues(self.r.trouver("autre.test")), ("ar", "fr"))  # un journal sur onze écrit en espagnol : ce n'est pas la langue du pays
        self.assertEqual(self.r.langues(self.r.trouver("journal.test")), ("fr",))
        self.assertEqual(self.r.langues(registre.Media("ailleurs.test", "XX")), ())

    def test_une_edition_appartient_au_site_qui_la_porte(self):
        self.assertEqual(self.r.trouver("sport.journal.test").nom, "Le Journal")
        self.assertIsNone(self.r.trouver("pasjournal.test"))
        self.assertIsNone(self.r.trouver("test"))

    def test_qui_nous_refuse_par_son_nom_n_est_plus_la(self):
        """« refus.json » est écrit chaque jour par la machine (collecte/refus.py)."""
        with tempfile.TemporaryDirectory() as d:
            for f in ("medias.json", "inscrits.json", "exclus.json"):
                (pathlib.Path(d) / f).write_text((self.dossier / f).read_text(encoding="utf-8"), encoding="utf-8")
            self.assertIsNotNone(registre.Registre(pathlib.Path(d)).trouver("autre.test"))
            (pathlib.Path(d) / "refus.json").write_text('{"sites": {"autre.test": "2026-12-31"}}', encoding="utf-8")
            self.assertIsNone(registre.Registre(pathlib.Path(d)).trouver("autre.test"))

    def test_qui_possede_ce_media(self):
        """Une étiquette neutre, toujours d'après une source ; une agence dont personne ne dit à qui elle est ne se montre pas."""
        smm, wd = "State Media Monitor 2026, SMM-1", "Wikidata, propriétaire ou éditeur : X"
        M = [({"etat": {"controle": "contrôlé par l'État", "source": smm}}, True, {"etat": "FR"}), ({"etat": {"controle": "public, ligne contrôlée par le pouvoir", "source": smm}}, True, {"etat": "FR"}),
             ({"etat": {"controle": "privé, ligne contrôlée par le pouvoir", "source": smm}}, True, {"etat": "FR*"}), ({"etat": {"controle": "propriété publique", "source": wd}, "groupe": "Ville de Nulle-Part"}, True, {"proprio": "Ville de Nulle-Part"}),
             ({"etat": {"controle": "propriété publique", "source": wd}, "groupe": "government"}, True, {"etat": "FR"}), ({"groupe": "Parti inventé", "pourquoi": "appartient à un parti ou à un mouvement politique, Parti inventé, selon Wikidata"}, True, {"proprio": "Parti inventé"}),
             ({"groupe": "Société inventée"}, True, {}), ({}, True, {}), ({"type": "agence"}, False, {}), ({"type": "agence", "groupe": "Société inventée"}, True, {}), ({"type": "agence"}, True, {}), ({"type": "agence"}, True, {"etat": "FR"})]
        (self.dossier / "medias.json").write_text(registre.compacter([{"domaine": f"m{n}.test", "pays": "FR", "nom": "M", **x} for n, (x, _, _) in enumerate(M)]), encoding="utf-8")
        (self.dossier / "agences.json").write_text(json.dumps({"m10.test": {"source": "Wikidata, Q1, P1454", "statut": "connu"}, "m11.test": {"source": "Wikidata, Q2, P1454", "statut": "entreprise d'État"}}), encoding="utf-8")
        r = registre.Registre(self.dossier)
        for n, (x, reconnu, etiquette) in enumerate(M):
            with self.subTest(x):
                self.assertEqual((r.trouver(f"m{n}.test").reconnu, r.trouver(f"m{n}.test").etiquette), (reconnu, etiquette))

    def test_exclu_ainsi_que_ses_miroirs(self):
        for d in ("faux.journal.test", "www2.faux.journal.test", "local.test"):
            with self.subTest(d):
                self.assertIsNone(self.r.trouver(d))


class Vrai(unittest.TestCase):
    """Le registre du dépôt tient ses promesses."""

    @classmethod
    def setUpClass(cls):
        cls.r = registre.Registre()
        cls.agences = json.loads((registre.REFERENTIEL / "agences.json").read_text(encoding="utf-8"))

    def test_objectifs(self):
        reconnus = [m for m in self.r.medias.values() if m.reconnu]
        self.assertGreater(len(reconnus), 12_000)  # le but est 3 000 ; une fabrication qui en perd des milliers doit se voir
        self.assertGreaterEqual(len({m.pays for m in reconnus}), 185)

    def test_chaque_agence_montree_a_un_statut_et_chaque_etiquette_une_source(self):
        for m in self.r.medias.values():
            if m.type == "agence" and m.reconnu and not m.groupe and not m.etat:
                self.assertIn(m.domaine, self.agences)
            if m.etiquette:
                self.assertTrue((m.etat or {}).get("source") or "selon Wikidata" in m.pourquoi, m.domaine)

    def test_un_media_ajoute_a_la_main_a_deux_sources(self):
        ajoutes = json.loads((RACINE / "referentiel/medias-ajoutes.json").read_text(encoding="utf-8"))
        self.assertEqual({m.domaine for m in self.r.medias.values() if m.listes == ("relu à la main",)} - set(ajoutes), set())
        for d, x in ajoutes.items():
            with self.subTest(d):
                self.assertGreaterEqual(len({urllib.parse.urlsplit(u).hostname for u in x["sources"]}), 2)
                self.assertTrue(x["etabli"])
                self.assertTrue(self.r.trouver(d).reconnu)
                self.assertEqual(self.r.trouver(d).pays, x["pays"])

    def test_chaque_reconnu_a_deux_listes_et_un_pays(self):
        for m in self.r.medias.values():
            self.assertIn(m.pays, PAYS, m.domaine)
            self.assertRegex(m.domaine, r"^[a-z0-9.-]+\.[a-z0-9-]{2,}$")
            if m.reconnu:
                if m.listes != ("relu à la main",):
                    self.assertGreaterEqual(len(m.listes), 2, m.domaine)
                self.assertTrue(m.nom, m.domaine)

    def test_aucun_media_interdit_sous_un_autre_nom(self):
        """RT, Sputnik et les autres ont plusieurs adresses : leur nom et leur groupe comptent autant que leur domaine."""
        interdits = re.compile(r"^(rt|rt (news|english|arabic|france|deutsch|de)|sputnik.*|radio sputnik|ria novosti|tsargrad.*|southfront|strategic culture.*|news.?front|izvestia|izvestija|rossiya 1|rossiya 24|ren tv|zvezda)$", re.I)
        vus = [(m.domaine, m.nom) for m in self.r.medias.values() if interdits.match(m.nom.strip()) or re.search(r"rossiya segodnya|rossiyskaya gazeta|izvest|tv-?novosti", m.groupe or "", re.I)]
        self.assertEqual(vus, [])
        for d in ("rt-english.com", "radiosputnik.ru", "RT.com", "rt.com."):
            with self.subTest(d):
                self.assertIsNone(self.r.trouver(d))

    def test_une_institution_n_est_pas_la_presse_de_son_siege(self):
        """L'ONU n'est pas la presse américaine, ni la Commission européenne la presse belge."""
        self.assertEqual([d for d in self.r.medias if re.search(r"(^|\.)(europa\.eu|un\.org|[a-z0-9-]+\.int)$", d)], [])

    def test_une_edition_suit_le_pays_relu(self):
        if m := self.r.medias.get("amharic.voanews.com"):
            self.assertEqual(m.pays, "US")

    def test_les_pays_relus_a_la_main_l_emportent(self):
        """Une rédaction en exil est rangée où elle travaille ; sans siège prouvé, le média n'est pas affiché."""
        for d, (pays, raison) in json.loads((RACINE / "referentiel/medias-pays.json").read_text(encoding="utf-8")).items():
            m = self.r.medias.get(d)
            with self.subTest(d):
                self.assertTrue(raison and (pays is None or pays in PAYS))
                if m:
                    self.assertTrue(m.pays == pays if pays else not m.reconnu)

    def test_un_pays_ne_repose_jamais_sur_gdelt_seul(self):
        faibles = {"GDELT", "GDELT, deux relevés", "pays couvert selon giti", "langue des articles"}
        for m in self.r.medias.values():
            if m.reconnu:
                pays = m.pourquoi.split("pays : ")[1].split(" ; ")[0].replace("GDELT, deux relevés", "GDELT").split(", ")
                self.assertFalse(set(pays) <= faibles, m.domaine)

    def test_aucun_service_de_l_etat_parmi_les_inscrits(self):
        self.assertEqual([m.domaine for m in self.r.medias.values() if not m.reconnu and re.search(r"(^|\.)(gov|gouv|gob|govt)\.[a-z]{2}$", m.domaine)], [])

    def test_aucun_exclu_n_est_reconnu(self):
        self.assertEqual({d for d, m in self.r.medias.items() if m.reconnu and self.r.trouver(d) is None}, set())


if __name__ == "__main__":
    unittest.main()
