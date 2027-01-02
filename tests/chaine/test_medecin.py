"""Le médecin des flux, avec de faux journaux."""
import datetime
import json
import pathlib
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
from collecte import flux, medecin  # noqa: E402
from registre import Media  # noqa: E402

LUNDI = datetime.datetime(2027, 1, 4, 5, tzinfo=datetime.UTC)
G = types.SimpleNamespace(trouver=lambda d: Media(d, "FR", reconnu=True) if d == "journal.test" else None, langues=lambda m: ("fr",))
X = {"domaine": "journal.test", "flux": "https://journal.test/feed"}


class Medecin(unittest.TestCase):
    def soigner(self, vivants, avant, trouve=None, verdict="à lire", semaines=0, x=X):
        self.visites = []

        def chercher(m, connus, *_):
            self.visites.append((m.domaine, connus))
            return {"verdict": verdict, "flux": trouve and {"u": trouve}}
        return medecin.soigner(x, avant, G, LUNDI + datetime.timedelta(weeks=semaines), lambda y, *_: ("", [1]) if y["flux"] in vivants else ("muet", []), chercher)

    def test_un_flux_vivant_ne_dit_rien(self):
        self.assertEqual(self.soigner({X["flux"]}, {}), {})
        self.assertEqual(self.soigner({X["flux"]}, {"muet": "2027-01-04", "raison": "muet"}, semaines=1), {})

    def test_on_attend_une_semaine_puis_on_cherche(self):
        s = self.soigner(set(), {})
        self.assertEqual((s, self.visites), ({"muet": "2027-01-04", "raison": "muet"}, []))
        self.assertEqual(self.soigner(set(), s, "https://journal.test/rss.xml", semaines=1), {"flux": "https://journal.test/rss.xml"})
        self.assertEqual(self.visites, [("journal.test", [X["flux"]])])

    def test_un_refus_reste_un_refus(self):
        s = {"muet": "2027-01-04", "raison": "muet"}
        self.assertEqual(self.soigner(set(), s, None, "robots.txt", 5), s)
        self.assertEqual(self.soigner(set(), s, None, semaines=5, x=X | {"domaine": "parti.test"}), s)

    def test_la_nouvelle_adresse_sert_a_la_lecture(self):
        neuve = "https://journal.test/rss.xml"
        self.assertEqual(self.soigner({neuve}, {"flux": neuve}), {"flux": neuve})
        with tempfile.TemporaryDirectory() as d:
            f, s = pathlib.Path(d, "flux.json"), pathlib.Path(d, "flux-sante.json")
            f.write_text(json.dumps({"flux": [X | {"titre_seul": True}, {"domaine": "b.test", "flux": "https://b.test/rss"}]}), encoding="utf-8")
            with mock.patch.object(flux, "FICHIER", f), mock.patch.object(flux, "SANTE", s):
                self.assertEqual([x["flux"] for x in flux.a_lire()], [X["flux"], "https://b.test/rss"])
                s.write_text(json.dumps({"journal.test": {"flux": neuve}, "b.test": {"muet": "2027-01-04", "raison": "?"}}), encoding="utf-8")
                self.assertEqual(flux.a_lire(), [X | {"flux": neuve, "titre_seul": True}, {"domaine": "b.test", "flux": "https://b.test/rss"}])


if __name__ == "__main__":
    unittest.main()
