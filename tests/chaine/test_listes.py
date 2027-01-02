"""Le robot des listes, avec un faux règlement, un faux Journal officiel et des journaux inventés."""
import contextlib
import copy
import datetime
import io
import json
import pathlib
import re
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
import listes  # noqa: E402
import registre  # noqa: E402
import reseau  # noqa: E402
from edition import silence  # noqa: E402

LUNDI = datetime.date(2027, 5, 3)
JOUR = str(LUNDI)
MEDIAS = [registre.Media(d, "FR", nom=n, groupe=g, reconnu=True) for d, n, g in (
    ("zarya.test", "La Une", None), ("aurore.test", "Заря", None), ("zarya-sport.test", "Zarya Sport", None), ("autre.test", "Autre Zarja", None), ("groupe.test", "Le Matin", "Zarya Holding"),
    ("zaryadnik.test", "Chargeur", None), ("calme.test", "Le Calme", None), ("bazarya.test", "Le Bazar", None))]
DEPOT = {
    "exclus.json": {"annexe_xv": ["Vieille Radio", "Radio Perdue / Perdue TV"], "sites": [{"domaine": "vieille.test"}], "sources": {
        "ue-833": {"adresse": "https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:02014R0833-20270101"},
        "ue-2642": {"adresse": "https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:02024R2642-20270101"}}},
    "elections-france.json": {"lu_le": "2027-04-20", "votes": [{"nom": "Présidentielle", "date": "2027-04-25", "silence": [["2027-04-23T22:00Z", "2027-04-25T18:00Z"]]},
                                                               {"nom": "Départementales", "date": None, "silence": None, "possibles": [{"date": "2027-06-06", "silence": [["2027-06-04T22:00Z", "2027-06-06T18:00Z"]]}]}]},
    "pays.json": {"langues": ["fr", "de"], "pays": [{"code": "CI", "noms": {"fr": "Côte d'Ivoire", "de": "Côte d’Ivoire"}}, {"code": "PS", "noms": {"fr": "Palestine", "de": "Palästina"}}]},
}


def page(*lignes: str) -> bytes:
    return ("<html><body>" + "\n".join(f"<div><p>{l}</p></div>" for l in lignes) + "</body></html>").encode()


def consolide(*noms: str, actes=("2022/350",)) -> bytes:
    return page("Amended by:", *(f"COUNCIL REGULATION (EU) {a} of 1 March 2022" for a in actes), "entities listed in Annex XV", "ANNEX XV", "List of legal persons, entities or bodies referred to in article 2f",
                "▼M10", *noms, "▼M11", "ANNEX XVI", "List of goods", "Zarya")


def voisin(*interdits: str, societes=()) -> bytes:
    return page("ANNEX I", "A.", "Natural persons", "Name", "1.", "Zarya", "B.", "Legal persons, entities and bodies", "Name", "Date of listing", *(l for s in societes for l in s),
                "ANNEX II", "Website: https://ministere.test/", "ANNEX V", "List of legal persons, entities or bodies referred to in Article 1c", *(interdits or ("[…]",)), "(", "1", ") Council Decision")


def reponse(*celex: str) -> bytes:
    return json.dumps({"results": {"bindings": [{"c": {"value": c}} for c in celex]}}).encode()


def journal(*textes: tuple[str, str, str], nature="DECRET") -> bytes:
    """Une archive comme celles de la DILA : (titre, jour de parution, article)."""
    s = io.BytesIO()
    with tarfile.open(fileobj=s, mode="w:gz") as t:
        for i, (titre, publie, article) in enumerate(textes):
            x = (f'<ARTICLE><CONTEXTE><TEXTE cid="JORFTEXT{i}" date_publi="{publie}" date_signature="{publie}" nature="{nature}" nor="X" num="1">\n<TITRE_TXT id_txt="JORFTEXT{i}">{titre}</TITRE_TXT>'
                 f"</TEXTE></CONTEXTE><BLOC_TEXTUEL><CONTENU><p>\n<br/>{article}</p></CONTENU></BLOC_TEXTUEL></ARTICLE>").encode()
            m = tarfile.TarInfo(f"20270501-210000/jorf/global/article/JORF/ARTI/{i}.xml")
            m.size = len(x)
            t.addfile(m, io.BytesIO(x))
    return s.getvalue()


