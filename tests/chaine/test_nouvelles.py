"""Les événements du jour : vingt-quatre heures de mémoire, et jamais une absence au moindre doute. Titres et médias inventés."""
import datetime
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[2] / "chaine"), str(pathlib.Path(__file__).resolve().parents[2] / "chaine/tri")]
try:
    import numpy
    from edition import nouvelles
except ImportError:
    numpy = None
from edition import assembler, editer  # noqa: E402

FIN = datetime.datetime(2026, 12, 31, 9)
H = "%Y-%m-%dT%H:%MZ"


def a(n, de, ti=None, age=3.0, r=1, **k):
    return {"u": f"https://m{n}.{de.lower()}.example/a{n}", "s": f"m{n}.{de.lower()}.example", "de": de, "r": r, "l": "fr", "ti": ti or f"Titre inventé {n} {de}", "t": (FIN - datetime.timedelta(hours=age)).strftime(H), **k}


@unittest.skipUnless(numpy, "numpy absent")
class Memoire(unittest.TestCase):
    def lot(self, xs):
        return [(numpy.array([nouvelles.cle(x) for x in xs], numpy.uint64), numpy.array([[n + 1, 0] for n in range(len(xs))], numpy.int8))]

    def test_le_site_et_la_chaine_ont_le_meme_seuil(self):
        mesures = json.loads((pathlib.Path(__file__).resolve().parents[2] / "referentiel/mesures.json").read_text(encoding="utf-8"))
        self.assertEqual({mesures["medias_minimum"], assembler.MEDIAS}, {nouvelles.MEDIAS})

    def test_deux_jours_et_rien_de_plus(self):
        vieux, recent, sans = a(1, "FR", age=49), a(2, "FR", age=46), a(3, "BE")
        m = nouvelles.Memoire([], {}, numpy.zeros((0, 1), numpy.int8))
        m.ajouter([vieux, recent, sans], self.lot([vieux, recent]), FIN)
        self.assertEqual(len(m.articles), 2)
        m.ajouter([a(9, "FR", age=-5)], self.lot([a(9, "FR", age=-5)]), FIN)  # daté de demain
        self.assertEqual([x["u"] for x in m.articles], [recent["u"], sans["u"]])
        self.assertEqual((m.v.tolist(), m.sourds()), ([[2, 0]], {"BE"}))  # un titre sans vecteur rend son pays sourd
        self.assertEqual((m.vecteurs() * 127).round().tolist(), [[2, 0], [0, 0]])
        m.ajouter([a(4, "DE")], self.lot([a(4, "DE")]), FIN + datetime.timedelta(hours=3))
        self.assertEqual(([x["de"] for x in m.articles], m.v.tolist()), (["BE", "DE"], [[1, 0]]))

    def test_la_memoire_se_range_et_se_relit(self):
        xs = [a(1, "FR"), a(2, "DE", p=["JP"])]
        m = nouvelles.Memoire([], {}, numpy.zeros((0, 1), numpy.int8))
        m.ajouter(xs, self.lot(xs), FIN)
        with tempfile.TemporaryDirectory() as d:
            m.garder(pathlib.Path(d) / "memoire")
            n = nouvelles.Memoire.relire(pathlib.Path(d) / "memoire")
            self.assertEqual((n.articles, n.places, n.v.tolist()), (m.articles, m.places, m.v.tolist()))
            self.assertEqual(nouvelles.Memoire.relire(pathlib.Path(d) / "absente").articles, [])

    def test_une_heure_manquee_n_est_pas_un_silence(self):
        m = nouvelles.Memoire([a(n, "FR", age=n) for n in range(24)], {}, None)
        self.assertTrue(m.pleine(FIN))
        self.assertFalse(m.pleine(FIN, nouvelles.MEMOIRE))
        m.articles.pop(12)
        self.assertFalse(m.pleine(FIN))


