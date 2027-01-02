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
from edition import assembler, editer, quarts  # noqa: E402

FIN = datetime.datetime(2026, 12, 31, 9)
H = "%Y-%m-%dT%H:%MZ"


def a(n, de, ti=None, age=3.0, r=1, **k):
    return {"u": f"https://m{n}.{de.lower()}.example/a{n}", "s": f"m{n}.{de.lower()}.example", "de": de, "r": r, "l": "fr", "ti": ti or f"Titre tout inventé {n} {de}", "t": (FIN - datetime.timedelta(hours=age)).strftime(H), **k}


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
        """Les flux donnent des titres à toute heure : ce n'est pas eux qui disent que GDELT a été lu."""
        lus = quarts.entre(FIN - datetime.timedelta(hours=24), FIN)
        m = nouvelles.Memoire([a(n, "FR", age=n) for n in range(48)], {}, None, lus)
        self.assertTrue(m.pleine(FIN))
        self.assertFalse(m.pleine(FIN, nouvelles.MEMOIRE))
        m.lus = lus[:40] + lus[48:]
        self.assertEqual((m.pleine(FIN), m.pleine(FIN, part=nouvelles.PRESQUE)), (False, True))  # assez pour comparer, pas pour dire « pas un mot »
        m.lus = lus[:40] + lus[64:]
        self.assertFalse(m.pleine(FIN, part=nouvelles.PRESQUE))

    def test_les_quarts_lus_suivent_la_memoire(self):
        m = nouvelles.Memoire([], {}, numpy.zeros((0, 1), numpy.int8), ["2026-12-29T08:45Z", "2026-12-29T09:00Z"])
        m.ajouter([a(1, "FR"), a(2, "DE")], [], FIN, ["2026-12-31T08:45Z"], lambda s: "fr" in s)
        self.assertEqual((m.lus, [x["de"] for x in m.articles]), (["2026-12-29T09:00Z", "2026-12-31T08:45Z"], ["FR"]))  # le second nous a dit non
        with tempfile.TemporaryDirectory() as d:
            m.garder(pathlib.Path(d) / "m")
            self.assertEqual(nouvelles.Memoire.relire(pathlib.Path(d) / "m").lus, m.lus)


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

    def test_un_titre_qui_nomme_le_lieu_rare_se_relit(self):
        """Un vrai cas : l'article n'avait pas de sujet connu, et son titre ne ressemblait pas. Il nommait pourtant le pays de l'événement."""
        for rare, relus in ((.5, {"Ressemble 0"}), (.005, set())):
            with mock.patch.object(nouvelles, "RARE", rare):
                self.assertEqual({x["ti"] for x in self.jour([-.01], 9000, p=["PE"])["muets"]["JP"]} & {"Ressemble 0"}, relus)

    def test_un_lieu_rare_ne_prouve_pas_que_nous_entendons(self):
        """Deux titres de sport qui nomment le pays ne disent rien des grandes nouvelles : c'est peut-être nous qui sommes sourds."""
        with mock.patch.object(nouvelles, "RARE", .5):
            self.assertEqual(self.jour([-.01, -.01], 9000, entendues=(1,), p=["PE"])["muets"], {})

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
        e.f, e.registre, e.attente, e.doute = f, mock.Mock(trouver=lambda s: "non" not in s), frozenset(), set()
        return e

    def test_une_absence_demande_toutes_les_reponses(self):
        tete, xs = a(0, "DE"), [a(n, "JP") for n in range(3)]
        cle, fait = [f"{editer.identite(x)} {editer.identite(tete)}" for x in xs], f"{editer.identite(tete)} fait"
        e = {"montrer": [tete], "muets": {"JP": xs}}
        for notes, attendu in (((.01, .0, .0), True), ((.01, .6, .0), False), ((.01, .02, .0), False), ((.01, None, .0), None)):
            with self.subTest(notes):
                self.assertEqual(self.edition({fait: 1.0} | {c: s for c, s in zip(cle, notes, strict=True) if s is not None}).muette(e, "JP"), attendu)
        self.assertIsNone(self.edition(dict.fromkeys(cle, .0)).muette(e, "JP"))  # la tête n'a pas encore prouvé qu'elle raconte un fait
        self.assertIsNone(self.edition({}).muette(e | {"muets": {"JP": []}}, "JP"))

    def test_sans_reponse_on_ne_dit_pas_que_rien_ne_manque(self):
        """Les machines de traduction ont manqué : la question reste ouverte, pour ce pays et pour lui seul."""
        xs, muets = [a(n, de) for n, de in enumerate(("DE", "FR", "IT", "ES"))], {"JP": [a(9, "JP")], "PE": [a(8, "PE")]}
        oui = {f"{editer.identite(xs[0])} fait": 1.0} | {f"{editer.identite(x)} {editer.identite(xs[0])}": 1.0 for x in xs[1:]}
        for memes, attendu in ((oui | {f"{editer.identite(muets['PE'][0])} {editer.identite(xs[0])}": .0}, {"JP"}), ({}, {"JP", "PE"})):
            with mock.patch.object(editer, "montrable", lambda *_: True), mock.patch.object(assembler.Edition, "titre", lambda *_: 0):
                e = self.edition(memes)
                e.nouvelles = [{"montrer": xs, "muets": muets, "pays": ["DE", "FR", "IT", "ES"], "sujets": [], "articles": []}]
                absents = e.les_evenements()[2]
                self.assertEqual((e.doute, list(absents)), (attendu, ["PE"] if attendu == {"JP"} else []))

    def test_le_titre_de_tete_est_le_meme_partout(self):
        """Le premier titre vise un vote en France : la question se pose, et se relit, avec le suivant."""
        xs = [a(0, "DE", e=1), *(a(n, de) for n, de in enumerate(("FR", "IT", "ES"), 1))]
        f = editer.Fenetre()
        _, questions = editer.accueillir(f, [{"montrer": xs, "muets": {}}])
        self.assertEqual({t["u"] for _, t in questions if t}, {xs[1]["u"]})
        self.assertEqual([x["u"] for x, t in questions if not t], [x["u"] for x in xs[1:]])  # un fait précis ? La tête, et celles qui la remplaceraient
        with mock.patch.object(editer, "montrable", lambda *_: True):
            self.assertEqual([x["de"] for x in self.edition({f"{editer.identite(x)} {editer.identite(t) if t else 'fait'}": 1.0 for x, t in questions}).confirmes({"montrer": xs})], ["FR", "IT", "ES"])

    def test_une_tete_trop_vague_laisse_sa_place(self):
        xs = [a(n, de) for n, de in enumerate(("DE", "FR", "IT", "ES", "PT"))]
        f, e, i = editer.Fenetre(), {"montrer": xs, "muets": {}}, editer.identite
        f.memes = {f"{i(xs[0])} fait": .1}
        self.assertEqual(editer.la_tete(f, e), xs[1])
        _, questions = editer.accueillir(f, [e])
        self.assertEqual({t["u"] for _, t in questions if t}, {xs[1]["u"]})
        with mock.patch.object(editer, "montrable", lambda *_: True):
            oui = {f"{i(x)} {i(xs[1])}": 1.0 for x in xs}
            self.assertEqual(self.edition(f.memes | oui).confirmes(e), [])  # la remplaçante n'a pas encore répondu
            self.assertEqual(len(self.edition(f.memes | oui | {f"{i(xs[1])} fait": .9}).confirmes(e)), 5)
        f.memes |= {f"{i(x)} fait": .1 for x in xs[:3]}
        self.assertIsNone(editer.la_tete(f, e))  # trois titres vagues : ce n'est pas un événement
        self.assertEqual(editer.accueillir(f, [e])[1], [])
        self.assertEqual(editer.confirmes(f, e), [])

    def test_la_tete_montree_raconte_toujours_un_fait(self):
        """Le premier titre est trop vague, le deuxième est dans une langue que nous ne montrons pas : aucun des deux ne se met en tête."""
        xs = [a(n, de) for n, de in enumerate(("DE", "RS", "IT", "ES", "PT"))]
        xs[1]["l"] = "sr"
        f, e, i = editer.Fenetre(), {"montrer": xs, "muets": {}, "pays": [x["de"] for x in xs], "sujets": []}, editer.identite
        f.memes = {f"{i(xs[0])} fait": .1}
        self.assertEqual((editer.la_tete(f, e), [x["u"] for x, t in editer.accueillir(f, [e])[1] if not t]), (xs[2], [xs[2]["u"], xs[3]["u"]]))
        f.memes |= {f"{i(xs[2])} fait": .9, f"{i(xs[3])} fait": .1} | {f"{i(x)} {i(xs[2])}": 1.0 for x in xs}
        f.prives = {i(x): 0 for x in xs}
        ed = self.edition(f.memes)
        ed.f = f
        self.assertEqual([x["de"] for x in ed.confirmes(e)], ["IT", "DE", "ES", "PT"])
        ed.nouvelles = [e]
        with mock.patch.object(assembler, "SEPT", 4), mock.patch.object(assembler.Edition, "titre", lambda _, x: x["de"]):
            r, comparer, _ = ed.les_evenements()
        self.assertEqual((r["e1"]["tete"], r["e1"]["t"], len(comparer[0]["lignes"])), ("IT", ["IT"], 4))  # les titres vagues se comparent, ils ne se mettent jamais en tête
        f.prives[i(xs[2])] = 1  # la tête expose quelqu'un : plus aucun titre prouvé ne peut se montrer
        self.assertEqual(ed.confirmes(e), [])

    def test_une_absence_qu_on_ne_peut_pas_montrer_n_est_pas_oubliee(self):
        """L'événement est vrai et le Japon n'en dit rien, mais la tête expose quelqu'un : le site dit qu'il ne sait pas, jamais « aucun sujet absent »."""
        xs, i = [a(n, de) for n, de in enumerate(("DE", "FR", "IT", "ES"))], editer.identite
        jp, pe = a(9, "JP"), a(8, "PE")
        oui = {f"{i(xs[0])} fait": 1.0, f"{i(xs[1])} fait": .1, f"{i(xs[2])} fait": .1} | {f"{i(x)} {i(xs[0])}": 1.0 for x in xs[1:]} | {f"{i(jp)} {i(xs[0])}": .0, f"{i(pe)} {i(xs[0])}": 1.0}
        for prive, lien, doute, absents in ((0, 1.0, set(), ["JP"]), (1, 1.0, {"JP"}, []), (1, .0, set(), [])):  # le dernier : un mélange n'est pas un événement, rien ne lui manque
            with self.subTest((prive, lien)), mock.patch.object(assembler.Edition, "titre", lambda *_: 0):
                e = self.edition(oui | {f"{i(x)} {i(xs[0])}": lien for x in xs[1:]})
                e.f.prives = {i(x): 0 for x in xs} | {i(xs[0]): prive}
                e.nouvelles = [{"montrer": xs, "muets": {"JP": [jp], "PE": [pe]}, "pays": ["DE", "FR", "IT", "ES"], "sujets": []}]
                self.assertEqual((list(e.les_evenements()[2]), e.doute), (absents, doute))

    def test_un_melange_ne_met_rien_en_doute_meme_loin_dans_la_liste(self):
        """Au septième rang, quelques titres seulement sont relus : les autres ne manquent à personne."""
        i, jp = editer.identite, a(99, "JP")
        es = [{"montrer": [a(20 * k + n, de) for n, de in enumerate(("DE", "FR", "IT", "ES"))], "muets": {}, "pays": [], "sujets": []} for k in range(editer.COMPARES)]
        es.append({"montrer": [a(500 + n, "DE") for n in range(15)], "muets": {"JP": [jp]}, "pays": [], "sujets": []})
        f = editer.Fenetre()
        _, questions = editer.accueillir(f, es)
        self.assertLess(sum(1 for x, t in questions if t and t["u"] == es[-1]["montrer"][0]["u"]), 14)
        for lien, doute in ((.0, set()), (None, {"JP"})):
            e = self.edition({f"{i(x)} {i(t) if t else 'fait'}": 1.0 if not t else .0 for x, t in questions if t is None or x["u"] == jp["u"] or lien is not None})
            e.nouvelles = es
            e.les_evenements()
            self.assertEqual(e.doute, doute, lien)

    def test_trop_peu_d_accords_n_est_pas_un_evenement(self):
        xs, i = [a(n, "DE") for n in range(8)], editer.identite
        for oui, attendu in ((2, 0), (3, 0), (4, 4)):  # avec la tête ; il en faut trois, et la moitié des réponses
            f = editer.Fenetre()
            f.memes = {f"{i(xs[0])} fait": 1.0} | {f"{i(x)} {i(xs[0])}": 1.0 if n < oui else .0 for n, x in enumerate(xs)}
            self.assertEqual(len(editer.accords(f, {"montrer": xs})), attendu)

    def test_aucun_titre_ne_peut_dire_l_evenement(self):
        """Ils sont tous dans une langue que nous ne montrons pas : ce n'est pas « aucun sujet absent »."""
        xs = [a(n, "RS") | {"l": "sr"} for n in range(4)]
        e = self.edition({})
        e.nouvelles = [{"montrer": xs, "muets": {"JP": [a(9, "JP")]}, "pays": [], "sujets": []}]
        self.assertEqual((e.les_evenements()[2], e.doute), ({}, {"JP"}))
        for vagues, doute in ((2, {"JP"}), (3, set())):  # deux titres vagues et pas de troisième à essayer : on ne sait pas ; trois vagues : ce n'est qu'un sujet
            ys = [a(n, "DE") for n in range(vagues)]
            e = self.edition({f"{editer.identite(y)} fait": .1 for y in ys})
            e.nouvelles = [{"montrer": ys + xs, "muets": {"JP": [a(9, "JP")]}, "pays": [], "sujets": []}]
            e.les_evenements()
            self.assertEqual(e.doute, doute)

    def test_un_evenement_trop_vague_ne_prend_la_place_de_personne(self):
        f, i = editer.Fenetre(), editer.identite
        es = [{"montrer": [a(10 * k + n, de) for n, de in enumerate(("DE", "FR", "IT", "ES"))], "muets": {}} for k in range(editer.COMPARES + 1)]
        f.memes = {f"{i(x)} fait": .1 for x in es[0]["montrer"][:3]}
        montrer, questions = editer.accueillir(f, es)
        vus = {x["u"] for x in montrer}
        self.assertFalse(vus & {x["u"] for x in es[0]["montrer"]})  # rien à traduire pour lui
        self.assertTrue({x["u"] for x in es[-1]["montrer"]} <= vus and questions)

    def test_un_media_qui_vient_de_dire_non_quitte_les_evenements(self):
        xs = [a(n, de) for n, de in enumerate(("DE", "FR", "IT", "ES"))]
        xs[3]["s"] = "non.example"
        with mock.patch.object(editer, "montrable", lambda *_: True):
            self.assertEqual([x["de"] for x in self.edition({f"{editer.identite(xs[0])} fait": 1.0} | {f"{editer.identite(x)} {editer.identite(xs[0])}": 1.0 for x in xs}).confirmes({"montrer": xs})], ["DE", "FR", "IT"])

    def test_une_reponse_illisible_n_est_pas_un_non(self):
        self.assertIsNone(assembler.meme.lire([{"token": "?", "logprob": -0.01}]))
        self.assertEqual(assembler.meme.lire([{"token": "B", "logprob": 0.0}]), 0.0)

    def test_un_titre_entre_seulement_s_il_raconte_la_meme_chose(self):
        xs = [a(n, de) for n, de in enumerate(("DE", "FR", "IT", "ES", "PT"))]
        cle = [f"{editer.identite(x)} {editer.identite(xs[0])}" for x in xs]
        with mock.patch.object(editer, "montrable", lambda *_: True):
            for notes, attendu in (((.995, .999, .98, None), ["DE", "FR", "IT"]), ((.995, .98, .2, .1), []), ((None,) * 4, [])):
                with self.subTest(notes):
                    e = self.edition({f"{editer.identite(xs[0])} fait": 1.0} | {c: s for c, s in zip(cle[1:], notes, strict=True) if s is not None})
                    self.assertEqual([x["de"] for x in e.confirmes({"montrer": xs})], attendu)


if __name__ == "__main__":
    unittest.main()
