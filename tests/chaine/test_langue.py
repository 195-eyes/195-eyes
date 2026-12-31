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
        for t, oui, non in (("Влада представља реформу", "sr", "ru hr ar"), ("Vlada predstavlja reformu", "sr hr sl", "ru bg"), ("السلطات", "ar fa ur", "he fr"), ("Уряд і школи", "uk", "ru bg be"), ("Урад прадставіў план", "be", "ru uk"), ("Школи и дороги", "ru uk", "be"), ("Үкімет жаңа жоспарын", "kk", "ru ky"), ("دولت برنامه‌ی تازه‌ای گفت", "fa", "ar"),
                            ("الحكومة الجديدة", "ar", "fa ur"), ("حکومت نے نیا منصوبہ", "ur", "ar fa"), ("政府公布改革方案", "zh ja", "ru fr"), ("정부 개혁안 발표", "ko", "zh ja"), ("12 345", "", "fr ar")):
            for l in oui.split():
                self.assertTrue(langue.possible(l, t), (t, l))
            for l in non.split():
                self.assertFalse(langue.possible(l, t), (t, l))

    def test_dans_le_doute_rien(self):
        for t, annonce, connues in (("12 345", "fr", ("fr",)), ("Школа и порт", "en", ("bg", "ru")), ("ᠲᠡᠮᠡᠭᠡᠨ", "en", ("en",))):
            with self.subTest(t):
                self.assertEqual(langue.du_titre(t, annonce, connues), "")

    def test_deux_langues_de_meme_ecriture(self):
        """Un journal en deux langues : les lettres propres à chacune décident, pas l'ordre du registre."""
        for t, annonce, connues, attendu in (
                ("Правительство представляет реформу школ", "be", ("be", "ru"), "ru"), ("Урад прадставіў рэформу школ краіны", "ru", ("be", "ru"), "be"), ("Правительство представляет реформу", "en", ("kk", "ru"), "ru"),
                ("Үкімет мектеп реформасын таныстырды", "ru", ("kk", "ru"), "kk"), ("Уряд представив реформу шкіл", "ru", ("ru",), ""), ("Уряд представив реформу шкіл", "uk", ("ru",), "uk"),
                ("دولت برنامه اصلاح مدارس را پیشنهاد کرد", "", ("ar", "en", "fa"), "fa"), ("الحكومة تعرض إصلاح المدارس", "", ("ar", "en", "fa"), "ar"),
                ("सरकारले विद्यालय सुधार योजना ल्यायो, बजेट मन्त्रालयबाट आउने", "en", ("hi", "ne"), "ne"), ("सरकार ने स्कूलों के सुधार की योजना पेश की", "en", ("hi", "ne"), "hi")):
            with self.subTest(t):
                self.assertEqual(langue.du_titre(t, annonce, connues), attendu)

    def test_une_langue_que_le_registre_ignore(self):
        en = "The government presents its school reform to the parliament"
        self.assertEqual(langue.du_titre(en, "ar", ("ar", "fr")), "en")  # ni l'annonce ni le registre n'ont raison : le titre est clair
        self.assertEqual(langue.du_titre("រដ្ឋាភិបាលបង្ហាញកំណែទម្រង់សាលារៀន", "en", ()), "km")
        self.assertEqual(langue.du_titre("The Future of Valmer : รัฐบาลเสนอแผนปฏิรูปโรงเรียนใหม่", "th", ("th",)), "th")
        self.assertEqual(langue.du_titre("LE GOUVERNEMENT PRÉSENTE SA RÉFORME DES ÉCOLES", "en", ("fr",)), "fr")


if __name__ == "__main__":
    unittest.main()
