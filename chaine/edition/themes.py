"""Les sujets du jour : quels pays en parlent, depuis quand, avec quels titres, et lesquels sortent de l'ordinaire.

Un pays parle d'un sujet comme il parle d'un autre pays : au moins deux de ses médias l'ont écrit, dont un reconnu ; un seul, reconnu, suffit si nous n'en lisons qu'un.
"""
import collections
import functools
import json
import math
import pathlib
import statistics

from edition import editer
from edition.editer import identite

RACINE = pathlib.Path(__file__).resolve().parents[2]
JOUR, PAYS, PAR_GROUPE = 10, 10, 3  # dix sujets du jour, dont dix pays au moins parlent, et trois au plus d'une même famille
TITRES, DEMANDES = 12, 5
PAREIL = 0.5  # deux sujets portés par les mêmes articles n'en font qu'un dans la liste du jour
RECUL = 7  # jours de comptages qu'il faut pour savoir ce qui est ordinaire


@functools.lru_cache(1)
def fiches() -> dict[str, dict]:
    f = RACINE / "referentiel/sujets.json"
    return json.loads(f.read_text(encoding="utf-8"))["sujets"] if f.exists() else {}


def qui_en_parle(f: editer.Fenetre) -> dict[str, dict[str, list[dict]]]:
    """Pour chaque sujet, les articles de chaque pays qui en parle vraiment."""
    lus, tout = f.par_pays(), collections.defaultdict(lambda: collections.defaultdict(list))
    for a in f.articles.values():
        for q in a.get("k", ()):
            if q in fiches():
                tout[q][a["de"]].append(a)
    r = {}
    for q, par in tout.items():
        bons = {de: xs for de, xs in par.items() if any(a["r"] for a in xs) and (len({a["s"] for a in xs}) >= 2 or lus.get(de, {"medias": 0})["medias"] == 1)}
        if bons:
            r[q] = bons
    return r


def ordinaire(q: str, passe: list[dict | None]) -> float:
    """La part des articles qui parlent de ce sujet un jour ordinaire. Sans assez de recul, celle que le lexique a mesurée."""
    jours = [j for j in passe if j and j.get("lus")]
    if len(jours) < RECUL:
        return fiches()[q].get("part", 0.0)
    return statistics.mean(sum(j["sujets"].get(q, {}).values()) / max(1, sum(n for n, _ in j["lus"].values())) for j in jours)


def du_jour(parlent: dict[str, dict], articles: int, passe: list[dict | None]) -> list[str]:
    """Les sujets dont beaucoup de pays parlent, et dont on parle plus que d'habitude. « Police » est partout chaque jour : ce n'est pas un sujet du jour."""
    notes = {}
    for q, par in parlent.items():
        if len(par) >= PAYS:
            part, avant = sum(map(len, par.values())) / max(1, articles), ordinaire(q, passe)
            # Un sujet nouveau n'a pas de passé : il compte comme trois fois l'habitude, jamais comme l'infini.
            notes[q] = math.log2(1 + len(par)) * (min(3.0, max(0.25, part / avant)) if avant else 3.0)
    r, vus, groupes = [], [], collections.Counter()
    for q in sorted(notes, key=lambda q: (-round(notes[q], 3), q)):
        ici, groupe = {a["u"] for xs in parlent[q].values() for a in xs}, fiches()[q].get("groupe", "propre")
        if groupes[groupe] >= PAR_GROUPE or any(len(ici & x) >= PAREIL * min(len(ici), len(x)) for x in vus):
            continue
        r.append(q)
        vus.append(ici)
        groupes[groupe] += 1
        if len(r) == JOUR:
            break
    return r


def titres(f: editer.Fenetre, par: dict[str, list[dict]], reprises: dict[str, tuple[int, int]], combien: int, prets: bool) -> list[dict]:
    """Un titre par pays d'abord, les dépêches les plus reprises en tête. « prets » : seulement ceux qui ont passé tous les contrôles."""
    rangs = []
    for de, xs in par.items():
        bons = [a for a in xs if (editer.montrable(f, a) if prets else a["r"] and editer.court(a) and identite(a) not in editer.retraits() and f.prives.get(identite(a)) != 1)]
        bons = [a for a in bons if not editer.mal_compris(f, a) or (prets and a["l"] in editer.LANGUES)]
        bons.sort(key=lambda a: (-min(20, reprises.get(a["u"], (0, 1))[1]), -bool(f.traductions.get(identite(a), {}).get("t")), a["t"], a["u"]))
        rangs += [(n, -min(20, reprises.get(a["u"], (0, 1))[1]), -len(xs), de, a["u"], a) for n, a in enumerate(bons[:3])]
    r, depeches = [], set()
    for *_, a in sorted(rangs, key=lambda x: x[:-1]):
        d = reprises.get(a["u"], (a["u"], 1))[0]
        if d not in depeches:
            depeches.add(d)
            r.append(a)
    return r[:combien]


def a_montrer(parlent: dict[str, dict], jour: list[str]) -> list[str]:
    """Les sujets qui ont une page : ceux du jour, puis les grands."""
    return [*jour, *(q for q, x in fiches().items() if x.get("grand") and q in parlent and q not in jour)]


def a_demander(f: editer.Fenetre, reprises: dict[str, tuple[int, int]], passe: list[dict | None]) -> list[dict]:
    """Les titres à relire et à traduire pour les pages de sujets : le premier de chaque sujet d'abord."""
    parlent = qui_en_parle(f)
    jour = du_jour(parlent, sum(x["articles"] for x in f.par_pays().values()), passe)
    listes = [titres(f, parlent[q], reprises, DEMANDES, prets=False) for q in a_montrer(parlent, jour)]
    return [xs[n] for n in range(DEMANDES) for xs in listes if n < len(xs)]
