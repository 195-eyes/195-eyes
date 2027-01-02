"""De la tranche à l'édition : ce qui compte, ce qui se montre, et ce qui ne doit jamais sortir. Titres et médias inventés."""
import contextlib
import datetime
import fnmatch
import io
import json
import pathlib
import re
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[2] / "chaine"), str(pathlib.Path(__file__).resolve().parents[2] / "chaine/tri"), str(pathlib.Path(__file__).resolve().parents[2] / "chaine/collecte"), str(pathlib.Path(__file__).resolve().parents[2] / "scripts")]
import refus  # noqa: E402
import reseau  # noqa: E402
import retirer  # noqa: E402
import robots  # noqa: E402
from edition import assembler, editer, garde, horaire, juger, menage, quarts, silence, themes, tranche  # noqa: E402
from registre import Media, Registre  # noqa: E402
from tri import juge3  # noqa: E402

HEURE = "2026-12-31T09:00Z"
MIDI = datetime.datetime(2026, 12, 31, 9, tzinfo=datetime.UTC)
OUI, HESITE, MOYEN, NON, A_PART = [.01, .01, .98], [.02, .03, .95], [.2, .2, .6], [.98, .01, .01], [.01, .98, .01]


class Medias:
    """Un registre inventé : « a1.de » est allemand et reconnu, « b1.de » allemand et seulement inscrit."""

    def __init__(self):
        self.vus = {}

    def langues_du_pays(self, pays):
        return {"DE": ("de",), "FR": ("fr",), "JP": ("ja",)}.get(pays, ())

    def trouver(self, site):
        if not site.endswith((".de", ".fr", ".jp", ".tv")):
            return None
        return self.vus.setdefault(site, Media(site, site[-2:].upper(), f"Journal {site}", site.startswith("a"), etat={"controle": "contrôlé par l'État", "source": "State Media Monitor"} if site == "a9.de" else None))


def article(n, site, titre=None, pays=("FR",), sur=1, heure="2026-12-31T08:00Z", **plus):
    """Une ligne de tranche. Le titre est inventé, long comme un vrai."""
    a = {"u": f"https://{site}/{n}", "s": site, "de": site[-2:].upper(), "r": int(site.startswith("a")), "l": {"jp": "ja", "br": "pt"}.get(site[-2:], site[-2:]), "ti": titre or f"Un titre inventé numéro {n} sur {site}", "t": heure}
    if pays:
        a |= {"p": {p: [sur, f"{p} ? {n}"] for p in pays}, "x": f"{a['ti']} — un résumé secret"}
    return a | plus


def notes(xs, s=OUI):
    return {juger.empreinte(q, a["x"]): s for a in xs for _, q in a.get("p", {}).values()}


def fenetre(*paires):
    """Une fenêtre faite de lots : (articles, réponse du second juge)."""
    f = editer.Fenetre()
    for xs, s in paires:
        f.ajouter(xs, notes(xs, s))
    return f


def confirmer(f, sauf=(), prives=()):
    f.recevoir({"id": editer.identite(a), "v": {p: 0.0 if a["u"] in sauf else 1.0 for p in a["p"]}, "w": {p: 0.0 if a["u"] in sauf else 1.0 for p in a["p"]}, "q": int(a["u"] in prives), "t": {"fr": f"Traduction de {a['u']}"}, "r": {}} for a in list(f.articles.values()) if "p" in a)
    return f


class Partage(unittest.TestCase):
    def test_chaque_question_va_a_une_seule_machine(self):
        xs = [article(n, "a1.de") for n in range(300)] + [article(n, "a1.de") for n in range(100)]
        parts = [{e for e, _, _ in juger.travail(xs, i, 4)} for i in (1, 2, 3, 4)]
        self.assertEqual(sum(map(len, parts)), 300)
        self.assertEqual(len(set.union(*parts)), 300)
        self.assertGreater(min(map(len, parts)), 40)

    def test_les_medias_reconnus_d_abord(self):
        xs = [article(1, "b1.de"), article(2, "a1.de"), article(3, "b2.de"), article(4, "a2.de")]
        self.assertEqual(sorted(q for _, q, _ in juger.travail(xs, 1, 1)[:2]), ["FR ? 2", "FR ? 4"])


class Tranche(unittest.TestCase):
    def test_une_ligne_par_article_utile(self):
        with mock.patch.object(tranche, "Registre", Medias):
            tranche._outils.cache_clear()
            try:
                x = tranche.lire({"u": "https://a1.de/1", "site": "a1.de", "l": "fr", "titre": "La France signe un accord avec l'Allemagne", "resume": "Un résumé.", "t": "2026-12-31T08:00Z"})
                rien = tranche.lire({"u": "https://a1.de/2", "site": "a1.de", "l": "fr", "titre": "Un chat perdu retrouve sa maison", "resume": "", "t": "2026-12-31T08:00Z"})
                danois = tranche.lire({"u": "https://a1.de/3", "site": "a1.de", "l": "da", "titre": "The governor presents her new school reform to the French parliament", "resume": "", "t": "2026-12-31T08:00Z"})
                inconnu = tranche.lire({"u": "https://ailleurs.test/2", "site": "ailleurs.test", "l": "fr", "titre": "La France signe", "resume": "", "t": "2026-12-31T08:00Z"})
            finally:
                tranche._outils.cache_clear()
        self.assertEqual((x["de"], sorted(x["p"])), ("DE", ["FR"]))  # l'Allemagne vue par un journal allemand ne compte pas
        self.assertIn("résumé", x["x"])
        self.assertNotIn("p", rien)
        self.assertNotIn("x", rien)
        self.assertIsNone(inconnu)
        self.assertEqual(danois["l"], "en")  # GDELT le disait danois


class Vingt4Heures(unittest.TestCase):
    def test_le_resume_ne_reste_pas(self):
        f = fenetre(([article(1, "a1.de")], OUI))
        with tempfile.TemporaryDirectory() as d:
            c = pathlib.Path(d) / "etat.jsonl.gz"
            f.garder(c)
            self.assertNotIn("secret", "".join(json.dumps(x, ensure_ascii=False) for x in tranche.ouvrir(c)))
            g = editer.Fenetre.relire(c)
        self.assertEqual((g.articles, g.lus, g.tiers), (f.articles, f.lus, f.tiers))
        self.assertEqual(editer.Fenetre.relire(pathlib.Path("nulle-part.gz")).articles, {})

    def test_tout_s_efface_apres_vingt_quatre_heures(self):
        f = confirmer(fenetre(([article(1, "a1.de", heure="2026-12-30T08:59Z"), article(2, "a1.de", heure="2026-12-30T09:00Z")], OUI)))
        f.vieillir(MIDI)
        self.assertEqual(list(f.articles), ["https://a1.de/2"])
        self.assertEqual((len(f.tiers), len(f.traductions), f.par_pays()["DE"]["articles"]), (1, 1, 1))

    def test_un_article_revu_ne_compte_pas_deux_fois(self):
        xs = [article(1, "a1.de"), article(2, "b1.de", pays=())]
        f = fenetre((xs, OUI))
        self.assertEqual(f.ajouter([xs[0]], notes(xs)), 0)
        self.assertEqual(f.par_pays()["DE"], {"medias": 2, "reconnus": 1, "articles": 2})

    def test_le_meme_article_sous_deux_adresses_compte_une_fois(self):
        """GDELT donne « www. », « cdn. », « m. » ou « ?source=… » pour le même article. Le même titre à un autre chemin, ou un autre titre au même, reste un autre article."""
        a = lambda u, ti="Le pont inventé de Valmer ferme ce soir", **x: article(1, "a1.de", ti) | {"u": f"https://{u}"} | x
        xs = [a("cdn.a1.de/pont-ferme"), a("a1.de/pont-ferme?source=accueil"), a("www.a1.de/pont-ferme/"), a("a1.de/pont-ferme-2"), a("a1.de/pont-ferme", "Le pont inventé de Valmer rouvre demain")]
        f = fenetre((xs, OUI))
        self.assertEqual(list(f.articles), ["https://www.a1.de/pont-ferme/", "https://a1.de/pont-ferme-2", "https://a1.de/pont-ferme"])
        self.assertEqual(f.par_pays()["DE"]["articles"], 3)
        with tempfile.TemporaryDirectory() as d:  # et la mise à jour suivante s'en souvient
            f.garder(pathlib.Path(d) / "etat.gz")
            self.assertEqual(editer.Fenetre.relire(pathlib.Path(d) / "etat.gz").ajouter([a("m.a1.de/pont-ferme")], {}), 0)
        for n, titre, fins in (
                (1, "大桥今晚关闭", ("", "?source=home", "?from=app", "?utm_source=x&utm_medium=y")),  # un titre chinois est court : la provenance n'y change rien non plus
                (1, "Le pont inventé de Valmer ferme ce soir", ("?id=7", "?id=7&dsrc=abc", "/amp?id=7", "/?cat_id=2&id=7")),
                (3, "A1 Nouvelles", ("?id=0", "?id=1", "?id=2")), (3, "A1 Nouvelles, toute l'actualité de Valmer", ("?nid=0", "?p=1", "?p=2")),  # le titre du site, pas celui de l'article
                (2, "A1 Nouvelles", ("?ville=x", "?ville=y")), (2, "Le pont inventé de Valmer ferme ce soir", ("-a", "-b"))):
            with self.subTest(titre, fins=fins):
                self.assertEqual(len(fenetre(([a(f"www.a1.de/lire{x}", titre) for x in fins], OUI)).articles), n)
        f.vus = {}  # un état écrit avant cette règle
        self.assertEqual(f.ajouter([a("m.a1.de/pont-ferme")], {}), 0)

    def test_le_lieu_part_avec_la_question(self):
        """Seulement pour le pays que le titre ne nomme pas, et seulement si une question se pose encore."""
        f = fenetre(([article(n, s, titre=f"Le ministre ferme le pont de la ville {fin}") for n, (s, fin) in enumerate((("a1.de", "haut"), ("a2.de", "1")))], OUI))
        dit = lambda titre, resume, langue, pays: f"{pays} {langue}" if titre.endswith("1") else ""  # noqa: E731
        lignes = editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f), lieux=dit)
        self.assertEqual({(x["titre"][-1], json.dumps(x.get("lieux"))) for x in lignes}, {("t", "null"), ("1", '{"FR": "FR de"}')})
        vus = []
        editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f), resumes={a["u"]: "Un résumé" for a in f.articles.values()}, lieux=lambda titre, resume, langue, pays: vus.append(resume) or "")
        self.assertEqual({*vus}, {"Un résumé"})  # sans lui, un pays nommé plus bas passerait pour absent

    def test_un_titre_retire_ne_revient_pas_sous_une_autre_adresse(self):
        with mock.patch.object(editer, "retraits", return_value=frozenset({editer.identite({"u": "https://www.a1.de/pont-ferme"})})):
            for u in ("https://www.a1.de/pont-ferme", "https://a1.de/pont-ferme/", "https://cdn.a1.de/pont-ferme", "https://m.a1.de/pont-ferme?source=accueil"):
                self.assertTrue(editer.retire(u), u)
            for u in ("https://www.a1.de/pont-ouvert", "https://www.b1.de/pont-ferme", ""):
                self.assertFalse(editer.retire(u), u)
        self.assertFalse(editer.retire("https://www.a1.de/pont-ferme"))
        with mock.patch.object(editer, "retraits", return_value=frozenset({editer.identite({"u": "https://a1.de/v.php?id=5"}), editer.identite({"u": "https://a1.de/x"}), editer.identite({"u": "https://a1.de/y/amp"})})):
            for u, parti in (("https://a1.de/v.php?id=5&utm_source=x", True), ("https://a1.de/v.php?id=6", False), ("https://a1.de/v.php", False), ("https://amp.a1.de/x/amp/", True), ("https://a1.de/x/amp-hours", False), ("https://a1.de/y", True)):
                self.assertEqual(editer.retire(u), parti, u)

    def test_un_flux_relu_huit_fois_ne_gonfle_rien(self):
        """Un article sans pays ni sujet n'est pas gardé : il faut pourtant se souvenir de l'avoir compté, d'une mise à jour à l'autre."""
        xs, f = [article(n, "b1.de", pays=()) for n in range(10)], editer.Fenetre()
        with tempfile.TemporaryDirectory() as d:
            for _ in range(8):
                f.ajouter(xs, {})
                f.vieillir(MIDI)
                f.garder(pathlib.Path(d) / "etat.gz")
                f = editer.Fenetre.relire(pathlib.Path(d) / "etat.gz")
        self.assertEqual(f.par_pays()["DE"]["articles"], 10)
        f.vieillir(MIDI + datetime.timedelta(days=2))
        self.assertEqual(f.vus, {})

    def test_sans_reponse_du_second_juge_rien_ne_compte(self):
        f = editer.Fenetre()
        f.ajouter([article(1, "a1.de"), article(2, "a2.de")], {})
        self.assertEqual(editer.regards(f, {}), ({}, {}))


