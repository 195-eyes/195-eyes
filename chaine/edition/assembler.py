"""Fabrique l'édition : ce que le site va montrer, et rien d'autre. Le format est décrit dans FORMAT.md.

    python chaine/edition/assembler.py <état.jsonl.gz> <dossier edition> --heure 2026-12-31T09:00Z --comptages <dossier> [--traduits <fichiers>] [--evenements <fichier>]

Ce programme ne juge rien : il compte, il range et il écrit. Le journal ne montre que des nombres.
"""
import argparse
import collections
import datetime
import functools
import json
import math
import pathlib
import statistics
import sys
import types
import urllib.parse

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "chaine"), str(RACINE / "chaine/tri")]
from edition import editer, garde, silence, themes  # noqa: E402
from edition.editer import HEURE, histoire, identite  # noqa: E402
from registre import Registre  # noqa: E402
import meme  # noqa: E402
import mots  # noqa: E402

TITRES = editer.MONTRES + editer.RESERVE
ECART, BAISSE = 2.5, 0.4  # « ce qui change » : deux fois et demie plus, ou deux fois et demie moins (seuil_change, dans mesures.json)
JOURS, MEDIAS, ARTICLES = 30, 5, 8
LANGUES = editer.LANGUES
COURBE = 30
GRANDS = 8
SEPT, EVENEMENTS = editer.SEPT, editer.EVENEMENTS
ABSENCES = 5


def _json(nom: str):
    return json.loads((RACINE / "referentiel" / nom).read_text(encoding="utf-8"))


def _mesures() -> dict:
    """Ce que les examens ont mesuré. « au_moins » : nous en ratons assez pour que le site dise « au moins 61 pays »."""
    f = RACINE / "referentiel/mesures.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def controles(jour: str) -> dict:
    """Ce que le contrôle de chaque semaine a trouvé depuis un mois. S'il s'arrête, ses vieux chiffres ne restent pas sur le site."""
    limite = (datetime.date.fromisoformat(jour) - datetime.timedelta(days=30)).isoformat()
    jours = {j: x for j, x in json.loads(editer.CONTROLE.read_text(encoding="utf-8"))["jours"].items() if j >= limite} if editer.CONTROLE.exists() else {}
    lus, non = (sum(x[i] for x in jours.values()) for i in (0, 1))
    return {"controles_faits": lus, "controles_refus": non, "date_controle": max(jours)} if lus >= 100 else {}


def mesures_du_jour(lus: dict, registre, jour: str) -> dict:
    """Les chiffres de la page « Méthode » que la machine compte elle-même. Les autres viennent des examens (referentiel/mesures.json)."""
    reconnus = [m for m in registre.medias.values() if m.reconnu]
    articles = sum(x["articles"] for x in lus.values())
    return {"articles_jour": round(articles, 1 - len(str(articles))) if articles else 0, "flux_lus": len(_json("flux.json")["flux"]), "medias_reconnus": len(reconnus), "couverts": len({m.pays for m in reconnus})} | controles(jour)


@functools.lru_cache(1)
def regions() -> dict[str, str]:
    return {c: r for r, cs in _json("regions.json")["regions"].items() for c in cs}


def comptages(f: editer.Fenetre, ouverts: dict, part: dict, suspens: dict[str, set[str]] = types.MappingProxyType({})) -> dict:
    """Des nombres, jamais un titre : ce qui se garde d'un jour à l'autre, et ce que le site donne à télécharger."""
    lus = {de: [x["articles"], x["medias"]] for de, x in sorted(f.par_pays().items())}
    regards = {}
    for pays in sorted({*ouverts, *part}):
        ici = {de: [len(xs), len({a["s"] for a in xs}), 0] for de, xs in ouverts.get(pays, {}).items()}
        for de, xs in part.get(pays, {}).items():
            ici.setdefault(de, [0, 0, 0])[2] = len(xs)
        regards[pays] = dict(sorted(ici.items()))
    sujets: dict[str, dict] = {}
    for a in f.articles.values():
        for k in a.get("k", ()):
            s = sujets.setdefault(k, {})
            s[a["de"]] = s.get(a["de"], 0) + 1
    return {"lus": lus, "regards": regards, "reste": {p: sorted(x) for p, x in sorted(suspens.items())}, "sujets": {k: dict(sorted(v.items())) for k, v in sorted(sujets.items())}}


