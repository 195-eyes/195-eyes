"""Les exemples du propriétaire, mot pour mot, et un essai par règle du premier juge. Tous les titres sont inventés."""
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine" / "tri"))
import juge1  # noqa: E402

RACINE = pathlib.Path(__file__).resolve().parents[2]
JUGE = juge1.Juge()


def oui(titre, langue, resume=""):
    return {a.pays for a in JUGE.juger(titre, resume, langue) if a.oui}


def sans_doute(titre, langue, resume=""):
    """Les pays que le premier juge retient sans qu'aucun piège connu ne ressemble au titre."""
    return {a.pays for a in JUGE.juger(titre, resume, langue) if a.sur}


# « à part » n'est pas le travail du premier juge : il dit seulement que le pays est bien le bon.
OUI = [
    ("Paris renonce à sa réforme des hôpitaux", "fr", {"FR"}),
    ("Un tribunal français condamne un géant américain du Web", "fr", {"FR"}),
    ("L'Inde commande cent avions à un constructeur français", "fr", {"FR", "IN"}),
    ("Berlin, Paris et Varsovie signent un accord de défense", "fr", {"DE", "FR", "PL"}),
    ("Un cyclone menace La Réunion", "fr", {"FR"}),
    ("Niamey et Abuja rouvrent leur frontière", "fr", {"NE", "NG"}),
    ("Un séisme secoue Mindanao", "fr", {"PH"}),
    ("Wellington vote sa loi sur l'eau", "fr", {"NZ"}),
    ("Séoul convoque l'ambassadeur du Japon", "fr", {"KR", "JP"}),
    ("Le Brésil bat le Maroc en amical", "fr", {"BR", "MA"}),
]
NON = [
    ("L'Union européenne vote une loi sur les plages", "fr", "FR"),
    ("Georgia lawmakers approve new district map", "en", "GE"),
    ("Jordan scores forty as hosts win", "en", "JO"),
    ("Peru recheado para a ceia de Natal", "pt", "PE"),
    ("Mali princ u dečjem pozorištu", "sr", "ML"),
    ("Monaco di Baviera, apre la fiera", "it", "MC"),
    ("Victoria unveils flood plan", "en", "SC"),
    ("Une porcelaine de Chine vendue à Londres", "fr", "CN"),
    ("Le Congo suspend ses exportations de cobalt", "fr", "CD"),
    ("Le Congo suspend ses exportations de cobalt", "fr", "CG"),
]


class Exemples(unittest.TestCase):
    def test_vrais_oui(self):
        for t, l, attendus in OUI:
            with self.subTest(t):
                self.assertLessEqual(attendus, oui(t, l))

    def test_vrais_non(self):
        for t, l, pays in NON:
            with self.subTest(t):
                self.assertNotIn(pays, sans_doute(t, l))

    def test_un_nom_compose_se_decline_mot_par_mot(self):
        """Le même début ne suffit pas : « коридор » n'est pas « Корея », « korps » non plus."""
        vrais = [("Правительство Южной Кореи меняет закон", "ru", "KR"), ("Уряд Південної Кореї змінює закон", "uk", "KR"), ("Rząd Korei Północnej milczy", "pl", "KP"), ("Vláda Saúdské Arábie mlčí", "cs", "SA"),
                 ("Izbori u Bosni i Hercegovini", "hr", "BA"), ("Η κυβέρνηση της Νότιας Κορέας αλλάζει τον νόμο", "el", "KR"), ("Etelä-Koreassa äänestetään sunnuntaina", "fi", "KR"), ("Pietų Korėjos vyriausybė keičia įstatymą", "lt", "KR"),
                 ("Qeveria e Malit të Zi ndryshon ligjin", "sq", "ME"), ("Guvernul Coreei de Sud schimbă legea", "ro", "KR"), ("Die Regierung der Vereinigten Arabischen Emirate schweigt", "de", "AE"), ("Влада Црне Горе мења закон", "sr", "ME")]
        for t, l, pays in vrais:
            with self.subTest(t):
                self.assertIn(pays, oui(t, l))
        faux = [("Rząd Mali zmienia prawo", "pl", "MT"), ("Rząd Malezji zmienia prawo", "pl", "MT"), ("Rząd Malawi zmienia prawo", "pl", "MT"), ("Уряд Мальдівів змінює закон", "uk", "MT"), ("Norsk kor vant konkurransen", "no", "KP"),
                ("Norske korps spiller i helgen", "no", "KP"), ("Nooit korting op brood", "nl", "KP"), ("Южный коридор откроют весной", "ru", "KR"), ("Южный корпус школы закрыт", "ru", "KR"), ("Северный коридор откроют весной", "ru", "KP"),
                ("Οι θέσεις εργασίας κατά χώρα", "el", "NL"), ("Červená hora láká turisty", "cs", "ME"), ("Der Cabrio-Vertrieb wächst", "de", "CV"), ("Hafen: Port Villach wächst", "de", "VU")]
        for t, l, pays in faux:
            with self.subTest(t):
                self.assertNotIn(pays, oui(t, l))

    def test_le_resume_dit_lequel(self):
        titre = "Le Congo suspend ses exportations de cobalt"
        self.assertEqual(oui(titre, "fr", "Kinshasa veut faire monter les prix, dit le gouvernement de la RDC."), {"CD"})
        self.assertEqual(oui(titre, "fr", "La décision a été prise à Brazzaville."), {"CG"})


