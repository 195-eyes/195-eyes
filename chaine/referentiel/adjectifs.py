"""Fabrique referentiel/adjectifs.json : « français », « französisch », « французский »…

    python chaine/referentiel/adjectifs.py <dossier des listes XX.tsv>

Une liste par langue : code du pays, tabulation, formes séparées par « | ». Une forme donnée à plusieurs pays
(« congolais », « guinéen ») reste donnée à tous : le premier juge sait qu'elle ne suffit pas à elle seule.
"""
import collections
import json
import pathlib
import re
import sys
import unicodedata

RACINE = pathlib.Path(__file__).resolve().parents[2]
ECRITURES = {"ru": "CYRILLIC", "uk": "CYRILLIC", "bg": "CYRILLIC", "mk": "CYRILLIC", "el": "GREEK", "ar": "ARABIC", "fa": "ARABIC", "ur": "ARABIC", "he": "HEBREW", "hi": "DEVANAGARI", "bn": "BENGALI"}


def forme_juste(langue: str, forme: str) -> bool:
    if not 3 <= len(forme) <= 45 or re.search(r"[\d|<>\"{}()/]", forme):
        return False
    lettres = [c for c in forme if c.isalpha()]
    attendue = ECRITURES.get(langue)
    if langue == "sr":
        return bool(lettres)
    return bool(lettres) and all(unicodedata.name(c, "").startswith(attendue or "LATIN") for c in lettres)


def principal() -> int:
    source = pathlib.Path(sys.argv[1])
    pays = {p["code"] for p in json.loads((RACINE / "referentiel/pays.json").read_text(encoding="utf-8"))["pays"]}
    r: dict[str, dict[str, list[str]]] = collections.defaultdict(dict)
    refus = collections.Counter()
    for f in sorted(source.glob("*.tsv")):
        for ligne in f.read_text(encoding="utf-8-sig").splitlines():
            code, _, formes = ligne.partition("\t")
            code = code.strip().upper()
            if not formes.strip():
                continue
            if code not in pays:
                refus[f.stem] += 1
                continue
            propres = sorted({unicodedata.normalize("NFC", " ".join(x.split())) for x in formes.split("|")} - {""})
            bonnes = [x for x in propres if forme_juste(f.stem, x)]
            refus[f.stem] += len(propres) - len(bonnes)
            if bonnes:
                r[code][f.stem] = sorted(set(r[code].get(f.stem, [])) | set(bonnes))
    sortie = {c: dict(sorted(r[c].items())) for c in sorted(r)}
    lignes = ",\n".join(f"{json.dumps(c)}: {json.dumps(v, ensure_ascii=False)}" for c, v in sortie.items())
    (RACINE / "referentiel/adjectifs.json").write_text("{\n" + lignes + "\n}\n", encoding="utf-8", newline="\n")
    n = sum(len(x) for v in sortie.values() for x in v.values())
    print(f"{len(sortie)} pays, {len(list(source.glob('*.tsv')))} langues, {n} formes ; refusées : {dict(refus)}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