class QuiParle(unittest.TestCase):
    def test_le_plus_severe_des_deux_crans(self):
        """Un pays monte après son examen, ou après le contrôle de la semaine. L'un n'efface jamais l'autre."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(editer, "RACINE", pathlib.Path(d)):
            (pathlib.Path(d) / "referentiel").mkdir()
            self.assertEqual(editer.crans(), {})
            for nom, x in (("seuils-examens", {"LU": 1, "VU": 1}), ("seuils", {"LU": 2, "FR": 1, "VU": 0})):
                (pathlib.Path(d) / f"referentiel/{nom}.json").write_text(json.dumps(x), encoding="utf-8")
            self.assertEqual(editer.crans(), {"LU": 2, "VU": 1, "FR": 1})

    def parlent(self, *paires, crans=None):
        return {p: sorted(d) for p, d in editer.regards(fenetre(*paires), crans or {})[0].items()}

    def test_deux_medias_dont_un_reconnu(self):
        autre = article(9, "a3.de", pays=())
        for nom, xs, attendu in (("deux reconnus", ["a1.de", "a2.de"], {"FR": ["DE"]}), ("un reconnu", ["a1.de", "b1.de"], {"FR": ["DE"]}), ("aucun reconnu", ["b1.de", "b2.de"], {}), ("un seul des deux lus", ["a1.de"], {})):
            with self.subTest(nom):
                self.assertEqual(self.parlent(([autre, *(article(n, s) for n, s in enumerate(xs))], OUI)), attendu)
        self.assertEqual(self.parlent(([article(1, "a1.de")], OUI)), {"FR": ["DE"]})  # le seul journal que nous lisons
        self.assertEqual(self.parlent(([article(1, "b1.de")], OUI)), {})

    def test_seul_oui_compte(self):
        for s in (MOYEN, NON, A_PART):
            self.assertEqual(self.parlent(([article(1, "a1.de"), article(2, "a2.de")], s)), {})
        self.assertEqual(self.parlent(([article(1, "a1.de", sur=0), article(2, "a2.de", sur=0)], [.03, .03, .94])), {})  # un doute demande plus de sûreté
        self.assertEqual(self.parlent(([article(1, "a1.de"), article(2, "a2.de")], [.03, .03, .94])), {"FR": ["DE"]})

    def test_un_cran_de_plus_apres_des_erreurs(self):
        xs = ([article(1, "a1.de"), article(2, "a2.de")], [.03, .02, .945])
        self.assertEqual(self.parlent(xs), {"FR": ["DE"]})
        self.assertEqual(self.parlent(xs, crans={"FR": 1}), {})

    def test_un_oeil_ne_s_ouvre_que_si_les_trois_juges_sont_d_accord(self):
        xs = [article(1, "a1.de"), article(2, "b1.de"), article(3, "a2.de")]
        f = fenetre((xs, OUI))
        parlent, _ = editer.regards(f, {})
        self.assertEqual(editer.ouverts(f, parlent), {})  # personne n'a encore confirmé
        confirmer(f, sauf=("https://a1.de/1",))
        parlent, _ = editer.regards(f, {})
        self.assertEqual([a["u"] for a in editer.ouverts(f, parlent)["FR"]["DE"]], ["https://b1.de/2", "https://a2.de/3"])  # le refusé ne compte plus
        confirmer(f, sauf=("https://a1.de/1", "https://a2.de/3"))
        self.assertEqual(editer.regards(f, {})[0], {})


class ATraduire(unittest.TestCase):
    def test_un_titre_par_couple_avant_le_deuxieme(self):
        xs = [article(f"{s}{n}", s) for s in ("a1.de", "a2.de", "a1.jp", "a2.jp") for n in range(4)]
        f = fenetre((xs, OUI))
        parlent, part = editer.regards(f, {})
        liste = editer.a_traduire(f, parlent, part, editer.depeches(f), resumes={a["u"]: "résumé" for a in xs[:1]})
        par = {editer.identite(a): a["de"] for a in xs}
        self.assertEqual(sorted(par[x["id"]] for x in liste[:2]), ["DE", "JP"])
        self.assertEqual({tuple(x["pour"]) for x in liste}, {("FR",)})
        self.assertEqual(len(liste), 2 * (editer.MONTRES + editer.RESERVE))
        self.assertEqual(sum(x["resume"] == "résumé" for x in liste), 1)

    def test_le_partage_garde_tout_et_l_ordre(self):
        liste = [{"id": n, "pour": [f"P{n % 7}"] if n % 5 else [], "part": []} for n in range(1000)]
        parts = editer.partager(liste, 6)
        self.assertEqual(sorted(x["id"] for p in parts for x in p), list(range(1000)))
        self.assertLessEqual(max(map(len, parts)) - min(map(len, parts)), 1)
        for p in parts:  # les plus utiles d'abord, chez chacune
            self.assertEqual([x["id"] for x in p], sorted(x["id"] for x in p))
            self.assertLess(p[9]["id"], 60)

    def test_un_evenement_reste_entier(self):
        """Les questions d'un même événement vont ensemble, et les événements se répartissent."""
        liste = [{"id": n, "pour": [], "part": [], "meme": [[f"t{n // 10}", "fr", "Un titre"]]} for n in range(60)] + [{"id": n, "pour": ["FR"], "part": []} for n in range(60, 300)]
        parts = editer.partager(liste, 6)
        self.assertEqual(sorted(x["id"] for p in parts for x in p), list(range(300)))
        tetes = [{x["meme"][0][0] for x in p if "meme" in x} for p in parts]
        self.assertEqual(sum(map(len, tetes)), 6)
        self.assertEqual([len(p) for p in parts], [50] * 6)
        self.assertEqual(editer.partager([], 6), [[]] * 6)

    def test_un_pays_vide_passe_d_abord_par_ses_regards_les_plus_fournis(self):
        xs = [article(f"{s}{n}", s) for s, combien in (("a1.de", 1), ("a1.jp", 5)) for n in range(combien)]
        f = fenetre((xs, OUI))
        parlent, part = editer.regards(f, {})
        premier = editer.a_traduire(f, parlent, part, editer.depeches(f))[0]
        self.assertEqual({editer.identite(a): a["de"] for a in xs}[premier["id"]], "JP")

    def test_ce_qui_est_fait_n_est_pas_redemande(self):
        f = confirmer(fenetre(([article(n, s) for s in ("a1.de", "a2.de") for n in range(2)], OUI)))
        f.recevoir([{"id": i, "t": {}, "r": dict.fromkeys(("en", "es", "pt", "ar"), "sens douteux")} for i in list(f.traductions)])
        parlent, part = editer.regards(f, {})
        self.assertEqual(editer.a_traduire(f, parlent, part, editer.depeches(f)), [])

    def test_a_part_se_confirme_aussi(self):
        """Le grand modèle relit le titre « à part ». S'il refuse, le titre ne compte plus, et le suivant est demandé."""
        f, premier = fenetre(([article(n, "a1.de") for n in range(2)], A_PART)), None
        for vote, reste in ((0.89, 1), (0.9, 1)):
            parlent, part = editer.regards(f, {})
            x, = editer.a_traduire(f, parlent, part, editer.depeches(f))
            self.assertEqual((x["pour"], x["part"]), ([], ["FR"]))
            self.assertNotEqual(x["id"], premier)
            f.recevoir([{"id": x["id"], "w": {"FR": vote}, "q": 0, "t": dict.fromkeys(editer.LANGUES, "Une traduction") if vote >= .9 else {}, "r": {}}])
            _, part = editer.regards(f, {})
            self.assertEqual(len(part["FR"]["DE"]), reste)
            premier = x["id"]
        self.assertEqual(editer.a_traduire(f, {}, part, editer.depeches(f)), [])
        with tempfile.TemporaryDirectory() as d:
            f.garder(pathlib.Path(d) / "e.gz")
            self.assertEqual(editer.Fenetre.relire(pathlib.Path(d) / "e.gz").cotes, f.cotes)
            with mock.patch.object(editer, "COIN", editer.COIN + 1):  # la question a changé : tout se redemande
                self.assertEqual(editer.Fenetre.relire(pathlib.Path(d) / "e.gz").cotes, {})
        self.assertEqual((len(f.sans_vote().cotes), [editer.confirme_a_part(f, a, "FR") for a in part["FR"]["DE"]]), (2, [True]))

    def test_le_temoin_manquant_se_redemande(self):
        f = fenetre(([article(1, "a1.de"), article(2, "a2.de")], OUI))
        i = editer.identite(article(1, "a1.de"))
        for raison, attendu in (("pas relu", [["fr", "pt", "ar"]]), ("pas de témoin", [["fr", "pt", "ar"]]), ("sens douteux", [["pt", "ar"]])):
            f.recevoir([{"id": i, "v": {"FR": 1.0}, "q": 0, "t": {"es": "Un titre"}, "r": {"fr": raison, "en": "nombre perdu"}}])
            parlent, part = editer.regards(f, {})
            self.assertEqual([x["vers"] for x in editer.a_traduire(f, parlent, part, editer.depeches(f)) if x["id"] == i], attendu)
        f.recevoir([{"id": i, "t": {"pt": "Um título"}, "r": {}}])  # langue après langue, rien ne se perd
        self.assertEqual(f.traductions[i], {"t": {"es": "Un titre", "pt": "Um título"}, "r": {"en": "nombre perdu", "fr": "sens douteux"}})
        f.recevoir([{"id": i, "t": {}, "r": {"ar": "langue"}}])  # trois refus : le titre a été mal compris, aucune traduction ne se montre
        self.assertEqual((f.traductions[i]["t"], {*f.traductions[i]["r"]}), ({}, {*editer.LANGUES}))
        self.assertNotIn(i, [x["id"] for x in editer.a_traduire(f, parlent, part, editer.depeches(f))])

    def test_un_titre_de_reserve_seulement_pour_les_langues_vides(self):
        xs = [article(f"{s}{n}", s) for s in ("a1.de", "a2.de") for n in range(5)]
        f = fenetre((xs, OUI))
        parlent, part = editer.regards(f, {})
        suite = editer.ranger_titres(list(f.articles.values()), "FR", editer.depeches(f))
        for n, a in enumerate(suite[:editer.MONTRES]):
            f.recevoir([{"id": editer.identite(a), "v": {"FR": 1.0}, "q": 0, "t": {"fr": "Un titre", "en": "A title"} | ({"es": "Un título"} if n == 2 else {}), "r": {"pt": "langue", "ar": "langue"}}])
        liste = {x["id"]: x["vers"] for x in editer.a_traduire(f, parlent, part, editer.depeches(f))}
        self.assertEqual([liste.get(editer.identite(a)) for a in suite], [["es"], ["es"], None] + [["pt", "ar"]] * editer.RESERVE + [None] * (10 - editer.MONTRES - editer.RESERVE))

    def test_un_titre_mal_compris_laisse_sa_place(self):
        """Refusé dans trois langues, il compte encore, mais les suivants sont demandés à sa place : pour un pays, un sujet, et « à part »."""
        xs = [article(f"{s}{n}", s) for s in ("a1.de", "a2.de") for n in range(7)]
        f = fenetre((xs, OUI))
        suite = editer.ranger_titres(list(f.articles.values()), "FR", editer.depeches(f))
        perdus = [editer.identite(a) for a in suite[:editer.MONTRES + editer.RESERVE]]
        for i in perdus:
            f.recevoir([{"id": i, "v": {"FR": 1.0}, "q": 0, "t": {"fr": "Un titre"}, "r": dict.fromkeys(("es", "pt", "ar"), "sens douteux")}])
        liste = [x["id"] for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f))]
        self.assertEqual((len(liste), {*liste} & {*perdus}), (14 - len(perdus), set()))
        self.assertEqual(editer.regards(f, {})[0]["FR"]["DE"].__len__(), 14)
        self.assertEqual({editer.identite(a) for a in themes.titres(f, {"DE": xs}, {}, 20, False)} & {*perdus}, set())
        g = fenetre(([article(n, "a1.de") for n in range(3)], A_PART))
        vus = []
        for _ in range(3):
            x, = editer.a_traduire(g, *editer.regards(g, {}), editer.depeches(g))
            vus.append(x["id"])
            g.recevoir([{"id": x["id"], "w": {"FR": 1.0}, "q": 0, "t": {}, "r": dict.fromkeys(("es", "pt", "ar"), "sens douteux")}])
        self.assertEqual(len({*vus}), 3)

    def test_un_titre_qui_expose_quelqu_un_n_est_pas_redemande(self):
        f = fenetre(([article(1, "a1.de"), article(2, "a2.de")], OUI))
        i = editer.identite(article(1, "a1.de"))
        f.recevoir([{"id": i, "v": {"FR": 1.0}, "q": 1, "t": {}, "r": {}}])
        parlent, part = editer.regards(f, {})
        self.assertNotIn(i, [x["id"] for x in editer.a_traduire(f, parlent, part, editer.depeches(f))])

    def test_un_melange_n_est_pas_un_evenement(self):
        """Trois pays d'accord au moins, tête comprise, et la moitié de ceux qui ont répondu. Sinon ce n'était pas un seul événement."""
        xs = [article(1, f"a1.{l}") for l in ("de", "fr", "jp", "br", "es", "it", "pl")]
        for oui, non, garde in ((3, 0, 3), (2, 0, 0), (2, 1, 0), (3, 3, 3), (3, 4, 0), (4, 3, 4)):
            f = fenetre((xs, OUI))
            f.memes[f"{editer.identite(xs[0])} {editer.FAIT}"] = 1.0
            for n, a in enumerate(xs[1:oui + non], 1):  # les autres n'ont pas encore de réponse
                f.memes[f"{editer.identite(a)} {editer.identite(xs[0])}"] = 1.0 if n < oui else 0.0
            with self.subTest(f"{oui} oui, {non} non"):
                self.assertEqual(len(editer.accords(f, {"montrer": xs})), garde)
        f.memes[f"{editer.identite(xs[0])} {editer.FAIT}"] = 0.0
        self.assertEqual(editer.accords(f, {"montrer": xs[:1]}), [])

    def test_un_titre_sorti_de_la_fenetre_ne_laisse_rien(self):
        """Vingt-quatre heures après, ses réponses et ses traductions partent avec lui ; celles des autres restent."""
        vieux, neuf = article(1, "a1.de", heure="2026-12-30T08:00Z"), article(2, "a1.de")
        f = fenetre(([vieux, neuf], OUI))
        for a in (vieux, neuf):
            i = editer.identite(a)
            f.traductions[i], f.prives[i] = {"t": {}, "r": {}}, 0
            for d in (f.tiers, f.cotes, f.petits):
                d[f"{i} FR"] = 1.0
        f.vieillir(datetime.datetime(2026, 12, 31, 9))
        i = editer.identite(neuf)
        self.assertEqual([*map(list, (f.articles, f.traductions, f.prives, f.tiers, f.cotes, f.petits))], [[neuf["u"]], [i], [i]] + [[f"{i} FR"]] * 3)

    def test_des_medias_differents_si_possible(self):
        """Le deuxième titre d'un même média passe après le premier de chaque autre, même s'il est plus repris."""
        xs = [article("x", "a1.de"), article("y", "a1.de"), article("z", "a2.de")]
        reprises = {xs[0]["u"]: (1, 9), xs[1]["u"]: (2, 8), xs[2]["u"]: (3, 1)}
        f = fenetre((xs, OUI))
        self.assertEqual([a["u"] for a in editer.ranger_titres(list(f.articles.values()), "FR", reprises)], [xs[0]["u"], xs[2]["u"], xs[1]["u"]])

    def test_seules_les_langues_reussies_se_montrent(self):
        """Le fichier du dépôt décide : 52 langues. Une langue qui n'y est pas se compte, sans se montrer."""
        sures = editer.langues_sures()
        self.assertTrue({"fr", "en", "es", "pt", "ar", "de", "zh", "ru"} <= sures and len(sures) >= 50)
        self.assertEqual([editer.court(article(1, "a1.de", l=l)) for l in ("de", "xx")], [True, False])

    def test_au_bord_des_seuils(self):
        """La sûreté exacte demandée au second juge, sans doute puis avec un doute du premier, et un cran plus haut. Les changer demande un nouvel examen."""
        for cran, sans, avec in ((0, .93, .95), (1, .95, .965), (2, .96, .97), (3, .965, .975)):
            for sur, seuil in ((1, sans), (0, avec)):
                with self.subTest(f"{cran} {sur}"):
                    self.assertEqual([editer.est_oui({"p": {"FR": (sur, x, 0)}}, "FR", cran) for x in (seuil, seuil - .001)], [True, False])
        self.assertEqual([editer.est_net({"p": {"FR": (1, x, 0)}}, "FR") for x in (.965, .964)], [True, False])
        self.assertEqual([editer.est_a_part({"p": {"FR": (1, 0, x)}}, "FR") for x in (.96, .959)], [True, False])

    def test_le_second_juge_tres_sur_passe_devant(self):
        """Son titre vient le premier, et la ligne dit que l'accord du petit modèle suffira ; une personne déjà lue ne l'est pas deux fois."""
        sur, moins = article(0, "a1.de"), article(1, "a2.de")
        f = fenetre(([moins], (0.0, 0.05, 0.955)), ([sur], (0.0, 0.02, 0.97)))
        self.assertEqual([a["u"] for a in editer.ranger_titres(list(f.articles.values()), "FR", editer.depeches(f))], [sur["u"], moins["u"]])
        f.prives[editer.identite(sur)] = 0
        x, y = editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f))
        self.assertEqual((x.get("net"), x.get("q"), y.get("net"), y.get("q")), (["FR"], 0, None, None))
        # Un pays où l'on a constaté des erreurs : le grand y relit tout.
        with mock.patch.object(editer, "crans", return_value={"FR": 1}):
            self.assertEqual([(z.get("net"), z.get("haut")) for z in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f))], [(["FR"], ["FR"]), (None, ["FR"])])

    def test_deux_niveaux_montrer_et_compter(self):
        """Un titre qui a fait hésiter compte, à condition qu'un autre média dise pareil. Il ne se montre pas, et ne se redemande pas."""
        xs = [article(1, "a1.de"), article(2, "a2.de"), article(3, "a1.de")]
        f = fenetre((xs, OUI))
        i, j, k = (editer.identite(x) for x in xs)
        f.prives = {i: 0, j: 0, k: 0}
        vu, compte = juge3.ATTEND, juge3.COMPTE  # « vu » : il compte déjà, et le grand doit encore dire s'il se montre
        for tiers, oeil, montre, demande in (({i: vu}, False, False, True), ({i: compte}, False, False, False), ({i: compte, k: compte}, False, False, False), ({i: compte, j: vu}, True, False, False), ({i: vu, j: vu}, True, False, True), ({i: 1.0}, True, True, True)):
            f.tiers = {f"{n} FR": v for n, v in tiers.items()}
            with self.subTest(str(list(tiers.values()))):
                parlent, part = editer.regards(f, {})
                self.assertEqual((bool(editer.ouverts(f, parlent)), editer.se_montre(f, xs[0], "FR")), (oeil, montre))
                demandes = {x["id"]: x["pour"] for x in editer.a_traduire(f, parlent, part, editer.depeches(f))}
                self.assertEqual(i in demandes, demande)  # pour la réponse du grand, puis pour sa traduction
                self.assertEqual(demandes.get(i), {vu: ["FR"], 1.0: []}.get(tiers[i]))
                self.assertTrue(all(demandes[n] == ["FR"] for n in (j, k) if f"{n} FR" not in f.tiers))

    def test_deux_titres_surs_de_deux_medias_ouvrent_l_oeil_sans_le_grand(self):
        """Le petit modèle les lit d'abord. Un seul média, un titre moins sûr, un pays surveillé ou un œil ouvert : le chemin ordinaire."""
        def ouvrent(f, **plus):
            return {x["id"]: x["ouvre"] for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f), **plus) if "ouvre" in x}
        xs = [article(1, "a1.de"), article(2, "a1.de"), article(3, "a2.de"), article(4, "a3.de")]
        ids = [editer.identite(x) for x in xs]
        f = fenetre((xs, OUI))
        demandes = ouvrent(f)
        self.assertEqual([*demandes.values()], [["FR"], ["FR"]])
        self.assertEqual(len({x["s"] for x in xs if editer.identite(x) in demandes}), 2)
        premier, second = demandes
        f.tiers[f"{premier} FR"] = juge3.ATTEND  # l'un est lu : un seul manque encore
        self.assertEqual(len(ouvrent(f)), 1)
        f.petits[f"{second} FR"] = .99  # le petit a déjà répondu : la question ne lui revient pas
        self.assertNotIn(second, ouvrent(f))
        f.tiers[f"{second} FR"] = juge3.ATTEND
        self.assertTrue(editer.ouverts(f, editer.regards(f, {})[0]))
        self.assertEqual(ouvrent(f), {})
        self.assertEqual(ouvrent(fenetre((xs[:2], OUI), ([xs[2]], HESITE))), {})  # un seul média très sûr
        with mock.patch.object(editer, "crans", return_value={"FR": 1}):
            self.assertEqual(ouvrent(fenetre((xs, OUI))), {})
        # Le petit a hésité sur l'un : un autre prend sa place, et l'œil garde son tour.
        h = fenetre((xs, OUI))
        h.petits[f"{premier} FR"] = .6
        self.assertEqual((len(ouvrent(h)), premier in ouvrent(h)), (2, False))
        # a1 a déjà dit oui : son autre titre, le mieux classé de tous, n'est pas un second avis.
        k = fenetre((xs[:1], OUI), ([xs[1]], (.0, .01, .99)), ([xs[3]], OUI))
        k.tiers[f"{ids[0]} FR"] = juge3.ATTEND
        self.assertEqual([*ouvrent(k)], [ids[3]])
        g = fenetre((xs, OUI))
        g.tiers[f"{ids[0]} FR"] = 0.0  # refusé : un autre le remplace, toujours de deux médias
        self.assertEqual(len(ouvrent(g)), 2)
        self.assertNotIn(ids[0], ouvrent(g))

    def test_une_depeche_recopiee_ne_fait_qu_un_avis(self):
        """Le même texte chez deux médias : le petit dirait deux fois la même chose, et une seule erreur ouvrirait l'œil."""
        meme = "Un titre inventé que deux journaux ont recopié mot pour mot"

        def ouvrent(f):
            return [x["id"] for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f)) if "ouvre" in x]
        copies, autre = [article(1, "a1.de", meme), article(2, "a2.de", meme)], article(3, "a3.de")
        f = fenetre((copies, OUI))
        self.assertEqual(ouvrent(f), [])
        f = fenetre((copies, OUI), ([autre], (.0, .03, .97)))  # les copies sont mieux notées : une seule passe, avec l'autre titre
        ids = ouvrent(f)
        self.assertEqual((len(ids), editer.identite(autre) in ids), (2, True))
        for lus, note in ((f.petits, .6), (f.tiers, juge3.ATTEND)):  # une copie est lue, par le petit ou par le grand : l'autre ne dira rien de plus
            lus[f"{editer.identite(copies[0])} FR"] = note
            self.assertNotIn(editer.identite(copies[1]), ouvrent(f))
            lus.clear()

    def test_deux_copies_n_ouvrent_pas_un_oeil_sans_le_grand(self):
        """Quel que soit le chemin, et même si elles sont arrivées l'une après l'autre."""
        meme = "Un titre inventé que deux journaux ont recopié mot pour mot"
        xs = [article(1, "a1.de", meme), article(2, "a2.de", meme, heure="2026-12-31T07:00Z"), article(3, "a3.de")]
        f = fenetre((xs, OUI))

        def voir(*lus):
            f.tiers = {f"{editer.identite(a)} FR": v for a, v in lus}
            return bool(editer.ouverts(f, editer.regards(f, {})[0]))
        self.assertFalse(voir((xs[0], juge3.ATTEND), (xs[1], juge3.ATTEND)))
        self.assertTrue(voir((xs[0], juge3.ATTEND), (xs[1], juge3.COMPTE)))  # deux médias l'ont publiée, et le grand en a lu une
        self.assertTrue(voir((xs[0], juge3.ATTEND), (xs[1], juge3.ATTEND), (xs[2], juge3.ATTEND)))
        self.assertTrue(voir((xs[0], juge3.ATTEND), (xs[2], juge3.COMPTE)))
        self.assertTrue(voir((xs[0], juge3.MONTRE)))  # un seul titre très sûr suffit toujours
        for cas in ([article(1, "a1.de", meme), article(2, "a2.de", meme, pays=("FR", "JP"))], [article(1, "a1.de", "Grève"), article(2, "a2.de", "Grève")]):  # un résumé qui nomme un pays de plus ; un titre très court
            f = fenetre((cas, OUI))
            self.assertFalse(voir(*((a, juge3.ATTEND) for a in cas)))
            self.assertTrue(voir((cas[0], juge3.ATTEND), (cas[1], juge3.COMPTE)))

    def test_l_oeil_ouvert_d_abord_se_referme_si_le_grand_refuse(self):
        """Un titre trop long pour se montrer n'ouvre pas à la place d'un titre court : le grand ne le lirait jamais ensuite."""
        longs = [article(n, f"a{n}.de", f"Un titre inventé {n} " + "beaucoup trop long pour tenir sur une page " * 9) for n in (1, 2)]
        courts = [article(n, f"a{n}.de") for n in (3, 4)]
        self.assertFalse(any(editer.court(x) for x in longs))
        f = fenetre((longs, (.0, .02, .98)), (courts, (.0, .03, .97)))
        demandes = [x for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f)) if "ouvre" in x]
        self.assertEqual({x["id"] for x in demandes}, {editer.identite(x) for x in courts})
        f.tiers |= {f"{x['id']} FR": juge3.ATTEND for x in demandes}
        self.assertTrue(editer.ouverts(f, editer.regards(f, {})[0]))
        suite = {x["id"] for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f)) if x["pour"]}
        self.assertLessEqual({x["id"] for x in demandes}, suite)  # le grand les lira
        f.tiers |= {f"{x['id']} FR": 0.0 for x in demandes}
        self.assertFalse(editer.ouverts(f, editer.regards(f, {})[0]))

    def finir(self, *xs):
        """Le petit dit oui, le grand hésite, jusqu'à ce que plus rien ne soit demandé."""
        f = fenetre((list(xs), OUI))
        for _ in range(20):
            parlent, part = editer.regards(f, {})
            demandes = [x for x in editer.a_traduire(f, parlent, part, editer.depeches(f)) if x["pour"]]
            if not demandes:
                vus = editer.ouverts(f, parlent)
                return sorted(vus.get("FR", ())), editer.en_suspens(f, parlent, vus)
            f.recevoir([{"id": x["id"], "v": {p: juge3.COMPTE if p in x.get("petit", ()) else juge3.ATTEND for p in x["pour"]}, "q": 0, "t": {}, "r": {}} for x in demandes])
        self.fail("les questions ne finissent pas")

    def test_un_pays_n_attend_jamais_sans_fin(self):
        """Tout est relu : l'œil est ouvert, ou il est fermé. Il n'attend plus."""
        a1, long = article(1, "a1.de"), article(2, "a2.de") | {"ti": "Un titre " + "bien trop long " * 20}
        meme = [article(1, s, "Le port de Marseille rouvre après trois jours de grève") for s in ("a1.de", "a2.de")]
        for nom, xs, oeil in (("un média non reconnu", [a1, article(2, "a2.de", r=0)], []), ("un seul média", [a1, article(2, "a1.de")], []), ("la même dépêche", meme, ["DE"]), ("un titre trop long", [a1, long], ["DE"])):
            with self.subTest(nom):
                self.assertEqual(self.finir(*xs), (oeil, {}))

    def test_la_copie_d_une_depeche_ne_cache_pas_celle_qui_se_montre(self):
        """La première a fait hésiter le grand, la seconde est confirmée : c'est elle que la page montre."""
        xs = [article(1, s, "Le port de Marseille rouvre après trois jours de grève") for s in ("a1.de", "a2.de")]
        for premier in xs:
            f = confirmer(fenetre((xs, OUI)))
            f.tiers[f"{editer.identite(premier)} FR"] = juge3.COMPTE
            e = assembler.Edition(f, HEURE).ecrire({"gdelt": "ok"})[0]
            self.assertEqual([e["titres"][n]["u"] for n in e["vues"]["FR"]["parlent"]["DE"]["t"]], [x["u"] for x in xs if x is not premier])

    def test_dix_copies_ne_se_demandent_pas_dix_fois(self):
        xs = [article(1, f"a{n}.de", "Le port de Marseille rouvre après trois jours de grève") for n in range(9)]
        f = fenetre((xs, OUI))
        f.tiers = {f"{editer.identite(x)} FR": juge3.COMPTE for x in xs[:2]}
        self.assertEqual([x for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f)) if x["pour"]], [])

    def test_un_titre_deja_confirme_ailleurs_n_attend_pas_l_autre_pays(self):
        xs = [article(n, f"a{n}.de", pays=("FR", "JP")) for n in (1, 2)]
        f = fenetre((xs, OUI))
        f.tiers = {f"{editer.identite(x)} FR": 1.0 for x in xs}
        self.assertEqual([(x["pour"], x["sur"]) for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f))], [(["JP"], 1)] * 2)

    def test_un_titre_qui_expose_quelqu_un_est_relu_quand_meme(self):
        """Il ne se montrera pas, mais il peut ouvrir l'œil : une panne du grand ne doit pas en décider."""
        f = fenetre(([article(1, "a1.de"), article(2, "a1.de")], OUI))
        for n in (1, 2):
            i = editer.identite(article(n, "a1.de"))
            f.tiers[f"{i} FR"], f.prives[i] = juge3.ATTEND, 1
        self.assertEqual([(x["pour"], x["vers"]) for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f))], [(["FR"], [])] * 2)

    def test_pendant_un_silence_personne_n_attend_sans_fin(self):
        long = {"ti": "Un titre " + "bien trop long " * 20, "e": 1}
        meme = "Le port de Marseille rouvre après trois jours de grève"
        for xs in ([article(1, "a1.de") | long, article(2, "a1.de")], [article(1, "a1.de", meme, e=1), article(1, "a2.de", meme)]):
            with self.subTest(xs[0]["ti"][:30]):
                self.assertEqual(self.finir(*xs)[1], {})

    def test_pendant_un_silence_les_autres_titres_sont_demandes_aussi(self):
        """Ceux qui visent le vote ouvrent l'œil, mais ne seront plus là : les autres doivent pouvoir l'ouvrir seuls."""
        f = fenetre(([article(n, s, e=1) for n, s in ((1, "a1.de"), (2, "a2.de"))] + [article(3, "a3.de"), article(4, "a4.de")], HESITE))
        for n, s in ((1, "a1.de"), (2, "a2.de")):
            f.tiers[f"{editer.identite(article(n, s))} FR"] = juge3.COMPTE
        demandes = {x["id"] for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f)) if x["pour"]}
        self.assertEqual(demandes, {editer.identite(article(n, s)) for n, s in ((3, "a3.de"), (4, "a4.de"))})

    def test_une_vieille_reponse_se_redemande(self):
        with tempfile.TemporaryDirectory() as d:
            f, c = editer.Fenetre(), pathlib.Path(d) / "e.gz"
            f.tiers = {"a FR": 1.0, "b FR": .2, "c FR": .999}
            f.garder(c)
            self.assertEqual(editer.Fenetre.relire(c).tiers, f.tiers)
            with mock.patch.object(editer, "REGLE", editer.REGLE + 1):
                self.assertEqual(editer.Fenetre.relire(c).tiers, {"a FR": juge3.ATTEND, "b FR": .2})  # le petit en était sûr : seul le grand doit relire

    def test_un_pays_sans_rien_de_confirme_passe_devant(self):
        f = fenetre(([article(n, s) for s in ("a1.de", "a2.de") for n in range(2)] + [article(n, s, pays=("BR",)) for s in ("a1.jp", "a2.jp") for n in (5, 6)], OUI), ([article(n, s) for s in ("a1.jp", "a2.jp") for n in (7, 8)], OUI))
        f.tiers = {f"{editer.identite(article(n, s))} FR": 1.0 for s in ("a1.de", "a2.de") for n in range(2)}
        demandes = [x["pour"] for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f)) if x["pour"]]
        self.assertEqual((demandes[0], ["FR"] in demandes), (["BR"], True))

    def test_pendant_un_silence_un_titre_ordinaire_est_toujours_demande(self):
        votes = [article(n, s, e=1) for s in ("a1.de", "a2.de") for n in range(5)]
        f = fenetre(([*votes, article(9, "a3.de", heure="2026-12-31T08:30Z")], OUI))
        for x in votes:
            i = editer.identite(x)
            f.tiers[f"{i} FR"], f.prives[i], f.traductions[i] = 1.0, 0, {"t": dict.fromkeys(editer.LANGUES, "x"), "r": {}}
        self.assertIn(editer.identite(article(9, "a3.de")), [x["id"] for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f)) if x["pour"]])

    def test_un_titre_cache_compte_encore_pour_un_autre_pays(self):
        """Il expose quelqu'un : jamais montré ni traduit. Mais le regard sur le Japon attend sa relecture."""
        f = fenetre(([article(1, "a1.de", pays=("FR", "JP")), article(2, "a2.de", pays=("FR", "JP"))], OUI))
        for n in (1, 2):
            i = editer.identite(article(n, f"a{n}.de"))
            f.tiers[f"{i} FR"], f.prives[i] = 1.0, 1
        self.assertEqual([(x["pour"], x["vers"], x["q"]) for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f))], [(["JP"], [], 1)] * 2)

    def test_la_reponse_du_petit_attend_le_grand(self):
        """Elle se garde, revient avec le titre, puis s'en va quand le grand a tranché."""
        f = fenetre(([article(0, "a1.de")], OUI))
        i = editer.identite(article(0, "a1.de"))
        f.recevoir([{"id": i, "e": {"FR": .6, "?": 1}, "t": {}, "r": {}}])
        with tempfile.TemporaryDirectory() as d:
            f.garder(pathlib.Path(d) / "e.gz")
            f = editer.Fenetre.relire(pathlib.Path(d) / "e.gz")
        x, = editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f))
        self.assertEqual((x["pour"], x["petit"]), (["FR"], {"FR": .6, "?": 1}))
        f.recevoir([{"id": i, "v": {"FR": 1.0}, "q": 0, "t": {}, "r": {}}])
        self.assertEqual(f.petits, {})

    def test_les_meilleurs_titres_d_abord(self):
        """La dépêche reprise passe devant, une seule fois ; puis un autre média ; jamais un média qui n'est pas reconnu."""
        depeche = "Le port de Marseille rouvre après trois jours de grève"
        xs = [article(1, "a1.de", "Un premier titre inventé assez long"), *(article(2, s, depeche) for s in ("a1.de", "a2.de", "b1.de")), article(3, "b2.de"), article(4, "a3.de", "Un autre titre inventé, très différent")]
        f = fenetre((xs, OUI))
        r = editer.ranger_titres(list(f.articles.values()), "FR", editer.depeches(f))
        self.assertEqual(r[0]["ti"], depeche)
        self.assertEqual(sum(a["ti"] == depeche for a in r), 1)
        self.assertEqual({a["s"][0] for a in r}, {"a"})