class Faux(unittest.TestCase):
    """Internet en carton : « pages » dit ce que répond chaque adresse ; une adresse absente refuse."""

    def setUp(self):
        self.pages, self.lues = {}, []
        self.r = copy.deepcopy(listes.VIDE)

        def lire(url, **_):
            self.lues.append(url)
            for fin, p in self.pages.items():
                if fin in url:
                    return p.pop(0) if isinstance(p, list) else p
            raise reseau.Refus("réponse 404", 404)
        for p in (mock.patch.object(listes, "lire", lire), mock.patch.object(listes, "_depot", DEPOT.__getitem__), mock.patch.object(listes, "Registre", lambda: mock.Mock(medias={m.domaine: m for m in MEDIAS}))):
            p.start()
            self.addCleanup(p.stop)

    def relire(self, cle, jour=LUNDI):
        listes.relire(self.r, cle, jour)
        self.assertNotIn(cle, self.r["non_lues"])
        return self.r


CONNUS = ("Vieille Radio", "Radio Perdue / Perdue TV")


class Union(Faux):
    def sites(self):
        return {d: x["lien"] for d, x in self.r["sites"].items()}

    def test_rien_de_nouveau_rien_ne_sort(self):
        self.pages = {"sparql": reponse("02014R0833-20270101", "32022R0350"), "02014R0833-20270101": consolide(*CONNUS)}
        r = self.relire("ue-833")
        self.assertEqual((r["sites"], r["disparus"], r["a_relire"]["ue-833"], r["lectures"]["ue-833"]), ({}, {}, {}, {"le": JOUR, "version": "02014R0833-20270101"}))

    def test_un_nom_nouveau_fait_sortir_ses_medias_et_ceux_qui_lui_ressemblent(self):
        self.pages = {"sparql": reponse("02014R0833-20270101", "02014R0833-20270501", "32022R0350"), "02014R0833-20270501": consolide(*CONNUS, "Zarja / Rassvet")}
        r = self.relire("ue-833")
        self.assertEqual(self.sites(), {"zarya.test": "même nom", "aurore.test": "même nom", "zarya-sport.test": "nom proche", "autre.test": "nom proche", "groupe.test": "nom proche", "zaryadnik.test": "nom proche"})
        self.assertEqual(r["sites"]["zarya.test"]["motif"], listes.INTERDIT)
        self.assertEqual(list(r["a_relire"]["ue-833"]), [f"Zarja / Rassvet : nom nouveau, {listes.INTERDIT} ; sites écartés : 6"])

    def test_un_nom_parti_ne_fait_rentrer_personne(self):
        self.r["sites"]["ancien.test"] = {"nom": "Radio Perdue / Perdue TV"}
        self.pages = {"sparql": reponse("02014R0833-20270101", "32022R0350"), "02014R0833-20270101": consolide("Vieille Radio")}
        r = self.relire("ue-833")
        self.assertEqual((list(r["sites"]), list(r["disparus"])), (["ancien.test"], ["Radio Perdue / Perdue TV"]))

    def test_un_acte_plus_recent_que_la_version_consolidee_compte(self):
        """Et une réponse en retard (la première) ne cache pas l'acte que donnent les autres."""
        avant = reponse("02014R0833-20270101", "32022R0350")
        for forme in (("In Annex XV to Regulation (EU) No 833/2014, the following entities are added:", "‘Zarya", "Rassvet’.", "ANNEX VI"),
                      ("ANNEX", "‘ANNEX XV", "LIST OF LEGAL PERSONS, ENTITIES OR BODIES REFERRED TO IN ARTICLE 2F", "Zarya", "’")):
            with self.subTest(forme[0]):
                self.r = copy.deepcopy(listes.VIDE)
                self.pages = {"sparql": [avant, reponse("02014R0833-20270101", "32022R0350", "32027R0701"), *[avant] * 6], "02014R0833-20270101": consolide(*CONNUS),
                              "32027R0701": page("Annex XV is amended in accordance with Annex V to this Regulation;", *forme)}
                self.relire("ue-833")
                self.assertEqual(self.sites()["zarya.test"], "même nom")
                self.assertFalse(any("32022R0350" in u for u in self.lues))  # déjà dans la version consolidée

    def test_un_acte_illisible_se_signale(self):
        self.pages = {"sparql": reponse("02014R0833-20270101", "32022R0350", "32027R0701", "32027R0702", "32027R0703"), "02014R0833-20270101": consolide(*CONNUS),
                      "32027R0702": page("Annex XV is amended in accordance with Annex V to this Regulation.", "ANNEX V", "Zarya joins the list."), "32027R0703": page("Annex IV is amended.")}
        self.assertEqual([x[:10] for x in self.relire("ue-833")["a_relire"]["ue-833"]], ["32027R0701", "32027R0702"])

    def test_une_annexe_qui_change_de_forme_garde_ce_qu_on_savait(self):
        for p in (consolide(), page("ANNEX 15", *CONNUS), b"<html>"):
            with self.subTest(p[:60]):
                self.r["sites"] = {"ancien.test": {"nom": "x"}}
                self.pages = {"sparql": reponse("02014R0833-20270101"), "02014R0833-20270101": p}
                listes.relire(self.r, "ue-833", LUNDI)
                self.assertEqual((list(self.r["non_lues"]), list(self.r["sites"]), self.r["lectures"]), (["ue-833"], ["ancien.test"], {}))

    def test_le_reglement_voisin(self):
        """Annexe V : interdit. Annexe I : une société dont le texte donne l'adresse ; ses voisins de nom restent, ses homonymes sortent."""
        ancienne = ("1.", "Vieille Société", "Website: https://vieille-societe.test/", "Zarya is not her name.")
        neuve = ("2.", "Aube Media", "a.k.a. Zarya", "(Russian: «Рассвет»)", "Website: https://www.aube.test/index.php?a=1, aube2.test, vieille.test", "It copies Le Calme.", "3.5.2027")
        self.pages = {"sparql": reponse("02024R2642-20270101", "02024R2642-20270501"), "02024R2642-20270101": voisin(societes=[ancienne]), "02024R2642-20270501": voisin("Le Calme", societes=[ancienne, neuve])}
        r = self.relire("ue-2642")
        self.assertEqual(self.sites(), {"aube.test": "adresse du texte officiel", "aube2.test": "adresse du texte officiel", "zarya.test": "même nom", "aurore.test": "même nom", "calme.test": "même nom"})
        self.assertEqual((r["sites"]["calme.test"]["motif"], r["sites"]["aube.test"]["motif"]), (listes.INTERDIT, listes.GEL))

    def test_le_depot_dit_quelle_version_il_a_lue(self):
        depot = json.loads((registre.REFERENTIEL / "exclus.json").read_text(encoding="utf-8"))
        self.assertGreater(len(depot["annexe_xv"]), 30)
        for cle, (celex, *_) in listes.REGLEMENTS.items():
            self.assertRegex(depot["sources"][cle]["adresse"], rf":0{celex[1:]}-\d{{8}}$")


