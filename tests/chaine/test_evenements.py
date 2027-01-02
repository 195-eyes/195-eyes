"""Un même événement dans plusieurs langues. Tous les titres et tous les noms sont inventés ; les vecteurs aussi, aucun modèle n'est lu."""
import importlib.util
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine/sujets"))
NUMPY = importlib.util.find_spec("numpy") is not None
if NUMPY:
    import evenements
    import numpy

LANGUES = ("fr", "en", "es", "de", "it", "pt", "nl", "pl", "sv", "tr", "id", "ro")
PAYS = ("FR", "US", "ES", "DE", "IT", "BR", "NL", "PL", "SE", "TR", "ID", "RO")


def a(n, titre="Le port de Valmer rouvre après la tempête", p=(), r=1, **autres):
    return {"ti": f"{titre} ({LANGUES[n]})", "l": LANGUES[n], "de": PAYS[n], "s": f"media{n}.test", "t": "2026-12-31T09:00Z", "p": dict.fromkeys(p, 1), "r": r} | autres


def autour(sens, proche, n, graine=1):
    """n vecteurs dont la ressemblance avec la direction « sens » vaut « proche », et qui n'ont rien d'autre en commun."""
    b = numpy.random.default_rng(graine).normal(size=(n, 256))
    b[:, :8] = 0
    v = numpy.zeros((n, 256))
    v[:, sens] = proche
    return v + b / numpy.linalg.norm(b, axis=1, keepdims=True) * (1 - proche**2) ** .5


@unittest.skipUnless(NUMPY, "numpy absent")
class Evenements(unittest.TestCase):
    def groupes(self, articles, vecteurs):
        r = evenements.grouper(articles, vecteurs)
        self.assertEqual(sorted(i for g in r for i in g), list(range(len(articles))))  # chaque titre a une place, une seule
        return sorted(sorted(g) for g in r)

    def test_un_evenement_en_six_langues(self):
        self.assertEqual(self.groupes([a(n, p=["JP"]) for n in range(6)] + [a(n, "Le parlement de Lagora vote", ["PE"]) for n in range(6, 9)],
                                      numpy.concatenate([autour(0, .85, 6), autour(1, .85, 3, 2)])), [[0, 1, 2, 3, 4, 5], [6, 7, 8]])

    def test_jamais_de_chaine(self):
        # Chaque titre ressemble beaucoup au suivant, et le premier n'a rien à voir avec le dernier.
        angles = numpy.linspace(0, numpy.pi * .75, 12)
        v = numpy.zeros((12, 256))
        v[:, 0], v[:, 1] = numpy.cos(angles), numpy.sin(angles)
        r = self.groupes([a(n, p=["JP"]) for n in range(12)], v)
        self.assertGreater(len(r), 1)
        for g in r:
            centre = v[g].mean(0) / numpy.linalg.norm(v[g].mean(0))
            self.assertGreater((v[g] @ centre).min(), .6)

    def test_deux_seismes_dans_deux_pays(self):
        v = numpy.concatenate([autour(0, .83, 3), autour(0, .83, 3, 2)])
        titre = "Un séisme secoue la région de Valmer"
        self.assertEqual(self.groupes([a(n, titre, ["JP"]) for n in range(3)] + [a(n, titre, ["PE"]) for n in range(3, 6)], v), [[0, 1, 2], [3, 4, 5]])
        self.assertEqual(self.groupes([a(n, titre, ["JP"]) for n in range(6)], v), [[0, 1, 2, 3, 4, 5]])

    def test_une_rubrique_ne_fait_pas_un_evenement(self):
        v = autour(0, .76, 6)
        self.assertEqual(len(self.groupes([a(n, "le ciel du jour, signe par signe") for n in range(6)], v)), 6)
        self.assertEqual(len(self.groupes([a(n, "Le port de Valmer rouvre", ["JP"]) for n in range(6)], v)), 1)

    def test_le_journal_du_pays_ne_le_nomme_pas(self):
        # « Le président démissionne » dans la presse du Japon, « le président du Japon démissionne » ailleurs.
        articles = [a(n, "Le président démissionne", ["JP"]) for n in range(5)] + [a(5, "Le président démissionne", de="JP")]
        self.assertEqual(self.groupes(articles, autour(0, .84, 6)), [[0, 1, 2, 3, 4, 5]])

    def test_une_depeche_reste_entiere(self):
        articles = [a(0), a(0, s="autre.test"), a(1, "Tout autre chose à Solvy")]
        self.assertEqual(self.groupes(articles, autour(0, .1, 3)), [[0, 1], [2]])

    def test_sans_pays_nomme_ni_sujet(self):
        articles = [{k: v for k, v in a(n).items() if k not in ("p", "r")} for n in range(3)]
        self.assertEqual(self.groupes(articles, autour(0, .97, 3)), [[0, 1, 2]])
        self.assertEqual(evenements.grouper([], numpy.zeros((0, 256))), [])

    def test_le_plus_repandu_d_abord_et_le_centre_en_tete(self):
        v = numpy.concatenate([autour(1, .9, 2), autour(0, .84, 5, 2)])
        v[4] = numpy.eye(256)[0]
        r = evenements.grouper([a(n, p=["JP"]) for n in range(7)], v)
        self.assertEqual([len(g) for g in r], [5, 2])
        self.assertEqual(r[0][0], 4)


