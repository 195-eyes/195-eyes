"""La veille, avec de fausses réponses."""
import contextlib
import datetime
import io
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
import veille  # noqa: E402

T = datetime.datetime(2027, 12, 1, 6, tzinfo=datetime.UTC)


def monde(horloge="2027-12-01T03:00:00Z", heure="2027-12-01T03:00Z", fin="2028-12-31T00:09:55Z", muet=()):
    def lire(url, tetes=None):
        if any(m in url for m in muet):
            raise OSError("muet")
        if "github" in url:
            return {"workflow_runs": [{"created_at": "2027-12-01T05:00:00Z", "triggering_actor": {"login": "github-actions[bot]"}}, {"created_at": horloge, "triggering_actor": {"login": veille.HORLOGE}}]}
        return {"events": [{"eventAction": "registration", "eventDate": "2026-12-31T00:09:55Z"}, {"eventAction": "expiration", "eventDate": fin}]} if "rdap" in url else {"heure": heure}
    return veille.regarder(T, lire)


class Veille(unittest.TestCase):
    def test_ce_qui_est_casse_se_voit(self):
        bien = {"horloge": False, "retard": False, "site": False, "domaine": False}
        self.assertEqual(monde(), bien)
        for plus, attendu in (({"horloge": "2027-11-29T03:00:00Z"}, {"horloge": True}), ({"heure": "2027-11-30T05:00Z"}, {"retard": True}), ({"fin": "2027-12-20T00:09:55Z"}, {"domaine": True}),
                              ({"muet": ("etat.json",)}, {"site": True, "retard": None}), ({"muet": ("github", "rdap")}, {"horloge": None, "domaine": None})):
            with self.subTest(plus):
                self.assertEqual(monde(**plus), bien | attendu)

    def test_une_panne_un_seul_message(self):
        envois, alertes = [], {}
        casse, bien, inconnu = {"site": True}, {"site": False}, {"site": None}
        for etat in (casse, casse, inconnu, casse, bien, casse):
            alertes = veille.suivre(etat, alertes, T, lambda *m: envois.append(m))
        self.assertEqual((len(envois), alertes), (2, {"site": "2027-12-01"}))

    def test_un_envoi_rate_se_reessaie(self):
        def refuse(*_):
            raise OSError
        with contextlib.redirect_stdout(io.StringIO()) as dit:
            self.assertEqual(veille.suivre({"site": True}, {}, T, refuse), {})
        self.assertNotIn("parti : ", dit.getvalue())  # l'essai de l'alerte compte ce mot

    def test_les_messages(self):
        for p in veille.MOTS:
            sujet, texte = veille.message(p)
            self.assertEqual(texte.count("\n\n"), 4)
            self.assertNotRegex(sujet + texte, r"@|https?:|token|secret|C:\\|—|!")

    def test_l_essai_dit_que_c_en_est_un(self):
        with mock.patch.dict("os.environ", {"ESSAI": "1"}):
            sujet, texte = veille.message("site")
        self.assertTrue(sujet.startswith("Essai. ") and texte.startswith("Ceci est un essai"))
        self.assertTrue(texte.endswith(veille.message("site")[1]))

    def test_l_essai_n_envoie_jamais_une_vraie_panne(self):
        """L'horloge est vraiment morte ce jour-là : son message ne part pas avec le mot « essai »."""
        vus, monde_casse = [], {"site": True, "horloge": True, "domaine": None}
        with tempfile.TemporaryDirectory() as d:
            for essai in ({"ESSAI": "1"}, {"ESSAI": ""}):
                with mock.patch.dict("os.environ", essai), mock.patch.object(sys, "argv", ["veille.py", str(pathlib.Path(d, "alertes.json"))]), contextlib.redirect_stdout(io.StringIO()), \
                        mock.patch.object(veille, "regarder", lambda *_, **__: dict(monde_casse)), mock.patch.object(veille, "suivre", lambda etat, *_: vus.append(etat) or {}):
                    veille.principal()
        self.assertEqual(vus, [{"site": True}, monde_casse])


if __name__ == "__main__":
    unittest.main()