def ce_qui_change(pays: str, ici: dict, lus: dict, passe: list[dict | None], suspens: set[str] = frozenset()) -> list[dict]:
    """Un pays parle nettement plus, ou nettement moins, que d'habitude. Il faut trente jours de recul, ou presque, et cinq médias.
    « suspens » : les presses dont les titres ne sont pas encore relus. Leur silence apparent ne veut rien dire."""
    jours = [j for j in passe if compte(pays, j) is not None]
    if len(jours) < JOURS * 0.8:
        return []
    r = []
    for de, (articles, medias) in sorted(lus.items()):
        if de == pays or de in suspens or articles < 100 or medias < MEDIAS:
            continue
        parts = [j["regards"].get(pays, {}).get(de, [0])[0] / j["lus"][de][0] for j in jours if j["lus"].get(de, [0])[0] >= 100 and de not in j["reste"].get(pays, ())]
        if len(parts) < JOURS * 0.7:
            continue
        habitude, xs = statistics.mean(parts), ici.get(de, [])
        attendu, vu, plancher = habitude * articles, len(xs), 0.5
        if vu >= ARTICLES and len({a["s"] for a in xs}) >= MEDIAS and vu >= ECART * max(attendu, plancher) and vu / articles > max(parts):
            r.append((math.log(vu / max(attendu, plancher)), {"de": de, "fois": round(vu / max(attendu, plancher), 1), "sens": "plus", "articles": vu, "medias": len({a["s"] for a in xs})}, xs))
        elif attendu >= 2 * ARTICLES and vu <= BAISSE * attendu and vu / articles < min(parts):
            r.append((math.log(attendu / max(vu, 1)), {"de": de, "fois": round(attendu / max(vu, 1), 1), "sens": "moins", "articles": vu, "medias": len({a["s"] for a in xs})}, xs))
    r.sort(key=lambda x: (-x[0], x[1]["de"]))
    sortie = []
    for _, ligne, xs in r[:3]:
        # Le sujet qui l'explique : présent dans un tiers au moins de ces articles. Sinon, on ne l'invente pas.
        sujets = collections.Counter(k for a in xs for k in set(a.get("k", ())) if k != pays)
        if ligne["sens"] == "plus" and sujets and (m := sujets.most_common(1)[0])[1] >= len(xs) / 3:
            ligne["sujet"] = m[0]
        sortie.append(ligne)
    return sortie


def relus(j: dict | None) -> bool:
    """Un jour passé dont presque tous les regards avaient été relus. Les autres ne servent pas de point de comparaison."""
    return bool(j) and "reste" in j and sum(map(len, j["reste"].values())) * 10 <= sum(1 for par in j["regards"].values() for x in par.values() if x[0])


def compte(pays: str, j: dict | None) -> int | None:
    """Combien de presses parlaient de ce pays ce jour-là. Rien si trop de regards sur lui attendaient encore."""
    n = sum(1 for x in j["regards"].get(pays, {}).values() if x[0]) if j else 0
    return None if j is None or len(j["reste"].get(pays, ())) * 10 > n else n


