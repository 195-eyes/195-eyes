"""Les exemples du propriétaire, mot pour mot, et un essai par règle du premier juge. Tous les titres sont inventés."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine" / "tri"))
import juge1  # noqa: E402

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
        poids = {a.pays: a.poids for a in JUGE.juger("悉尼举行会议", "", "zh")}
        self.assertLess(poids["AU"], juge1.SEUIL)
        self.assertIn("AU", oui("澳大利亚悉尼举行会议", "zh"))

    def test_petits_mots_colles(self):
        self.assertIn("FR", oui("وفرنسا توقع اتفاقا جديدا", "ar"))
        self.assertIn("FR", oui("프랑스가 새 예산안을 발표했다", "ko"))

    def test_ecritures_indiennes(self):
        self.assertEqual(oui("चुनाव में देरी", "hi"), set())
        self.assertIn("CN", oui("चीन ने नया बजट पेश किया", "hi"))
        self.assertIn("FR", oui("ফ্রান্সের নতুন বাজেট", "bn"))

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


if __name__ == "__main__":
    unittest.main()