CONVOQUE = "Décret n° 2027-1 du 1er mai 2027 portant convocation des électeurs pour l'élection "


class JournalOfficiel(Faux):
    def votes(self, *archives):
        self.pages = {f"JORF_2027050{i}": a for i, a in enumerate(archives, 1)}
        self.pages["OPENDATA/JORF/"] = "".join(f'<a href="JORF_{j}-210000.tar.gz">' for j in ["20270409", *(f"2027050{i}" for i in range(1, len(archives) + 1))]).encode()
        listes.relire(self.r, "journal-officiel", LUNDI)
        return {v["date"]: v["silence"] for v in self.r["votes"]}

    def test_une_date_nouvelle_s_ajoute(self):
        texte = "Les électeurs sont convoqués le dimanche 30 mai 2027. Toutefois, ils votent le samedi 29 mai 2027 à Saint-Pierre. Le décret du dimanche 17 mai 2026 est abrogé le dimanche 7 mai 2028."
        for titre, dates in ((CONVOQUE + "des députés à l'Assemblée nationale", ["2027-05-30", "2027-06-06"]), (CONVOQUE + "du Président de la République", ["2027-05-30", "2027-06-13"]),
                             (CONVOQUE + "des représentants au Parlement européen", ["2027-05-30"]),
                             ("Décret fixant la date du renouvellement des conseils municipaux et communautaires et portant convocation des électeurs", ["2027-05-30", "2027-06-06"]),
                             ("Décret portant convocation des collèges électoraux pour procéder à l'élection des conseillers départementaux, des conseillers régionaux et des conseillers à l'Assemblée de Corse", ["2027-05-30", "2027-06-06"]), ("Décret n° 2027-2 décidant de soumettre un projet de loi au référendum", ["2027-05-30"])):
            with self.subTest(titre):
                self.r = copy.deepcopy(listes.VIDE)
                v = self.votes(journal((titre, "2027-05-01", texte)))
                self.assertEqual(v["2027-05-30"], [["2027-05-28T22:00Z", "2027-05-30T18:00Z"]])
                self.assertEqual(sorted(v), [d for d in dates if d != "2027-06-06"])  # le 6 juin est déjà un silence du dépôt

    def test_un_vote_d_un_seul_endroit_ne_compte_pas(self):
        texte = "Les électeurs sont convoqués le dimanche 30 mai 2027."
        locaux = [CONVOQUE + x for x in ("d'un député à l'Assemblée nationale (3e circonscription d'un département)", "d'un député à l'Assemblée nationale (Mayotte)", "de trois députés à l'Assemblée nationale (1re circonscription)", "des sénateurs",
                                         "des conseillers territoriaux", "des députés de la 2e circonscription")]
        locaux += [CONVOQUE + "des conseillers municipaux de la commune de Valmer", "Arrêté relatif à l'élection municipale partielle des conseillers municipaux", CONVOQUE + "des conseillers départementaux du canton de Valmer", "Décret relatif au référendum local", "Décret relatif à la campagne en vue du référendum"]
        self.assertEqual(self.votes(journal(*((t, "2027-05-01", texte) for t in locaux)), journal((CONVOQUE + "des députés à l'Assemblée nationale", "2027-05-01", texte), nature="ARRETE")), {})
        self.assertEqual((self.r["a_relire"]["journal-officiel"], self.r["non_lues"]), ({}, {}))

    def test_un_vieux_decret_republie_ne_compte_pas(self):
        self.assertEqual(self.votes(journal((CONVOQUE + "du Président de la République", "2027-01-27", "le dimanche 23 mai 2027"))), {})

    def test_une_date_connue_reste(self):
        self.votes(journal((CONVOQUE + "des représentants au Parlement européen", "2027-05-01", "le dimanche 30 mai 2027")))
        self.r["lectures"]["journal-officiel"]["le"] = "2027-04-01"
        self.assertEqual(list(self.votes(journal())), ["2027-05-30"])

    def test_un_decret_sans_date_se_signale(self):
        self.votes(journal((CONVOQUE + "des députés à l'Assemblée nationale", "2027-05-01", "La date sera fixée plus tard, le lundi 31 mai 2027."), ("Décret du 1er mai 2027 portant dissolution de l'Assemblée nationale", "2027-05-01", "L'Assemblée est dissoute.")))
        self.assertEqual(len(self.r["a_relire"]["journal-officiel"]), 2)

    def test_un_jour_illisible_attend_la_fois_suivante(self):
        bon = journal((CONVOQUE + "des représentants au Parlement européen", "2027-05-01", "le dimanche 30 mai 2027"))
        self.assertEqual(list(self.votes(bon, b"pas une archive", bon)), ["2027-05-30"])
        self.assertEqual((self.r["lectures"]["journal-officiel"], list(self.r["non_lues"])), ({"le": "", "version": "JORF_20270501-210000.tar.gz"}, ["journal-officiel"]))
        self.lues.clear()
        self.votes(bon, journal(), journal())
        self.assertEqual(([re.search(r"2027\d+", u)[0] for u in self.lues[1:]], self.r["non_lues"]), (["20270502", "20270503"], {}))

    def test_des_journaux_manquants_se_signalent(self):
        self.pages = {"JORF_2027": journal(), "OPENDATA/JORF/": b'<a href="JORF_20270601-210000.tar.gz">'}
        self.assertIn("20270410 et 20270601", next(iter(self.relire("journal-officiel")["a_relire"]["journal-officiel"])))