class Assembler(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(assembler, "Registre", Medias)
        p.start()
        self.addCleanup(p.stop)

    def edition(self, f, **k):
        return assembler.Edition(f, HEURE, **k).ecrire({"gdelt": "ok"})

    def test_une_edition_entiere(self):
        f = confirmer(fenetre(([article(n, s) for s in ("a1.de", "a9.de", "b1.de", "a1.jp", "b1.jp") for n in range(3)], OUI), ([article(n, s) for s in ("a1.jp", "a2.jp") for n in (7, 8)], A_PART)))
        e, preuves = self.edition(f)
        v = e["vues"]["FR"]
        self.assertEqual((e["format"], e["prochaine"], v["n"], sorted(v["parlent"])), (1, "2026-12-31T12:00Z", 2, ["DE", "JP"]))
        self.assertEqual((v["parlent"]["DE"]["articles"], v["parlent"]["DE"]["medias"], v["parlent"]["DE"]["reconnus"], v["parlent"]["DE"]["part"]), (9, 3, 2, 1.0))
        self.assertEqual(v["apart"]["n"], 4)  # des articles, comme la page le dit
        self.assertEqual(e["vues"]["BR"], {"n": 0, "parlent": {}, "cinq": dict.fromkeys(assembler.LANGUES, []), "change": [], "trouves": 0})
        for p, x in v["parlent"].items():  # la preuve retombe toujours sur le chiffre
            self.assertEqual(len(preuves["FR"][p]["liste"]) + preuves["FR"][p]["autres"]["articles"], x["articles"])
        self.assertEqual(len({t["id"] for t in e["titres"]}), len(e["titres"]))
        self.assertTrue(all(t["s"].startswith("a") and t["t"] for t in e["titres"]))  # jamais un média qui n'est pas reconnu
        self.assertEqual({t["s"]: t.get("etat") for t in e["titres"]}["a9.de"], "DE")  # le site attend un pays, pas une phrase
        self.assertEqual({p[2].split("/")[2]: p[5:] for p in preuves["FR"]["DE"]["liste"]}["a9.de"], [0, "DE"])  # la preuve aussi dit à qui est ce média
        self.assertNotIn("secret", json.dumps([e, preuves], ensure_ascii=False))

    def test_un_titre_non_confirme_ne_se_montre_pas(self):
        f = confirmer(fenetre(([article(n, s) for s in ("a1.de", "a2.de") for n in range(2)], OUI)))
        del f.tiers[f"{editer.identite(article(0, 'a1.de'))} FR"]
        e, preuves = self.edition(f)
        self.assertNotIn("https://a1.de/0", [t["u"] for t in e["titres"]])
        self.assertEqual(e["vues"]["FR"]["parlent"]["DE"]["articles"], 4)
        self.assertEqual(len(preuves["FR"]["DE"]["liste"]), 4)

    def test_pas_encore_relu_n_est_jamais_rien(self):
        """Aucun titre relu sur la France : « nous vérifions encore ». Une presse relue, une autre non : « au moins »."""
        f = confirmer(fenetre(([article(n, s) for s in ("a1.de", "a2.de", "a1.jp", "a2.jp") for n in range(2)], OUI)))
        tiers, f.tiers = f.tiers, {}
        e, preuves = self.edition(f)
        self.assertEqual((e["vues"]["FR"], "FR" in preuves, "n" in e["vues"]["BR"]), ({"attente": True, "trouves": 8, "reste": {"DE": 1.0, "JP": 1.0}}, False, True))
        f.tiers = {k: v for k, v in tiers.items() if k in {f"{editer.identite(article(n, s))} FR" for s in ("a1.de", "a2.de") for n in range(2)}}
        e, _ = self.edition(f)
        v = e["vues"]["FR"]
        self.assertEqual((v["n"], v["reste"], v["trouves"], e["au_moins"]), (1, {"JP": 1.0}, 8, True))
        self.assertEqual(assembler.Edition(f, HEURE).comptes["reste"], {"FR": ["JP"]})
        # Un jour passé ne sert de comparaison que s'il dit lui-même qu'il est complet, et seulement pour les pays où il l'est.
        plein = {"regards": {"FR": {d: [9, 3, 0] for d in ("DE", "JP")}, "BR": {f"X{n}": [1, 1, 0] for n in range(20)}}, "reste": {"IE": ["DE"]}}
        self.assertEqual([assembler.relus(j) for j in (None, plein, plein | {"reste": {"IE": list("ABCDEFGHI")}}, {"regards": plein["regards"]})], [False, True, False, False])
        self.assertEqual([assembler.compte(c, plein) for c in ("FR", "IE", "KE")], [2, None, 0])

    def test_a_part_pas_encore_relu_n_est_pas_rien(self):
        xs = [article(n, s) for s in ("a1.de", "a1.jp") for n in range(3)]
        f = fenetre((xs, A_PART), ([article(9, "a1.de"), article(9, "a2.de")], OUI))
        for n in ("a1.de", "a2.de"):
            f.tiers[f"{editer.identite(article(9, n))} FR"] = 1.0
        self.assertEqual(self.edition(f)[0]["vues"]["FR"]["apart"], {"attente": True})
        for n in range(3):  # la presse allemande est relue, la japonaise attend : elle ne compte pas encore
            f.cotes[f"{editer.identite(article(n, 'a1.de'))} FR"], f.prives[editer.identite(article(n, "a1.de"))] = 1.0, 0
        self.assertEqual(self.edition(f)[0]["vues"]["FR"]["apart"]["n"], 3)

    def test_un_titre_retire_ne_fait_attendre_personne(self):
        f = fenetre(([article(n, "a1.de") for n in range(2)] + [article(3, "b1.de")], OUI))
        with mock.patch.object(editer, "retraits", return_value=frozenset(editer.identite(article(n, "a1.de")) for n in range(2))):
            self.assertEqual(self.edition(f)[0]["vues"]["FR"]["n"], 0)

    def test_une_langue_mal_traduite_se_compte_sans_se_montrer(self):
        f = fenetre(([article(n, s) for s in ("a1.de", "a2.de") for n in range(2)], OUI))
        with mock.patch.object(editer, "langues_sures", return_value=frozenset({"fr"})):
            demandes = editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f))
            self.assertEqual([(x["pour"], x["vers"]) for x in demandes], [(["FR"], [])] * len(demandes))
            self.assertTrue(demandes)
            e, _ = self.edition(confirmer(f))
        self.assertEqual((e["vues"]["FR"]["n"], e["vues"]["FR"]["parlent"]["DE"]["t"], e["titres"]), (1, [], []))

    def test_une_presse_ne_compte_pas_moins_parce_que_nous_la_traduisons_mal(self):
        """Un seul média reconnu, et des juges très sûrs : l'œil s'ouvre comme pour une langue montrée. Le titre, lui, ne sort pas."""
        f = fenetre(([article(0, "a1.de"), article(1, "a1.de")], OUI))
        for montrees, titres in ((None, True), (frozenset({"fr"}), False)):
            with self.subTest(montrees), mock.patch.object(editer, "langues_sures", return_value=montrees):
                a = next(iter(f.articles.values()))
                f.tiers = {f"{editer.identite(a)} FR": juge3.ATTEND}
                self.assertTrue(editer.a_relire(f, a, "FR"))  # le grand doit encore répondre : ce n'est pas « rien »
                f.tiers = {f"{editer.identite(x)} FR": juge3.MONTRE for x in f.articles.values()}
                f.prives = {editer.identite(x): 0 for x in f.articles.values()}
                self.assertTrue(editer.ouvert(f, list(f.articles.values()), "FR"))
                self.assertEqual(editer.montrable(f, a), titres)

    def test_un_titre_qui_expose_quelqu_un_compte_sans_se_montrer(self):
        xs = [article(n, s) for s in ("a1.de", "a2.de") for n in range(2)]
        e, preuves = self.edition(confirmer(fenetre((xs, OUI)), prives=("https://a1.de/0",)))
        self.assertNotIn("https://a1.de/0", [t["u"] for t in e["titres"]])
        self.assertEqual(e["vues"]["FR"]["parlent"]["DE"]["articles"], 4)
        self.assertEqual({p[2]: bool(p[0]) for p in preuves["FR"]["DE"]["liste"]}["https://a1.de/0"], False)
        self.assertNotIn("numéro 0 sur a1.de", json.dumps([e, preuves], ensure_ascii=False))

    def test_un_titre_que_personne_n_a_relu_ne_se_montre_pas(self):
        f = confirmer(fenetre(([article(n, s) for s in ("a1.de", "a2.de") for n in range(2)], OUI)))
        del f.prives[editer.identite(article(0, "a1.de"))]
        self.assertNotIn("numéro 0 sur a1.de", json.dumps(self.edition(f), ensure_ascii=False))

    def test_un_titre_retire_disparait_partout(self):
        f = confirmer(fenetre(([article(n, s) for s in ("a1.de", "a2.de") for n in range(2)], OUI)))
        liste = retirer.retirer({"vieux": "2026-11-01", "hier": "2026-12-30"}, ["https://a1.de/0"], "2026-12-31")
        self.assertEqual(liste, {"hier": "2026-12-30", editer.identite(article(0, "a1.de")): "2026-12-31"})
        with mock.patch.object(editer, "retraits", lambda: frozenset(liste)):
            tout = json.dumps(self.edition(f), ensure_ascii=False)
            self.assertNotIn(editer.identite(article(0, "a1.de")), [x["id"] for x in editer.a_traduire(f, *editer.regards(f, {}), editer.depeches(f))])
        self.assertNotIn("https://a1.de/0", tout)
        self.assertIn("https://a1.de/1", tout)

    def test_un_titre_retire_ne_revient_pas_par_une_vue_d_avant(self):
        f = confirmer(fenetre(([article(n, s) for s in ("a1.de", "a2.de") for n in range(2)], OUI)))
        e, preuves = self.edition(f)
        parti = editer.identite(article(0, "a1.de"))
        garde.oublier(e, preuves, lambda t: t["id"] == parti, lambda u: u == "https://a1.de/0")
        garde.nettoyer(e)
        self.assertNotIn("https://a1.de/0", json.dumps([e, preuves]))
        self.assertEqual((len(e["titres"]), len(preuves["FR"]["DE"]["liste"])), (3, 3))

    def test_un_media_qui_nous_dit_non_emporte_ses_articles(self):
        f = fenetre(([article(n, s) for s in ("a1.de", "x.inconnu") for n in range(2)], OUI))
        self.assertEqual((f.quitter(Medias()), {a["s"] for a in f.articles.values()}, list(f.lus)), (2, {"a1.de"}, ["DE a1.de 1"]))

    def test_un_titre_de_l_avant_veille_ne_compte_pour_aucun_sujet(self):
        vieux, neuf = (article(n, "a1.de", pays=(), heure=h, k=["Q1"]) for n, h in ((1, "2026-12-29T17:00Z"), (2, HEURE)))
        f = editer.Fenetre()
        f.heure = HEURE
        editer.accueillir(f, [{"montrer": [neuf], "muets": {"DE": [vieux]}}])
        self.assertEqual({u[-1]: "k" in a for u, a in f.articles.items()}, {"2": True, "1": False})

    def test_un_titre_trop_long_ne_se_montre_pas(self):
        self.assertEqual([editer.court({"ti": t, "l": "fr"}) for t in ("x" * 160, "x" * 161, "un " * 25, "un " * 26, "court")], [True, False, True, False, False])

    def test_un_pays_sans_examen_reussi_ne_montre_rien(self):
        f = confirmer(fenetre(([article(n, s) for s in ("a1.de", "a2.de") for n in range(2)], OUI)))
        e, preuves = self.edition(f, attente=frozenset({"FR"}))
        self.assertEqual((e["vues"]["FR"], e["titres"], preuves), ({"attente": True}, [], {}))
        self.assertIn(["FR", 1.0], self.edition(f)[0]["pays"]["DE"]["regarde"])
        self.assertNotIn("regarde", e["pays"]["DE"])  # et la fiche des autres ne le nomme pas

    def test_les_comptages_ne_contiennent_aucun_titre(self):
        f = confirmer(fenetre(([article(n, s, k=["Q1"]) for s in ("a1.de", "a2.de") for n in range(2)], OUI)))
        c = assembler.Edition(f, HEURE).comptes
        self.assertEqual(c, {"lus": {"DE": [4, 2]}, "regards": {"FR": {"DE": [4, 2, 0]}}, "reste": {}, "sujets": {"Q1": {"DE": 4}}, "vote": 0})

    def test_ce_qui_change(self):
        jour = {"lus": {"DE": [1000, 20]}, "regards": {"FR": {"DE": [4, 3, 0]}}, "reste": {}}
        xs = [article(n, f"a{n % 6}.de", k=["Q5"]) for n in range(20)]
        change = lambda ici, passe, medias=20: assembler.ce_qui_change("FR", {"DE": ici}, {"DE": [1000, medias]}, passe)  # noqa: E731
        self.assertEqual(change(xs, [jour] * 30), [{"de": "DE", "fois": 5.0, "sens": "plus", "articles": 20, "medias": 6, "sujet": "Q5"}])
        self.assertEqual(change(xs, [jour] * 20 + [None] * 10), [])  # pas assez de recul
        self.assertEqual(change(xs[:7], [jour] * 30), [])
        self.assertEqual(change([article(n, "a1.de") for n in range(20)], [jour] * 30), [])  # un seul média ne fait pas une tendance
        self.assertEqual(change(xs, [jour] * 29 + [jour | {"regards": {"FR": {"DE": [30, 9, 0]}}}]), [])  # déjà vu ce mois-ci
        beaucoup = jour | {"regards": {"FR": {"DE": [40, 9, 0]}}}
        self.assertEqual([(x["sens"], x["fois"]) for x in change(xs[:8], [beaucoup] * 30)], [("moins", 5.0)])
        trouee = [jour] * 15 + [jour | {"regards": {"FR": {}}, "reste": {"FR": ["DE"]}}] * 15  # ces jours-là, on ne savait pas : ils ne valent pas zéro
        self.assertEqual(change(xs[:8], trouee), [])
        self.assertEqual(assembler.ce_qui_change("FR", {}, {"DE": [1000, 20]}, [beaucoup] * 30, {"DE"}), [])  # pas encore relue n'est pas muette
        self.assertEqual(change(xs[:8], [beaucoup] * 30, medias=4), [])

    def test_un_pays_lu_d_habitude_et_muet_aujourd_hui(self):
        jour = {"lus": {"DE": [9, 2], "JP": [5, 1]}, "regards": {}, "sujets": {}}
        e = assembler.Edition(fenetre(([article(1, "a1.de"), article(2, "a2.de")], OUI)), HEURE, [None] * 25 + [jour] * 3 + [{**jour, "lus": {"FR": [1, 1]}}])
        self.assertEqual(e.echecs(), ["JP"])

    def test_varier(self):
        xs = [(10 - i / 10, {"u": str(i), "de": d}) for i, d in enumerate("DE DE FR ES IT JP US BR NG".split())]
        r = [a["de"] for a in assembler.varier(xs, 5)]
        self.assertEqual(r, ["DE", "FR", "JP", "US", "BR"])
        self.assertEqual(len(assembler.varier(xs[:4], 5)), 3)
        depeche = {"d0": 1, "d1": 1}.get  # la même dépêche, reprise en Belgique et en Autriche, ne prend qu'une place
        xs = [(9 - n, {"u": f"d{n}", "de": de}) for n, de in enumerate(("BE", "AT", "JP"))]
        self.assertEqual([a["de"] for a in assembler.varier(xs, 5, lambda a: depeche(a["u"], a["u"]))], ["BE", "JP"])

    def test_cinq_titres_dans_chaque_langue(self):
        """Un titre sans traduction espagnole ne prend pas une place dans la page espagnole."""
        f = confirmer(fenetre(([article(1, "a1.de"), article(2, "a9.de", titre="La France ouvre un grand pont")], OUI)))
        for a, t in zip(f.articles.values(), ({"fr": "Un", "es": "Uno"}, {"fr": "Deux"})):
            f.traductions[editer.identite(a)] = {"t": t, "r": {}}
            a["l"] = "de"
        cinq = self.edition(f)[0]["vues"]["FR"]["cinq"]
        self.assertEqual(({l: len(x) for l, x in cinq.items()}), {"fr": 1, "en": 0, "es": 1, "pt": 0, "ar": 0, "de": 1})

    def test_la_meme_entree_donne_le_meme_fichier(self):
        f = confirmer(fenetre(([article(n, s) for s in ("a1.de", "a2.de", "a1.jp") for n in range(3)], OUI)))
        self.assertEqual(json.dumps(self.edition(f)), json.dumps(self.edition(f)))

    def test_histoire(self):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "2026-12-29.json").write_text("{}", encoding="utf-8")
            self.assertEqual(assembler.histoire(pathlib.Path(d), "2026-12-31", 3), [None, {}, None])


