"""Les noms courts d'Unicode CLDR : une panne n'efface jamais le fichier d'avant."""
import contextlib
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[2] / "chaine"), str(pathlib.Path(__file__).resolve().parents[2] / "chaine/referentiel")]
import cldr  # noqa: E402
import reseau  # noqa: E402


class Noms(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.racine = pathlib.Path(d.name)
        (self.racine / "referentiel").mkdir()
        (self.racine / "referentiel/pays.json").write_text(json.dumps({"pays": [{"code": "AA"}, {"code": "BB"}]}), encoding="utf-8")
        self.fichier = self.racine / "referentiel/noms-cldr.json"
        self.fichier.write_text("avant", encoding="utf-8")

    def lancer(self, reponse):
        def lire(url, **_):
            local = next(l for l in sorted({*cldr.LANGUES, *(x for v in cldr.AUTRES.values() for x in v)}, key=len, reverse=True) if f"/{l}/" in url)
            noms = reponse(local)
            return json.dumps({"main": {local: {"localeDisplayNames": {"territories": noms}}}}).encode(), {}
        with mock.patch.object(cldr, "RACINE", self.racine), mock.patch.object(cldr.reseau, "lire", lire), contextlib.redirect_stdout(io.StringIO()) as dit:
            code = cldr.principal()
        return code, dit.getvalue()

    def test_une_langue_absente_est_passee_et_dite(self):
        def reponse(l):
            if l == "zu":
                raise reseau.Refus("absent", 404)
            return {"AA": f"Aland {l}", "BB": f"Bland {l}", "BB-alt-short": f"B {l}"}
        code, dit = self.lancer(reponse)
        self.assertEqual(0, code)
        self.assertIn("zu", dit)
        noms = json.loads(self.fichier.read_text(encoding="utf-8"))
        self.assertEqual(["Bland fr", "B fr", "Bland fr-CA", "B fr-CA"], noms["BB"]["fr"])
        self.assertNotIn("zu", noms["AA"])

    def test_une_panne_garde_le_fichier_d_avant(self):
        def reponse(l):
            if l == "zu":
                raise reseau.Refus("en panne", 503)
            return {"AA": f"Aland {l}", "BB": f"Bland {l}"}
        with self.assertRaises(reseau.Refus):
            self.lancer(reponse)
        self.assertEqual("avant", self.fichier.read_text(encoding="utf-8"))

    def test_un_pays_sans_nom_garde_le_fichier_d_avant(self):
        with self.assertRaises(SystemExit):
            self.lancer(lambda l: {"AA": f"Aland {l}"} if l == "de" else {"AA": f"Aland {l}", "BB": f"Bland {l}"})
        self.assertEqual("avant", self.fichier.read_text(encoding="utf-8"))

    def test_ni_parentheses_ni_code(self):
        self.lancer(lambda l: {"AA": f"Aland {l}", "AA-alt-variant": "Aland (Nord)", "BB": f"Bland {l}", "BB-alt-short": "BB"})
        noms = json.loads(self.fichier.read_text(encoding="utf-8"))
        self.assertEqual(["Aland en"], noms["AA"]["en"])
        self.assertEqual(["Bland en"], noms["BB"]["en"])


if __name__ == "__main__":
    unittest.main()
