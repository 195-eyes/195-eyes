"""L'inventaire des composants : chaque outil y est avec sa version, et un trou arrête tout."""
import json
import pathlib
import re
import sys
import tempfile
import unittest

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "machine"))
import composants as c  # noqa: E402

NODE, LLAMA = "v26.15.1\n", "version: 1.2.0-dev (build 13638, commit cbe12fcef)\nbuilt with GNU 13\n"
DEB = c.systeme("openssl\t3.0.13-0ubuntu3\tamd64\ng++\t4:13.2\tamd64", "ubuntu-24.04")
PYTHON = c.python([("PyYAML", "6.0.5"), ("typing_extensions", "4.1"), ("ctranslate2", "4.9.4"), ("numpy", "2.5.5"), ("tokenizers", "0.23.3")])


class Inventaire(unittest.TestCase):
    def npm(self):
        with tempfile.TemporaryDirectory() as d:
            for ou, nom in (("npm", "npm"), ("npm/node_modules/abbrev", "abbrev"), ("npm/node_modules/@npmcli/arborist", "@npmcli/arborist"), ("npm/node_modules/abbrev/essai", "pas-un-paquet")):
                f = pathlib.Path(d, "node_modules", ou, "package.json")
                f.parent.mkdir(parents=True)
                f.write_text(json.dumps({"name": nom, "version": "1.2.3"}), encoding="utf-8")
            return c.npm(pathlib.Path(d, "node_modules"))

    def test_tout_y_est_une_fois(self):
        tout = c.inventaire(DEB + DEB + PYTHON + self.npm() + c.outils(NODE, LLAMA))
        refs = [x["bom-ref"] for x in tout["components"]]
        self.assertEqual(len(refs), len(set(refs)))
        for r in ("pkg:deb/ubuntu/g%2B%2B@4:13.2?arch=amd64&distro=ubuntu-24.04", "pkg:pypi/pyyaml@6.0.5", "pkg:pypi/typing-extensions@4.1", "pkg:npm/%40npmcli/arborist@1.2.3", "pkg:npm/abbrev@1.2.3", "pkg:github/nodejs/node@v26.15.1", "pkg:github/ggml-org/llama.cpp@b13638"):
            self.assertIn(r, refs)
        self.assertNotIn("pas-un-paquet", [x["name"] for x in tout["components"]])

    def test_ce_que_github_exige_pour_signer(self):
        """actions/attest ne reconnaît un inventaire que s'il porte ces trois champs ; sinon la signature échoue après la fusion."""
        tout = c.inventaire(DEB + PYTHON + self.npm() + c.outils(NODE, LLAMA))
        self.assertEqual((tout["bomFormat"], tout["specVersion"]), ("CycloneDX", "1.6"))
        self.assertTrue(re.fullmatch(r"urn:uuid:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", tout["serialNumber"]))

    def test_un_trou_arrete_tout(self):
        for manque in (DEB + self.npm() + c.outils(NODE, LLAMA), DEB + PYTHON + c.outils(NODE, LLAMA), DEB + PYTHON + self.npm()):
            with self.assertRaises(SystemExit):
                c.inventaire(manque)
        for node, llama in ((NODE, "version inconnue"), ("", LLAMA)):
            with self.assertRaises(SystemExit):
                c.outils(node, llama)


if __name__ == "__main__":
    unittest.main()