class Garde(unittest.TestCase):
    """Avant de publier : on publie moins plutôt que faux, et jamais rien de figé pour un détail."""

    def edition(self, heure, n, titre, articles=40):
        t = [{"id": titre, "u": f"https://a1.de/{titre}"}]
        return {"heure": heure, "titres": t, "lus": {"DE": {}, "JP": {}}, "vues": {"FR": {"n": n, "trouves": articles, "parlent": {"DE": {"t": [0], "articles": articles}}, "cinq": {"fr": [0]}, "change": []}, "JP": {"n": 0, "parlent": {}, "cinq": {"fr": []}, "change": []}}}

    def test_une_source_se_compare_a_elle_meme(self):
        self.assertEqual([garde.source(*x) for x in ((0, [9, 9, 9]), (4, [9, 9, 9]), (5, [9, 9, 9]), (1, [9]))], ["absent", "partiel", "ok", "ok"])

    def test_un_elan_porte_par_cinq_medias_passe(self):
        avant, apres = self.edition("2026-12-31T06:00Z", 1, "aa", 10), self.edition(HEURE, 9, "bb", 200)
        self.assertEqual(garde.emballes(apres, avant, {"FR": 5}), [])
        self.assertEqual(garde.emballes(apres, avant, {"FR": 4}), ["FR"])
        self.assertEqual(garde.emballes(self.edition(HEURE, 9, "bb", 29), avant, {}), [])
        del avant["vues"]["FR"]["trouves"]
        self.assertEqual(garde.emballes(apres, avant, {"FR": 0}), [], "sans compte comparable, rien ne dit que c'est un élan")

    def test_un_pays_qui_s_emballe_garde_sa_vue_avec_son_heure(self):
        avant, apres, preuves = self.edition("2026-12-31T06:00Z", 1, "aa"), self.edition(HEURE, 9, "bb"), {"FR": {"DE": "neuve"}}
        garde.garder(apres, preuves, avant, {"FR": {"DE": "ancienne"}}, ["FR"])
        garde.nettoyer(apres)
        self.assertEqual((apres["vues"]["FR"]["n"], apres["vues"]["FR"]["heure"], preuves["FR"]["DE"]), (1, "2026-12-31T06:00Z", "ancienne"))
        self.assertEqual([t["id"] for t in apres["titres"]], ["aa"])
        self.assertEqual((apres["vues"]["FR"]["cinq"], apres["vues"]["FR"]["parlent"]["DE"]["t"]), ({"fr": [0]}, [0]))

    def test_un_pays_qui_sort_d_attente_passe_aussi_devant_le_garde_fou(self):
        avant, apres, preuves = self.edition("2026-12-31T06:00Z", 1, "aa"), self.edition(HEURE, 9, "bb", 200), {"FR": {"DE": "neuve"}}
        avant["vues"]["FR"] = {"attente": True, "trouves": 12, "reste": {"DE": 0.1}, "inapercu": [{"evenement": "e1", "n": 40, "articles": 0, "t": [0]}]}
        self.assertEqual(garde.emballes(apres, avant, {"FR": 2}), ["FR"])
        garde.garder(apres, preuves, avant, {}, ["FR"])
        self.assertEqual((apres["vues"]["FR"], preuves), ({"attente": True, "trouves": 12, "reste": {"DE": 0.1}, "heure": "2026-12-31T06:00Z"}, {}))  # jamais les absences d'une autre édition

    def test_une_vue_gardee_oublie_un_pays_que_l_on_ne_lit_plus(self):
        avant, apres, preuves = self.edition("2026-12-31T06:00Z", 2, "aa"), self.edition(HEURE, 9, "bb"), {}
        avant["vues"]["FR"]["parlent"]["MT"] = {"t": [0], "articles": 3}
        garde.garder(apres, preuves, avant, {"FR": {"DE": "a", "MT": "b"}}, ["FR"])
        self.assertEqual((apres["vues"]["FR"]["n"], list(apres["vues"]["FR"]["parlent"]), preuves["FR"]), (1, ["DE"], {"DE": "a"}))

    def test_une_vue_gardee_ne_vit_pas_plus_d_un_jour(self):
        avant, apres = self.edition("2026-12-30T06:00Z", 1, "aa"), self.edition(HEURE, 9, "bb")
        garde.garder(apres, {}, avant, {}, ["FR"])
        self.assertEqual(apres["vues"]["FR"]["n"], 9)
        avant["heure"], avant["vues"]["FR"]["heure"] = "2026-12-31T06:00Z", "2026-12-30T06:00Z"  # déjà gardée huit fois
        garde.garder(apres, {}, avant, {}, ["FR"])
        self.assertEqual(apres["vues"]["FR"]["n"], 9)

    def test_un_temoin_mal_juge_retire_le_pays_et_lui_seul(self):
        class Juge:
            def juger(self, paires):
                return [tuple(NON if q == "FR ?" else OUI) for q, _ in paires]
        cas = [{"pays": p, "q": f"{p} ?", "t": "Un titre inventé", "oui": True} for p in ("FR", "JP")]
        self.assertEqual(juger.temoins_faux([Juge()], cas), ["FR"])
        self.assertEqual(juger.temoins_faux([Juge()], [cas[1] | {"oui": False}]), ["JP"])
        e, preuves = self.edition(HEURE, 3, "bb"), {"FR": {}, "JP": {}}
        garde.retirer(e, preuves, ["FR"])
        garde.nettoyer(e)
        self.assertEqual((e["vues"]["FR"], e["vues"]["JP"]["n"], list(preuves), e["titres"]), ({"attente": True}, 0, ["JP"], []))

    def test_la_moyenne_de_deux_modeles(self):
        class Juge:
            def __init__(self, s):
                self.s = s

            def juger(self, paires):
                return [self.s] * len(paires)
        self.assertEqual(juger.moyenne([Juge((0, 0, 1)), Juge((1, 0, 0))], [("q", "t")] * 2), [(.5, 0, .5)] * 2)

    def test_chaque_pays_a_ses_temoins(self):
        cas = json.loads(juger.TEMOINS.read_text(encoding="utf-8"))["cas"]
        codes = [p["code"] for p in json.loads((juger.TEMOINS.parent / "pays.json").read_text(encoding="utf-8"))["pays"]]
        self.assertEqual({(x["pays"], x["oui"]) for x in cas}, {(c, o) for c in codes for o in (True, False)})

