"""Une dépêche reprise par quarante journaux compte quarante fois, mais ne prend qu'une place à l'écran.

Deux articles d'une même langue sont la même dépêche si leurs titres disent presque les mêmes mots avec les mêmes nombres,
ou si leurs résumés commencent par la même phrase et que leurs titres se ressemblent un peu. Dans le doute, ils restent séparés.
"""
import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from juge1 import COLLEES, MOT, plier  # noqa: E402

PROCHES = 0.7  # part des mots communs
RARES = 4  # deux titres ne sont comparés que s'ils partagent l'un de leurs mots les plus rares
FOULE = 150  # au-delà, un mot n'est pas rare : on compare seulement les titres qui en partagent deux
DEBUT = 80  # caractères du résumé
CHIFFRES = re.compile(r"\d+")


def mots(titre: str) -> frozenset[str]:
    p = plier(titre)
    if COLLEES.search(p):  # le chinois ou le thaï n'ont pas d'espaces : des paires de signes
        c = "".join(MOT.findall(p))
        return frozenset(c[i:i + 2] for i in range(len(c) - 1))
    return frozenset(MOT.findall(p))


def _meme_titre(a: frozenset, b: frozenset) -> bool:
    if min(len(a), len(b)) < 4 or {x for x in a if CHIFFRES.search(x)} != {x for x in b if CHIFFRES.search(x)}:
        return a == b
    commun = len(a & b)
    return commun >= PROCHES * len(a | b)


def grouper(articles: list[dict]) -> list[list[int]]:
    """Rend les groupes, chacun une liste de places dans « articles », du plus grand au plus petit."""
    ensembles = [mots(a["titre"]) for a in articles]
    chef = list(range(len(articles)))

    def tete(i: int) -> int:
        while chef[i] != i:
            chef[i] = chef[chef[i]]
            i = chef[i]
        return i

    def unir(i: int, j: int) -> None:
        a, b = tete(i), tete(j)
        chef[max(a, b)] = min(a, b)

    pareils: dict[tuple, int] = {}
    debuts = collections.defaultdict(list)
    for i, a in enumerate(articles):
        if ensembles[i]:
            unir(i, pareils.setdefault((a["l"], ensembles[i]), i))
        if len(d := " ".join(plier(a.get("resume") or "").split())[:DEBUT]) == DEBUT:
            debuts[a["l"], d].append(i)
    uniques = [i for i in range(len(articles)) if tete(i) == i and len(ensembles[i]) >= 4]
    frequence = collections.Counter((articles[i]["l"], m) for i in uniques for m in ensembles[i])
    seaux = collections.defaultdict(list)
    for i in uniques:
        l = articles[i]["l"]
        rares = sorted(ensembles[i], key=lambda m: (frequence[l, m], m))[:RARES]
        for m in rares:
            if frequence[l, m] <= FOULE:
                seaux[l, m].append(i)
        for n, m in enumerate(rares):
            for k in rares[n + 1:]:
                if frequence[l, m] > FOULE and frequence[l, k] > FOULE:
                    seaux[l, m, k].append(i)
    for s in seaux.values():
        for n, i in enumerate(s):
            for j in s[n + 1:]:
                if tete(i) != tete(j) and _meme_titre(ensembles[i], ensembles[j]):
                    unir(i, j)
    # Une même première phrase, chez des journaux différents. Le texte passe-partout d'un site ne compte pas.
    for s in debuts.values():
        sites = {articles[i]["site"] for i in s}
        if len(sites) < 2 or len(s) > 3 * len(sites):
            continue
        for i in s[1:]:
            a, b = ensembles[s[0]], ensembles[i]
            if len(a & b) >= 0.2 * len(a | b):
                unir(s[0], i)
    groupes = collections.defaultdict(list)
    for i in range(len(articles)):
        groupes[tete(i)].append(i)
    return sorted(groupes.values(), key=lambda g: (-len(g), g[0]))