class Noms(unittest.TestCase):
    def test_noms_voisins(self):
        self.assertEqual(oui("Nigerii grozi susza", "pl"), {"NG"})
        self.assertEqual(oui("Guinea-Bissau votes on Sunday", "en"), {"GW"})
        self.assertEqual(oui("Papua New Guinea opens new port", "en"), {"PG"})
        self.assertEqual(oui("Dominican Republic raises minimum wage", "en"), {"DO"})

    def test_mot_partage_dans_toutes_les_ecritures(self):
        for t, l in (("الكونغو يوقف تصدير الكوبالت", "ar"), ("コンゴ、輸出停止", "ja"), ("刚果暂停钴出口", "zh"), ("Конго приостановило экспорт", "ru")):
            with self.subTest(t):
                self.assertFalse(oui(t, l) & {"CD", "CG"})

    def test_ecritures_sans_espace(self):
        self.assertIn("FR", oui("法国政府公布新预算", "zh"))
        self.assertIn("KR", oui("韓国の国会、予算案を可決", "ja"))

    def test_katakana_mot_entier(self):
        self.assertNotIn("ML", oui("マリンスポーツが人気", "ja"))
        self.assertIn("ML", oui("マリで新政権発足", "ja"))

    def test_deux_signes_ne_suffisent_pas(self):
        self.assertNotIn("UY", oui("中央銀行が利上げを決定", "ja"))

    def test_deux_signes_pesent_moitie(self):
        poids = {a.pays: a.poids for a in JUGE.juger("珀斯举行会议", "", "zh")}
        self.assertLess(poids["AU"], juge1.SEUIL)
        self.assertIn("AU", oui("澳大利亚珀斯举行会议", "zh"))

    def test_petits_mots_colles(self):
        self.assertIn("FR", oui("وفرنسا توقع اتفاقا جديدا", "ar"))
        self.assertIn("FR", oui("프랑스가 새 예산안을 발표했다", "ko"))

    def test_ecritures_indiennes(self):
        self.assertEqual(oui("चुनाव में देरी", "hi"), set())
        self.assertIn("CN", oui("चीन ने नया बजट पेश किया", "hi"))
        self.assertIn("FR", oui("ফ্রান্সের নতুন বাজেট", "bn"))

    def test_terminaisons_du_sud_de_l_asie(self):
        """« En Iran », « du Japon », « la Chine a » : chaque langue colle ses terminaisons au nom."""
        for t, l, p in (("ஈரானில் புதிய பாலம் திறப்பு", "ta", "IR"), ("ජපානයේ නව පාලමක්", "si", "JP"), ("पाकिस्तानच्या संसदेत नवा कायदा", "mr", "PK"), ("अमेरिकेत नवा कायदा", "mr", "US"),
                        ("પાકિસ્તાનમાં નવો કાયદો", "gu", "PK"), ("પાકિસ્તાને નવો કાયદો કર્યો", "gu", "PK"), ("चीनले नयाँ पुल खोल्यो", "ne", "CN"), ("ഇറാനിൽ പുതിയ പാലം", "ml", "IR"), ("ಚೀನಾದಲ್ಲಿ ಹೊಸ ಸೇತುವೆ", "kn", "CN")):
            with self.subTest(t):
                self.assertIn(p, oui(t, l))

    def test_noms_courts_dans_toutes_les_langues(self):
        """Wikidata donne « République populaire de Chine » ou « pays Ukraine » : la presse écrit le nom court."""
        for t, l, p in (("China's birth rate falls again", "en", "CN"), ("中国公布新预算", "zh", "CN"), ("韩国公布新预算", "zh", "KR"), ("中国、新予算を発表", "ja", "CN"), ("ยูเครนเปิดสะพานใหม่", "th", "UA"),
                        ("ယူကရိန်း တံတားသစ်ဖွင့်", "my", "UA"), ("Kanalinsel Jersey meldet Sturmschäden", "de", "JE"), ("ЮАР открыла новый мост", "ru", "ZA"), ("BVI premier opens new bridge", "en", "VG")):
            with self.subTest(t):
                self.assertIn(p, oui(t, l))
                self.assertEqual({p}, {a.pays for a in JUGE.juger(t, "", l) if a.oui})

    def test_tous_les_mots_d_un_nom_se_declinent(self):
        for t, l, p in (("Парламент Южного Судана принял бюджет", "ru", "SS"), ("Экономика Экваториальной Гвинеи растёт", "ru", "GQ"), ("Prezydent Korei Południowej jedzie do Tokio", "pl", "KR"),
                        ("Rząd Irlandii Północnej ogłosił budżet", "pl", "GB"), ("Vláda Nového Zélandu schválila zákon", "cs", "NZ"), ("Uuden-Seelannin hallitus erosi", "fi", "NZ")):
            with self.subTest(t):
                self.assertIn(p, sans_doute(t, l))
        # « Gouvernement d'Irlande » s'arrêterait au milieu d'un nom plus long.
        self.assertNotIn("IE", oui("Rząd Irlandii Północnej ogłosił budżet", "pl"))

    def test_chaque_cas_mene_au_bon_pays_jamais_au_voisin(self):
        """« Severním Irskem » est l'Irlande du Nord : décliné, le nom composé ne doit pas retomber sur l'Irlande."""
        for t, l, p, voisin in (
            ("Spor se Severním Irskem pokračuje", "cs", "GB", "IE"), ("У Северној Ирској расту цене", "sr", "GB", "IE"), ("Rząd Irlandii Północnej milczy", "pl", "GB", "IE"),
            ("Qeveria e Irlandës së Veriut hesht", "sq", "GB", "IE"), ("У Француској Полинезији расту цене", "sr", "PF", "FR"), ("Na Američkim Djevičanskim Otocima rastu cijene", "hr", "VI", "US"),
            ("V Jižním Súdánu rostou ceny", "cs", "SS", "SD"), ("Guvernul Sudanului de Sud tace", "ro", "SS", "SD"), ("У Екваторијалној Гвинеји расту цене", "sr", "GQ", "GN"),
            ("У Црној Гори расту цене", "sr", "ME", "GE"), ("Lõuna-Sudaanis tõusevad hinnad", "et", "SS", "CZ"), ("V Spojených štátoch rastú ceny", "sk", "US", "SK"),
            ("V Združenih državah Amerike rastejo cene", "sl", "US", "SI"), ("У Јужној Кореји расту цене", "sr", "KR", "KP"), ("У Северној Македонији расту цене", "sr", "MK", "GR"),
            ("Guvernul Regatului Unit tace", "ro", "GB", "RO"), ("W Timorze Wschodnim rosną ceny", "pl", "TL", "ID"), ("Etelä-Afrikassa hinnat nousevat", "fi", "ZA", "FI"),
            ("Yhdistyneessä kuningaskunnassa hinnat nousevat", "fi", "GB", "FI"), ("Dominikaani Vabariigis tõusevad hinnad", "et", "DO", "DM"),
            ("Հարավային Կորեայի կառավարությունը լռում է", "hy", "KR", "KP"), ("ამერიკის შეერთებულ შტატებში ფასები იზრდება", "ka", "US", "GE"),
        ):
            with self.subTest(t):
                self.assertIn(p, oui(t, l))
                self.assertNotIn(voisin, oui(t, l))
        self.assertNotIn("IE", oui("Guvernul Irlandei de Nord tace", "ro"))

    def test_un_nom_seul_se_decline_aussi(self):
        for t, l, p in (
            ("Бюджет Росії зростає", "uk", "RU"), ("Ціни в Польщі зростають", "uk", "PL"), ("Уряд Китаю мовчить", "uk", "CN"), ("Уряд Єгипту мовчить", "uk", "EG"),
            ("Власти Израиля молчат", "ru", "IL"), ("Экономика Кубы падает", "ru", "CU"), ("Президент Беларуси молчит", "ru", "BY"), ("Рим готовит новый налог", "ru", "IT"),
            ("Vlada Kube šuti", "hr", "CU"), ("Ceny w Polsce rosną", "pl", "PL"), ("Suomessa hinnat nousevat", "fi", "FI"), ("Turkin hallitus vaikenee", "fi", "TR"),
            ("Islannissa hinnat nousevat", "fi", "IS"), ("Vilniuje kyla kainos", "lt", "LT"), ("Өзбекстанда баға өсті", "kk", "UZ"), ("Türkiyədə qiymətlər artır", "az", "TR"),
            ("Verð hækkar á Ítalíu", "is", "IT"), ("Qeveria e Zvicrës hesht", "sq", "CH"),
        ):
            with self.subTest(t):
                self.assertIn(p, oui(t, l))
        self.assertNotIn("CU", oui("Кубок страны разыграют в мае", "ru"))

    def test_les_noms_que_la_presse_emploie(self):
        for t, l, p in (("Britain backs new rail plan", "en", {"GB"}), ("La Bosnie vote son budget", "fr", {"BA"}), ("Gli Usa alzano i dazi", "it", {"US"}), ("Der Kreml schweigt", "de", {"RU"}),
                        ("AS naikkan tarif baja", "id", {"US"}), ("미 상원, 예산안 통과", "ko", {"US"}), ("美 대통령, 러 방문", "ko", {"US", "RU"}), ("米大統領が訪中へ", "ja", {"US", "CN"}), ("以军空袭加沙", "zh", {"IL", "PS"})):
            with self.subTest(t):
                self.assertLessEqual(p, oui(t, l))

    def test_un_continent_n_est_pas_un_pays(self):
        for t, l in (("América Latina crece un dos por ciento", "es"), ("Страны Латинской Америки растут", "ru"), ("Kraje Ameryki Łacińskiej rosną", "pl"), ("Çmimet në Amerikën Latine rriten", "sq"), ("AS Roma menang atas tamu", "id")):
            with self.subTest(t):
                self.assertNotIn("US", oui(t, l))

    def test_un_signe_ne_se_prend_pas_dans_un_autre_mot(self):
        for t, l, p in (("25日米国市場は反発", "ja", "JP"), ("米ロサンゼルスで山火事", "ja", "RU"), ("完美方案公布", "zh", "US"), ("以军事手段解决问题", "zh", "IL")):
            with self.subTest(t):
                self.assertNotIn(p, oui(t, l))

    def test_un_saint_ou_un_etat_n_est_pas_un_pays(self):
        for t, l, p in (("Φωτιά στην Αγία Μαρίνα το πρωί", "el", "SM"), ("Εκκλησία του Αγίου Λουκά ανοίγει ξανά", "el", "LC"), ("Stan zjednoczony wokół sprawy", "pl", "US"), ("Spojený stát hledá prezidenta", "cs", "US"),
                        ("Свети Николай събра хиляди вярващи", "bg", "MK"), ("Blagdan Svetog Nikole slave pomorci", "hr", "MK"), ("Mode in Mailand wird teurer", "de", "IL"), ("Pháp luật về đất đai thay đổi", "vi", "FR")):
            with self.subTest(t):
                self.assertNotIn(p, oui(t, l))
        for t, l, p in (("Sveta Lucija donosi darove djeci", "hr", "LC"), ("Svatý Martin přijede na bílém koni", "cs", "SX"), ("Černé hory uhlí zmizí", "cs", "ME")):
            with self.subTest(t):
                self.assertNotIn(p, sans_doute(t, l))

    def test_toute_la_terminaison_peut_tomber(self):
        self.assertIn("SD", oui("Lietuva ir Sudano vyriausybė tarėsi", "lt"))
        self.assertIn("LB", sans_doute("Η κυβέρνηση του Λιβάνου παραιτήθηκε", "el"))

    def test_un_sigle_au_genitif(self):
        self.assertIn("US", sans_doute("USAs president besøker Oslo", "no"))
        self.assertNotIn("VI", oui("V.I. statue moved to the park", "en"))

    def test_un_mot_plus_long_avale_le_nom(self):
        """« 发展中国家 » (pays en développement) contient « 中国 » (Chine)."""
        for t, l, p in (("发展中国家呼吁减债", "zh", "CN"), ("中国地方で大雨", "ja", "CN"), ("内蒙古新增铁路", "zh", "MN")):
            with self.subTest(t):
                self.assertNotIn(p, oui(t, l))
        self.assertIn("MN", sans_doute("蒙古国通过新预算", "zh"))

    def test_une_forme_jamais_vue_ne_suffit_pas_seule(self):
        """« Sudano » est juste, mais nous ne l'avons jamais vu à côté d'un autre indice : il en faut un second."""
        self.assertNotIn("SD", sans_doute("Lietuva ir Sudano vyriausybė tarėsi", "lt"))
        self.assertIn("CN", sans_doute("Kiinan hallitus hyväksyi budjetin", "fi"))

    def test_un_nom_court_sans_espaces_n_est_jamais_sur(self):
        """En thaï, rien ne sépare les mots : un nom de quatre signes se trouve aussi au milieu d'un autre."""
        self.assertIn("LA", oui("ลาวเปิดสะพานใหม่", "th"))
        self.assertNotIn("LA", sans_doute("ลาวเปิดสะพานใหม่", "th"))
        for t, p in (("หนังสนุกเข้าฉายวันนี้", "GL"), ("ติดตั้งแผงโซลาร์บนหลังคา", "KR")):
            with self.subTest(t):
                self.assertNotIn(p, oui(t, "th"))

    def test_norvegien(self):
        self.assertIn("FR", oui("Frankrike vedtar nytt budsjett", "no"))

    def test_chypre(self):
        self.assertIn("CY", oui("Cypriot parliament passes budget", "en"))

    def test_sigles_en_capitales_seulement(self):
        self.assertIn("US", oui("US Senate passes budget", "en"))
        self.assertNotIn("US", oui("Join us for the holidays", "en"))
        self.assertNotIn("IT", oui("Ý kiến chuyên gia về giá vàng", "vi"))
        self.assertNotIn("US", oui("AS Roma menang atas tamu", "id"))