class Silence(unittest.TestCase):
    """Un vote en France : rien ne se montre ni ne se compte du vendredi midi au dimanche, 20 h 05."""
    CALENDRIER = {"votes": [{"nom": "vote inventé", "date": "2027-04-11", "silence": [["2027-04-09T22:00Z", "2027-04-11T18:00Z"]]}, {"nom": "date inconnue", "date": None, "silence": None, "possibles": [{"date": "2028-03-05", "silence": [["2028-03-03T23:00Z", "2028-03-05T19:00Z"]]}]},
                            {"nom": "ni date ni heures", "date": None, "silence": None}], "candidats": [{"noms": ["Camille Valmer", "卡米耶"]}]}

    def setUp(self):
        for f in (silence._candidats, silence.heures):
            f.cache_clear()
            self.addCleanup(f.cache_clear)
        p = mock.patch.object(silence, "_fichier", lambda: self.CALENDRIER)
        p.start()
        self.addCleanup(p.stop)

    def test_l_heure_de_paris(self):
        for jour, heure, attendu in (((2027, 4, 11), 20, "2027-04-11T18:00Z"), ((2027, 1, 10), 20, "2027-01-10T19:00Z"), ((2027, 3, 28), 20, "2027-03-28T18:00Z"), ((2027, 3, 28), 0, "2027-03-27T23:00Z"), ((2027, 3, 28), 2, "2027-03-28T01:00Z"), ((2027, 3, 28), 3, "2027-03-28T01:00Z"), ((2027, 10, 31), 2, "2027-10-31T00:00Z"), ((2027, 10, 31), 3, "2027-10-31T02:00Z"), ((2027, 10, 31), 20, "2027-10-31T19:00Z"), ((2027, 10, 31), 0, "2027-10-30T22:00Z")):
            self.assertEqual(silence.paris(datetime.date(*jour), heure).strftime(silence.HEURE), attendu)

    def test_les_heures(self):
        for heure, tu in (("2027-04-09T00:00Z", False), ("2027-04-09T01:00Z", True), ("2027-04-09T10:00Z", True), ("2027-04-11T18:04Z", True), ("2027-04-11T18:05Z", False)):  # « oui » dès trois mises à jour avant vendredi midi
            with self.subTest(heure):
                self.assertEqual(silence.en_cours(heure), ["2027-04-09T10:00Z", "2027-04-11T18:05Z"] if tu else None)

    def test_une_date_pas_encore_fixee_compte_deja(self):
        self.assertEqual(silence.en_cours("2028-03-04T12:00Z"), ["2028-03-03T11:00Z", "2028-03-05T19:05Z"])

    def test_un_vote_que_le_calendrier_ignore(self):
        d = "2027-06-13T12:00Z"
        self.assertEqual(silence.en_cours(d, 900, [100] * 7), ["2027-06-12T22:00Z", "2027-06-13T18:05Z"])
        for heure, vus, avant in ((d, 200, [100] * 7), (d, 100, [10] * 7), ("2027-06-12T12:00Z", 900, [100] * 7), ("2027-06-13T18:05Z", 900, [100] * 7), (d, 900, [100] * 3)):
            self.assertIsNone(silence.en_cours(heure, vus, avant))

    def test_au_bord_de_la_regle(self):
        """Cent cinquante articles et trois fois la médiane suffisent, tout juste ; un de moins, non."""
        d = "2027-06-13T12:00Z"
        for vus, avant, tu in ((150, [50] * 7, True), (149, [10] * 7, False), (300, [100] * 7, True), (299, [100] * 7, False)):
            with self.subTest(f"{vus} {avant[0]}"):
                self.assertEqual(silence.en_cours(d, vus, avant) is not None, tu)

    def test_les_silences_qu_un_titre_peut_croiser(self):
        """Un titre vit huit jours : il porte chaque silence de ces jours-là, et pas ceux d'un autre mois."""
        vote = ["2027-04-09T10:00Z", "2027-04-11T18:05Z"]
        for heure, croise in (("2027-03-31T10:00Z", False), ("2027-03-31T10:01Z", True), ("2027-04-10T00:00Z", True), ("2027-04-12T18:04Z", True), ("2027-04-12T18:05Z", False)):
            with self.subTest(heure):
                self.assertEqual([x for x in silence.paires(heure) if x == vote], [vote] * croise)
        self.assertEqual(silence.paires("2027-08-01T12:00Z"), [])

    def test_ce_qui_vise_le_vote(self):
        for t, l, pays, attendu in (("Frankreich wählt am Sonntag", "de", {"FR", "DE"}, True), ("Frankreich: 52,3 % nach ersten Zahlen", "de", {"FR"}, True), ("France's runoff begins", "en", {"FR"}, True), ("法国总统选举投票开始", "zh", {"FR"}, True), ("فرنسا تنتخب رئيسا", "ar", {"FR"}, True),
                                    ("Camille Valmer leads", "en", {"GB"}, True), ("卡米耶领先", "zh", {"CN"}, True), ("Un titre dans une langue inconnue", "xx", {"FR"}, True), ("Deutschland wählt", "de", {"DE"}, False), ("Frankreich baut einen Hafen", "de", {"FR"}, False), ("La grève continue", "fr", {"FR"}, False)):
            with self.subTest(t):
                self.assertEqual(silence.vise(t, l, pays), attendu)

    def test_une_edition_se_tait(self):
        votes = [article(n, f"a{n}.de", heure="2027-04-10T08:00Z", e=1) for n in (1, 2, 3)]
        autres = [article(n, f"a{n}.jp", heure="2027-04-10T08:00Z") for n in (4, 5)]
        for heure, regards, tu in (("2027-04-10T09:00Z", ["JP"], True), ("2027-04-11T18:05Z", ["DE", "JP"], False)):
            with self.subTest(heure):
                f = confirmer(fenetre((votes + autres, OUI)))
                e = assembler.Edition(f, heure)
                x, preuves = e.ecrire({})
                self.assertEqual((sorted(x["vues"]["FR"]["parlent"]), "silence" in x), (regards, tu))
                self.assertEqual(tu, not any("a1.de" in json.dumps(y) for y in (x["titres"], preuves, e.comptes["regards"])))
                self.assertEqual(e.comptes["vote"], 3)
                self.assertTrue(all("silence" in t for t in x["titres"] if t["de"] == "DE"))
                self.assertFalse(any("silence" in t for t in x["titres"] if t["de"] == "JP"))
                lignes = {de: p["liste"] for de, p in preuves["FR"].items()}
                self.assertTrue(all(len(l) == 6 and l[5] for l in lignes.get("DE", ())))  # une page gardée hors ligne se taira seule, preuve comprise
                self.assertTrue(all(len(l) == 5 for l in lignes["JP"]))
        self.assertEqual(len(f.articles), 5)  # l'état les garde : ils reviennent dimanche soir

    def test_le_vrai_calendrier(self):
        """Chaque silence du fichier officiel va du samedi zéro heure au dimanche 20 heures, à Paris."""
        x, vus = json.loads(silence.FICHIER.read_text(encoding="utf-8")), 0
        for v in x["votes"]:
            for a, b in [p for y in ([v] if v.get("silence") else v.get("possibles", ())) for p in y["silence"]]:
                d, vus = datetime.date.fromisoformat(b[:10]), vus + 1
                self.assertEqual((d.weekday(), a, b), (6, silence.paris(d - datetime.timedelta(days=1), 0).strftime(silence.HEURE), silence.paris(d, 20).strftime(silence.HEURE)))
        self.assertGreater(vus, 5)
        self.assertEqual([(v["date"], v["certaine"]) for v in x["votes"][:2]], [("2027-04-11", True), ("2027-04-25", True)])
        for l in silence.MOTS:
            self.assertFalse(silence._motif(l).search(" "), l)


