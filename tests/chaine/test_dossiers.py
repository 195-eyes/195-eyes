"""Un dossier de pays se rafraîchit seul, mais jamais au prix d'un examen. Personnes et événements inventés."""
import datetime
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
import dossiers  # noqa: E402

T = datetime.datetime(2027, 1, 4, 12, tzinfo=datetime.UTC)
JOUR = datetime.timedelta(days=1)
HUIT = ("fr", "en", "es", "pt", "de", "it", "nl", "pl")


def lien(q):
    return {"rank": "normal", "mainsnak": {"datavalue": {"value": {"id": q}}}}


def pays(chef="Q1", **noms):
    return {"labels": {l: {"value": v} for l, v in noms.items()}, "claims": {"P35": [lien(chef)]}}


def personne(nom, langues=HUIT, sorte="Q5"):
    return {"labels": {l: {"value": nom} for l in langues}, "claims": {"P31": [lien(sorte)]}}


class Rafraichir(unittest.TestCase):
    def setUp(self):
        self.fiches = {"Q45": pays(pt="Portugal"), "Q1": personne("Aurélio Inventado")}
        self.retenus = []

    def passage(self, r, jours=0.0, seulement=("PT",)):
        """Seul le Portugal est à relire : les autres l'ont été à l'instant."""
        quand = T + jours * JOUR
        codes = dossiers.json.loads((dossiers.REFERENTIEL / "fiches.json").read_text(encoding="utf-8"))
        r = r | {"lus": {c: quand.isoformat() for c in codes if c not in seulement} | {c: v for c, v in r.get("lus", {}).items() if c in seulement}}
        return dossiers.rafraichir(r, quand, lambda q: self.fiches[q], lambda r, prets, jour: self.retenus.append(prets))

    def test_un_dirigeant_se_confirme_un_jour_plus_tard(self):
        r = self.passage({})
        self.assertEqual((list(r["attend"]), self.retenus), (["PT"], []))
        r = self.passage(r, .5)  # trop tôt : le pays n'est même pas relu
        self.assertEqual(self.retenus, [])
        r = self.passage(r, 1.1)
        self.assertEqual(self.retenus, [{"PT": {"dirigeant": {l: ["Aurélio Inventado"] for l in sorted(HUIT)}}}])
        self.assertEqual((r["attend"], r["ids"]["PT"]), ({}, ["Q1"]))

    def test_une_plaisanterie_corrigee_le_lendemain_n_entre_pas(self):
        r = self.passage({})
        self.fiches["Q45"] = pays(chef="Q2", pt="Portugal")
        self.fiches["Q2"] = personne("Un autre Inventé")
        r = self.passage(r, 1.1)
        self.assertEqual((self.retenus, r["attend"]["PT"]["depuis"]), ([], (T + 1.1 * JOUR).isoformat()))

    def test_un_nom_de_pays_attend_six_jours(self):
        self.fiches["Q45"] = pays(pt="Lusitânia Inventada")
        r = self.passage({})
        for jours, vus in ((1.1, 0), (2.2, 0), (6.5, 1)):
            r = self.passage(r, jours)
            self.assertEqual(len(self.retenus), vus, jours)
        self.assertIn("Lusitânia Inventada", self.retenus[0]["PT"]["nom"]["pt"])
        self.assertIn("Portugal", self.retenus[0]["PT"]["nom"]["pt"])  # le nom d'avant reste

    def test_une_fiche_qui_n_est_pas_une_personne_connue_ne_change_rien(self):
        for fausse in (personne("Un fruit inventé", sorte="Q89"), personne("Peu connu", HUIT[:5])):
            self.fiches["Q1"] = fausse
            r = self.passage({})
            self.assertEqual((r["attend"], r["noms"], r["refuses"]), ({}, {}, {}))
        self.fiches["Q45"] = pays(pt="Lusitânia Inventada")  # et n'empêche pas de relire le nom du pays
        self.assertEqual(list(self.passage({})["attend"]["PT"]["change"]), ["nom"])

    def test_une_fiche_illisible_repasse_le_lendemain_sans_prendre_la_place_des_autres(self):
        self.fiches["Q45"] = {"labels": {"pt": {}}}
        r = self.passage({})
        self.assertEqual((r["attend"], r["noms"], list(r["refuses"])), ({}, {}, ["PT"]))
        age = T - datetime.datetime.fromisoformat(r["lus"]["PT"])
        self.assertTrue(dossiers.SEMAINE - dossiers.JOUR <= age < dossiers.SEMAINE, age)

    def test_douze_pays_au_plus(self):
        vus = []
        dossiers.rafraichir({}, T, lambda q: vus.append(q) or {}, None)
        self.assertEqual(len(vus), dossiers.PAR_PASSAGE)


class SousExamen(unittest.TestCase):
    """Le vrai premier juge et le vrai examen du Portugal."""

    @classmethod
    def setUpClass(cls):
        cls.actuel = dossiers.Juge(neufs={})

    def passer(self, prets):
        r = dossiers.copy.deepcopy(dossiers.VIDE)
        examiner, juge = dossiers.examiner, dossiers.Juge
        with mock.patch.object(dossiers, "examiner", lambda j: examiner(j, "PT")), mock.patch.object(dossiers, "Juge", lambda neufs: juge(neufs=neufs) if neufs else self.actuel):
            dossiers.passer(r, prets, "2027-01-04")
        return r

    def test_le_bon_dossier_entre_et_le_mauvais_reste_dehors(self):
        # Un examen a pour piège un titre sur la Cornouailles : si « Cornish » devenait un nom du Portugal, il passerait.
        bon, mauvais = {"dirigeant": {"pt": ["Aurélio Inventado"]}}, {"nom": {"en": ["Portugal", "Cornish"]}}
        self.assertEqual(self.passer({"PT": bon})["noms"], {"PT": bon})
        r = self.passer({"PT": mauvais})
        self.assertEqual((r["noms"], r["refuses"]["PT"]["raison"]), ({}, "examen moins bon : PT"))

    def test_le_nom_d_un_autre_pays_est_refuse(self):
        r = self.passer({"PT": {"nom": {"fr": ["Portugal", "Espagne"]}}})
        self.assertEqual((r["noms"], r["refuses"]["PT"]["raison"]), ({}, "le nom fr est déjà celui de ES"))

    def test_un_mauvais_dossier_n_arrete_pas_les_autres(self):
        notes = {(): 1, ("FR",): 1, ("PT",): 0, ("FR", "PT"): 0}
        with mock.patch.object(dossiers, "Juge", lambda neufs: tuple(sorted(neufs))), mock.patch.object(dossiers, "examiner", lambda j: {("PT", 0): ("oui", bool(notes[j]), True)}):
            r = dossiers.copy.deepcopy(dossiers.VIDE)
            dossiers.passer(r, {"FR": {"dirigeant": {}}, "PT": {"dirigeant": {}}}, "2027-01-04")
        self.assertEqual((list(r["noms"]), list(r["refuses"])), (["FR"], ["PT"]))


if __name__ == "__main__":
    unittest.main()
