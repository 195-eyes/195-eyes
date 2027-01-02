"""Le passage d'une machine à l'autre : illisible sans la clé, et sans danger à l'ouverture."""
import contextlib
import io
import json
import os
import pathlib
import re
import shutil
import sys
import tarfile
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
from edition import passage  # noqa: E402

CLE = {"CLE_PASSAGE": "x" * 40, "GITHUB_REPOSITORY": "o/d", "JETON": "j"}


@unittest.skipUnless(shutil.which("openssl"), "openssl absent")
class Paquet(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = pathlib.Path(d.name)
        (self.d / "etat").mkdir()
        (self.d / "etat/a.json").write_text("un titre inventé", encoding="utf-8")
        p = mock.patch.dict(os.environ, CLE)
        p.start()
        self.addCleanup(p.stop)

    def test_aller_et_retour(self):
        p = passage.fermer([self.d / "etat"])
        self.assertNotIn("inventé".encode(), p)
        passage.ouvrir(p, self.d / "la")
        self.assertEqual((self.d / "la/etat/a.json").read_text(encoding="utf-8"), "un titre inventé")

    def test_une_autre_cle_ou_un_octet_change(self):
        p = passage.fermer([self.d / "etat"])
        with self.assertRaises(ValueError):
            passage.ouvrir(p[:-30] + bytes([p[-30] ^ 1]) + p[-29:], self.d / "la")
        with mock.patch.dict(os.environ, {"CLE_PASSAGE": "y" * 40}), self.assertRaises(ValueError):
            passage.ouvrir(p, self.d / "la")
        with mock.patch.dict(os.environ, {"CLE_PASSAGE": "courte"}), self.assertRaises(SystemExit):
            passage.fermer([self.d / "etat"])

    def test_rien_ne_sort_du_dossier(self):
        t = io.BytesIO()
        with tarfile.open(fileobj=t, mode="w:gz") as f:
            i = tarfile.TarInfo("../dehors.txt")
            i.size = 1
            f.addfile(i, io.BytesIO(b"x"))
        with self.assertRaises(tarfile.TarError):
            passage.ouvrir(passage.chiffrer(t.getvalue()), self.d / "la")
        self.assertFalse((self.d / "dehors.txt").exists())


class Reprendre(unittest.TestCase):
    def test_seulement_main_et_seulement_vivant(self):
        a = lambda i, b, d, e=False: {"id": i, "expired": e, "created_at": d, "workflow_run": {"head_branch": b}}  # noqa: E731
        liste = [a(1, "main", "2026-12-30"), a(2, "piege", "2026-12-31"), a(3, "main", "2026-12-31", True)]
        self.assertEqual(passage.dernier(liste)["id"], 1)
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("etat.clos", b"paquet")
        with mock.patch.dict(os.environ, CLE):
            self.assertEqual(passage.reprendre("etat", lambda u: z.getvalue() if u.endswith("/1/zip") else json.dumps({"artifacts": liste}).encode()), b"paquet")
            self.assertIsNone(passage.reprendre("etat", lambda u: b'{"artifacts": []}'))

    @unittest.skipUnless(shutil.which("openssl"), "openssl absent")
    def test_ce_qui_est_ferme_revient_a_sa_place(self):
        """Les lignes mêmes de la mise à jour : un dossier fermé par une étape, repris par la suivante, retrouve son chemin."""
        edition = (pathlib.Path(__file__).resolve().parents[2] / ".github/workflows/edition.yml").read_text(encoding="utf-8")
        reprises = re.findall(r"passage\.py reprendre (\S+) (\S+)", edition)
        self.assertEqual({n for _, n in reprises}, {"etat", "nouvelles"})
        for cible, nom in reprises:
            [dossier] = re.findall(rf"passage\.py fermer {nom}\.clos (\S+)", edition)
            with self.subTest(nom), tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, CLE):
                la = pathlib.Path(d)
                (la / "avant" / dossier).mkdir(parents=True)
                (la / "avant" / dossier / "a.json").write_text("{}", encoding="utf-8")
                paquet = passage.fermer([la / "avant" / dossier])
                with mock.patch.object(passage, "reprendre", lambda _, p=paquet: p), mock.patch.object(sys, "argv", ["passage.py", "reprendre", str(la / cible), nom]), contextlib.redirect_stdout(io.StringIO()):
                    passage.principal()
                self.assertTrue((la / dossier / "a.json").exists())

    def test_une_panne_n_efface_pas_la_memoire(self):
        """GitHub ne répond pas : plusieurs essais, puis l'étape échoue. Elle ne repart jamais de zéro pour une panne."""
        essais = []

        def panne(_):
            essais.append(1)
            raise passage.urllib.error.URLError("panne")
        with mock.patch.object(passage, "_une_fois", panne), mock.patch.object(passage.time, "sleep", lambda _: None), mock.patch.dict(os.environ, CLE | {"GITHUB_REPOSITORY": "a/b"}), \
                mock.patch.object(sys, "argv", ["passage.py", "reprendre", ".", "etat"]), self.assertRaises(SystemExit) as e:
            passage.principal()
        self.assertEqual((len(essais), "GitHub" in str(e.exception)), (5, True))

    def test_le_jeton_ne_suit_pas_le_renvoi(self):
        r = passage.urllib.request.Request("https://api.github.com/x", headers={"Authorization": "Bearer j"})
        suite = passage._SansJeton().redirect_request(r, None, 302, "", {}, "https://ailleurs.test/fichier")
        self.assertFalse(suite.has_header("Authorization"))


if __name__ == "__main__":
    unittest.main()