class Pays(Faux):
    def cldr(self, l, **noms):
        return json.dumps({"main": {l: {"localeDisplayNames": {"territories": {"CI": "Côte d’Ivoire", "PS": "Territoires", "PS-alt-short": "Palestine" if l == "fr" else "Palästina"} | noms}}}}).encode()

    def test_les_ecarts_se_signalent(self):
        self.pages = {"cldr-core": b'{"version": "50.1.0"}', "50.1.0/cldr-json/cldr-localenames-full/main/fr": self.cldr("fr"), "main/de": self.cldr("de")}
        self.assertEqual(self.relire("cldr")["noms"], [])
        self.pages["main/de"] = self.cldr("de", CI="Elfenbeinküste")
        self.assertEqual(self.relire("cldr", LUNDI + datetime.timedelta(days=30))["noms"], [{"code": "CI", "langue": "de", "ici": "Côte d’Ivoire", "cldr": "Elfenbeinküste"}])

    def test_une_version_bizarre_n_est_pas_une_adresse(self):
        self.pages = {"cldr-core": b'{"version": "../../autre"}', "main/": self.cldr("fr")}
        listes.relire(self.r, "cldr", LUNDI)
        self.assertEqual((len(self.lues), list(self.r["non_lues"])), (1, ["cldr"]))


