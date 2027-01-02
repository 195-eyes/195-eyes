"""Un dossier de pays se rafraîchit seul, mais jamais au prix d'un examen. Personnes et événements inventés."""
import copy
import datetime
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
import dossiers  # noqa: E402
import juge1  # noqa: E402

T = datetime.datetime(2027, 1, 4, 12, tzinfo=datetime.UTC)
JOUR = datetime.timedelta(days=1)
DOUZE = ("fr", "en", "es", "pt", "de", "it", "nl", "pl", "ar", "ru", "ja", "zh")
NOUVEAU = {"dirigeant": {l: ["Aurélio Inventado"] for l in sorted(DOUZE)}}


def lien(q):
    return {"rank": "normal", "mainsnak": {"datavalue": {"value": {"id": q}}}}


def pays(*chefs, **noms):
    return {"labels": {l: {"value": v} for l, v in (noms or {"pt": "Portugal"}).items()}, "claims": {"P35": [lien(c) for c in chefs]}}


def personne(nom, langues=DOUZE, sorte="Q5"):
    return {"labels": {l: {"value": nom} for l in langues}, "claims": {"P31": [lien(sorte)]}}


class Rafraichir(unittest.TestCase):
    def setUp(self):
        self.fiches, self.r, self.accepter = {"Q45": pays("Q1"), "Q1": personne("Aurélio Inventado")}, {}, True
        self.entres = []

    def examen(self, r, prets, jour, garder):
        self.entres.append(copy.deepcopy(prets))
        for c, x in prets.items():
            if self.accepter:
                r["noms"].setdefault(c, {}).update(x)
            else:
                r["refuses"][f"{c} dirigeant"] = {"jour": jour, "raison": "examen moins bon"}

    def passage(self, jours=0.0):
        """Seul le Portugal est à relire : les autres l'ont été à l'instant."""
        quand = T + jours * JOUR
        codes = json.loads((dossiers.REFERENTIEL / "fiches.json").read_text(encoding="utf-8"))
        self.r["lus"] = {c: quand.isoformat() for c in codes if c != "PT"} | {c: v for c, v in self.r.get("lus", {}).items() if c == "PT"}
        self.r = dossiers.rafraichir(self.r, quand, lambda q: self.fiches[q], self.examen)
        return self.r

    def test_un_dirigeant_se_confirme_un_jour_plus_tard(self):
        self.assertEqual((list(self.passage()["attend"]["PT"]), self.entres), (["dirigeant"], []))
        self.passage(.5)  # trop tôt : le pays n'est même pas relu
        self.assertEqual(self.entres, [])
        self.assertEqual(self.passage(1.1)["attend"], {})
        self.assertEqual(self.entres, [{"PT": NOUVEAU}])
        self.passage(8)
        self.assertEqual((len(self.entres), self.r["attend"]), (1, {}))  # entré : plus rien à dire

    def test_des_langues_ajoutees_chaque_jour_ne_remettent_pas_l_attente_a_zero(self):
        self.passage()
        self.fiches["Q1"] = personne("Aurélio Inventado", (*DOUZE, "sv", "da"))
        self.passage(1.1)
        self.assertEqual(self.entres, [{"PT": NOUVEAU}])  # seulement ce qui a été lu deux fois
        self.passage(8)
        self.passage(9.1)
        self.assertEqual(len(self.entres[1]["PT"]["dirigeant"]), 14)

    def test_une_plaisanterie_corrigee_le_lendemain_n_entre_pas(self):
        self.passage()
        self.fiches |= {"Q45": pays("Q2"), "Q2": personne("Un autre Inventé")}
        self.assertEqual((self.passage(1.1)["attend"]["PT"]["dirigeant"]["depuis"], self.entres), ((T + 1.1 * JOUR).isoformat(), []))

    def test_un_dirigeant_encore_peu_connu_entre_quand_il_le_devient(self):
        self.fiches["Q1"] = personne("Aurélio Inventado", DOUZE[:5])
        self.assertEqual(self.passage()["attend"], {})
        self.fiches["Q1"] = personne("Aurélio Inventado")
        self.passage(7)
        self.passage(8.1)
        self.assertEqual(self.entres, [{"PT": NOUVEAU}])

    def test_un_refus_se_repose_chaque_semaine_et_garde_sa_raison(self):
        self.accepter = False
        for jours in (0, 1.1):
            self.passage(jours)
        self.assertEqual(self.passage(8)["refuses"]["PT dirigeant"]["raison"], "examen moins bon")
        self.accepter = True
        self.passage(9.1)
        self.assertEqual((len(self.entres), self.r["noms"]), (2, {"PT": NOUVEAU}))

    def test_le_moins_connu_de_deux_chefs_change(self):
        """Le plus connu remplit beaucoup plus de langues : il ne cache pas le départ de l'autre."""
        self.fiches |= {"Q45": pays("Q1", "Q2"), "Q1": personne("Aurélio Inventado", tuple(dossiers.fabrique.LANGUES)), "Q2": personne("Ancienne Inventée"), "Q3": personne("Nouvelle Inventée")}
        for jours in (0, 1.1):
            self.passage(jours)
        self.fiches["Q45"] = pays("Q1", "Q3")
        for jours in (8, 9.1):
            self.passage(jours)
        self.assertEqual(self.r["noms"]["PT"]["dirigeant"]["fr"], ["Aurélio Inventado", "Nouvelle Inventée"])

    def test_un_faux_nom_dans_une_seule_langue_n_entre_pas_ou_s_en_va(self):
        self.passage()
        self.fiches["Q1"]["labels"]["fr"] = {"value": "Une Plaisanterie"}
        self.assertNotIn("fr", self.passage(1.1)["noms"]["PT"]["dirigeant"])  # lu une seule fois
        for jours in (8, 9.1):
            self.passage(jours)
        self.assertEqual(self.r["noms"]["PT"]["dirigeant"]["fr"], ["Une Plaisanterie"])  # tenu une semaine
        self.fiches["Q1"] = personne("Aurélio Inventado")
        for jours in (16, 17.1):
            self.passage(jours)
        self.assertEqual(self.r["noms"]["PT"], NOUVEAU)

    def test_une_personne_deja_au_dossier_reste_tant_qu_elle_est_en_poste(self):
        self.fiches |= {"Q45": pays("Q1", "Q2"), "Q2": personne("Discrète Inventée")}
        for jours in (0, 1.1):
            self.passage(jours)
        self.fiches["Q2"] = personne("Discrète Inventée", ("fr", "en", "es"))  # la fiche a perdu des langues
        for jours in (8, 9.1):
            self.passage(jours)
        self.assertEqual(self.r["noms"]["PT"]["dirigeant"]["fr"], ["Aurélio Inventado", "Discrète Inventée"])
        self.fiches["Q45"] = pays("Q1")
        for jours in (16, 17.1):
            self.passage(jours)
        self.assertEqual(self.r["noms"]["PT"], NOUVEAU)

    def test_une_fiche_d_un_seul_nom_commun_ne_suffit_pas(self):
        self.fiches["Q1"] = {"labels": {"mul": {"value": "Une Plaisanterie"}}, "claims": {"P31": [lien("Q5")]}}
        self.assertEqual((self.passage()["attend"], self.r["refuses"]), ({}, {}))

    def test_un_poste_vide_garde_l_ancien_nom(self):
        for jours in (0, 1.1):
            self.passage(jours)
        self.fiches["Q45"] = pays()
        for jours in (8, 9.1):
            self.passage(jours)
        self.assertEqual((self.r["noms"]["PT"], self.r["attend"]), (NOUVEAU, {}))

    def test_un_nom_commun_a_toutes_les_langues_latines(self):
        self.fiches["Q1"] = {"labels": {"mul": {"value": "Aurélio Inventado"}} | {l: {"value": "أوريليو"} for l in ("ar", "fa", "ur", "ru", "uk", "bg", "el", "ko")}, "claims": {"P31": [lien("Q5")]}}
        for jours in (0, 1.1):
            self.passage(jours)
        d = self.entres[0]["PT"]["dirigeant"]
        self.assertEqual((d["es"], d["ar"], d.get("ja")), (["Aurélio Inventado"], ["أوريليو"], None))

    def test_un_conseil_ne_change_rien_et_n_empeche_pas_de_relire_le_nom(self):
        self.fiches |= {"Q1": personne("Un conseil inventé", sorte="Q89"), "Q45": pays("Q1", pt="Lusitânia Inventada")}
        self.assertEqual((list(self.passage()["attend"]["PT"]), self.r["refuses"]), (["nom"], {}))

    def test_un_nom_de_pays_attend_six_jours_et_s_en_va_quand_wikidata_le_retire(self):
        self.fiches["Q45"] = pays(pt="Lusitânia Inventada")
        for jours, vus in ((0, 0), (1.1, 0), (2.2, 0), (6.5, 1)):
            self.passage(jours)
            self.assertEqual(len(self.entres), vus, jours)
        self.assertLessEqual({"Lusitânia Inventada", "Portugal"}, {*self.r["noms"]["PT"]["nom"]["pt"]})  # le nom d'avant reste
        self.fiches["Q45"] = pays()
        self.assertEqual(self.passage(13)["noms"], {})

    def test_un_nom_qui_attend_ne_retient_pas_le_dirigeant(self):
        self.fiches["Q45"] = pays("Q1", pt="Lusitânia Inventada")
        for jours in (0, 1.1):
            self.passage(jours)
        self.assertEqual((self.entres, list(self.r["attend"]["PT"])), ([{"PT": NOUVEAU}], ["nom"]))

    def test_une_fiche_cassee_repasse_le_lendemain_et_n_arrete_personne(self):
        for cassee in ({"labels": {"pt": {}}}, {"labels": [], "claims": {"P35": [{}]}}, {"labels": "?"}):
            self.r, self.fiches["Q45"] = {}, cassee
            self.assertEqual((list(self.passage()["refuses"]), self.r["attend"]), (["PT fiche"], {}))
            age = T - datetime.datetime.fromisoformat(self.r["lus"]["PT"])
            self.assertTrue(dossiers.SEMAINE - JOUR <= age < dossiers.SEMAINE, age)
        self.r, self.fiches["Q45"] = {}, {"labels": [], "claims": []}  # une fiche vide se lit, et ne dit rien
        self.assertEqual(self.passage()["refuses"], {})

    def test_douze_pays_au_plus_et_un_fichier_abime(self):
        vus = []
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sys, "argv", ["", f"{d}/n.json"]), \
                mock.patch.object(dossiers, "rafraichir", lambda r, t, garder: vus.append(r) or copy.deepcopy(dossiers.VIDE)), mock.patch("builtins.print"):
            for abime in ("[]", "null", "{", '{"noms": null, "lus": 3}'):
                pathlib.Path(d, "n.json").write_text(abime, encoding="utf-8")
                dossiers.principal()
        self.assertEqual(vus, [{}] * 4)
        lus = []
        dossiers.rafraichir({}, T, lambda q: lus.append(q) or {}, None)
        self.assertEqual(len(lus), dossiers.PAR_PASSAGE)


