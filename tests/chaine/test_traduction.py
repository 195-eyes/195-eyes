"""Les contrôles d'un titre traduit. Tous les titres sont inventés."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
from traduction import controles, nombres  # noqa: E402
from tri import juge1  # noqa: E402

BONS = [
    ("Le port de Rochelune rouvre après 12 jours de grève", "fr", "Rochelune port reopens after 12 days of strike", "en"),
    ("政府、道路に5億円を投じる", "ja", "Le gouvernement consacre 500 millions de yens aux routes", "fr"),
    ("政府12月に選挙を行う", "ja", "Le gouvernement organise des élections en décembre", "fr"),
    ("Правительство выделит 1,2 миллиарда рублей на мосты", "ru", "La administración destinará 1.200 millones de rublos a los puentes", "es"),
    ("Regierung investiert 3,5 Milliarden Euro in Schulen", "de", "Government invests 3.5 billion euros in schools", "en"),
    ("الحكومة تخصص ٢٥ مليون دولار للمستشفيات", "ar", "O governo destina 25 milhões de dólares aos hospitais", "pt"),
    ("Dos ministros dimiten en una semana", "es", "Two ministers resign in one week", "en"),
    ("सरकार ने सड़कों के लिए 200 करोड़ रुपये दिए", "hi", "Le gouvernement accorde 2 milliards de roupies aux routes", "fr"),
    ("Volby se budou konat 14.11.2027", "cs", "Les élections auront lieu le 14 novembre 2027", "fr"),
    ("La inflación baja al 4,5 % en junio", "es", "Die Inflation sinkt im Juni auf 4,5 Prozent", "de"),
    ("El siglo XXI empieza en el puerto", "es", "The 21st century starts at the port", "en"),
    ("Un total de 12.300 hogares sin luz", "es", "12,300 homes without power", "en"),
    ("Khởi công 7 cây cầu mới ở miền trung", "vi", "بدء بناء سبعة جسور جديدة في وسط البلاد", "ar"),
    ("Výstava potrvá do 16. 12. 2026", "sk", "L’exposition dure jusqu’au 16 décembre 2026", "fr"),
    ("V meste pribudne sto stromov", "sk", "Cent arbres de plus dans la ville", "fr"),
    ("नई सड़क पर 10 हजार पेड़", "hi", "Dez mil árvores na nova estrada", "pt"),
    ("Twenty-five villages lose water supply", "en", "25 villages privés d’eau", "fr"),
    ("Rekordjahr: Der Hafen verdient Milliarden", "de", "Año récord: el puerto gana miles de millones", "es"),
    ("Valmer verhängt eine Millionenbusse", "de", "Valmer inflige une amende de plusieurs millions", "fr"),
    ("港口千亿美元市场大跌", "zh", "Plunge in the port's market worth hundreds of billions of dollars", "en"),
    ("Глава порта: с „Валмер Строй“ договориться не удалось", "ru", "Port head: no deal reached with Valmer Stroy", "en"),
    ("Drei Monate, die die Stadt veränderten", "de", "Three months that changed the city", "en"),
    ("南非总统访问港口", "zh", "Le président sud-africain visite le port", "fr"),
    ("货船在港口附近沉没，未成年人获救", "zh", "Un cargo coule près du port, des mineurs secourus", "fr"),
    ("불가리아 의회, 예산안 통과", "ko", "Le parlement bulgare adopte le budget", "fr"),
    ("不正会計で社長が辞任", "ja", "Le président démissionne pour fraude comptable", "fr"),
    ("Hãng hàng không mở đường bay mới", "vi", "Une compagnie aérienne ouvre une nouvelle ligne", "fr"),
    ("هجوم بطائرة بدون طيار على الميناء", "ar", "Drone attack on the port", "en"),
    ("Drone attack on the port", "en", "هجوم بطائرة بدون طيار على الميناء", "ar"),
    ("Le Pas-de-Calais ouvre un centre pour les sans-abri", "fr", "Northern France opens a centre for homeless people", "en"),
    ("Port no longer safe, minister says", "en", "Le port n’est plus sûr, selon le ministre", "fr"),
    ("O porto está mais cheio do que nunca", "pt", "The port is fuller than ever", "en"),
    ("Sin embargo, el puerto abre", "es", "However, the port opens", "en"),
    ("The port is busier than ever", "en", "Le port est plus que jamais occupé", "fr"),
    ("The 21st century starts at the port", "en", "Le XXIe siècle commence au port", "fr"),
    ("250 boats leave the port", "en", "Zweihundertfünfzig Boote verlassen den Hafen", "de"),
    ("71 boats leave the port", "en", "Soixante et onze bateaux quittent le port", "fr"),
    ("100 000 bateaux au port", "fr", "مئة ألف قارب في الميناء", "ar"),
    ("Le maire n’a pas accepté l’accord", "fr", "The mayor rejected the deal", "en"),
    ("The mayor failed to stop the project", "en", "Le maire n’a pas réussi à arrêter le projet", "fr"),
    ("Turyści nie żyją po burzy", "pl", "Turistas mueren tras la tormenta", "es"),
    ("Port signs $5bn deal", "en", "Le port signe un accord de 5 milliards de dollars", "fr"),
    ("港口收入增长百分之五", "zh", "Les revenus du port augmentent de 5 %", "fr"),
    ("Le port est interdit aux moins de 13 ans", "fr", "يحظر الميناء على من هم دون سن 13 عاما", "ar"),
    ("Le maire : « nous nous retirons du projet de pont »", "fr", "Der Bürgermeister: „Wir ziehen uns aus dem Brückenprojekt zurück“", "de"),
]
MAUVAIS = [
    ("Le port de Rochelune rouvre après 12 jours de grève", "fr", "Rochelune port reopens after 21 days of strike", "en", "perdu"),
    ("政府、道路に5億円を投じる", "ja", "Le gouvernement consacre 5 millions de yens aux routes", "fr", "perdu"),
    ("Regierung investiert 3,5 Milliarden Euro in Schulen", "de", "Government invests 3.5 million euros in schools", "en", "perdu"),
    ("सरकार ने सड़कों के लिए 200 करोड़ रुपये दिए", "hi", "Le gouvernement accorde 200 millions de roupies aux routes", "fr", "perdu"),
    ("Chi gần 1,85 tỷ đồng xây cầu", "vi", "Nearly 1.85 million dong spent on a bridge", "en", "perdu"),
    ("Ministri piatich krajín sa stretnú na hrade", "sk", "Les ministres de quatre pays se réunissent au château", "fr", "lettres"),
    ("Dos ministros dimiten en una semana", "es", "Three ministers resign in one week", "en", "lettres"),
    ("La inflación baja al 4,5 % en junio", "es", "Die Inflation sinkt im Juni auf 4,5", "de", "pour cent"),
    ("Le maire promet des écoles neuves", "fr", "The mayor promises 9 schools", "en", "inventé"),
    ("Le port de Rochelune rouvre lundi matin", "fr", "Le port de Rochelune rouvre lundi matin", "en", "langue"),
    ("Le port de Rochelune rouvre lundi matin", "fr", "ميناء روشلون يفتح", "de", "langue"),
    ("Le port de Rochelune rouvre lundi matin", "fr", "Translation: The port of Rochelune reopens on Monday morning", "en", "commente"),
    ("Le port rouvre", "fr", "The port of the city reopens after a long strike by the dock workers and the whole country is relieved today", "en", "longueur"),
    ("Le port de Rochelune rouvre lundi matin", "fr", "The port port port of Rochelune reopens on Monday", "en", "répétition"),
    ("Le port de Rochelune rouvre lundi matin", "fr", "", "en", "vide"),
    ("Le port de Rochelune rouvre lundi matin", "fr", "The port of Rochelune (reopens on Monday", "en", "parenthèse"),
    ("Valmer bestreitet Schäden am Hafen", "de", "Valmer nie nie des dégâts au port", "fr", "répétition"),
    ("港口千亿美元市场大跌", "zh", "Mercado portuário de trilhões de dólares despenca", "pt", "grandeur"),
    ("Le maire promet des millions", "fr", "The mayor promises billions", "en", "grandeur"),
    ("Le gouvernement ne fermera pas le port", "fr", "The government will close the port", "en", "négation perdue"),
    ("세 척의 배가 항구를 떠났다", "ko", "Cinq bateaux quittent le port", "fr", "lettres"),
    ("정부는 항구를 닫지 않는다", "ko", "Le gouvernement ferme le port", "fr", "négation perdue"),
    ("政府は港を閉鎖しない", "ja", "Le gouvernement ferme le port", "fr", "négation perdue"),
    ("政府不会关闭港口", "zh", "Le gouvernement fermera le port", "fr", "négation perdue"),
    ("Правительство не закроет порт", "ru", "Die Regierung schließt den Hafen", "de", "négation perdue"),
    ("لن تغلق الحكومة الميناء", "ar", "O governo fechará o porto", "pt", "négation perdue"),
    ("Port no longer safe, minister says", "en", "Le port est sûr, selon le ministre", "fr", "négation perdue"),
    ("The port will reopen on Monday", "en", "Le port ne rouvrira pas lundi", "fr", "négation inventée"),
    ("Dreizehn Boote im Hafen", "de", "Trois bateaux au port", "fr", "lettres"),
    ("五人离开港口", "zh", "Trois personnes quittent le port", "fr", "lettres"),
    ("Two boats leave the port", "en", "Deux cents bateaux quittent le port", "fr", "lettres"),
    ("Thirty-four boats leave the port", "en", "Quatre-vingt-dix bateaux quittent le port", "fr", "lettres"),
    ("Port signs $5m deal", "en", "Le port signe un accord de 5 dollars", "fr", "perdu"),
    ("Le port rouvre lundi matin", "fr", "الميناء \u202eيفتح أبوابه صباح الاثنين", "ar", "caché"),
    ("Le port rouvre lundi matin", "fr", "The port <b>reopens</b> on Monday morning", "en", "commente"),
    ("Le port de Rochelune rouvre lundi matin", "fr", "Port", "en", "longueur"),
    ("Le port de Rochelune rouvre lundi matin", "fr", "The port of Rochelune reopens on Mondaй", "en", "langue"),
    ("Le port de Rochelune rouvre lundi matin", "fr", "The port reopens on Monday, the port reopens on Monday, the port reopens on Monday", "en", "répétition"),
    ("A cidade pecha a ponte vella durante o inverno", "gl", "A cidade pecha a ponte vella durante o inverno", "pt", "pas traduit"),
    ("Le port gagne de l’argent", "fr", "The port earns 5% more", "en", "pour cent"),
    ("«Die Menschen in Valmer brauchen eine Brücke»", "de", "La gente en Valmer necesita un puente", "es", "citation"),
]


class Controles(unittest.TestCase):
    def test_bonnes_traductions(self):
        for o, l, t, v in BONS:
            with self.subTest(t):
                self.assertEqual(controles.refus(o, l, t, v), [])

    def test_mauvaises_traductions(self):
        for o, l, t, v, raison in MAUVAIS:
            with self.subTest(t):
                self.assertTrue(any(raison in r for r in controles.refus(o, l, t, v)), controles.refus(o, l, t, v))


class Nombres(unittest.TestCase):
    def valeurs(self, texte, l):
        return [sorted(x / 1000 for x in n.valeurs) for n in nombres.lire(texte, l)]

    def test_lire(self):
        self.assertEqual(self.valeurs("1.234,56 euros", "de"), [[1234.56]])
        self.assertEqual(self.valeurs("1.200 euros", "es"), [[1.2, 1200]])
        self.assertEqual(self.valeurs("10 000 euros", "fr"), [[10000]])
        self.assertEqual(self.valeurs("de 2026 à 2027", "fr"), [[2026], [2027]])
        self.assertEqual(self.valeurs("3万人", "ja"), [[30000]])
        self.assertEqual(self.valeurs("vingt-cinq ports", "fr"), [[25]])
        self.assertEqual(self.valeurs("5 miljoonan euron laina", "fi"), [[5_000_000]])

    def test_lire_en_lettres(self):
        for t, l, n in (("Dreizehn Boote", "de", 13), ("fünfundzwanzig Boote", "de", 25), ("Beim dritten Versuch", "de", 3), ("quatre-vingt-dix bateaux", "fr", 90), ("deux cents bateaux", "fr", 200),
                        ("vingt et un bateaux", "fr", 21), ("trente-quatre bateaux", "fr", 34), ("Thirty-four boats", "en", 34), ("veintitrés barcos", "es", 23), ("trezentos mil barcos", "pt", 300_000),
                        ("五人离开", "zh", 5), ("二十三人", "zh", 23), ("五万人", "zh", 50_000), ("第十二天", "zh", 12), ("百分之五", "zh", 5), ("दो नावें", "hi", 2), ("तीन नावें", "hi", 3),
                        ("ثلاثة عشر قاربا", "ar", 13), ("خمسة وعشرين قاربا", "ar", 25), ("ملياري دولار", "ar", 2_000_000_000), ("مليونين", "ar", 2_000_000), ("ثلاثة ملايين", "ar", 3_000_000), ("اليوم الثاني عشر", "ar", 12)):
            with self.subTest(t):
                self.assertEqual(self.valeurs(t, l), [[n]])
        self.assertEqual(self.valeurs("三星发布新手机", "zh"), [])  # le nom d'une entreprise

    def test_deux_traductions_disent_le_meme_nombre(self):
        self.assertTrue(nombres.desaccord("Trois bateaux au port", "Treize bateaux au port", "fr"))
        self.assertFalse(nombres.desaccord("Trois bateaux au port", "3 bateaux au port", "fr"))
        self.assertFalse(nombres.desaccord("O porto reabre na segunda-feira", "O porto reabre segunda", "pt"))
        self.assertFalse(nombres.desaccord("Un port neuf à Valmer", "Un nouveau port à Valmer", "fr"))
        self.assertTrue(nombres.desaccord("12 bateaux au port", "Des bateaux au port", "fr"))
        self.assertFalse(nombres.desaccord("Un bateau au port", "Le bateau est au port", "fr"))

    def test_un_mois_peut_s_ecrire_en_lettres(self):
        for t, l in (("7 月 5 日开会", "zh"), ("12 월 3일 회의", "ko")):
            self.assertEqual([n.mois for n in nombres.lire(t, l)], [True, False])
        self.assertEqual(nombres.ecarts("7 月 5 日开会", "zh", "Réunion le 5 juillet", "fr"), [])

    def test_abreviation_possible(self):
        """« 5m » est peut-être cinq mètres ; « $5m », non."""
        self.assertEqual(self.valeurs("5m wave", "en"), [[5, 5_000_000]])
        for t in ("$5B deal", "€5bn deal", "Rs 5 bn deal"):
            self.assertEqual(self.valeurs(t, "en"), [[5_000_000_000]])

    def test_entree_enorme(self):
        nombres.lire("9" * 5000 + " " + "1," * 3000, "fr")


class Pays(unittest.TestCase):
    """Les pays nommés sont les mêmes des deux côtés. Titres inventés, fautes vues dans de vraies traductions."""

    @classmethod
    def setUpClass(cls):
        cls.juge = juge1.Juge()

    def test_un_pays_change_ou_disparait(self):
        for o, l, t, v, raison in (
            ("Crnogorski predsjednik putuje u Hrvatsku", "hr", "El presidente de Croacia viaja a Croacia", "es", "pays perdu : ME"),
            ("Bezárják Csádban a nagykövetséget", "hu", "Die Botschaft in Tschechien wird geschlossen", "de", "pays inventé : CZ"),
            ("JAV aprobavo naują tyrimą", "lt", "Se aprobó una nueva prueba", "es", "pays perdu : US"),
        ):
            with self.subTest(t):
                self.assertIn(raison, controles.refus(o, l, t, v, self.juge))

    def test_un_mot_de_l_autre_langue_ou_un_sigle_devine(self):
        for o, l, t, v, raison in (("Le parti du port gagne", "fr", "Die Partei PDRV-XK gewinnt im Hafen", "de", "sigle deviné"),
                                   ("Bezárják Csádban a nagykövetséget", "hu", "Die Botschaft in Csádban wird geschlossen", "de", "pays resté dans l'autre langue")):
            with self.subTest(t):
                self.assertIn(raison, controles.refus(o, l, t, v, self.juge))

    def test_un_mot_a_plusieurs_sens_ne_suffit_pas(self):
        for o, l, t, v in (("Дома на улице Мира", "ru", "Des maisons dans la rue Mira", "fr"), ("Vestir um casaco grosso no inverno", "pt", "Llevar un abrigo grueso en invierno", "es"),
                           ("미 상원, 中 칩 수출 통제안 AI 통과", "ko", "US Senate passes China AI chip export controls", "en")):
            with self.subTest(o):
                self.assertEqual([x for x in controles.refus(o, l, t, v, self.juge) if x.startswith("pays")], [])


if __name__ == "__main__":
    unittest.main()