class Prudence(unittest.TestCase):
    def test_mots_ordinaires(self):
        for t, l, p in (("Man jailed for ten years", "en", "CI"), ("Sale of old school approved by council", "en", "MA"), ("Van crashes into shop window", "en", "TR"), ("South wind expected this weekend", "en", "CM"),
                        ("القطاع المالي يسجل نموا", "ar", "ML")):
            with self.subTest(t):
                self.assertNotIn(p, oui(t, l))

    def test_mots_trompeurs(self):
        """Des mots de tous les jours que d'autres langues lisent comme un pays, un habitant ou une capitale."""
        for t, l, p in (("Slik kan du finne billig strøm", "no", "FI"), ("Det finns hopp för skolan", "sv", "FI"), ("Beteg lett a tanár", "hu", "LV"), ("Levelet írt a tanár", "hu", "IE"), ("Hladina řek stoupá", "cs", "GR"),
                        ("Man aangehouden na inbraak", "nl", "IM"), ("Male suspect arrested after chase", "en", "MV"), ("Lima orang terluka di pasar", "id", "PE"), ("Viện nghiên cứu mở cửa", "vi", "AT"), ("Mỹ phẩm giả bị thu giữ", "vi", "US"),
                        ("Pháp luật mới về giao thông", "vi", "FR"), ("Ama ganha prémio de poesia", "pt", "JO"), ("Festa de São João enche a praça", "pt", "AG"), ("Vitória do time da casa", "pt", "SC"), ("مهرجان عربي للشعر", "ar", "QA"), ("चेक बाउंस मामले में फैसला", "hi", "CZ"),
                        ("Ο καιρός αλλάζει το βράδυ", "el", "EG"), ("بازار مالی کشور آرام شد", "fa", "ML"), ("Republika Srpska usvojila budžet", "sr", "RS")):
            with self.subTest(t):
                self.assertNotIn(p, oui(t, l))
        self.assertIn("BA", oui("Republika Srpska usvojila budžet", "sr"))

    def test_un_nom_plausible_mais_trompeur_reste_fragile(self):
        for t, l, p in (("Sofía gana el concurso", "es", "BG"), ("Vienne rénove son théâtre", "fr", "AT"), ("Granada estrena tranvía", "es", "GD"), ("Iren eröffnet neue Schule", "de", "IE"),
                        ("Mumbai opens new bridge", "en", "IN"), ("เปรูเปิดสะพานใหม่", "th", "PE")):
            with self.subTest(t):
                self.assertIn(p, oui(t, l))
                self.assertNotIn(p, sans_doute(t, l))

    def test_le_mot_ecrit_compte_autant_que_le_nom(self):
        """« Peste » (roumain : plus de) ressemble à une forme de « Pesta », ancien nom de Budapest."""
        for t, l, p in (("Peste 40 de școli se închid", "ro", "HU"), ("George câștigă premiul", "ro", "GE"), ("Hatte er recht?", "de", "AE"), ("Λουκέτο στην οδό Σοφίας", "el", "BG")):
            with self.subTest(t):
                self.assertNotIn(p, oui(t, l))
        for t, l, p in (("Economia Georgiei crește din nou", "ro", "GE"), ("Turgi hinnad tõusevad", "et", "TR"), ("เช็กราคาน้ำมันวันนี้", "th", "CZ"), ("Uma nova ponte abre em Salvador", "pt", "SV")):
            with self.subTest(t):
                self.assertNotIn(p, sans_doute(t, l))

    def test_une_banque_de_six_pays_n_est_pas_d_un_seul(self):
        self.assertNotIn("CF", oui("Bank of Central African States raises rates", "en"))

    def test_un_piege_ne_mord_pas_un_bout_de_mot(self):
        """« na » est un piège de la Namibie, mais « Namíbia » n'est pas « na »."""
        self.assertIn("NA", oui("Namíbia abre novo porto na costa", "pt"))
        self.assertIn("UA", oui("Ukraine and UK agree new London pact", "en"))

    def test_un_mot_vague_n_efface_pas_un_pays(self):
        self.assertIn("IR", oui("Irán responde a la Unión Europea", "es"))
        self.assertIn("TD", oui("Chad president said the border will reopen", "en"))

    def test_une_institution_dit_son_pays(self):
        """« Corte dei Conti » existe dans plusieurs pays ; « Banca di Corea » n'en a qu'un."""
        self.assertNotIn("FR", oui("La Corte dei Conti boccia il ponte", "it"))
        self.assertNotIn("KR", oui("Milli Məclis yeni qanunu qəbul etdi", "az"))
        self.assertIn("KR", oui("La Banca di Corea alza i tassi", "it"))
        self.assertNotIn("CH", oui("Die Bundesversammlung wählt den Präsidenten", "de"))
        self.assertNotIn("FR", oui("감사원, 예산 감사 착수", "ko"))
        self.assertNotIn("FI", oui("国家評議会、新議長を選出", "ja"))
        self.assertIn("DE", oui("Der Bundestag stimmt über das Gesetz ab", "de"))
        self.assertIn("IL", oui("クネセト、予算案を可決", "ja"))
        # Le Liechtenstein se sert de la banque suisse : le nom, partagé, ne doit pas cacher le mot « suisse ».
        self.assertIn("CH", oui("La Banque nationale suisse relève ses taux", "fr"))

    def test_les_etats_d_une_region_ne_sont_pas_les_etats_unis(self):
        for t, l in (("Les États de la région se réunissent", "fr"), ("Los Estados de la región se reúnen", "es"), ("Die Staaten der Region beraten", "de"), ("Штаты сотрудников сократили", "ru")):
            with self.subTest(t):
                self.assertNotIn("US", oui(t, l))
        self.assertIn("US", oui("Les États-Unis ouvrent un pont", "fr"))
        self.assertNotIn("CF", oui("Bank of Central African States raises key rate", "en"))

    def test_une_region_seule_pose_la_question_avec_un_doute(self):
        for t, l, p in (("Kerala votes on new fishing law", "en", "IN"), ("Inondations en Bavière : trois morts", "fr", "DE"), ("Cataluña aprueba los presupuestos", "es", "ES")):
            with self.subTest(t):
                self.assertIn(p, oui(t, l))
                self.assertNotIn(p, sans_doute(t, l))

    def test_la_justice_europeenne_n_est_pas_le_luxembourg(self):
        self.assertNotIn("LU", sans_doute("Gericht in Luxemburg kippt deutsche Abgabe", "de"))
        self.assertIn("LU", oui("Luxemburgs Regierung erhöht den Mindestlohn", "de"))

    def test_le_mot_pays_devant_le_nom(self):
        """La source écrit « pays Bulgarie » en thaï, la presse seulement « Bulgarie »."""
        self.assertIn("BG", oui("บัลกาเรียเปิดสะพานใหม่", "th"))

    def test_le_norvegien_a_deux_codes(self):
        self.assertIn("SE", oui("Ny bro i Sverige", "nb"))

    def test_une_ville_seule_n_est_jamais_sure(self):
        for t, p in (("Hamilton council approves budget", "BM"), ("Mary Smith wins local poetry prize", "TM"), ("Trinidad port strike ends", "BO")):
            with self.subTest(t):
                self.assertNotIn(p, sans_doute(t, "en"))

    def test_majuscule_exigee(self):
        self.assertNotIn("ML", oui("Un mali de dix points pour le club", "fr"))
        self.assertIn("ML", oui("MALI : LA JUNTE ANNONCE DES ELECTIONS", "fr"))

    def test_titre_en_capitales(self):
        self.assertIn("PK", oui("KARACHI PORT REOPENS AFTER STORM", "en"))
        self.assertNotIn("US", oui("AJAX VS FEYENOORD OPNIEUW UITGESTELD", "nl"))
        self.assertIn("US", oui("VS stemt over nieuwe begroting", "nl"))

    def test_jerusalem_ne_tranche_pas(self):
        for t, l in (("Jérusalem sous la neige pour la fête", "fr"), ("Heavy snow falls on Jerusalem", "en"), ("ثلوج كثيفة على القدس", "ar")):
            with self.subTest(t):
                self.assertFalse(oui(t, l) & {"IL", "PS"})

    def test_piege_avec_trait_d_union(self):
        self.assertNotIn("HT", oui("La basilique Saint-Marc de Venise ferme", "fr"))

    def test_un_mot_qui_garde_l_emporte(self):
        """« ecarte_si » et « garde_si » dans le même titre : le mot qui garde gagne, et le doute tombe."""
        j = object.__new__(juge1.Juge)
        j.vagues = set()
        j.pieges = {"GE": [{"mot": "georgia", "langues": {"en"}, "sens": "l'État américain", "ecarte": ["atlanta"], "garde": ["batumi"], "toujours": False}]}
        indice = [juge1.Indice("GE", "nom", "georgia", 0, 7, False)]
        self.assertEqual(j._pieges_vus("GE", juge1.Texte("Georgia team flies from Batumi to Atlanta", ""), "en", indice), ([], set()))
        self.assertEqual(j._pieges_vus("GE", juge1.Texte("Georgia team flies to Atlanta", ""), "en", indice), ([], {"georgia"}))
        self.assertEqual(j._pieges_vus("GE", juge1.Texte("Georgia team flies home", ""), "en", indice), ([("georgia", "l'État américain")], set()))

    def test_ecarte_et_garde(self):
        self.assertNotIn("GE", oui("Georgia governor visits Atlanta school", "en"))
        self.assertIn("GE", sans_doute("Georgia parliament meets in Tbilisi", "en"))

    def test_le_resume_seul_ne_suffit_pas(self):
        self.assertNotIn("PE", oui("Un accord commercial signé hier", "fr", "Le texte lie aussi le Pérou."))

    def test_un_nom_de_pays_n_est_pas_partage_avec_une_region(self):
        """Hong Kong est aussi une région de la Chine dans les listes : le nom garde tout son poids."""
        self.assertEqual({a.pays: a.poids for a in JUGE.juger("Hong Kong opens new port", "", "en")}, {"HK": 1.0})

    def test_le_nom_du_pays_passe_avant_la_region_voisine(self):
        self.assertNotIn("BE", oui("Le Luxembourg vote son budget", "fr"))
        self.assertIn("LU", oui("Le Luxembourg vote son budget", "fr"))


