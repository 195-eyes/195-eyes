"""Les compteurs et la version sobre."""
import contextlib
import datetime
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
import compteurs  # noqa: E402
from edition import horaire  # noqa: E402

T = datetime.datetime(2027, 2, 1, 12, tzinfo=datetime.UTC)


class Compteurs(unittest.TestCase):
    def test_heures(self):
        etapes = [{"started_at": "2027-02-01T09:00:00Z", "completed_at": "2027-02-01T09:30:00Z"}, {"started_at": "2027-02-01T11:00:00Z", "completed_at": None}, {"started_at": None}]
        demandes = []

        def lire(u):
            demandes.append(u)
            return {"jobs": etapes} if "/jobs" in u else {"workflow_runs": [{"id": 1}, {"id": 2}]}
        self.assertEqual(compteurs.heures(T, lire), 3.0)
        self.assertIn("created=%3E2027-01-31T12:00:00Z", demandes[0])

    def test_appels_les_notres_seulement(self):
        def ligne(nom, n):
            return {"dimensions": {"scriptName": nom}, "sum": {"requests": n}}
        self.assertEqual(compteurs.appels({"data": {"viewer": {"accounts": [{"workersInvocationsAdaptive": [ligne("195-eyes-horloge", 48), ligne("un-autre", 90000)]}]}}}), 48)

    def test_zero_appel_veut_dire_non_lu(self):
        """Une clé qui ne voit pas l'horloge répond zéro, sans erreur : ce n'est pas un feu vert."""
        def reponse(n):
            return lambda u, *_: {"workflow_runs": []} if "github" in u else {"data": {"viewer": {"accounts": [{"workersInvocationsAdaptive": [{"dimensions": {"scriptName": "195-eyes-horloge"}, "sum": {"requests": n}}] if n else []}]}}}
        for n, attendu in ((0, None), (48, 48)):
            with tempfile.TemporaryDirectory() as d, mock.patch.object(compteurs, "_json", reponse(n)), contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch.object(sys, "argv", ["compteurs.py", str(pathlib.Path(d, "c.json"))]), mock.patch.dict("os.environ", {"JETON": "x", "CLOUDFLARE_CLE_ALERTES": "x", "CLOUDFLARE_COMPTE": "x"}):
                compteurs.principal()
                self.assertEqual(json.loads(pathlib.Path(d, "c.json").read_text(encoding="utf-8"))["lus"]["appels calculés"], attendu)

    def test_la_version_sobre(self):
        def sobre(h, avant=False):
            return compteurs.bilan({"heures de machine": h, "appels calculés": None}, {"sobre": avant})["sobre"]
        self.assertEqual([sobre(25), sobre(30), sobre(26, True), sobre(20, True), sobre(None), sobre(None, True)], [False, True, True, False, False, True])

    def test_une_mise_a_jour_sur_deux(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d, "compteurs.json")
            self.assertFalse(horaire.sobre(f))
            f.write_text(json.dumps({"sobre": True}), encoding="utf-8")
            self.assertTrue(horaire.sobre(f))
            f.write_text("{", encoding="utf-8")
            self.assertFalse(horaire.sobre(f))
        self.assertEqual([horaire.horaire(h, T, s)["faire"] for h, s in (("2027-02-01T08:45Z", False), ("2027-02-01T08:45Z", True), ("2027-02-01T05:45Z", True), ("", True))], ["oui", "non", "oui", "oui"])


if __name__ == "__main__":
    unittest.main()
