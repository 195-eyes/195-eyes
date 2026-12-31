"""Fait passer les examens au premier juge seul : ce qu'il retrouve, ce qu'il laisse passer.

    python chaine/tri/mesurer.py [codes] [--erreurs]
"""
import collections
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from juge1 import REFERENTIEL, Juge  # noqa: E402


def principal() -> int:
    codes = [a for a in sys.argv[1:] if not a.startswith("-")]
    detail = "--erreurs" in sys.argv
    juge = Juge()
    total = collections.Counter()
    rates = {}
    for f in sorted((REFERENTIEL / "examens").glob("*.json")):
        if codes and f.stem not in codes:
            continue
        try:
            titres = json.loads(f.read_text(encoding="utf-8"))["titres"]
        except (ValueError, KeyError):
            continue
        n = collections.Counter()
        for x in titres:
            a = next((a for a in juge.juger(x["t"], x.get("d", ""), x["l"]) if a.pays == f.stem), None)
            vu = bool(a and a.oui)
            n[(x["r"], vu)] += 1
            n[("doute", x["r"])] += bool(vu and a.doutes)
            if detail and x["r"] != "a_part" and vu != (x["r"] == "oui"):
                print(f"{f.stem} {x['l']} {'RATE' if x['r'] == 'oui' else 'PIEGE'} {x['t']} | {a.poids if a else 0} {a.doutes if a else ''} {x.get('p', '')}")
        total.update(n)
        oui = n[("oui", True)] + n[("oui", False)]
        rates[f.stem] = (n[("oui", True)] / max(oui, 1), n[("non", True)])
    r = total[("oui", True)] / max(total[("oui", True)] + total[("oui", False)], 1)
    print(f"{len(rates)} pays ; vrais « oui » retrouvés : {r:.1%} ; pièges qui passent : {total[('non', True)]} sur {total[('non', True)] + total[('non', False)]}")
    print(f"dont avec un doute : {total[('doute', 'oui')]} vrais oui, {total[('doute', 'non')]} pièges")
    print("pays sous 14 sur 20 :", " ".join(c for c, (x, _) in rates.items() if x < 0.7))
    print("pays où un piège passe :", " ".join(f"{c}{n}" for c, (_, n) in rates.items() if n))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
