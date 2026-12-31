"""Les dépêches reprises. Tous les titres et tous les noms sont inventés."""
import itertools
import pathlib
import sys
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine/tri"))
import doublons  # noqa: E402


def a(titre, site="un.test", langue="fr", resume=""):
    return {"titre": titre, "site": site, "l": langue, "resume": resume}


class Depeches(unittest.TestCase):
    def groupes(self, *articles):
        return [len(g) for g in doublons.grouper(list(articles))]

    def test_le_meme_titre_a_un_mot_pres(self):
        self.assertEqual(self.groupes(a("Le port de Valmer rouvre après trois jours de tempête"), a("Direct - Le port de Valmer rouvre après trois jours de tempête", "deux.test"),
                                      a("Le port de Valmer rouvre, après trois jours de tempête", "trois.test")), [3])

    def test_un_nombre_different_est_une_autre_nouvelle(self):
        self.assertEqual(self.groupes(a("Inondations à Valmer : 12 villages coupés du monde"), a("Inondations à Valmer : 19 villages coupés du monde", "deux.test")), [1, 1])

    def test_deux_langues_ne_se_melangent_pas(self):
        self.assertEqual(self.groupes(a("Valmer Portus Lagora Mirande Solvy"), a("Valmer Portus Lagora Mirande Solvy", "deux.test", "es")), [1, 1])

    def test_deux_nouvelles_voisines_restent_separees(self):
        self.assertEqual(self.groupes(a("Le parlement de Valmer vote le budget de la défense"), a("Le parlement de Valmer rejette la loi sur les forêts", "deux.test")), [1, 1])

    def test_sans_espaces(self):
        self.assertEqual(self.groupes(a("瓦尔梅尔港口三天风暴后重新开放", langue="zh"), a("快讯：瓦尔梅尔港口三天风暴后重新开放", "deux.test", "zh"), a("瓦尔梅尔议会通过国防预算", "trois.test", "zh")), [2, 1])

    def test_meme_premiere_phrase_titre_refait(self):
        d = "Le gouvernement de Valmer a annoncé lundi la réouverture de son port principal, fermé depuis trois jours."
        self.assertEqual(self.groupes(a("Valmer : le port principal rouvre", resume=d), a("Réouverture du port principal à Valmer", "deux.test", resume=d)), [2])

    def test_le_texte_passe_partout_d_un_site_ne_relie_rien(self):
        d = "Toute l'actualité du jour, en direct et en continu, avec nos journalistes sur le terrain partout dans le pays."
        self.assertEqual(self.groupes(a("Le port de Valmer rouvre", resume=d), a("Le port de Lagora ferme", resume=d), a("Le port de Solvy change de nom", resume=d)), [1, 1, 1])

    def test_un_seul_mot_change_tout(self):
        for x, y, l in (("La Valmérie attaque la Lagorie au large de Solvy", "La Lagorie attaque la Valmérie au large de Solvy", "fr"),
                        ("L'ambassade appelle ses ressortissants à quitter la Valmérie", "L'ambassade appelle ses ressortissants à quitter la Lagorie", "fr"),
                        ("Former minister will stand trial over fraud charges", "Former minister will not stand trial over fraud charges", "en"),
                        ("L'ancien ministre de Valmer sera jugé pour fraude", "L'ancien ministre de Valmer ne sera pas jugé pour fraude", "fr"),
                        ("瓦尔梅尔港口三天风暴后重新开放", "瓦尔梅尔港口三天风暴后不重新开放", "zh"), ("ヴァルメル港は三日後に再開する見通し", "ヴァルメル港は三日後に再開しない見通し", "ja"),
                        ("Séisme de magnitude 5,8 au large de Valmer", "Séisme de magnitude 8,5 au large de Valmer", "fr"), ("Football : Valmer 2-1 Lagora en finale", "Football : Valmer 1-2 Lagora en finale", "fr"),
                        ("Accident de car près de Valmer : trois morts", "Accident de car près de Valmer : treize morts", "fr"), ("La bourse de Valmer termine en hausse lundi", "La bourse de Valmer termine en baisse lundi", "fr"),
                        ("Tribunal condena al exministro de Valmer por fraude", "Tribunal anula condena al exministro de Valmer por fraude", "es"), ("Prime minister of Valmer to resign after the vote", "Prime minister of Valmer refuses to resign after the vote", "en"),
                        ("Le ministre de Valmer démissionne après le vote", "Faux : le ministre de Valmer démissionne après le vote", "fr"), ("Inondations dans tout le Soudan, routes coupées", "Inondations dans tout le Soudan du Sud, routes coupées", "fr"),
                        ("المحكمة تقضي بدستورية قانون الموانئ في فالمير", "المحكمة تقضي بعدم دستورية قانون الموانئ في فالمير", "ar"), ("瓦尔梅尔政府宣布港口扩建计划", "瓦尔梅尔政府宣布取消港口扩建计划", "zh"),
                        ("Accident de car près de Valmer dans la nuit", "Accident de car près de Valmer dans la nuit : 13 morts", "fr"),
                        ("Valmer Portus Lagora Mirande Solvy", "Valmer Portus Lagora Mirande Solvy Tarn", "xx")):
            with self.subTest(y):
                self.assertEqual(self.groupes(a(x, langue=l), a(y, "deux.test", l)), [1, 1])

    def test_deux_pays_differents_sont_deux_nouvelles(self):
        x, y = a("Le port principal rouvre après trois jours de tempête"), a("Direct : le port principal rouvre après trois jours de tempête", "deux.test")
        self.assertEqual(self.groupes(x | {"pays": ["TD"]}, y | {"pays": ["TD"]}), [2])
        self.assertEqual(self.groupes(x | {"pays": ["TD"]}, y | {"pays": ["SD"]}), [1, 1])

    def test_quelques_mots_de_plus(self):
        long = "Le port de Valmer rouvre après trois jours de tempête"
        self.assertEqual(self.groupes(a(long), a(f"Direct : {long}", "deux.test")), [2])
        self.assertEqual(self.groupes(a(long), a(f"{long} | Le Journal", "deux.test")), [2])
        self.assertEqual(self.groupes(a(long), a(f"{long}, les habitants soulagés, la mairie promet des travaux", "deux.test")), [1, 1])

    def test_meme_resume_mais_autre_nouvelle(self):
        d = "Le bilan s'alourdit d'heure en heure, selon les secours, qui poursuivent leurs recherches dans la nuit et demandent des renforts."
        self.assertEqual(self.groupes(a("Inondations à Valmer : 12 morts", resume=d), a("Inondations à Lagora : 19 morts", "deux.test", resume=d)), [1, 1])
        self.assertEqual(self.groupes(a("Inondations à Valmer", resume=d) | {"pays": ["TD"]}, a("Inondations à Lagora", "deux.test", resume=d) | {"pays": ["SD"]}), [1, 1])
        self.assertEqual(self.groupes(a("Le maire de Valmer sera jugé", resume=d), a("Le maire de Valmer ne sera pas jugé", "deux.test", resume=d)), [1, 1])
        self.assertEqual(self.groupes(a("Inondations à Valmer", resume=d + " Le maire parle."), a("Inondations : Valmer sous l'eau", "deux.test", resume=d + " La pluie continue.")), [1, 1])
        self.assertEqual(self.groupes(a("Inondations à Valmer", resume=d + " Le maire parle."), a("Inondations : Valmer sous l'eau", "deux.test", resume=d[:100] + "…")), [2])
        self.assertEqual(self.groupes(a("Inondations à Valmer", resume=d), a("Un prix littéraire remis à Lagora", "deux.test", resume=d)), [1, 1])

    def test_le_texte_passe_partout_de_deux_sites_freres(self):
        d = "Toute l'actualité du jour, en direct et en continu, avec nos journalistes sur le terrain partout dans le pays."
        self.assertEqual(self.groupes(*[a(f"Le port de {v} change de nom", site, resume=d) for v, site in (("Valmer", "un.test"), ("Lagora", "un.test"), ("Solvy", "deux.test"), ("Mirande", "deux.test"))]), [1] * 4)

    def test_beaucoup_de_titres_banals(self):
        """Des titres faits des mêmes mots courants : le travail reste borné."""
        noms = "port ville mairie école route pont gare place marché hôpital stade musée parc usine ferme".split()
        xs = [a(f"Le {p} de {q} ferme le {r} de {s}", f"s{n}.test") for n, (p, q, r, s) in enumerate(itertools.islice(itertools.product(noms, repeat=4), 0, 50625, 13))]
        depart = time.monotonic()
        self.assertEqual(len(doublons.grouper(xs)), len(xs))
        self.assertLess(time.monotonic() - depart, 20)

    def test_chaque_article_est_dans_un_seul_groupe(self):
        xs = [a(f"Titre numéro {i % 7} du journal de Valmer", f"s{i}.test") for i in range(40)] + [a(""), a("?")]
        g = doublons.grouper(xs)
        self.assertEqual(sorted(i for x in g for i in x), list(range(42)))


if __name__ == "__main__":
    unittest.main()
