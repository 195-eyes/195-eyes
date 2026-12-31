"""Deviner la langue d'un titre, et choisir entre ce que le flux annonce et ce que le registre sait."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
from traduction import langue  # noqa: E402


class Langue(unittest.TestCase):
    def test_deviner(self):
        for t, l in (("Le gouvernement présente sa réforme des écoles", "fr"), ("The government presents its school reform", "en"), ("El gobierno presenta su reforma de las escuelas", "es"),
                     ("O governo apresenta a sua reforma das escolas", "pt"), ("Die Regierung stellt ihre Schulreform vor", "de"), ("الحكومة تعرض إصلاح المدارس", "ar")):
            self.assertEqual(langue.deviner(t), l)
            self.assertTrue(langue.est(t, l))
        self.assertFalse(langue.est("Правительство представляет реформу школ", "fr"))
        self.assertEqual(langue.deviner("12 345"), "")

    def test_les_lettres_disent_ce_qui_est_possible(self):
        for t, oui, non in (("Влада представља реформу", "sr ru", "hr ar"), ("Vlada predstavlja reformu", "sr hr sl", "ru bg"), ("السلطات", "ar fa ur", "he fr"), ("政府公布改革方案", "zh ja", "ru fr"), ("정부 개혁안 발표", "ko", "zh ja"), ("12 345", "", "fr ar")):
            for l in oui.split():
                self.assertTrue(langue.possible(l, t), (t, l))
            for l in non.split():
                self.assertFalse(langue.possible(l, t), (t, l))

    def test_dans_le_doute_rien(self):
        t = "Правительство представляет реформу"
        self.assertEqual(langue.du_titre(t, "en", ("kk", "ru")), "")
        self.assertEqual(langue.du_titre(t, "ru", ("kk", "ru")), "ru")
        self.assertEqual(langue.du_titre("12 345", "fr", ("fr",)), "")


if __name__ == "__main__":
    unittest.main()
