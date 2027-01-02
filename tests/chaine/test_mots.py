"""Les mots qui changent, dans « Comparer » : dans le doute, rien n'est surligné. Tous les titres sont inventés."""
import contextlib
import pathlib
import sys
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
from edition import assembler, editer  # noqa: E402
from traduction import traduire  # noqa: E402
from tri import mots  # noqa: E402

TITRES = [("DE", "de", "Bericht: Nordland beschießt Hafen von Solm", "beschießt"), ("FR", "fr", "Nordland bombarde le port de Solm", "bombarde"),
          ("IT", "it", "Nordland bombarda il porto di Solm", "bombarda"), ("ES", "es", "Nordland relanza la guerra en Solm", "relanza la guerra"),
          ("PT", "pt", "Nordland bombardeia o porto de Solm", "bombardeia"), ("PL", "pl", "Nordland ostrzelał port w Solm", "ostrzelał"), ("NL", "nl", "Haven van Solm onder vuur", "onder vuur")]


def titre(n):
    de, langue, texte, _ = TITRES[n]
    return {"u": f"https://journal-{n}.example/a", "s": f"journal-{n}.example", "r": 1, "t": "2027-01-01T10:00Z", "de": de, "l": langue, "ti": texte}


class Faux:
    """Un grand modèle qui répond par cœur, et qui s'arrête après tant de réponses."""

    def __init__(self, combien=10**6, autre="guerre|guerra"):
        self.combien, self.autre, self.questions = combien, autre, []

    def _une(self, x):
        self.questions.append(x)
        self.combien -= 1
        return self.combien >= 0

    def copier(self, q, case):
        if not self._une(q):
            return None
        if "Translation (fr)" in q:
            return "relance la guerre"
        return next(m for _, _, t, m in TITRES if t in q)

    def opposer(self, x, y, case):
        return (0.97 if any(m in z["m"] for z in (x, y) for m in self.autre.split("|")) else 0.02) if self._une((x["id"], y["id"])) else None


def evenement():
    xs = [titre(n) for n in range(7)]
    return {"montrer": xs, "pays": [x["de"] for x in xs], "sujets": [], "muets": {}}


def fenetre(e):
    f = editer.Fenetre(e["montrer"])
    tete = editer.identite(e["montrer"][0])
    f.memes = {f"{editer.identite(a)} {tete}": 1.0 for a in e["montrer"][1:]} | {f"{tete} fait": 1.0}
    f.prives = {editer.identite(a): 0 for a in e["montrer"]}
    f.traductions = {editer.identite(e["montrer"][3]): {"t": {"fr": "Nordland relance la guerre à Solm"}, "r": {}}}
    return f


class Placer(unittest.TestCase):
    def test_lettre_pour_lettre_une_fois_et_en_mots_entiers(self):
        for texte, copie, place in (("Le port est bombardé", "bombardé", [12, 20]), ("Le port est bombardé", "« bombardé ».", [12, 20]), ("Le port est bombardé", "bombarde", None), ("Le port est bombardé", "bombard", None),
                                    ("Coup sur coup", "coup", [9, 13]), ("coup sur coup", "coup", None), ("Le port est bombardé", "NONE", None), ("Le port est bombardé", "Le port est bombardé", None), ("Le port est bombardé", "", None),
                                    ("北国轰炸索尔姆港口", "轰炸", [2, 4]), ("Plus de 12", "12", None)):
            with self.subTest(f"{texte} {copie}"):
                self.assertEqual(mots.placer(texte, copie), place)