# Titres inventés par un relecteur neuf : la langue, le titre, les pays à trouver, et ceux dont le juge ne doit jamais être sûr (« * » : aucun).
RELECTURE = [
    ("zh", "中印尼领导人会晤", "ID", "IN"),
    ("zh", "其中美国商品占一半", "US", "CN"),
    ("zh", "家中印度客人", "IN", "CN"),
    ("zh", "台中美食节开幕", "", "*"),
    ("zh", "高中美术老师获奖", "", "*"),
    ("zh", "人民币对美元汇率上调", "", "US"),
    ("zh", "对美食的热爱不变", "", "*"),
    ("zh", "这道菜绝对美味", "", "*"),
    ("zh", "周末走访美食街", "", "*"),
    ("zh", "义乌方面回应商户投诉", "", "*"),
    ("zh", "国泰方面回应航班取消", "", "*"),
    ("zh", "新打印方式节省纸张", "", "*"),
    ("zh", "以军工企业为主的展览开幕", "", "*"),
    ("zh", "学生可以军训", "", "*"),
    ("zh", "周日方可入场", "", "*"),
    ("zh", "王美军当选市长", "", "*"),
    ("zh", "李英军出任局长", "", "*"),
    ("zh", "专访韩小树", "", "*"),
    ("zh", "中美外长通电话", "CN US", ""),
    ("zh", "俄乌继续谈判", "RU UA", ""),
    ("zh", "中俄签署能源协议", "CN RU", ""),
    ("zh", "巴以冲突持续", "IL PS", ""),
    ("zh", "黎以边境再起冲突", "IL LB", ""),
    ("zh", "驻美伊拉克大使辞职", "IQ", ""),
    ("zh", "在美以色列人集会", "IL", ""),
    ("zh", "美军空袭港口", "US", ""),
    ("zh", "中方回应关税", "CN", ""),
    ("zh", "外交部：中方坚决反对", "CN", ""),
    ("zh", "俄军称击落无人机", "RU", ""),
    ("ja", "金価格、前日比1.2%高", "", "*"),
    ("ja", "日比谷公園で花の市", "", "*"),
    ("ja", "日比野さんが受賞", "", "*"),
    ("ja", "久米株式会社が新製品", "", "*"),
    ("ja", "単独軍事行動を示唆", "", "*"),
    ("ja", "石英軍手を発売", "", "*"),
    ("ja", "米ウクライナ首脳が会談", "US UA", ""),
    ("ja", "米イスラエル首脳が会談", "US IL", ""),
    ("ja", "日米首脳が会談", "JP US", ""),
    ("ja", "米中貿易協議が再開", "US CN", ""),
    ("ja", "日中外相が会談", "JP CN", ""),
    ("ja", "28日、米軍が空爆", "US", ""),
    ("ru", "Газа хватит на всю зиму", "", "*"),
    ("ru", "ЗАПАСЫ ГАЗА ВЫРОСЛИ", "", "*"),
    ("ru", "В Газе открыли больницу", "PS", ""),
    ("uk", "Газу вистачить на всю зиму", "", "*"),
    ("bg", "Газа поскъпва", "", "*"),
    ("pl", "Gazy cieplarniane rosną", "", "*"),
    ("pl", "Gazu wystarczy do wiosny", "", "*"),
    ("lv", "Gāze kļūst dārgāka", "", "*"),
    ("lt", "Gazos kaina kyla", "", "*"),
    ("be", "Газу хопіць на зіму", "", "*"),
    ("hr", "Gaza i zavoji u ljekarnama", "", "*"),
    ("hr", "Napad na Gazu", "PS", ""),
    ("it", "Usa l'auto aziendale per andare in vacanza, licenziato", "", "*"),
    ("it", "Usa, il presidente firma la legge", "US", ""),
    ("it", "Negli Usa la legge passa", "US", ""),
    ("hu", "Választás Dél-Amerikában", "", "*"),
    ("nl", "Droogte in Zuid-Amerika", "", "*"),
    ("no", "Tørke i Sør-Amerika", "", "*"),
    ("da", "Tørke i Sydamerika", "", "*"),
    ("sq", "Zgjedhje në Amerikën Qendrore", "", "*"),
    ("sq", "Vendet e Amerikës Qendrore", "", "*"),
    ("bn", "দক্ষিণ আমেরিকায় খরা", "", "*"),
    ("te", "దక్షిణ అమెరికాలో కరువు", "", "*"),
    ("ml", "തെക്കേ അമേരിക്കയിൽ വരൾച്ച", "", "*"),
    ("kn", "ದಕ್ಷಿಣ ಅಮೆರಿಕದಲ್ಲಿ ಬರ", "", "*"),
    ("mr", "दक्षिण अमेरिकेत दुष्काळ", "", "*"),
    ("gu", "દક્ષિણ અમેરિકામાં દુકાળ", "", "*"),
    ("pa", "ਦੱਖਣੀ ਅਮਰੀਕਾ ਵਿੱਚ ਸੋਕਾ", "", "*"),
    ("ta", "தென் அமெரிக்காவில் வறட்சி", "", "*"),
    ("ur", "جنوبی امریکہ میں خشک سالی", "", "*"),
    ("ne", "दक्षिण अमेरिकामा खडेरी", "", "*"),
    ("th", "ภัยแล้งในอเมริกาใต้", "", "*"),
    ("tl", "Tagtuyot sa Timog Amerika", "", "*"),
    ("my", "တောင်အမေရိကတွင် မိုးခေါင်", "", "*"),
    ("km", "គ្រោះរាំងស្ងួតនៅអាមេរិកខាងត្បូង", "", "*"),
    ("lo", "ໄພແຫ້ງແລ້ງໃນອາເມລິກາໃຕ້", "", "*"),
    ("tr", "Güney Amerika'da kuraklık", "", "*"),
    ("az", "Cənubi Amerikada quraqlıq", "", "*"),
    ("uz", "Janubiy Amerikada qurgʻoqchilik", "", "*"),
    ("kk", "Оңтүстік Америкада құрғақшылық", "", "*"),
    ("ky", "Түштүк Америкада кургакчылык", "", "*"),
    ("hy", "Երաշտ Հարավային Ամերիկայում", "", "*"),
    ("ka", "გვალვა სამხრეთ ამერიკაში", "", "*"),
    ("fi", "Kuivuus Latinalaisessa Amerikassa", "", "*"),
    ("si", "දකුණු ඇමරිකාවේ නියඟය", "", "*"),
    ("am", "ድርቅ በደቡብ አሜሪካ", "", "*"),
    ("ko", "전통의 美 전시회", "", "*"),
    ("ko", "공원 북측 주차장 확장", "", "*"),
    ("ko", "佛 탄신일 행사", "", "*"),
    ("ko", "獨 무대 선보인다", "", "*"),
    ("ko", "한미 정상회담 개최", "KR US", ""),
    ("cs", "Vláda Severního Irska rezignovala", "GB", "IE"),
    ("cs", "Vláda Jižního Súdánu rezignovala", "SS", "SD"),
    ("cs", "Pomoc Jižnímu Súdánu dorazila", "SS", "SD"),
    ("cs", "Činy místo slov", "", "*"),
    ("cs", "Činu lituje", "", "*"),
    ("sk", "Činy, nie slová", "", "*"),
    ("ru", "Кубы и шары украсили парк", "", "*"),
    ("uk", "Куби та кулі прикрасили парк", "", "*"),
    ("ru", "Вены на ногах: что делать", "", "*"),
    ("pl", "Kubę czeka operacja", "", "*"),
    ("cs", "Kuby se vrátil", "", "*"),
    ("hr", "Kino otvara vrata", "", "CN"),
    ("pl", "Pali się las", "", "TD"),
    ("pl", "Sądy zawieszają pracę", "", "YE"),
    ("pl", "Logo miasta zmienione", "", "NE"),
    ("hr", "Pale cijene goriva", "", "TD"),
    ("ru", "Воры вынесли сейф", "", "AL"),
    ("ru", "Лиру поддержал центробанк", "", "UG"),
    ("uk", "Теми тижня", "", "GH"),
    ("sl", "Teme tedna", "", "GH"),
    ("lt", "Lukas pelnė taškus", "", "MT"),
    ("ru", "Президент Кубы подал в отставку", "CU", ""),
    ("cs", "Vláda Číny odpověděla", "CN", ""),
    ("fi", "Puolessa vuodessa kaikki muuttui", "", "PL"),
    ("fi", "Puolesta ja vastaan", "", "PL"),
    ("fi", "Mallin mukaan sataa", "", "MT"),
    ("uk", "Місця для паркування", "", "GT"),
    ("uk", "Високі ціни", "", "BA"),
    ("sq", "Përmes një aplikacioni", "", "RU"),
    ("bs", "Riječi zahvale", "", "HR"),
    ("sl", "Češče na sprehod", "", "CZ"),
    ("tr", "Romanı yayımlandı", "", "IT"),
    ("ky", "Окуучулар катарга турушту", "", "QA"),
    ("vi", "Sân bay Tân Sơn Nhất đông khách", "", "JP"),
    ("vi", "Nhất trí thông qua nghị quyết", "", "JP"),
    ("vi", "Đội hạng Nhất thắng", "", "JP"),
    ("ru", "Решение Брюсселя о пошлинах", "", "BE"),
    ("el", "Σύνοδος Βρυξελλών για την ενέργεια", "", "BE"),
    ("en", "New Britain earthquake kills three", "", "GB"),
    ("de", "Konzert im Emirates-Stadion", "", "AE"),
    ("fi", "Myrsky Yhdysvaltain Neitsytsaarilla", "VI", "US"),
    ("en", "Storm hits the U.S. Virgin Islands", "VI", "US"),
    ("bn", "গিনি-বিসাউয়ে নির্বাচন", "GW", "GN"),
    ("lv", "Vētra Amerikas Samoa", "", "WS"),
    ("ko", "미국령 사모아에 태풍", "", "WS"),
    ("ja", "アメリカ領サモアで地震", "", "WS"),
    ("hu", "Roma családok segítése", "", "IT"),
    ("kk", "Балық судан шықты", "", "SD"),
    ("tt", "Ул хатны кабул итте", "", "AF"),
    ("hi", "पाक कला प्रतियोगिता", "", "PK"),
    ("fa", "امارات متحده قانون تازه‌ای تصویب کرد", "AE", ""),
]


