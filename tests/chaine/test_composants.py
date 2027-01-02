"""L'inventaire des composants : chaque outil y est, avec sa version et son empreinte, et un trou arrête tout."""
import json
import pathlib
import sys
import unittest

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "machine"))
import composants as c  # noqa: E402

NODE, LLAMA = "v26.15.1\n", "version: 1.2.0-dev (build 13638, commit cbe12fcef)\nbuilt with GNU 13\n"


class Inventaire(unittest.TestCase):
    def setUp(self):
        self.modeles = json.loads((RACINE / "machine/modeles.json").read_text(encoding="utf-8"))

    def test_tout_y_est_une_fois(self):
        deb = c.systeme("libgomp1\t14.2.0-4ubuntu2~24.04\tamd64\ng++\t4:13.2\tamd64")
        tout = c.inventaire(deb + deb + c.python([("PyYAML", "6.0.5"), ("typing_extensions", "4.1")]) + c.outils(NODE, LLAMA) + c.modeles(self.modeles))
        refs = [x["bom-ref"] for x in tout["components"]]
        self.assertEqual(len(refs), len(set(refs)))
        for r in ("pkg:deb/ubuntu/g%2B%2B@4%3A13.2?arch=amd64", "pkg:pypi/pyyaml@6.0.5", "pkg:pypi/typing-extensions@4.1", "pkg:github/nodejs/node@v26.15.1", "pkg:github/ggml-org/llama.cpp@b13638"):
            self.assertIn(r, refs)
        self.assertEqual((tout["bomFormat"], tout["specVersion"]), ("CycloneDX", "1.6"))

    def test_chaque_modele_porte_son_empreinte(self):
        vus = {x["hashes"][0]["content"] for x in c.modeles(self.modeles)}
        self.assertEqual(vus, {f["sha256"] for m in self.modeles["modeles"].values() for f in m["fichiers"]})

    def test_une_version_illisible_arrete_tout(self):
        for node, llama in ((NODE, "version inconnue"), ("", LLAMA)):
            with self.assertRaises(SystemExit):
                c.outils(node, llama)

    def test_les_versions_sont_celles_du_dockerfile(self):
        recette = (RACINE / "machine/Dockerfile").read_text(encoding="utf-8")
        for x in c.outils(NODE, LLAMA):
            self.assertIn(x["version"], recette)


if __name__ == "__main__":
    unittest.main()