class Reference(unittest.TestCase):
    def test_il_faut_les_deux_sens(self):
        self.assertTrue(mots.differe("a", "b", {"a b": .95, "b a": .91}))
        self.assertIs(mots.differe("a", "b", {"a b": .95, "b a": .5}), False)
        self.assertIs(mots.differe("a", "b", {"b a": .5}), False)  # un seul sens suffit pour dire « pareil »
        self.assertIsNone(mots.differe("a", "b", {"a b": .95}))

    def test_un_premier_titre_a_part_laisse_sa_place(self):
        autres = {mots.paire(x, y): .99 if "a" in (x, y) else .01 for x in "abcd" for y in "abcd" if x != y}
        self.assertEqual(mots.reference([*"abcd"], autres), ("b", ["a"]))

    def test_personne_ne_ressemble_a_personne(self):
        autres = {mots.paire(x, y): .99 for x in "abcd" for y in "abcd" if x != y}
        self.assertIsNone(mots.reference([*"abcd"], autres))
        self.assertEqual(mots.a_demander([*"abcd"], autres), [])

    def test_une_reponse_manque(self):
        self.assertIsNone(mots.reference([*"abc"], {"a b": .01}))
        self.assertEqual(mots.a_demander([*"abc"], {"a b": .01, "a c": .99}), [("c", "a")])


