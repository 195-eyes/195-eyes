"""Contrôle la forme des examens : referentiel/examens/XX.json.

    python chaine/referentiel/verifier_examens.py [codes]
"""
import json
import pathlib
import re
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2] / "referentiel"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from titres import sans_caches  # noqa: E402

REPONSES = {"oui", "a_part", "non"}


def controler(chemin: pathlib.Path) -> list[str]:
    try:
        d = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"illisible ({type(e).__name__})"]
    pb = []
    if set(d) != {"code", "titres"} or d["code"] != chemin.stem:
        return ["il faut exactement code et titres, et le bon code"]
    t = d["titres"]
    for n, x in enumerate(t, 1):
        if not {"t", "l", "r"} <= set(x) <= {"t", "l", "r", "d", "p"}:
            pb.append(f"titre {n} : champs")
            continue
        if x["r"] not in REPONSES:
            pb.append(f"titre {n} : réponse {ascii(x['r'])}")
        if not re.fullmatch(r"[a-z]{2,3}", x["l"]):
            pb.append(f"titre {n} : langue {ascii(x['l'])}")
        v = x["t"] + x.get("d", "")
        if sans_caches(v) != v or re.search(r"[\t\r\n]", v):
            pb.append(f"titre {n} : caractère caché")
        if not 8 <= len(x["t"]) <= 200:
            pb.append(f"titre {n} : longueur")
        if x["r"] != "oui" and not x.get("p"):
            pb.append(f"titre {n} : un piège s'explique dans p")
    if pb:
        return pb
    par = {r: [x for x in t if x["r"] == r] for r in REPONSES}
    if len(t) < 40:
        pb.append(f"{len(t)} titres au lieu de 40")
    if len(par["oui"]) < 20:
        pb.append(f"{len(par['oui'])} oui au lieu de 20")
    if len(par["non"]) < 12 or len(par["non"]) + len(par["a_part"]) < 20:
        pb.append(f"{len(par['non'])} non et {len(par['a_part'])} à part : il en faut 12 et 20 en tout")
    for r in ("oui", "non"):
        if len({x["l"] for x in par[r]}) < 5:
            pb.append(f"{r} : moins de cinq langues")
    if len({x["t"].casefold() for x in t}) != len(t):
        pb.append("titres en double")
    return pb


def principal() -> int:
    pays = [p["code"] for p in json.loads((RACINE / "pays.json").read_text(encoding="utf-8"))["pays"]]
    total = lus = 0
    for c in sys.argv[1:] or pays:
        lus += 1
        for p in controler(RACINE / "examens" / f"{c}.json"):
            total += 1
            print(f"{c} : {p}")
    print(f"{lus} examens lus, {total} problème(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(principal())