class Tenue(unittest.TestCase):
    def test_chaque_liste_a_son_rythme_et_une_panne_n_efface_rien(self):
        r, appels = copy.deepcopy(listes.VIDE) | {"sites": {"ancien.test": {}}}, []

        def lecture(panne):
            def f(_r, _jour, _cle):
                appels.append(1)
                if panne:
                    raise panne
                return "v1"
            return {"x": (listes.SEMAINE, f)}
        for jours, panne, attendus, muette in ((0, None, 1, None), (5, None, 1, None), (6, KeyError("b"), 2, "2027-05-09"), (7, reseau.Refus("réponse 503"), 3, "2027-05-09"), (8, None, 4, None), (13, None, 4, None)):
            with self.subTest(jours), mock.patch.object(listes, "LISTES", lecture(panne)):
                listes.relire(r, "x", LUNDI + datetime.timedelta(days=jours))
                self.assertEqual((len(appels), r["non_lues"].get("x", {}).get("depuis"), list(r["sites"])), (attendus, muette, ["ancien.test"]))
        self.assertEqual(r["lectures"]["x"]["le"], "2027-05-11")

    def test_un_robots_txt_ferme_la_porte(self):
        ferme = mock.Mock(permet=lambda c: not c.startswith("/ferme"))
        with mock.patch.object(listes, "_regles", lambda _: ferme), mock.patch.object(reseau, "lire", return_value=(b"oui", {})) as lire:
            self.assertEqual(listes.lire("https://office.test/ouvert"), b"oui")
            self.assertEqual([lire.call_args.kwargs["refuse"](u) for u in ("https://office.test/ferme/a", "https://office.test/b")], ["robots.txt", ""])
            with self.assertRaises(reseau.Refus):
                listes.lire("https://office.test/ferme")
            self.assertEqual(lire.call_count, 1)

    def test_le_fichier_s_ecrit_meme_si_rien_ne_se_lit(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d, "listes.json")
            f.write_text('{"sites": {"ancien.test": {}}, "votes": [{"date": "2027-05-30"}]}', encoding="utf-8")
            with mock.patch.object(listes, "lire", side_effect=OSError("panne")), mock.patch.object(sys, "argv", ["listes.py", str(f)]), contextlib.redirect_stdout(io.StringIO()) as dit:
                self.assertEqual(listes.principal(), 0)
            r = json.loads(f.read_text(encoding="utf-8"))
            self.assertEqual((list(r["sites"]), len(r["votes"]), list(r["non_lues"]), [p.name for p in pathlib.Path(d).iterdir()]), (["ancien.test"], 1, list(listes.LISTES), ["listes.json"]))
            self.assertRegex(dit.getvalue(), "1 sites écartés.*non lues : ue-833")


class Crochets(unittest.TestCase):
    """Le registre et le silence lisent listes.json quand la machine l'a posé, et s'en passent sinon."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = pathlib.Path(d.name)

    def test_le_registre_ecarte_les_sites_de_la_liste(self):
        for nom, contenu in (("medias.json", '[{"domaine": "journal.test", "pays": "FR", "nom": "Le Journal"}, {"domaine": "zarya.test", "pays": "FR", "nom": "Zarya"}]'), ("inscrits.json", "{}"), ("exclus.json", '{"sites": []}')):
            (self.d / nom).write_text(contenu, encoding="utf-8")
        self.assertIsNotNone(registre.Registre(self.d).trouver("zarya.test"))
        (self.d / "listes.json").write_text(json.dumps(listes.VIDE | {"sites": {"zarya.test": {}}}), encoding="utf-8")
        g = registre.Registre(self.d)
        self.assertEqual((g.trouver("fr.zarya.test"), g.trouver("journal.test").nom), (None, "Le Journal"))

    def test_le_silence_ajoute_les_votes_de_la_liste(self):
        f = self.d / "elections-france.json"
        f.write_text('{"votes": [{"nom": "un", "silence": [["2027-04-09T22:00Z", "2027-04-11T18:00Z"]]}]}', encoding="utf-8")
        caches = (silence._fichier, silence.heures, silence._candidats)
        for c in caches:
            self.addCleanup(c.cache_clear)
        with mock.patch.object(silence, "FICHIER", f):
            for ajoute, attendu in (([], [11]), ([{"nom": "deux", "silence": [["2027-05-28T22:00Z", "2027-05-30T18:00Z"]]}], [11, 30])):
                (self.d / "listes.json").write_text(json.dumps(listes.VIDE | {"votes": ajoute}), encoding="utf-8")
                for c in caches:
                    c.cache_clear()
                self.assertEqual([b.day for _, b in silence.heures()], attendu)
            (self.d / "listes.json").unlink()
            silence._fichier.cache_clear()
            self.assertEqual(len(silence._fichier()["votes"]), 1)


if __name__ == "__main__":
    unittest.main()