@mock.patch.object(editer.mots, "PROUVE", True)
class Chaine(unittest.TestCase):
    def setUp(self):
        for cible in (mock.patch.object(editer, "montrable", lambda *_: True), mock.patch.object(editer, "langues_sures", lambda: None)):
            cible.start()
            self.addCleanup(cible.stop)

    def page(self, f, e):
        """Les mots surlignés, tels que le site les reçoit."""
        x = assembler.Edition.__new__(assembler.Edition)
        x.f, x.registre, x.nouvelles, x.doute = f, types.SimpleNamespace(trouver=lambda s: True), [e], set()
        with mock.patch.object(assembler.Edition, "titre", lambda _, a: a["ti"]):
            (c,) = x.les_evenements()[1]
        return {y["t"]: {v: [y["t"][a:b] if v == "o" else (a, b) for a, b in p] for v, p in y["mots"].items()} for y in c["lignes"] if "mots" in y}

    def test_d_une_mise_a_jour_a_l_autre(self):
        """Les mots de la référence et ceux du titre qui en diffère, dans l'original et la traduction. Rien tant que tout n'est pas lu."""
        e = evenement()
        f = fenetre(e)
        self.assertEqual(self.page(f, e), {})
        (ligne,) = editer.a_surligner(f, [e])
        f.recevoir([traduire.surligner(Faux(9), ligne, time.time() + 9)])
        self.assertEqual((len(f.mots), len(f.autres), self.page(f, e)), (7, 2, {}))
        (ligne,) = editer.a_surligner(f, [e])
        suite = Faux()
        f.recevoir([traduire.surligner(suite, ligne, time.time() + 9)])
        self.assertEqual(len(suite.questions), 4 + 1 + 1)  # les quatre titres qui restent, l'autre sens pour celui qui diffère, sa traduction
        self.assertEqual(self.page(f, e), {TITRES[0][2]: {"o": ["beschießt"]}, TITRES[3][2]: {"o": ["relanza la guerra"]}})  # la référence n'a pas de traduction en français : rien n'y est surligné
        f.mots[editer.identite(e["montrer"][0])]["r"] = {"fr": "pilonne"}
        f.traductions[editer.identite(e["montrer"][0])] = {"t": {"fr": "Nordland pilonne le port de Solm"}, "r": {}}
        self.assertEqual(self.page(f, e)[TITRES[3][2]]["fr"], [(9, 9 + len("relance la guerre"))])
        self.assertEqual(editer.a_surligner(f, [e]), [])  # plus rien à demander

    def test_l_etat_se_garde_et_s_oublie(self):
        e = evenement()
        f = fenetre(e)
        f.recevoir([traduire.surligner(Faux(), *editer.a_surligner(f, [e]), time.time() + 9)])
        del f.articles[e["montrer"][3]["u"]]
        f.oublier_les_questions()
        i = editer.identite(e["montrer"][3])
        self.assertTrue(f.mots and f.autres)
        self.assertFalse(i in f.mots or any(i in k for k in f.autres))

    def test_sans_preuve_rien_ne_se_demande_ni_ne_se_surligne(self):
        f = fenetre(e := evenement())
        f.recevoir([traduire.surligner(Faux(), *editer.a_surligner(f, [e]), time.time() + 9)])
        self.assertTrue(self.page(f, e))
        with mock.patch.object(editer.mots, "PROUVE", False):
            self.assertEqual((editer.a_surligner(fenetre(e), [e]), self.page(f, e)), ([], {}))

    def test_moins_de_sept_pays_ou_pas_le_meme_evenement(self):
        e = evenement()
        f = fenetre(e)
        f.memes[next(iter(f.memes))] = 0.2
        self.assertEqual(editer.a_surligner(f, [e]), [])

    def test_le_temps_est_fini(self):
        e = evenement()
        f = fenetre(e)
        r = traduire.surligner(Faux(), *editer.a_surligner(f, [e]), time.time() - 1)
        self.assertEqual((r["mots"], r["autres"]), ({}, {}))

    def test_jamais_un_mot_surligne_sans_son_vis_a_vis(self):
        """En français, la référence a une traduction où ses mots ne se retrouvent pas : rien n'est surligné dans cette langue."""
        xs = [{"id": i, "l": "de", "ti": ti, "m": m, "t": {"fr": fr}, "r": {"fr": r}} for i, ti, m, fr, r in (("a", "Es beschießt den Hafen", "beschießt", "Le port est bombardé", "tire"), ("b", "Es trifft den Hafen", "trifft", "Il touche le port", "touche"), ("c", "Nordland relanza la guerra en Solm", "relanza la guerra", "Nordland relance la guerre à Solm", "relance la guerre"), ("d", "Nordland bombarda il porto", "bombarda", "Nordland bombarde le port", "bombarde"))]
        autres = {"a b": .01, "a d": .01, "a c": .99, "c a": .99}
        self.assertEqual({i: sorted(x) for i, x in mots.surligner(xs, autres).items()}, {"a": ["o"], "c": ["o"]})
        xs[0]["r"]["fr"] = "bombardé"
        self.assertEqual({i: sorted(x) for i, x in mots.surligner(xs, autres).items()}, {"a": ["fr", "o"], "c": ["fr", "o"]})
        xs[0]["t"] = {}  # sans traduction, la référence n'est pas sur la page française, sauf si elle est en français
        self.assertEqual(sorted(mots.surligner(xs, autres)["c"]), ["o"])
        xs[0]["l"] = "fr"
        self.assertEqual(sorted(mots.surligner(xs, autres)["c"]), ["fr", "o"])

    def test_une_reponse_illisible_ne_bloque_pas_l_evenement(self):
        m = traduire.Modele.__new__(traduire.Modele)
        x, y = ({"id": i, "l": "fr", "ti": "Un titre", "m": "titre"} for i in "xy")
        for reponse, attendu in (({"logprobs": {"content": [{"top_logprobs": [{"token": "Yes", "logprob": -.01}]}]}}, 0.0), ({}, None)):
            m._demander = lambda *_, _r=reponse, **__: _r
            self.assertEqual(m.opposer(x, y, 0), attendu)

    def test_dans_le_programme_entier(self):
        """La ligne voyage avec les titres, et ses réponses reviennent à côté des leurs."""
        e = evenement()
        lignes = editer.a_surligner(fenetre(e), [e])
        part = editer.partager([*lignes, {"id": "x", "pour": ["PT"], "part": []}], 2)
        self.assertEqual(sorted(len(x) for x in part), [1, 1])
        sortie = traduire.verser([], lambda: contextlib.nullcontext(Muet()), lambda: contextlib.nullcontext(Muet()), 1.0, None, evenements=lignes)
        self.assertEqual([(x["id"], len(x["mots"])) for x in sortie], [(lignes[0]["id"], 7)])


class Muet(Faux, traduire.Modele):
    def __init__(self):
        Faux.__init__(self)
        self.cases = 1


if __name__ == "__main__":
    unittest.main()
