"""Vérifie que chaque pays a de quoi être reconnu : une fiche rattachée à l'île au lieu de l'État serait vide.

    python chaine/referentiel/verifier_noms.py
"""
import json
import pathlib
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2] / "referentiel"
# Ces États n'ont vraiment pas de ville distincte de leur capitale, ou pas de région.
SANS = {"ville": {"LI", "MC", "NR", "SM", "VA"}, "region": {"KI", "TV", "VA"}}


def fautes(pays: dict, noms: dict) -> list[str]:
    if len(noms["nom"]) < 40:
        return [f"nom dans {len(noms['nom'])} langues, il en faut 40"]
    if pays["statut"] == "territoire":
        return []
    return [f"aucun {s}" for s in ("habitant", "capitale", "region", "ville") if not noms[s] and pays["code"] not in SANS.get(s, ())]


if __name__ == "__main__":
    tous = json.loads((RACINE / "pays.json").read_text(encoding="utf-8"))["pays"]
    mauvais = [(p["code"], x) for p in tous for x in fautes(p, json.loads((RACINE / "noms" / f"{p['code']}.json").read_text(encoding="utf-8")))]
    for code, x in mauvais:
        print(f"{code} : {x}")
    print(f"{len(tous)} dossiers de noms lus, {len(mauvais)} problème(s)")
    sys.exit(1 if mauvais else 0)