class Relecture(unittest.TestCase):
    """Des mots de tous les jours qui ressemblent à un pays : « la veille » en japonais, le gaz en russe, « dont » en chinois."""

    def test_chaque_titre(self):
        for langue, titre, attendus, interdits in RELECTURE:
            with self.subTest(titre):
                avis = JUGE.juger(titre, "", langue)
                self.assertLessEqual(set(attendus.split()), {a.pays for a in avis if a.oui})
                surs = {a.pays for a in avis if a.sur}
                self.assertEqual(surs if interdits == "*" else surs & set(interdits.split()), set())

    def test_titres_inventes(self):
        """Deux mille titres inventés par des relecteurs neufs, en soixante langues : langue, titre, pays attendus.
        Tout pays attendu est au moins un « oui » ; aucun autre n'est sûr."""
        for ligne in (pathlib.Path(__file__).parent / "titres-inventes.tsv").read_text(encoding="utf-8").splitlines():
            langue, titre, attendus = ligne.split("\t")
            avis, attendus = JUGE.juger(titre, "", langue), set(attendus.split())
            with self.subTest(f"{langue} {titre}"):
                self.assertLessEqual(attendus, {a.pays for a in avis if a.oui})
                self.assertLessEqual({a.pays for a in avis if a.sur}, attendus)


