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
        for t, annonce, connues in (("12 345", "fr", ("fr",)), ("Портал Лагора", "en", ("bg", "ru")), ("ᠲᠡᠮᠡᠭᠡᠨ", "en", ("en",))):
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

    def test_le_registre_se_trompe_ou_ne_sait_pas_tout(self):
        """Une langue sœur, ou une langue que notre table connaît mal : jamais la mauvaise étiquette."""
        for t, annonce, connues, permis in (
                ("Үкімет мектеп реформасын таныстырды, депутаттар қолдады", "ru", ("ru",), {"", "kk"}), ("Уряд представив реформу шкіл, депутати її підтримали", "ru", ("ru",), {"", "uk"}),
                ("Правителството представи реформа на училищата в страната", "ru", ("ru",), {"", "bg"}), ("Урад прадставіў рэформу школ, дэпутаты яе падтрымалі", "ru", ("ru",), {"", "be"}),
                ("Ҳукумат мактаблар ислоҳотини тақдим этди, депутатлар қўллади", "ru", ("ru",), {"", "uz"}), ("دولت برنامه اصلاح مدارس را به مجلس پيشنهاد كرد", "ar", ("ar",), {"", "fa"}),
                ("Inilahad ng pamahalaan ang reporma ng mga paaralan sa kongreso", "id", ("id",), {"", "tl"}), ("Governo de Valmer apresenta reforma das escolas ao parlamento", "es", ("es",), {"", "pt"}),
                ("Serikali yawasilisha mageuzi ya shule bungeni leo asubuhi", "en", ("en",), {"", "sw"}), ("Rialtas Valmer a chur athchóiriú na scoileanna i láthair", "en", ("en",), {"", "ga"}),
                ("Gwamnati ta gabatar da gyaran makarantu ga majalisa a yau", "en", ("en",), {"", "ha"}), ("Regeringen lägger fram sin skolreform för riksdagen i dag", "en", ("en",), {"", "sv"})):
            with self.subTest(t):
                self.assertIn(langue.du_titre(t, annonce, connues), permis)

    def test_deux_ecritures_dans_un_titre(self):
        self.assertEqual(langue.du_titre("ప్రభుత్వం పథకం - Valmer Daily News | Telugu News Latest Telugu News", "en", ("en",)), "")

    def test_un_journal_en_langues_soeurs(self):
        t = "Vlada predstavlja reformu škola pred parlamentom"
        self.assertEqual((langue.du_titre(t, "bs", ("bs", "hr", "sr")), langue.du_titre(t, "hr", ("hr",))), ("bs", "hr"))

    def test_un_journal_qui_ecrit_aussi_dans_une_langue_rare(self):
        """Notre table ne connaît pas le tsonga : l'anglais et le portugais clairs passent quand même."""
        connues = ("en", "ny", "pt", "ts")
        self.assertEqual(langue.du_titre("The government presents its new school reform to the parliament", "en", connues), "en")
        self.assertEqual(langue.du_titre("Governo apresenta a sua reforma das escolas ao parlamento", "en", connues), "pt")
        self.assertEqual(langue.du_titre("Mfumo wu humesa nawu wa swikolo eka palamende namuntlha", "en", ("en", "ts")), "")

    def test_une_langue_que_notre_table_ignore_ne_prend_pas_le_nom_de_sa_voisine(self):
        """Le papiamento ressemble à l'espagnol, les créoles au français."""
        for t, annonce, connues in (("Gobierno ta anuncia plan nobo pa scolnan", "pap", ("en", "es")), ("Gobierno ta anuncia plan nobo pa scolnan", "en", ("en", "es")), ("Gouvènman an prezante refòm lekòl yo nan palman an", "fr", ("fr",)),
                                    ("Gouvernman prezant so reform bann lekol dan parlman ek enn budget", "en", ("en", "fr")), ("Mfumo wu humesa nawu wa swikolo eka palamende", "ts", ("ts", "en")), ("Premye minis la bay demisyon li", "fr", ("fr", "ht")),
                                    ("Ame etɔ̃ ku le ʋufɔku aɖe me le Valmer", "fr", ("ee", "fr")), ("La policía detién a dos sospechosos na capital", "ast", ("es",))):
            with self.subTest(t + annonce):
                self.assertEqual(langue.du_titre(t, annonce, connues), "")

    def test_gdelt_se_trompe_de_langue(self):
        """Des titres américains notés « danois » : ni la langue du journal ni la traduction ne doivent le croire."""
        us, clair, court = ("en",), "The governor of Valmer presents her new school reform to the parliament", "Valmer needs schools, not roads"
        for t, dite, connues, pays, attendu in (
                (clair, "da", ("da",), us, "en"), (clair, "da", ("da", "en"), us, "en"), (court, "da", ("da",), us, "en"), (clair, "ur", ("ur",), ("ur", "en"), "en"),
                ("Regeringen fremlægger sin nye skolereform for Folketinget i dag", "da", ("da",), ("da",), "da"), ("Regeringen fremlægger sin nye skolereform for Folketinget", "da", (), us, "da"),
                ("El gobierno de Valmer presenta su reforma de las escuelas", "es", ("es",), ("es",), "es"), ("Noticias de Valmer", "es", (), ("es",), "es"),  # jamais « galicien » sur un titre court
                ("Vlada predstavlja reformu škola", "hr", ("de",), ("de",), "hr"), ("Le film « The Last Lighthouse of Valmer » ouvre le festival", "fr", ("fr",), ("fr",), "fr"),
                ("政府公布學校改革方案", "zh", (), ("zh",), "zh"), ("政府が学校の改革案を発表", "zh", (), ("zh",), "ja"), ("Mfumo wu humesa nawu", "ts", ("ts",), ("en",), "ts")):
            with self.subTest(t):
                self.assertEqual(langue.corriger(t, dite, connues, pays), attendu)

    def test_ce_que_le_flux_annonce_aide_un_titre_clair(self):
        """Personne ne connaît la langue du journal : il faut un écart de vingt, ou de dix si le flux l'annonce."""
        t = "Le gouvernement réforme"
        p = langue.poids(t)
        ecart = p["fr"] - max(v for l, v in p.items() if l != "fr")
        self.assertTrue(langue.ANNONCEE <= ecart < langue.SEULE, ecart)
        self.assertEqual((langue.du_titre(t, "fr", ("fa",)), langue.du_titre(t, "", ())), ("fr", ""))
        self.assertEqual(langue.du_titre("Storm warning", "en", ("fa",)), "")  # un écart de sept : « en » par défaut ne suffit pas

    def test_un_nom_de_site_dans_une_autre_ecriture(self):
        self.assertEqual(langue.du_titre("The government presents its reform to the parliament | Валмерские новости дня", "ru", ("ru",)), "")

    def test_une_langue_que_le_registre_ignore(self):
        en = "The government presents its new school reform to the parliament before the end of the year"
        self.assertEqual(langue.du_titre(en, "ar", ("ar", "fr")), "en")  # ni l'annonce ni le registre n'ont raison : le titre est clair
        self.assertEqual(langue.du_titre("រដ្ឋាភិបាលបង្ហាញកំណែទម្រង់សាលារៀន", "en", ()), "km")
        self.assertEqual(langue.du_titre("The Future of Valmer : รัฐบาลเสนอแผนปฏิรูปโรงเรียนใหม่", "th", ("th",)), "th")
        self.assertEqual(langue.du_titre("LE GOUVERNEMENT PRÉSENTE SA RÉFORME DES ÉCOLES", "en", ("fr",)), "fr")


if __name__ == "__main__":
    unittest.main()
