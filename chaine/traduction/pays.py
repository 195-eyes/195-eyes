"""Les pays nommés dans un titre et dans sa traduction sont les mêmes.

Le premier juge lit les deux textes. Un pays écrit en clair d'un côté et absent de l'autre, c'est le « président
monténégrin » devenu « président croate » : le titre n'est pas montré. Un mot à plusieurs sens ne suffit pas pour refuser.
"""
import collections

CLAIRS = {"nom", "habitant", "adjectif", "variante", "capitale"}
LIEUX = CLAIRS | {"ville", "region"}  # « Ginevra », un prénom, devenu « Genève »


def _vus(juge, texte: str, langue: str, sortes: set[str] = CLAIRS) -> tuple[set[str], set[str]]:
    """Tous les pays dont un mot est là ; puis ceux qui sont écrits en clair."""
    indices = juge.indices(texte, langue)
    ensemble = collections.defaultdict(set)
    for x in indices:
        ensemble[(x.debut, x.fin)].add(x.pays)
    return {x.pays for x in indices}, {x.pays for x in indices if x.sorte in sortes and len(ensemble[(x.debut, x.fin)]) == 1 and not juge._fragile(x, langue)}


def ecarts(juge, original: str, langue: str, traduction: str, vers: str) -> list[str]:
    tous_o, clairs_o = _vus(juge, original, langue)
    tous_t, clairs_t = _vus(juge, traduction, vers, LIEUX)
    return [f"pays perdu : {p}" for p in sorted(clairs_o - tous_t)] + [f"pays inventé : {p}" for p in sorted(clairs_t - tous_o)]