def varier(xs: list[tuple[float, dict]], combien: int, nouvelle=lambda a: a["u"]) -> list[dict]:
    """Les plus importants d'abord : jamais deux fois le même pays ni la même dépêche (« nouvelle »), et pas plus de deux d'un même continent
    par groupe de cinq, tant qu'il y en a d'autres."""
    reste, r = sorted(xs, key=lambda x: (-x[0], x[1]["u"])), []
    while reste and len(r) < combien:
        groupe, pays, dites = collections.Counter(regions().get(a["de"]) for a in r[len(r) // 5 * 5:]), {a["de"] for a in r}, {nouvelle(a) for a in r}
        reste = [x for x in reste if x[1]["de"] not in pays and nouvelle(x[1]) not in dites]
        if not reste:
            break
        r.append(next((x for x in reste if groupe[regions().get(x[1]["de"])] < 2), reste[0])[1])
    return r


class Edition:
    def __init__(self, f: editer.Fenetre, heure: str, passe: list[dict | None] = (), nouvelles: dict | None = None, attente: frozenset[str] = frozenset(), traduit: bool = True):
        self.traduit = traduit  # non : les machines de traduction ont manqué, et le site montre aussi les titres dans leur langue
        # Un vote en France : ces articles ne se montrent pas, et ne se comptent pas.
        self.visent = sum("e" in a and a["de"] not in silence.FRANCE for a in f.articles.values())
        self.silence = silence.en_cours(heure, self.visent, [j["vote"] for j in passe if j and "vote" in j])
        self.f, self.heure, self.passe, self.attente = f.sans_vote() if self.silence else f, heure, list(passe), attente
        f = self.f
        self.registre, self.titres, self.places = Registre(), [], {}
        self.parlent, self.part = editer.regards(f)
        self.ouverts = editer.ouverts(f, self.parlent)
        self.reprises, self.lus = editer.depeches(f), f.par_pays()
        self.suspens = editer.en_suspens(f, self.parlent, self.ouverts)
        self.surs = [j if relus(j) else None for j in self.passe]
        self.comptes = comptages(f, self.ouverts, self.part, self.suspens) | {"vote": self.visent}
        self.nouvelles, self.cherches = (nouvelles or {}).get("evenements", []), set((nouvelles or {}).get("cherches", ()))
        self.doute: set[str] = set()  # les pays où une absence proposée n'a pas eu toutes ses réponses, ou ne peut pas se montrer
        self.pays_de = {u: len(e["pays"]) for e in self.nouvelles for u in e["articles"]}  # adresse → combien de pays racontent cet événement

    @staticmethod
    def taire(a: dict) -> list[list]:
        """Les heures pendant lesquelles cet article, qui vise un vote en France, ne se montre nulle part. Une liste vide : aucune."""
        return [heures] if "e" in a and (heures := silence.paires(a["t"])) else []

    def ligne(self, a: dict, montrer: bool) -> list:
        """Un article dans la preuve d'un chiffre. Les zéros de la fin ne s'écrivent pas."""
        m = self.registre.trouver(a["s"])
        e = m.etiquette if m else {}
        r = [a["ti"] if montrer else "", m and m.nom or a["s"], a["u"], a["t"], a["l"], *(self.taire(a) or [0]), e.get("etat", 0), e.get("proprio", 0)]
        while not r[-1]:
            r.pop()
        return r

    def titre(self, a: dict) -> int:
        """La place de ce titre dans la liste. Il n'y entre qu'une fois."""
        i = identite(a)
        if i not in self.places:
            m = self.registre.trouver(a["s"])
            x = {"id": i, "u": a["u"], "s": a["s"], "m": (m and m.nom) or a["s"], "de": a["de"], "h": a["t"], "l": a["l"], "o": a["ti"], "t": self.f.traductions.get(i, {}).get("t", {})}
            if (n := self.reprises.get(a["u"], (0, 1))[1]) > 1:
                x["reprises"] = n
            if m:
                x |= m.etiquette
            for heures in self.taire(a):
                x["silence"] = heures  # la page le cache seule pendant ces heures, même relue hors ligne
            self.places[i] = len(self.titres)
            self.titres.append(x)
        return self.places[i]

    def dit(self, a: dict, l: str) -> bool:
        """Ce titre peut-il se lire dans cette langue ?"""
        return a["l"] == l or l in self.f.traductions.get(identite(a), {}).get("t", {})

    def les_cinq(self, xs: list[tuple[float, dict]], l: str) -> list[dict]:
        r = varier([x for x in xs if self.dit(x[1], l)], 8, self.depeche)
        return r if self.traduit else [*r, *(a for a in varier(xs, 8, self.depeche) if a["de"] not in {b["de"] for b in r})][:8]

    def depeche(self, a: dict) -> int | str:
        return self.reprises.get(a["u"], (a["u"], 1))[0]

    def vue(self, pays: str) -> tuple[dict, dict]:
        """Ce que les autres disent de ce pays, et la preuve de chaque chiffre."""
        if pays in self.attente:
            return {"attente": True}, {}
        trouves = {"trouves": sum(map(len, self.parlent.get(pays, {}).values()))}
        if pays in self.suspens:
            trouves["reste"] = {de: round(len(self.parlent[pays][de]) / max(1, self.lus[de]["articles"]), 5) for de in sorted(self.suspens[pays])}
            if pays not in self.ouverts:  # « rien trouvé » serait faux : nous n'avons pas fini de lire
                return {"attente": True} | trouves, {}
        ici, preuves, parlent, cinq = self.ouverts.get(pays, {}), {}, {}, []
        for de, xs in sorted(ici.items()):
            surs = editer.ranger_titres([a for a in xs if editer.se_montre(self.f, a, pays) and editer.montrable(self.f, a)], pays, self.reprises)
            medias, reconnus = {a["s"] for a in xs}, [a for a in xs if a["r"]]
            parlent[de] = {"t": [self.titre(a) for a in surs[:TITRES]], "articles": len(xs), "medias": len(medias), "reconnus": len({a["s"] for a in reconnus}),
                           "part": round(len(xs) / max(1, self.lus[de]["articles"]), 5)}
            # La preuve d'un chiffre : qui, quand, et le lien. Le titre n'y est que s'il a passé tous les contrôles ; un titre retiré n'y est plus du tout.
            preuves[de] = {"liste": [self.ligne(a, editer.montrable(self.f, a) and editer.se_montre(self.f, a, pays))
                                     for a in sorted(reconnus, key=lambda a: a["t"], reverse=True) if identite(a) not in editer.retraits()],
                           "autres": {"articles": len(xs) - len(reconnus), "medias": len(medias - {a["s"] for a in reconnus})}}
            for a in surs[:2]:
                poids = math.log2(1 + min(40, self.reprises.get(a["u"], (0, 1))[1])) + 1.5 * math.log2(1 + self.pays_de.get(a["u"], 1))
                cinq.append((round(poids, 2), a))
        a_part = [(self.reprises.get(a["u"], (0, 1))[1], a) for xs in self.part.get(pays, {}).values() for a in self.un_a_part(xs, pays) if editer.montrable(self.f, a) and editer.confirme_a_part(self.f, a, pays)]
        r = {"n": len(ici), "parlent": parlent, "cinq": {l: [self.titre(a) for a in self.les_cinq(cinq, l)] for l in LANGUES}, "change": ce_qui_change(pays, ici, self.comptes["lus"], self.surs, self.suspens.get(pays, frozenset()))} | trouves
        cotes = {de: self.un_a_part(xs, pays) for de, xs in self.part.get(pays, {}).items()}
        vrais = [de for de, xs in cotes.items() if any(editer.confirme_a_part(self.f, a, pays) for a in xs)]
        if not a_part and any(f"{identite(a)} {pays}" not in self.f.cotes for xs in cotes.values() for a in xs):
            r["apart"] = {"attente": True}
        elif vrais:  # seulement les presses dont un titre de ce genre a été relu
            r["apart"] = {"n": sum(len(self.part[pays][de]) for de in vrais), "t": [self.titre(a) for a in varier(a_part, 12, self.depeche)]}
        return r, preuves

    def fiche(self, pays: str) -> dict:
        lus = self.lus.get(pays)
        sujets = collections.Counter({k: v[pays] for k, v in self.comptes["sujets"].items() if pays in v})
        medias = collections.Counter({k.split()[1]: sum(hs.values()) for k, hs in self.f.lus.items() if k.split()[0] == pays and k.split()[2] == "1"})
        connus = sorted(((len(m.listes), n, m) for d, n in medias.items() if (m := self.registre.trouver(d))), key=lambda x: (-x[0], -x[1], x[2].domaine))
        regards = self.comptes["regards"]
        courbe = [compte(pays, j) for j in [*self.surs[-(COURBE - 1):], self.comptes]]
        r = {"sujets": sujets.most_common(12), "grands": [[m.domaine, m.nom or m.domaine, m.etiquette.get("etat"), m.etiquette.get("proprio")] for _, _, m in connus[:GRANDS]],
             "regarde": sorted(([v, round(x[pays][0] / lus["articles"], 5)] for v, x in regards.items() if lus and v not in self.attente and x.get(pays, [0])[0]), key=lambda x: (-x[1], x[0]))[:12],
             "regarde_par": [] if pays in self.attente else sorted(([de, round(x[0] / self.lus[de]["articles"], 5)] for de, x in regards.get(pays, {}).items() if x[0]), key=lambda x: (-x[1], x[0]))[:12],
             "courbe": courbe if pays not in self.attente and any(x is not None for x in courbe[:-1]) else []}
        return {k: v for k, v in r.items() if v}

    def sujets(self) -> tuple[dict, list[str]]:
        """Chaque sujet lu aujourd'hui : les pays qui en parlent, avec leurs articles, leurs médias et l'heure du premier ; puis quelques titres."""
        parlent = themes.qui_en_parle(self.f)
        jour = themes.du_jour(parlent, sum(x["articles"] for x in self.lus.values()), self.passe)
        pages, r = set(themes.a_montrer(parlent, jour)), {}
        for q, par in sorted(parlent.items(), key=lambda x: int(x[0][1:])):
            xs = themes.titres(self.f, par, self.reprises, themes.TITRES if q in pages else themes.DEMANDES, prets=True)
            r[q] = {"pays": {de: [len(ys), len({a["s"] for a in ys}), min(a["t"] for a in ys)] for de, ys in sorted(par.items())}, "t": [self.titre(a) for a in xs]}
        return r, jour

    def meme(self, a: dict, tete: dict) -> float | None:
        return editer.meme_evenement(self.f, a, tete)

    def un_a_part(self, xs: list[dict], pays: str) -> list[dict]:
        """Le titre « à part » de cette presse : le même que celui qu'on a fait relire (editer.a_traduire)."""
        return editer.ranger_titres([a for a in xs if not editer.mal_compris(self.f, a)], pays, self.reprises, 2)[:1]

    def confirmes(self, e: dict) -> list[dict]:
        return editer.confirmes(self.f, e, self.registre.trouver)

    def muette(self, e: dict, pays: str) -> bool | None:
        """La presse de ce pays n'en a rien dit : même ses titres les plus proches parlent d'autre chose. Une seule réponse hésite : on ne dit rien.
        Une seule manque : on ne sait pas encore, et le site le dit."""
        tete = editer.la_tete(self.f, e)
        notes = [self.meme(a, tete) for a in e["muets"][pays]]
        return None if not notes or None in notes or editer.un_fait(self.f, tete) is None else all(s < meme.RIEN for s in notes)

    def les_evenements(self) -> tuple[dict, list[dict], dict[str, list[dict]]]:
        """Les événements qui servent, ceux qu'on compare, et ce qui est passé inaperçu dans chaque pays."""
        r, comparer, absents = {}, [], {}
        relies = {id(e): lignes for e, lignes in editer.retenus(self.f, self.nouvelles)}
        for n, e in enumerate(self.nouvelles, 1):
            xs, k = self.confirmes(e), f"e{n}"
            tete = editer.la_tete(self.f, e)
            dits = {p: self.muette(e, p) for p in e.get("muets", ())} if tete else {} if len(editer.candidats(e)) == editer.TETES else dict.fromkeys(e.get("muets", ()))  # moins de trois titres ont pu être essayés : on ne sait pas
            if len(xs) < 3 and tete and dits and (any(self.meme(a, tete) is None for a in relies.get(id(e), ())) or editer.accords(self.f, e, self.registre.trouver)):
                # L'événement n'est pas encore relu ; ou il est vrai, et trop peu de ses titres peuvent se montrer. Une absence ne s'oublie pas : on ne sait pas la dire.
                dits = {p: oui and None for p, oui in dits.items()}
            self.doute |= {p for p, oui in dits.items() if oui is None}
            silences = [p for p, oui in dits.items() if oui] if len(xs) >= 3 else []
            compare = len(comparer) < EVENEMENTS and len({a["de"] for a in xs}) >= SEPT
            if not (compare or silences):
                continue
            r[k] = {"tete": self.titre(xs[0]), "sujets": e["sujets"], "pays": e["pays"], "t": [self.titre(a) for a in xs if editer.un_fait(self.f, a)]}  # « t » : ceux qui peuvent prendre la place de la tête, dans une langue où elle n'a pas de traduction
            if compare:
                places = mots.surligner([editer.mots_de(self.f, a) for a in xs], self.f.autres) if mots.PROUVE else {}
                comparer.append({"evenement": k, "lignes": [{"t": self.titre(a)} | ({"mots": x} if (x := places.get(identite(a))) else {}) for a in xs]})
            for p in silences:
                absents.setdefault(p, []).append({"evenement": k, "n": len(set(e["pays"]) - {p}), "articles": 0, "t": [self.titre(a) for a in xs if a["de"] != p][:6]})
        return r, comparer, {p: xs[:ABSENCES] for p, xs in absents.items()}

    def elan(self, depuis: str) -> dict[str, int]:
        """Pour chaque pays, combien de médias ont écrit sur lui depuis cette heure."""
        return {p: len({a["s"] for xs in par.values() for a in xs if a["t"] > depuis}) for p, par in self.parlent.items()}

    def echecs(self) -> list[str]:
        """Les pays que nous lisons d'habitude, et dont rien n'est venu aujourd'hui : leur place dit que la lecture a échoué, pas qu'ils n'ont pas de presse."""
        semaine = [j for j in self.passe[-7:] if j]
        vus = collections.Counter(de for j in semaine for de in j["lus"])
        return sorted(de for de, n in vus.items() if n * 2 > len(semaine) and de not in self.lus)

    def ecrire(self, sources: dict[str, str]) -> tuple[dict, dict[str, dict]]:
        codes = [p["code"] for p in _json("pays.json")["pays"]]
        vues, preuves = {}, {}
        for pays in codes:
            vues[pays], preuves[pays] = self.vue(pays)
        sujets, jour = self.sujets()
        nouvelles = {}
        if self.nouvelles:
            r, comparer, absents = self.les_evenements()
            nouvelles = {"evenements": r, "comparer": comparer}
            for pays, v in vues.items():
                if pays not in self.attente:
                    v["inapercu"] = {"raison": "medias"} if self.lus.get(pays, {"medias": 0})["medias"] < MEDIAS else absents[pays] if pays in absents else {"raison": "cherche"} if pays in self.doute or pays not in self.cherches else []
        suite = datetime.datetime.strptime(self.heure, HEURE) + datetime.timedelta(hours=3)
        return {"format": 1, "heure": self.heure, **({"silence": self.silence} if self.silence else {}), "prochaine": suite.strftime(HEURE), "sources": sources, "lus": self.lus, **({"echecs": x} if (x := self.echecs()) else {}), **({"au_moins": True} if _mesures().get("au_moins") or self.suspens else {}), "vues": vues, "sujets": sujets, "du_jour": jour, **nouvelles, "pays": {c: x for c in codes if (x := self.fiche(c))},
                "titres": self.titres}, {c: p for c, p in preuves.items() if p}


def poser(chemin: pathlib.Path, x) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")


def principal() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("etat")
    p.add_argument("sortie")
    p.add_argument("--heure", required=True)
    p.add_argument("--comptages", required=True)
    p.add_argument("--traduits", nargs="*", default=[])
    p.add_argument("--evenements")
    p.add_argument("--avant", help="le dossier de l'édition précédente")
    o = p.parse_args()
    f = editer.Fenetre.relire(pathlib.Path(o.etat))
    lignes = [json.loads(x) for t in o.traduits for x in pathlib.Path(t).read_text(encoding="utf-8").splitlines() if x]
    recus, traduits = f.recevoir(lignes), any(x["t"] for x in lignes)
    f.quitter(registre := Registre())
    f.garder(pathlib.Path(o.etat))
    attente = RACINE / "referentiel/en-attente.json"
    e = Edition(f, o.heure, histoire(pathlib.Path(o.comptages), o.heure[:10]), json.loads(pathlib.Path(o.evenements).read_text(encoding="utf-8")) if o.evenements else None,
                frozenset(json.loads(attente.read_text(encoding="utf-8"))["pays"]) if attente.exists() else frozenset(), traduits)
    edition, preuves = e.ecrire(f.sources() | ({} if traduits else {"traduction": "absent"}))
    sortie, gardes = pathlib.Path(o.sortie), []
    if o.avant and (vieille := pathlib.Path(o.avant) / "edition.json").exists() and (avant := json.loads(vieille.read_text(encoding="utf-8")))["format"] == edition["format"]:
        gardes = [] if e.silence else garde.emballes(edition, avant, e.elan(avant["heure"]))  # une vue d'avant le silence compterait ce qu'il tait
        anciennes = {p: json.loads(x.read_text(encoding="utf-8")) for p in gardes if (x := pathlib.Path(o.avant) / f"preuves/{p}.json").exists()}
        garde.garder(edition, preuves, avant, anciennes, gardes)
        garde.contester(edition, preuves, editer.refuses(), identite)
        garde.oublier(edition, preuves, lambda t: t["id"] in editer.retraits() or not registre.trouver(t["s"]) or ((sures := editer.langues_sures()) is not None and t["l"] not in sures),
                      lambda u: identite({"u": u}) in editer.retraits() or registre.exclu(urllib.parse.urlsplit(u).hostname or ""))
    garde.retirer(edition, preuves, f.faux)
    garde.nettoyer(edition)
    poser(sortie / "edition.json", edition)
    poser(sortie / "mesures.json", mesures_du_jour(edition["lus"], registre, o.heure[:10]))
    for pays, x in preuves.items():
        poser(sortie / f"preuves/{pays}.json", x)
    poser(pathlib.Path(o.comptages) / f"{o.heure[:10]}.json", e.comptes)
    print(f"{recus} titres traduits ou refusés ; {len(edition['titres'])} montrables ; {sum(v.get('n', 0) > 0 for v in edition['vues'].values())} pays regardés, "
          f"{sum(v.get('n', 0) for v in edition['vues'].values())} regards ; {len(edition['lus'])} pays lus ; gardés d'avant : {' '.join(gardes) or 'aucun'} ; retirés : {' '.join(f.faux) or 'aucun'}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
