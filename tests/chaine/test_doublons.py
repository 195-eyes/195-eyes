"""Les dépêches reprises. Tous les titres et tous les noms sont inventés."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine/tri"))
import doublons  # noqa: E402


def a(titre, site="un.test", langue="fr", resume=""):
    return {"titre": titre, "site": site, "l": langue, "resume": resume}


class Depeches(unittest.TestCase):
    def groupes(self, *articles):
        return [len(g) for g in doublons.grouper(list(articles))]

    def test_le_meme_titre_a_un_mot_pres(self):
        self.assertEqual(self.groupes(a("Le port de Valmer rouvre après trois jours de tempête"), a("Le port de Valmer rouvre après trois jours de forte tempête", "deux.test"),
                                      a("Le port de Valmer rouvre, après trois jours de tempête", "trois.test")), [3])

    def test_un_nombre_different_est_une_autre_nouvelle(self):
        self.assertEqual(self.groupes(a("Inondations à Valmer : 12 villages coupés du monde"), a("Inondations à Valmer : 19 villages coupés du monde", "deux.test")), [1, 1])

    def test_deux_langues_ne_se_melangent_pas(self):
        self.assertEqual(self.groupes(a("Valmer Portus Lagora Mirande Solvy"), a("Valmer Portus Lagora Mirande Solvy", "deux.test", "es")), [1, 1])

    def test_deux_nouvelles_voisines_restent_separees(self):
        self.assertEqual(self.groupes(a("Le parlement de Valmer vote le budget de la défense"), a("Le parlement de Valmer rejette la loi sur les forêts", "deux.test")), [1, 1])

    def test_sans_espaces(self):
        self.assertEqual(self.groupes(a("瓦尔梅尔港口三天风暴后重新开放", langue="zh"), a("瓦尔梅尔港口三天风暴后重新开放了", "deux.test", "zh"), a("瓦尔梅尔议会通过国防预算", "trois.test", "zh")), [2, 1])

    def test_meme_premiere_phrase_titre_refait(self):
        d = "Le gouvernement de Valmer a annoncé lundi la réouverture de son port principal, fermé depuis trois jours."
        self.assertEqual(self.groupes(a("Valmer : le port principal rouvre", resume=d), a("Réouverture du port principal à Valmer", "deux.test", resume=d)), [2])

    def test_le_texte_passe_partout_d_un_site_ne_relie_rien(self):
        d = "Toute l'actualité du jour, en direct et en continu, avec nos journalistes sur le terrain partout dans le pays."
        self.assertEqual(self.groupes(a("Le port de Valmer rouvre", resume=d), a("Le port de Lagora ferme", resume=d), a("Le port de Solvy change de nom", resume=d)), [1, 1, 1])

    def test_chaque_article_est_dans_un_seul_groupe(self):
        xs = [a(f"Titre numéro {i % 7} du journal de Valmer", f"s{i}.test") for i in range(40)] + [a(""), a("?")]
        g = doublons.grouper(xs)
        self.assertEqual(sorted(i for x in g for i in x), list(range(42)))


if __name__ == "__main__":
    unittest.main()
