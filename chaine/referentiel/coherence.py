"""Trouve les mots qui trompent le premier juge : vus souvent dans la presse, jamais à côté d'un autre indice du même pays.

    python chaine/referentiel/coherence.py <sortie.tsv> <articles.jsonl.gz> [...]

« Finlande » côtoie Helsinki ou « finlandais ». Le norvégien « finne » (trouver) ne côtoie jamais rien : c'est un mot
courant. La liste se relit à la main, langue par langue ; elle ne contient que des mots seuls, jamais un titre.
"""
import collections
import gzip
import json
import multiprocessing
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tri"))
import juge1  # noqa: E402

JUGE = None


def _ouvrir() -> None:
    global JUGE
    JUGE = juge1.Juge()


def _compter(lignes: list[str]) -> collections.Counter:
    n: collections.Counter = collections.Counter()
    for ligne in lignes:
        a = json.loads(ligne)
        titre, resume = JUGE.indices(a["titre"], a["l"]), JUGE.indices(a["resume"], a["l"], True)
        formes = collections.defaultdict(set)
        for x in titre + resume:
            formes[x.pays].add(x.forme)
        for l, f, p, s in {(a["l"], x.forme, x.pays, x.sorte) for x in titre}:
            n[(l, f, p, s, "vu")] += 1
            n[(l, f, p, s, "avec")] += len(formes[p]) > 1
        if not a["titre"].isupper():
            for x in titre:
                n[(a["l"], x.forme, x.pays, x.sorte, "petit")] += a["titre"][x.debut:x.debut + 1].islower()
    return n


def _paquets(fichiers: list[str], taille: int = 2000):
    for f in fichiers:
        with gzip.open(f, "rt", encoding="utf-8") as lignes:
            lot = []
            for ligne in lignes:
                lot.append(ligne)
                if len(lot) == taille:
                    yield lot
                    lot = []
            yield lot


def principal() -> int:
    total: collections.Counter = collections.Counter()
    with multiprocessing.Pool(12, _ouvrir) as groupe:
        for n in groupe.imap_unordered(_compter, _paquets(sys.argv[2:])):
            total.update(n)
    lignes = [(l, f, p, s, n, total[(l, f, p, s, "avec")], total[(l, f, p, s, "petit")]) for (l, f, p, s, quoi), n in total.items() if quoi == "vu"]
    lignes.sort(key=lambda x: (x[0], -x[4]))
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as sortie:
        sortie.writelines("\t".join(map(str, x)) + "\n" for x in lignes)
    print(len(lignes), "formes vues")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