class Refus(unittest.TestCase):
    JOUR = "2026-12-31"

    def revoir(self, robot, semaine, avant=None, minutes=6):
        """« robot » et « semaine » : ce que répond chaque site, ou rien s'il est muet."""
        demandes = []

        def lire(d, _):
            demandes.append(d)
            return semaine.get(d, "")
        r = refus.revoir(sorted(robot), avant or {}, self.JOUR, minutes, lambda d: (robot.get(d), None), lire)
        return r, sorted(demandes)

    def test_qui_refuse_quitte_le_site(self):
        """Un site muet garde sa réponse d'hier ; un site qui rouvre sa porte revient."""
        avant = {"sites": {"hier.de": "2026-12-01", "rouvre.de": "2026-12-01"}, "raisons": {"hier.de": "notre nom", "rouvre.de": "tous les robots"}}
        r, _ = self.revoir({"a.de": "notre nom", "b.de": "", "c.de": None, "hier.de": None, "rouvre.de": ""}, {}, avant)
        self.assertEqual((r["sites"], r["raisons"]), ({"a.de": self.JOUR, "hier.de": "2026-12-01"}, {"a.de": "notre nom", "hier.de": "notre nom"}))

    def test_la_reserve_se_relit_chaque_semaine(self):
        avant = {"sites": {"garde.de": "2026-12-01", "leve.de": "2026-12-01", "muet.de": "2026-12-01"}, "raisons": dict.fromkeys(("garde.de", "leve.de", "muet.de"), "conditions"),
                 "vus": {"garde.de": "2026-12-28", "leve.de": "2026-12-24", "muet.de": "2026-12-20", "recent.de": "2026-12-30"}}
        r, lus = self.revoir(dict.fromkeys(("garde.de", "leve.de", "muet.de", "recent.de", "neuf.de"), ""), {"muet.de": None, "neuf.de": "tdmrep.json"}, avant)
        self.assertEqual(lus, ["leve.de", "muet.de", "neuf.de"])  # ni celui d'avant-hier, ni celui de trois jours
        self.assertEqual(r["raisons"], {"garde.de": "conditions", "muet.de": "conditions", "neuf.de": "tdmrep.json"})
        self.assertEqual(r["vus"], {"garde.de": "2026-12-28", "leve.de": self.JOUR, "muet.de": "2026-12-20", "neuf.de": self.JOUR, "recent.de": "2026-12-30"})

    def test_sans_temps_on_garde_ce_qu_on_savait(self):
        avant = {"sites": {"a.de": "2026-12-01"}, "raisons": {"a.de": "page"}, "revus": {}, "vus": {"a.de": "2026-12-01"}}
        self.assertEqual(self.revoir({"a.de": "", "b.de": ""}, {"b.de": "page"}, avant, 0), (avant, []))

    def test_un_site_qui_ne_repond_jamais_ne_retient_personne(self):
        """Il tient sa case. Les autres passent, le programme rend la main à l'heure, et la mise à jour suivante prend la suite."""
        rideau = threading.Event()
        self.addCleanup(rideau.set)

        def robot(d):
            if d == "muet.de":
                rideau.wait(20)
            return "notre nom" if d == "non.de" else "", None
        debut = time.monotonic()
        r = refus.revoir(["muet.de", "non.de", "oui.de"], {}, self.JOUR, 0.02, robot, lambda *_: "")
        self.assertLess(time.monotonic() - debut, 5)
        self.assertEqual((list(r["sites"]), r["revus"]), (["non.de"], {"non.de": self.JOUR, "oui.de": self.JOUR}))
        demandes = []
        r = refus.revoir(["muet.de", "non.de", "oui.de"], r, self.JOUR, 1, lambda d: (demandes.append(d), ("tous les robots", None))[1], lambda *_: "")
        self.assertEqual((demandes, sorted(r["sites"])), (["muet.de"], ["muet.de", "non.de"]))

    def test_le_premier_jour_on_demande_a_ceux_qui_viennent_d_arriver(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "gal.jsonl.gz"
            tranche.ranger(f, [{"site": "a1.de"}, {"site": "b1.de"}, {"site": "inconnu.test"}])
            self.assertEqual(refus.medias(pathlib.Path(d) / "absent.gz", [f, pathlib.Path(d) / "flux.gz"], Medias()), ["a1.de"])

    def test_ce_que_dit_robots(self):
        for texte, raison in (("User-agent: 195EyesBot\nDisallow: /", "notre nom"), ("User-agent: *\nDisallow: /", "tous les robots"), ("User-agent: *\nContent-Signal: ai-input=no", "signal d'usage"),
                              ("User-agent: *\nDisallow: /admin", ""), ("User-agent: GPTBot\nDisallow: /", ""), ("User-agent: *\nContent-Signal: search=yes, ai-train=no", "")):
            with self.subTest(texte), mock.patch.object(refus.robots, "regles", lambda _, t=texte: robots.comprendre(t)):
                self.assertEqual(refus.chaque_jour("a.de")[0], raison)
        for r, raison in ((robots.Regles(reserve=True), "en-tête"), (robots.Regles(lu=False), None)):
            with mock.patch.object(refus.robots, "regles", lambda _, r=r: r):
                self.assertEqual(refus.chaque_jour("a.de")[0], raison)

    def test_la_reserve_dans_la_page_et_les_conditions(self):
        pied, ouvert = '<p>Journal</p><a href="/conditions-utilisation">Conditions d\'utilisation</a>', robots.comprendre("User-agent: *\nDisallow: /prive")
        for accueil, conditions, attendu in (('<meta name="tdm-reservation" content="1">' + pied, "", "page"), (pied, "<p>La fouille de textes est réservée, au sens de l'article L. 122-5-3.</p>", "conditions"),
                                             (pied, "<p>Any text and data mining is reserved.</p>", "conditions"), (pied, "<p>Les copies privées sont permises.</p>", ""), (pied, None, ""), (None, "", None)):
            lus = []

            def lire(url, *_, accueil=accueil, conditions=conditions, lus=lus):
                lus.append(url)
                if (t := conditions if "conditions" in url else accueil) is None:
                    raise reseau.Refus("panne", 500)
                return t.encode(), {}
            with self.subTest(attendu, conditions=conditions), mock.patch.object(refus.flux, "_lire", lire), mock.patch.object(refus.robots, "reserve_du_site", lambda *_: False):
                self.assertEqual(refus.chaque_semaine("a.fr", ouvert), attendu)
                self.assertLessEqual(len(lus), 2)
        for code, attendu in ((401, ""), (403, ""), (404, ""), (410, ""), (402, None), (429, None), (503, None)):  # une porte fermée n'a rien à lire ; une panne se redemande
            with self.subTest(code), mock.patch.object(refus.flux, "_lire", mock.Mock(side_effect=reseau.Refus("non", code))), mock.patch.object(refus.robots, "reserve_du_site", lambda *_: False):
                self.assertEqual(refus.chaque_semaine("a.fr", ouvert), attendu)
        for tdm, attendu in ((True, "tdmrep.json"), (None, None)):
            with mock.patch.object(refus.robots, "reserve_du_site", lambda *_, t=tdm: t):
                self.assertEqual(refus.chaque_semaine("a.fr", ouvert), attendu)

    def test_la_fouille_nommee_dans_les_conditions(self):
        for t in ("Text and data mining is not permitted", "les opérations de fouille de textes et de données", "Text- und Data-Mining im Sinne des § 44b UrhG", "minería de textos y datos", "mineração de dados", "tekst- en datamining", "禁止数据挖掘", "التنقيب في النصوص والبيانات"):
            self.assertRegex(t, refus.FOUILLE)
        for t in ("No part of this site may be copied", "La fouille archéologique continue", "Bitcoin mining news", "Toute reproduction est interdite"):
            self.assertNotRegex(t, refus.FOUILLE)

    def test_une_seule_lecture_par_jour(self):
        with tempfile.TemporaryDirectory() as d:
            etat, sortie, demandes = pathlib.Path(d) / "etat.jsonl.gz", pathlib.Path(d) / "refus.json", []
            fenetre(([article(1, "a1.de")], OUI)).garder(etat)

            def demander(x):
                demandes.append(x)
                return "notre nom", None
            with mock.patch.object(sys, "argv", ["refus.py", str(etat), str(sortie)]), mock.patch.object(refus.revoir, "__defaults__", (6, demander, None)), contextlib.redirect_stdout(io.StringIO()):
                refus.principal()
                refus.principal()
                self.assertEqual(demandes, ["a1.de"])
                vu = json.loads(sortie.read_text(encoding="utf-8"))
                self.assertEqual(list(vu["sites"]), ["a1.de"])
                sortie.write_text(json.dumps(vu | {"revus": {"a1.de": "2026-01-01"}}), encoding="utf-8")
                refus.principal()
            self.assertEqual(demandes, ["a1.de", "a1.de"])

    def test_le_registre_les_oublie(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "inscrits.json").write_text('{"DE": "a.de b.de"}', encoding="utf-8")
            (d / "medias.json").write_text("[]", encoding="utf-8")
            (d / "exclus.json").write_text('{"sites": []}', encoding="utf-8")
            self.assertTrue(Registre(d).trouver("a.de"))
            (d / "refus.json").write_text('{"sites": {"a.de": "2026-12-31"}}', encoding="utf-8")
            self.assertEqual([bool(Registre(d).trouver(x)) for x in ("a.de", "www.a.de", "b.de")], [False, False, True])


class Horaire(unittest.TestCase):
    def test_la_version_de_secours_se_depose_chaque_jour(self):
        """Le site sans ses titres, que l'horloge met en ligne si tout s'arrête : il doit dater de la veille au plus, quel que soit le retard des départs."""
        motifs = re.search(r'case "\$HEURE" in (\S+)\) node site/construire\.mjs travail/edition endormi', (editer.RACINE / ".github/workflows/edition.yml").read_text(encoding="utf-8"))[1].split("|")
        for pas, premier in ((3, 0), (6, 0), (6, 3)):
            for retard in range(0, 100, 5):
                debuts = [datetime.datetime(2027, 1, 2, h, 7, tzinfo=datetime.UTC) + datetime.timedelta(minutes=retard) for h in range(premier, 24, pas)]
                heures = [horaire.horaire("", d)["heure"] for d in debuts]
                self.assertTrue(any(fnmatch.fnmatchcase(h, m) for h in heures for m in motifs), (pas, premier, retard, heures))

    def test_la_suite_commence_ou_la_derniere_finit(self):
        for dernier, attendu in (("2026-12-31T06:00Z", ("202612310600", "202612310900", "oui")), ("", ("202612300900", "202612310900", "oui")),
                                 ("2026-12-31T08:15Z", ("202612310815", "202612310900", "non")), ("2026-12-20T06:00Z", ("202612300900", "202612310900", "oui")), ("2027-01-01T00:00Z", ("202701010000", "202612310900", "non"))):
            with self.subTest(dernier):
                r = horaire.horaire(dernier, MIDI + datetime.timedelta(minutes=17))
                self.assertEqual((r["debut"], r["fin"], r["faire"]), attendu)

    def test_un_trou_de_gdelt_se_redemande_et_se_dit(self):
        f = editer.Fenetre()
        f.compter({"gdelt": 9000}, MIDI, quarts.entre(MIDI - datetime.timedelta(hours=24), MIDI))
        self.assertEqual((f.sources()["gdelt"], quarts.manquants(f.quarts, MIDI)), ("ok", []))
        plus_tard = MIDI + datetime.timedelta(hours=3)
        f.compter({"gdelt": 0}, plus_tard, [])
        self.assertEqual((f.sources()["gdelt"], quarts.manquants(f.quarts, plus_tard)), ("absent", quarts.entre(MIDI, plus_tard)))
        f.compter({"gdelt": 900}, plus_tard + datetime.timedelta(hours=3), quarts.entre(plus_tard, plus_tard + datetime.timedelta(hours=3)))
        self.assertEqual(f.sources()["gdelt"], "partiel")  # elle répond de nouveau, et trois heures manquent encore
        with tempfile.TemporaryDirectory() as d:
            f.garder(e := pathlib.Path(d) / "etat.gz")
            self.assertEqual(editer.Fenetre.relire(e).quarts, f.quarts)

    def test_les_flux_donnent_toujours_deux_jours(self):
        f = editer.Fenetre()
        for jour in (4, 3, 2, 1, 0):
            f.heure = (MIDI - datetime.timedelta(days=jour, hours=3 if jour else 9)).strftime(editer.HEURE)
            f.compter({"flux": 5000}, MIDI - datetime.timedelta(days=jour), [])
        self.assertEqual(f.sources()["flux"], "ok")  # deux mises à jour sautées n'y changent rien

    def test_le_site_connait_le_nom_de_la_source(self):
        self.assertEqual([tranche.source(x) for x in ("travail/gal.jsonl.gz", "travail\\flux.jsonl.gz")], ["gdelt", "flux"])

    def test_le_volume_d_une_source_a_la_meme_heure(self):
        """Même heure des jours d'avant, ramenée à une heure ; la nuit ne se compare pas au jour, et une mise à jour sautée ne fausse rien."""
        def lire(f, vu, fin, heures=3):
            f.heure = (fin - datetime.timedelta(hours=heures)).strftime(editer.HEURE)
            f.compter({"gal": vu}, fin)
            return f.sources()["gal"]

        def apres_quatre_jours():
            f = editer.Fenetre()
            for jour in (4, 3, 2, 1):
                lire(f, 300, MIDI.replace(hour=0) - datetime.timedelta(days=jour))
                lire(f, 3000, MIDI - datetime.timedelta(days=jour))
            return f
        nuit = MIDI.replace(hour=0)
        for vu, fin, heures, dit in ((2900, MIDI, 3, "ok"), (1400, MIDI, 3, "partiel"), (0, MIDI, 3, "absent"), (2900, MIDI, 6, "partiel"), (5800, MIDI, 6, "ok"), (290, nuit, 3, "ok"), (140, nuit, 3, "partiel")):
            with self.subTest(f"{vu} {fin} {heures}"):
                self.assertEqual(lire(apres_quatre_jours(), vu, fin, heures), dit)
        self.assertEqual(lire(editer.Fenetre(), 5, MIDI), "ok")  # sans passé, on ne dit rien


class Menage(unittest.TestCase):
    def test_un_mois_entier_se_reduit_sans_rien_perdre(self):
        jour = {"lus": {"DE": [10, 2]}, "regards": {"FR": {"DE": [4, 3, 1]}}, "reste": {"FR": ["JP"]}, "sujets": {"Q1": {"DE": 4}}, "vote": 1}
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            for j in ("2025-10-30", "2025-10-31", "2025-11-01", "2026-12-30"):
                (d / f"{j}.json").write_text(json.dumps(jour), encoding="utf-8")
            self.assertEqual(menage.reduire(d, "2026-12-05"), [])  # le 31 octobre 2025 n'a pas encore quatre cents jours révolus
            self.assertEqual(menage.reduire(d, "2026-12-06"), ["2025-10"])
            self.assertEqual(sorted(f.stem for f in d.iterdir()), ["2025-10", "2025-11-01", "2026-12-30"])
            self.assertEqual(json.loads((d / "2025-10.json").read_text(encoding="utf-8")), {"jours": 2, "lus": {"DE": [20, 4]}, "regards": {"FR": {"DE": [8, 6, 2]}}, "reste": {"FR": {"JP": 2}}, "sujets": {"Q1": {"DE": 8}}, "vote": 2})
            self.assertEqual(menage.reduire(d, "2026-12-06"), [])


if __name__ == "__main__":
    unittest.main()
