"""Les dépêches reprises. Tous les titres et tous les noms sont inventés."""
import pathlib
import sys
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine/tri"))
import doublons  # noqa: E402

PORT = "Le port de Valmer rouvre après trois jours de tempête"


def a(titre, site="un.test", langue="fr", **plus):
    return {"titre": titre, "site": site, "l": langue} | plus


class Depeches(unittest.TestCase):
    def ensemble(self, x, y, langue="fr", **plus):
        return len(doublons.grouper([a(x, langue=langue), a(y, "courrier-de-lagora.test", langue, **plus)])) == 1

    def test_la_meme_depeche(self):
        for y in (PORT, PORT.upper(), f" {PORT}. ", f"Direct : {PORT}", f"[Vidéo] - {PORT}", f"{PORT} | Le Courrier de Lagora", f"{PORT} - courrier-de-lagora.test", f"{PORT}…"):
            with self.subTest(y):
                self.assertTrue(self.ensemble(PORT, y, media="Le Courrier de Lagora"))
        self.assertTrue(self.ensemble("Le maire : « L’école rouvre »", 'Le maire : "L\'école rouvre"'.replace('"', "“", 1).replace('"', "”").replace("“", "« ").replace("”", " »")))
        self.assertTrue(self.ensemble("瓦尔梅尔港口三天风暴后重新开放", "快讯：瓦尔梅尔港口三天风暴后重新开放", "zh"))

    def test_un_rien_change_tout(self):
        for x, y, l in (("Le ministre de Valmer démissionne après le vote", "Le palais dément : le ministre de Valmer démissionne après le vote", "fr"),
                        ("Le ministre de Valmer démissionne après le vote", "Faux : le ministre de Valmer démissionne après le vote", "fr"),
                        ("Le ministre de Valmer démissionne après le vote", "Le ministre de Valmer démissionne après le vote ?", "fr"),
                        ("Le ministre de Valmer démissionne", "Le ministre de Valmer refuse de démissionner", "fr"), ("The minister resigns after vote", "Palace denies: the minister resigns after vote", "en"),
                        ("La bourse de Valmer finit la séance à +3 %", "La bourse de Valmer finit la séance à -3 %", "fr"), ("Un policier tue à Valmer dans la nuit", "Un policier tué à Valmer dans la nuit", "fr"),
                        ("Un incendie détruit le marché central dans la nuit", "Valmer : un incendie détruit le marché central dans la nuit", "fr"), ("Valmer : un incendie détruit le marché", "Lagora : un incendie détruit le marché", "fr"),
                        ("Accident de car près de Valmer : trois morts", "Accident de car près de Valmer : treize morts", "fr"), ("Football : Valmer 2-1 Lagora en finale", "Football : Valmer 1-2 Lagora en finale", "fr"),
                        ("La Valmérie attaque la Lagorie au large", "La Lagorie attaque la Valmérie au large", "fr"), ("瓦尔梅尔港口三天风暴后重新开放", "瓦尔梅尔港口三天风暴后不重新开放", "zh"),
                        ("Séisme de magnitude 5,8 au large de Valmer", "Séisme de magnitude 8,5 au large de Valmer", "fr"), (PORT, f"{PORT} - Lagora", "fr"), (PORT, f"{PORT} | Annulé", "fr"), ("Éditorial", "Éditorial", "fr")):
            with self.subTest(y):
                self.assertFalse(self.ensemble(x, y, l))

    def test_ni_une_autre_langue_ni_un_autre_pays(self):
        self.assertEqual(len(doublons.grouper([a(PORT), a(PORT, "deux.test", "es")])), 2)
        self.assertEqual(len(doublons.grouper([a(PORT, pays=["TD"]), a(PORT, "deux.test", pays=["SN"]), a(PORT, "trois.test", pays=["TD"])])), 2)

    def test_chaque_article_est_dans_un_seul_groupe(self):
        xs = [a(f"Titre numéro {i % 7} du journal de Valmer", f"s{i}.test") for i in range(40)] + [a(""), a("?")]
        g = doublons.grouper(xs)
        self.assertEqual((sorted(i for x in g for i in x), len(g)), (list(range(42)), 9))

    def test_vite(self):
        depart = time.monotonic()
        self.assertEqual(len(doublons.grouper([a(f"Le port numéro {n} de Valmer - {'x ' * 40}", f"s{n}.test") for n in range(20000)])), 20000)
        self.assertLess(time.monotonic() - depart, 10)


if __name__ == "__main__":
    unittest.main()
