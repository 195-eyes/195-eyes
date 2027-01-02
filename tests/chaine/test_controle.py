"""Le contrôle de chaque semaine : qui est contrôlé, ce qu'un désaccord retire, et quand les juges deviennent plus sévères. Titres et médias inventés."""
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_edition as base  # noqa: E402
from edition import assembler, controle, editer  # noqa: E402

VIDE = {"le": "", "pays": {}, "retires": {}, "jours": {}}


def montres(n=8):
    """Une fenêtre où la France est racontée par huit titres, tous vérifiés."""
    xs = [base.article(k, f"a{k}.de") for k in range(n)]
    f = base.fenetre((xs, base.OUI))
    f.recevoir([{"id": editer.identite(a), "v": {"FR": 1.0}, "q": 0, "t": {}, "r": {}} for a in xs])
    return f


class Controle(unittest.TestCase):
    def test_on_ne_controle_que_ce_qui_se_montre(self):
        f = montres()
        xs = controle.tirer(f, VIDE, "2026-12-31")
        self.assertEqual((len(xs), {x["pays"] for x in xs}), (editer.MONTRES, {"FR"}))
        self.assertEqual(xs, controle.tirer(f, VIDE, "2026-12-31"), "le même jour donne le même tirage : une étape relancée ne change rien")
        f.prives = dict.fromkeys(f.prives, 1)
        self.assertEqual(controle.tirer(f, VIDE, "2026-12-31"), [])

    def test_une_fois_par_jour_et_chaque_pays_une_fois_par_semaine(self):
        f = montres()
        self.assertEqual(controle.tirer(f, VIDE | {"le": "2026-12-31"}, "2026-12-31"), [])
        self.assertEqual(controle.tirer(f, VIDE | {"pays": {"FR": {"le": "2026-12-26"}}}, "2026-12-31"), [])
        self.assertTrue(controle.tirer(f, VIDE | {"pays": {"FR": {"le": "2026-12-25"}}}, "2026-12-31"))

    def test_un_desaccord_retire_le_titre_et_s_oublie_apres_lui(self):
        c, crans = controle.ranger(VIDE | {"retires": {"vieux FR": "2026-12-21", "encore FR": "2026-12-23"}}, {"jour": "2026-12-31", "lus": [["a", "FR", 0.01], ["b", "FR", 0.9]]}, 0.05)
        self.assertEqual(c["retires"], {"encore FR": "2026-12-23", "a FR": "2026-12-31"})
        self.assertEqual((c["pays"]["FR"]["suite"], c["jours"], crans), ("10", {"2026-12-31": [2, 1]}, {}))

    def test_le_titre_refuse_ne_compte_plus_et_ne_se_montre_plus(self):
        f = montres(2)
        a = f.articles["https://a0.de/0"]
        self.assertTrue(editer.confirme(f, a, "FR"))
        with mock.patch.object(editer, "refuses", return_value=frozenset({f"{editer.identite(a)} FR"})):
            self.assertFalse(editer.confirme(f, a, "FR"))
            self.assertEqual(editer.regards(f, {})[0], {}, "il ne reste qu'un média : ce pays n'en parle plus")

    def test_les_seuils_montent_puis_redescendent(self):
        def passer(c, non, oui):
            return controle.ranger(c, {"jour": "2026-12-31", "lus": [[f"x{n}", "FR", 0.0] for n in range(non)] + [[f"y{n}", "FR", 1.0] for n in range(oui)]}, 0.05)
        self.assertEqual(passer(VIDE, 2, 3)[1], {}, "deux désaccords : on attend")
        self.assertEqual(passer(VIDE, 4, 36)[1], {}, "sur quarante titres, l'erreur du contrôleur en explique deux")
        c, crans = passer(VIDE, 3, 2)
        self.assertEqual((crans, c["pays"]["FR"]["suite"]), ({"FR": 1}, ""))
        c, crans = passer(c, 0, 39)
        self.assertEqual(crans, {"FR": 1})
        self.assertEqual(passer(c, 0, 1)[1], {}, "quarante contrôles propres : il redescend")

    def test_aucun_pays_ne_s_eteint_tout_seul(self):
        c = VIDE
        for _ in range(9):
            c, crans = controle.ranger(c, {"jour": "2026-12-31", "lus": [[f"x{n}", "FR", 0.0] for n in range(5)]}, 0.05)
        self.assertEqual(crans, {"FR": len(editer.SEUILS) - 1})
        self.assertEqual(len(editer.SEUILS), len(editer.A_PART))

    def test_un_titre_sans_reponse_ne_compte_pas(self):
        class Muet:
            def suites(self, travail, fin, faire, cases):
                return {(n, v): x for s in travail for n, a, vs in s for v in vs if (x := faire(self, a, v, 0))}

            def voter(self, a, pays, case):
                return None if a["id"] == "b" else (0.9, 0.05)
        xs = [{"id": i, "pays": "FR", "l": "de", "titre": "Un titre inventé"} for i in "ab"]
        self.assertEqual(controle.juger(xs, Muet(), 0), [["a", "FR", 0.9]])

    def test_le_site_ne_donne_ses_chiffres_qu_apres_cent_controles(self):
        with mock.patch.object(editer, "CONTROLE", pathlib.Path("rien")):
            self.assertEqual(assembler.controles(), {})
        for n, attendu in ((99, {}), (150, {"controles_faits": 150, "controles_refus": 4, "date_controle": "2026-12-31"})):
            f = mock.Mock(**{"exists.return_value": True, "read_text.return_value": f'{{"jours": {{"2026-12-31": [{n}, 4]}}}}'})
            with mock.patch.object(editer, "CONTROLE", f):
                self.assertEqual(assembler.controles(), attendu)


if __name__ == "__main__":
    unittest.main()