@unittest.skipUnless(numpy, "numpy absent")
class Absence(unittest.TestCase):
    """Trente-deux pays racontent trois nouvelles ; la presse du Japon, bien lue, en raconte deux, et ne dit rien de la première."""

    def jour(self, japon=(), lus=3000, sourds=(), entendues=(1, 2), age=14, **dit):
        pays = [f"{x}{y}" for x in "ABCD" for y in "ABCDEFGH"]
        xs, v, groupes = [], [], []
        for q in range(3):
            lot = [a(n, de, f"Nouvelle {q} {n} {de}", k=[f"Q{q + 1}"], p=["PE"], age=age) | {"u": f"https://{de}.example/{q}/{n}"} for de in (*pays, *(["JP"] if q in entendues else [])) for n in (1, 2)]
            groupes.append(list(range(len(xs), len(xs) + len(lot))))
            xs += lot
            v += [[float(q == m) for m in range(3)] + [0.0]] * len(lot)
        for n in range(lus):
            xs.append(a(n % 9, "JP", f"Autre chose {n}") | {"u": f"https://jp.example/{n}"})
            v.append([0.0, 0.0, 0.0, 1.0])
        for n, c in enumerate(japon):
            xs[-1 - n] |= {"ti": f"Ressemble {n}"} | dit
            v[-1 - n] = [c, 0.0, 0.0, (1 - c * c) ** .5]
        with mock.patch.object(nouvelles.evenements, "grouper", lambda *_: groupes), mock.patch.object(nouvelles.evenements, "comparables", lambda g, _: g[::2][:15]):
            r, self.cherches = nouvelles.les_evenements(xs, numpy.array(v, numpy.float32), FIN, None if sourds is None else set(sourds))
        return next(e for e in r if e["sujets"] == ["Q1"])

    def test_rien_de_ressemblant(self):
        e = self.jour()
        self.assertEqual((len(e["pays"]), e["sujets"], list(e["muets"]), len(e["muets"]["JP"])), (32, ["Q1"], ["JP"], 3))

    def test_chaque_titre_ressemblant_sera_relu(self):
        self.assertEqual({x["ti"] for x in self.jour([.45, .5])["muets"]["JP"]} >= {"Ressemble 0", "Ressemble 1"}, True)
        self.assertEqual(len(self.jour([.5] * 8, 9000)["muets"]["JP"]), 8)

    def test_deja_dit_avant_hier(self):
        self.assertEqual(self.jour([.5], t=(FIN - datetime.timedelta(hours=40)).strftime(H))["muets"]["JP"][0]["ti"], "Ressemble 0")  # hors des vingt-quatre heures, et relu quand même
        for age in (11, 43):  # trop jeune : ses journaux n'ont pas eu le temps ; trop vieille : ils en ont peut-être parlé avant
            self.assertNotIn("muets", self.jour(age=age) if age < 24 else self.vieille(age))
        self.assertEqual(self.jour(sourds=None)["muets"], {})  # la mémoire n'a pas encore ses deux jours

    def vieille(self, age):
        """Une nouvelle qui dure : son premier titre est ancien, les autres sont du jour."""
        return self.jour([.9], t=(FIN - datetime.timedelta(hours=age)).strftime(H))

    def test_le_meme_lieu_et_le_meme_sujet_se_relisent(self):
        self.assertEqual({x["ti"] for x in self.jour([.01], k=["Q1", "Q7"], p=["PE"])["muets"]["JP"]} & {"Ressemble 0"}, {"Ressemble 0"})
        self.assertEqual(len(self.jour([.01], k=["Q1"], p=["PE"])["muets"]["JP"]), 3)

    def test_trop_de_titres_ressemblants_pour_les_relire(self):
        self.assertEqual(self.jour([.5] * 9, 9000)["muets"], {})
        self.assertEqual(self.jour([.5] * 4)["muets"], {})  # plus d'un article sur mille

    def test_une_presse_trop_peu_lue(self):
        self.assertEqual(self.jour(lus=90)["muets"], {})
        self.assertEqual((self.jour()["muets"].keys(), self.cherches), ({"JP"}, ["JP"]))
        self.assertEqual((self.jour(sourds=["JP"])["muets"], self.cherches), ({}, []))  # un de ses titres n'a pas pu être lu
        self.assertEqual(self.jour(entendues=(1,))["muets"], {})  # nous n'y reconnaissons pas les autres grandes nouvelles : c'est peut-être nous


class Parole(unittest.TestCase):
    """Le grand modèle a le dernier mot : sans sa réponse, ou s'il hésite, le site ne dit rien."""

    def edition(self, memes):
        f = editer.Fenetre()
        f.memes = memes
        e = assembler.Edition.__new__(assembler.Edition)
        e.f = f
        return e

    def test_une_absence_demande_toutes_les_reponses(self):
        tete, xs = a(0, "DE"), [a(n, "JP") for n in range(3)]
        cle = [f"{editer.identite(x)} {editer.identite(tete)}" for x in xs]
        e = {"montrer": [tete], "muets": {"JP": xs}}
        for notes, attendu in (((.01, .02, .0), True), ((.01, .6, .0), False), ((.01, .5, .0), False), ((.01, None, .0), False)):
            with self.subTest(notes):
                self.assertEqual(self.edition({c: s for c, s in zip(cle, notes, strict=True) if s is not None}).muette(e, "JP"), attendu)
        self.assertFalse(self.edition({}).muette(e | {"muets": {"JP": []}}, "JP"))

    def test_un_titre_entre_seulement_s_il_raconte_la_meme_chose(self):
        xs = [a(n, de) for n, de in enumerate(("DE", "FR", "IT", "ES", "PT"))]
        cle = [f"{editer.identite(x)} {editer.identite(xs[0])}" for x in xs]
        with mock.patch.object(editer, "montrable", lambda *_: True):
            for notes, attendu in (((.995, .999, .98, None), ["DE", "FR", "IT"]), ((.995, .98, .2, .1), []), ((None,) * 4, [])):
                with self.subTest(notes):
                    e = self.edition({c: s for c, s in zip(cle[1:], notes, strict=True) if s is not None})
                    self.assertEqual([x["de"] for x in e.confirmes({"montrer": xs})], attendu)


if __name__ == "__main__":
    unittest.main()