class Lecture(unittest.TestCase):
    def test_un_fichier_absent_ou_abime_ne_coute_que_les_nouveautes(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d, "noms-neufs.json")
            for texte in (None, "", "[]", "null", '{"noms": null}', '{"noms": {"PT": []}}', '{"noms": {"PT": {"nom": 3}}}'):
                if texte is not None:
                    f.write_text(texte, encoding="utf-8")
                self.assertEqual(juge1.noms_neufs(pathlib.Path(d)), {}, texte)
            f.write_text(json.dumps({"noms": {"PT": NOUVEAU}}), encoding="utf-8")
            self.assertEqual(juge1.noms_neufs(pathlib.Path(d)), {"PT": NOUVEAU})


class SousExamen(unittest.TestCase):
    """Le vrai premier juge et le vrai examen du Portugal."""

    @classmethod
    def setUpClass(cls):
        cls.actuel = dossiers.Juge(neufs={})

    def passer(self, prets):
        r = copy.deepcopy(dossiers.VIDE)
        examiner, juge = dossiers.examiner, dossiers.Juge
        with mock.patch.object(dossiers, "examiner", lambda j: examiner(j, "PT")), mock.patch.object(dossiers, "Juge", lambda neufs: juge(neufs=neufs) if neufs else self.actuel):
            dossiers.passer(r, prets, "2027-01-04")
        return r

    def test_le_bon_dirigeant_entre_et_le_mauvais_nom_reste_dehors(self):
        # L'examen a pour piège un titre sur la Cornouailles : si « Cornish » devenait un nom du Portugal, il passerait.
        r = self.passer({"PT": {"nom": {"en": ["Cornish", "Portugal"]}} | NOUVEAU})
        self.assertEqual((r["noms"], r["refuses"]["PT nom"]["raison"]), ({"PT": NOUVEAU}, "examen moins bon : PT"))

    def test_le_nom_d_un_autre_pays_est_refuse_dans_toutes_les_ecritures(self):
        for l, nom, c in (("fr", "Espagne", "ES"), ("zh", "西班牙", "ES"), ("th", "โตโก", "TG"), ("nb", "Tyskland", "DE")):
            self.assertEqual(dossiers.deja_pris(self.actuel, "PT", {l: [nom]}), {(l, nom): c})
        self.assertEqual(dossiers.deja_pris(self.actuel, "PT", {"fr": ["République portugaise"]}), {})
        r = self.passer({"PT": {"nom": {"fr": ["Espagne", "Lusitanie Inventée", "Portugal"]}}})  # l'un ne retient pas l'autre
        self.assertEqual((r["noms"], r["refuses"]["PT nom"]["raison"]), ({"PT": {"nom": {"fr": ["Lusitanie Inventée", "Portugal"]}}}, "déjà le nom d'un autre : fr ES"))

    def test_le_temps_manque(self):
        with mock.patch.object(dossiers, "EXAMEN", -1):
            self.assertEqual(self.passer({"PT": NOUVEAU})["refuses"]["PT dirigeant"]["raison"], "le temps a manqué")

    def test_un_mauvais_dossier_n_arrete_pas_les_autres(self):
        notes = {(): 1, ("FR",): 1, ("PT",): 0, ("FR", "PT"): 0}
        with mock.patch.object(dossiers, "Juge", lambda neufs: tuple(sorted(neufs))), mock.patch.object(dossiers, "examiner", lambda j: {("PT", 0): ("oui", bool(notes[j]), True, frozenset())}):
            r = copy.deepcopy(dossiers.VIDE)
            dossiers.passer(r, {"FR": {"dirigeant": {}}, "PT": {"dirigeant": {}}}, "2027-01-04")
        self.assertEqual((list(r["noms"]), list(r["refuses"])), (["FR"], ["PT dirigeant"]))

    def test_un_autre_pays_qui_s_invite_dans_un_titre(self):
        avant = {("PT", 0): ("oui", True, True, frozenset())}
        self.assertEqual(dossiers.pire(avant, {("PT", 0): ("oui", True, True, frozenset({"TG"}))}), ["PT"])


if __name__ == "__main__":
    unittest.main()
