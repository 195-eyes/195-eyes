"""Les exemples du propriétaire, mot pour mot, et les règles du premier juge."""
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
        self.assertEqual(oui("Le Congo suspend ses exportations de cobalt", "fr", "Kinshasa veut faire monter les prix, dit le gouvernement de la RDC."), {"CD"})


class Regles(unittest.TestCase):
    def test_noms_voisins(self):
        self.assertEqual(oui("Nigerii grozi susza", "pl"), {"NG"})
        self.assertEqual(oui("Guinea-Bissau votes on Sunday", "en"), {"GW"})
        self.assertEqual(oui("Papua New Guinea opens new port", "en"), {"PG"})
        self.assertEqual(oui("Dominican Republic raises minimum wage", "en"), {"DO"})

    def test_ecritures_sans_espace(self):
        self.assertIn("FR", oui("法国政府公布新预算", "zh"))
        self.assertIn("KR", oui("韓国の国会、予算案を可決", "ja"))

    def test_petits_mots_colles(self):
        self.assertIn("FR", oui("وفرنسا توقع اتفاقا جديدا", "ar"))
        self.assertIn("FR", oui("프랑스가 새 예산안을 발표했다", "ko"))

    def test_sigles_en_capitales_seulement(self):
        self.assertIn("US", oui("US Senate passes budget", "en"))
        self.assertNotIn("US", oui("Join us for the holidays", "en"))


if __name__ == "__main__":
    unittest.main()