class Decoupage(unittest.TestCase):
    """Le chinois n'écrit pas d'espaces : un nom à cheval sur deux mots n'y est pas."""

    def test_a_cheval(self):
        for texte, nom, attendu in (("其中国有企业", "中国", True), ("中国有企业", "中国", False), ("桃園市長出席", "桃園市", False), ("美国务卿抵达", "美国", False), ("中美元首会晤", "中美", False), ("全国人大常委会", "全国人大", False)):
            i = texte.index(nom)
            self.assertEqual(JUGE.decoupe.a_cheval(texte, i, i + len(nom)), attendu, texte)


class MotsCourants(unittest.TestCase):
    """En tête de titre, « Кубы и шары » (des cubes) ne dit pas Cuba ; « Берлинские », lui, dit bien Berlin."""

    def test_liste(self):
        mots = json.loads((RACINE / "referentiel/mots-minuscules.json").read_text(encoding="utf-8"))
        for langue, mot in (("ru", "россии"), ("uk", "росії"), ("cs", "číny"), ("pl", "rosji"), ("hu", "berlini"), ("hr", "engleski"), ("uk", "москві")):
            self.assertNotIn(mot, mots.get(langue, "").split(), "un nom de pays n'est pas un mot courant")
        for langue, mot in (("ru", "вены"), ("cs", "činu"), ("ro", "limba")):
            self.assertIn(mot, mots[langue].split())

    def test_vietnamien_deux_facons_d_ecrire(self):
        self.assertEqual(*({a.pays for a in JUGE.juger(t, "", "vi")} for t in ("Tỉnh Khánh Hoà họp", "Tỉnh Khánh Hòa họp")))


