"""Le registre des médias : compter tout, n'afficher que les reconnus, ne jamais lire un site exclu."""
import json
import pathlib
import sys
import tempfile
import unittest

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
        self.r = registre.Registre(r)

    def test_reconnu_et_inscrit(self):
        self.assertEqual((self.r.trouver("journal.test").reconnu, self.r.trouver("journal.test").langues), (True, ("fr",)))
        self.assertEqual((self.r.trouver("autre.test").reconnu, self.r.trouver("autre.test").pays), (False, "MA"))

    def test_une_edition_appartient_au_site_qui_la_porte(self):
        self.assertEqual(self.r.trouver("sport.journal.test").nom, "Le Journal")
        self.assertIsNone(self.r.trouver("pasjournal.test"))
        self.assertIsNone(self.r.trouver("test"))

    def test_exclu_ainsi_que_ses_miroirs(self):
        for d in ("faux.journal.test", "www2.faux.journal.test", "local.test"):
            with self.subTest(d):
                self.assertIsNone(self.r.trouver(d))


class Vrai(unittest.TestCase):
    """Le registre du dépôt tient ses promesses."""

    @classmethod
    def setUpClass(cls):
        cls.r = registre.Registre()

    def test_objectifs(self):
        reconnus = [m for m in self.r.medias.values() if m.reconnu]
        self.assertGreater(len(reconnus), 3000)
        self.assertGreaterEqual(len({m.pays for m in reconnus}), 185)

    def test_chaque_reconnu_a_deux_listes_et_un_pays(self):
        for m in self.r.medias.values():
            self.assertIn(m.pays, PAYS, m.domaine)
            self.assertRegex(m.domaine, r"^[a-z0-9.-]+\.[a-z0-9-]{2,}$")
            if m.reconnu:
                self.assertGreaterEqual(len(m.listes), 2, m.domaine)
                self.assertTrue(m.nom, m.domaine)

    def test_aucun_exclu_n_est_reconnu(self):
        self.assertEqual({d for d, m in self.r.medias.items() if m.reconnu and self.r.trouver(d) is None}, set())


if __name__ == "__main__":
    unittest.main()
