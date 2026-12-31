"""Vérifie la forme des dossiers de pièges. Sans argument : tous les pays, et aucun ne doit manquer.

    python chaine/referentiel/verifier_pieges.py FR GE MC
"""
import json
import pathlib
import re
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2]
CODES = {p["code"] for p in json.loads((RACINE / "referentiel/pays.json").read_text(encoding="utf-8"))["pays"]}
CLES = {"code", "surs", "metonymes", "pieges", "voisins", "a_part"}
LANGUE = re.compile(r"^(\*|[a-z]{2,3}(-[A-Z][a-z]{3})?)$")


def liste_de_mots(v, mini=0) -> bool:
    return isinstance(v, list) and len(v) >= mini and all(isinstance(x, str) and x.strip() for x in v)


def fautes(code: str) -> list[str]:
    f = RACINE / "referentiel/pieges" / f"{code}.json"
    if not f.exists():
        return ["dossier absent"]
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except ValueError as e:
        return [f"JSON illisible : {e}"]
    r = []
    if set(d) != CLES:
        return [f"clés inattendues ou absentes : {sorted(set(d) ^ CLES)}"]
    if d["code"] != code:
        r.append("mauvais code")
    if len(d["surs"]) < 8:
        r.append(f"surs : {len(d['surs'])}, il en faut 8")
    if len(d["pieges"]) < 3:
        r.append(f"pieges : {len(d['pieges'])}, il en faut 3")
    attendus = {
        "surs": ({"mot", "langues", "quoi"}, ()),
        "metonymes": ({"mot", "langues", "sens", "piege"}, ()),
        "pieges": ({"mot", "langues", "sens", "ecarte_si", "garde_si"}, ("ecarte_si", "garde_si")),
    }
    for partie, (cles, listes) in attendus.items():
        for i, x in enumerate(d[partie]):
            ou = f"{partie}[{i}]"
            if not isinstance(x, dict) or set(x) - {"toujours"} != cles:
                r.append(f"{ou} : clés {sorted(cles)} attendues")
                continue
            if not x["mot"].strip():
                r.append(f"{ou} : mot vide")
            if not liste_de_mots(x["langues"], 1) or not all(LANGUE.match(l) for l in x["langues"]):
                r.append(f"{ou} : langues invalides")
            for l in listes:
                if not liste_de_mots(x[l]):
                    r.append(f"{ou} : {l} invalide")
            # « toujours » : ce mot-là ne désigne jamais le pays (« المالي » : l'adjectif « financier »).
            if partie == "pieges" and not x["ecarte_si"] and x.get("toujours") is not True:
                r.append(f"{ou} : ecarte_si vide")
    surs = {x["mot"].casefold() for x in d["surs"] if isinstance(x, dict) and "mot" in x}
    for x in d["pieges"]:
        if isinstance(x, dict) and x.get("mot", "").casefold() in surs:
            r.append(f"{x['mot']!r} est à la fois sûr et piégé")
    if not all(v in CODES for v in d["voisins"]):
        r.append("voisins : code inconnu")
    if not liste_de_mots(d["a_part"]):
        r.append("a_part invalide")
    return r


if __name__ == "__main__":
    voulus = sys.argv[1:] or sorted(CODES)
    mauvais = 0
    for c in voulus:
        for x in fautes(c):
            mauvais += 1
            print(f"{c} : {x}")
    print(f"{len(voulus)} dossiers lus, {mauvais} problème(s)")
    sys.exit(1 if mauvais else 0)