class Homonymes(unittest.TestCase):
    """Un homonyme n'efface jamais un titre qui parle du pays. Titres inventés."""

    @classmethod
    def setUpClass(cls):
        cls.juge = juge1.Juge()

    def vus(self, langue, titre):
        return {i.pays for i in self.juge.indices(titre, langue)}

    def test_le_vrai_pays_reste(self):
        for langue, titre, pays in (
                ("zh", "伊朗日前宣布新政策", "IR"), ("zh", "沙特内政部发布公告", "SA"), ("zh", "越南国家主席访华", "VN"), ("zh", "中国李姓总理访问德国", "CN"), ("zh", "日本海关查获毒品", "JP"),
                ("zh", "北京人口连续下降", "CN"), ("zh", "以軍空襲南黎巴嫩", "LB"), ("zh", "印度香米出口创新高", "IN"), ("ja", "日本海軍の歴史", "JP"), ("ja", "タイ科学相が辞任", "TH"),
                ("en", "South Lebanon residents return to ruined homes", "LB"), ("en", "Indian head coach resigns after defeat", "IN"), ("en", "Indian village cut off by floods", "IN"),
                ("vi", "Động đất mạnh ở Trung Quốc", "CN"), ("vi", "Kinh tế của Trung Quốc chậm lại", "CN"), ("vi", "Đại hội Nhật Bản khai mạc", "JP"), ("zh", "中国南海舰队举行演习", "CN"),
                ("it", "Panama City, proteste contro il governo", "PA"), ("fr", "Covid-19 en Suède : le rapport est publié", "SE")):
            with self.subTest(titre):
                self.assertIn(pays, self.vus(langue, titre))

    def test_l_homonyme_s_efface(self):
        for langue, titre, pays in (("fr", "Un navire en panne dans le golfe d'Oman", "OM"), ("en", "Fog closes the airport in New Mexico", "MX"), ("en", "A quiet day in Lake Wales", "GB"), ("en", "Japanese spider crabs in the aquarium", "JP")):
            with self.subTest(titre):
                self.assertNotIn(pays, self.vus(langue, titre))
    def test_un_poisson_n_est_pas_un_pays(self):
        self.assertNotIn("CL", oui("Chilean sea bass prices soar in restaurants", "en"))
        self.assertIn("CL", oui("Chile limits Chilean sea bass fishing off Patagonia", "en"))


if __name__ == "__main__":
    unittest.main()
