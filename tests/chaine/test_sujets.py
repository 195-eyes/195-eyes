"""Les sujets d'un titre, puis les sujets du jour. Tous les titres sont inventés."""
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[2] / "chaine"), str(pathlib.Path(__file__).resolve().parent)]
from edition import themes  # noqa: E402
from sujets import lexique  # noqa: E402
from test_edition import article, confirmer, fenetre  # noqa: E402

NOMS = {l: "x" for l in ("fr", "en", "es", "pt", "ar", "de")}
FICHES = {"Q1": {"noms": NOMS, "groupe": "economie"}, "Q2": {"noms": NOMS, "propre": 1}, "Q3": {"noms": NOMS, "groupe": "nature", "grand": 1}, "Q4": {"noms": NOMS, "groupe": "nature"}}


class Mots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            mots = {"fr": {"inflation": "Q1", "valmer": "Q2", "valmer times": "", "eau": "Q3"}, "en": {"inflation": "Q1", "water": "Q3", "valmer": "Q2"}, "pl": {lexique.cle("inflacja", "pl"): "Q1"}, "ar": {lexique.cle("تضخم", "ar"): "Q1"}, "ja": {"物価": "Q1", "物価指数表": ""}}
            (pathlib.Path(d) / "sujets-mots.json").write_text(json.dumps(mots), encoding="utf-8")
            (pathlib.Path(d) / "sujets.json").write_text(json.dumps({"sujets": FICHES}), encoding="utf-8")
            cls.lexique = lexique.Lexique(pathlib.Path(d))

    def test_un_titre_et_ses_sujets(self):
        for titre, langue, attendu in (("L’inflation recule à Valmer", "fr", ["Q1", "Q2"]), ("Le Valmer Times change de main", "fr", []), ("À valmer tout, on perd", "fr", []), ("Ceny rosną, inflacji nie widać końca", "pl", ["Q1"]),
                                       ("البنك المركزي يواجه التضخم", "ar", ["Q1"]), ("政府は物価の対策を発表", "ja", ["Q1"]), ("物価指数表を公開", "ja", []), ("L’inflation recule", "xx", []), ("VALMER GAGNE ENCORE UNE FOIS", "fr", []), ("", "fr", [])):
            with self.subTest(titre):
                self.assertEqual(self.lexique.sujets(titre, langue), attendu)

    def test_un_mot_pris_dans_un_nom_n_est_pas_un_sujet(self):
        for titre, attendu in (("Shares in Lagora Water Group fall after the report", []), ("The city asks people to save water before summer", ["Q3"]), ("Water prices rise again in the north", ["Q3"]), ("Minister Says Water Prices Will Rise Again", ["Q3"])):
            with self.subTest(titre):
                self.assertEqual(self.lexique.sujets(titre, "en"), attendu)


class Jour(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(themes, "fiches", lambda: FICHES)
        p.start()
        self.addCleanup(p.stop)

    def test_un_pays_parle_d_un_sujet_comme_il_parle_d_un_pays(self):
        """Deux médias, dont un reconnu ; un seul suffit s'il est reconnu et qu'on n'en lit pas d'autre."""
        f = fenetre(([article(1, "a1.de", pays=(), k=["Q1"]), article(2, "b1.de", pays=(), k=["Q1"]), article(3, "a1.jp", pays=(), k=["Q1"]), article(4, "a1.fr", pays=(), k=["Q1"]), article(5, "a2.fr", pays=(), k=["Q4"]),
                      article(6, "b1.tv", pays=(), k=["Q1", "Q999"]), article(7, "b2.tv", pays=(), k=["Q1"])], [0, 0, 1]))
        self.assertEqual({q: sorted(par) for q, par in themes.qui_en_parle(f).items()}, {"Q1": ["DE", "JP"]})

    def test_le_sujet_du_jour_sort_de_l_ordinaire(self):
        def par(q, n, debut=0):
            return {f"P{k}": [{"u": f"{q}/{debut + k}", "s": "a"}] for k in range(n)}
        jour = {"lus": {"DE": [1000, 9]}, "sujets": {"Q3": {"DE": 30}, "Q1": {"DE": 2}}}
        with mock.patch.object(themes, "fiches", lambda: FICHES | {"Q5": {"noms": NOMS, "groupe": "sport"}}):
            self.assertEqual(themes.du_jour({"Q3": par("a", 30), "Q1": par("b", 20), "Q2": par("c", 5)}, 1000, [jour] * 10), ["Q1", "Q3"])
            self.assertEqual(themes.du_jour({"Q3": par("a", 30), "Q5": par("a", 25)}, 1000, []), ["Q3"])  # les mêmes articles : un seul sujet

    def test_les_titres_d_un_sujet_viennent_de_pays_differents(self):
        xs = [article(n, f"a{n}.{'de' if n < 4 else 'jp'}", k=["Q1"]) for n in range(1, 6)]
        f = confirmer(fenetre((xs, [0, 0, 1])), prives=("https://a4.jp/4",))
        r = themes.titres(f, themes.qui_en_parle(f).get("Q1", {}) or {"DE": xs[:3], "JP": xs[3:]}, {}, 3, prets=True)
        self.assertEqual({a["de"] for a in r[:2]}, {"DE", "JP"})
        self.assertNotIn("https://a4.jp/4", [a["u"] for a in r])


class Vrai(unittest.TestCase):
    """Le lexique du dépôt."""

    @classmethod
    def setUpClass(cls):
        cls.l = lexique.Lexique()

    def test_un_nom_dans_les_six_langues_et_des_mots_connus(self):
        for q, x in self.l.fiches.items():
            self.assertTrue(set(NOMS) == set(x["noms"]) and all(x["noms"].values()) and ("propre" in x) != ("groupe" in x), q)
        self.assertEqual({q for ms in self.l.mots.values() for q in ms.values() if q} - self.l.fiches.keys(), set())

    def test_inflation_partout_la_meme(self):
        for titre, langue in (("L’inflation ralentit", "fr"), ("Inflation slows again", "en"), ("التضخم يتراجع", "ar"), ("La inflación baja", "es"), ("Инфляция замедляется", "ru"), ("Die Inflation sinkt", "de")):
            with self.subTest(titre):
                self.assertIn("Q35865", self.l.sujets(titre, langue))


if __name__ == "__main__":
    unittest.main()