@unittest.skipUnless(NUMPY, "numpy absent")
class Comparables(unittest.TestCase):
    def test_un_titre_par_pays_et_un_media_reconnu(self):
        articles = [a(0), a(0, "Le port de Valmer rouvre enfin ce matin", s="b.test"), a(1, r=0), a(2), a(3, "Trop court"[:4])]
        self.assertEqual(evenements.comparables(list(range(5)), articles), [0, 3])

    def test_d_autres_langues_et_d_autres_regions_d_abord(self):
        articles = [a(1), a(1, "Valmer port reopens after storm", de="GB"), a(1, "Valmer port opens again after the storm", de="CA"), a(2, de="MX"), a(3), a(10), a(0, de="SN")]
        self.assertEqual({articles[i]["l"] for i in evenements.comparables(list(range(7)), articles, 5)}, {"en", "es", "de", "id", "fr"})

    def test_le_pays_concerne_passe_devant(self):
        articles = [a(n, p=["RO"]) for n in range(11)] + [a(11)]
        self.assertEqual(evenements.comparables(list(range(12)), articles)[0], 11)

    def test_la_meme_depeche_n_est_pas_un_autre_regard(self):
        articles = [a(1), a(1, de="GB"), a(1, de="AU"), a(2)]
        self.assertEqual(evenements.comparables(list(range(4)), articles), [0, 3])

    def test_quinze_au_plus(self):
        codes = "FR US ES DE IT BR NL PL SE TR ID RO JP KR IN CN EG ZA".split()
        self.assertEqual(len(evenements.comparables(list(range(18)), [a(0, f"Le port de Valmer rouvre, bilan numéro {n}", de=c) for n, c in enumerate(codes)])), 15)


@unittest.skipUnless(NUMPY, "numpy absent")
class VecteurDeSens(unittest.TestCase):
    def test_ce_qui_tient_a_la_langue_est_retire(self):
        s = object.__new__(evenements.Sens)
        coreen, francais, tous = numpy.eye(4, dtype=numpy.float32)[:3]
        sens = numpy.eye(4, dtype=numpy.float32)[3]
        s.rubriques = numpy.zeros(4, numpy.float32), -9.0
        s.moyennes, s.bruts = {"ko": coreen, "fr": francais, "": tous}, lambda titres: numpy.stack([coreen + sens, francais + sens, tous + sens])
        v = s(["un", "deux", "trois"], ["ko", "fr", "xx"])
        self.assertTrue(numpy.allclose(v, sens))

    def test_une_rubrique_ne_ressemble_a_rien(self):
        v = numpy.concatenate([autour(0, .8, 40), autour(1, .8, 60, 2)]).astype(numpy.float32)
        s = object.__new__(evenements.Sens)
        s.rubriques = evenements._apprendre(v, numpy.r_[numpy.ones(40), numpy.zeros(60)], .1)
        s.moyennes, s.bruts = {"": numpy.zeros(256, numpy.float32)}, lambda titres: numpy.concatenate([autour(0, .8, 1, 3), autour(1, .8, 1, 4)]).astype(numpy.float32)
        r = s(["Votre horoscope du jeudi", "Le port de Valmer rouvre"], ["fr", "fr"])
        self.assertEqual(numpy.linalg.norm(r, axis=1).round(3).tolist(), [0, 1])


if __name__ == "__main__":
    unittest.main()
