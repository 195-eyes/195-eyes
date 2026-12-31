"""Fabrique referentiel/mots-ordinaires.json : les noms de villes et de régions qui sont aussi des mots courants.

    python chaine/referentiel/ordinaires.py <articles.jsonl.gz>

Dans les langues où un nom propre prend une majuscule, un mot souvent écrit en minuscules dans la presse du jour
n'est pas un nom propre. On ne garde que des mots seuls, jamais un titre.
"""
import collections
import gzip
import json
import pathlib
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "chaine" / "tri"))
import juge1  # noqa: E402

SORTES = ("variante", "region", "ville", "institution", "dirigeant")
ASSEZ, PART = 4, 0.06


def principal() -> int:
    noms: dict[str, set[str]] = collections.defaultdict(set)
    for f in (RACINE / "referentiel/noms").glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        for s in SORTES:
            for l, formes in d[s].items():
                noms[l] |= {m for x in formes if len(juge1.MOT.findall(x)) == 1 for m in [juge1.plier(x)]}
    petits, tous = collections.Counter(), collections.Counter()
    with gzip.open(sys.argv[1], "rt", encoding="utf-8") as lignes:
        for ligne in lignes:
            a = json.loads(ligne)
            l = a["l"]
            if l not in juge1.MAJUSCULES or l not in noms:
                continue
            for texte in (a["titre"], a["resume"]):
                if texte.isupper():
                    continue
                for mot in juge1.MOT.findall(texte):
                    m = juge1.plier(mot)
                    if m in noms[l]:
                        tous[(l, m)] += 1
                        petits[(l, m)] += mot.islower()
    r = collections.defaultdict(list)
    for (l, m), n in sorted(tous.items()):
        if petits[(l, m)] >= ASSEZ and petits[(l, m)] >= n * PART:
            r[l].append(m)
    texte = ",\n".join(f"{json.dumps(l)}: {json.dumps(ms, ensure_ascii=False)}" for l, ms in sorted(r.items()))
    (RACINE / "referentiel/mots-ordinaires.json").write_text("{\n" + texte + "\n}\n", encoding="utf-8", newline="\n")
    print({l: len(m) for l, m in r.items()})
    return 0


if __name__ == "__main__":
    sys.exit(principal())
