"""Fabrique referentiel/langues.json : de quoi reconnaître dans quelle langue une traduction est écrite.

    python chaine/referentiel/langues.py JOUR.jsonl.gz [JOUR.jsonl.gz …] --essai AUTRE_JOUR.jsonl.gz

Les fichiers sont des jours d'articles gardés hors du dépôt. Il n'en sort que des fréquences de groupes de trois
lettres : aucun titre, aucun mot entier n'y est écrit.
"""
import argparse
import collections
import gzip
import json
import math
import pathlib
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "chaine"))
from traduction import langue  # noqa: E402

LUES = "fr en es pt de it ca ro nl sv da pl cs hr hu fi tr id vi sq".split()
PAR_LANGUE, GARDES = 9000, 1000
DEFAUT = -12.0  # le même plancher pour toutes : une langue peu lue ne doit pas y gagner


def titres(fichiers: list[str], combien: int) -> dict[str, list[str]]:
    r: dict[str, list[str]] = {l: [] for l in LUES}
    par_site: collections.Counter = collections.Counter()
    vus = set()
    for f in fichiers:
        with gzip.open(f, "rt", encoding="utf-8") as lignes:
            for x in map(json.loads, lignes):
                if x["l"] not in r or len(r[x["l"]]) >= combien or len(x["titre"]) < 25 or x["titre"] in vus:
                    continue
                if par_site[x["l"], x["site"]] >= max(20, combien // 60):  # un seul journal ne fait pas une langue
                    continue
                par_site[x["l"], x["site"]] += 1
                vus.add(x["titre"])
                r[x["l"]].append(x["titre"])
    return r


def principal() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("jours", nargs="+")
    a.add_argument("--essai", required=True)
    o = a.parse_args()
    table = {}
    for l, ts in titres(o.jours, PAR_LANGUE).items():
        n = collections.Counter(g for t in ts for g in langue.groupes(t))
        total = sum(n.values())
        table[l] = {"defaut": DEFAUT, "groupes": {g: round(math.log(k / total), 2) for g, k in n.most_common(GARDES)}}
        print(l, len(ts), "titres", end=" ; ")
    neuf = RACINE / "referentiel/langues.json"
    neuf.write_text("{\n" + ",\n".join(f"{json.dumps(l)}: {json.dumps(d, ensure_ascii=False, separators=(',', ':'))}" for l, d in table.items()) + "\n}\n", encoding="utf-8", newline="\n")
    langue.table.cache_clear()
    for l, ts in titres([o.essai], 600).items():
        r = collections.Counter(langue.deviner(t) for t in ts)
        print(f"\n{l} : {r[l] / max(1, len(ts)):.1%} de {len(ts)}", r.most_common(4), end="")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(principal())
