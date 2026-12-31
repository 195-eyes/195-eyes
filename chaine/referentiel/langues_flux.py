"""Fabrique referentiel/langues-flux.json : de quoi reconnaître la langue d'un titre parmi plus de cent.

    python chaine/referentiel/langues_flux.py <titres.json>

« titres.json » : {langue: [[titre, site], …]}, gardé hors du dépôt. Il n'en sort que des fréquences de groupes de trois lettres.
Les langues viennent de GDELT, qui se trompe parfois : une langue n'entre que si assez de titres et de sites la portent.
"""
import collections
import json
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from traduction import langue  # noqa: E402

TITRES, SITES, GARDES, PLANCHER, PAR_LANGUE = 45, 3, 700, -120, 2500
# Des langues que GDELT croit voir là où le titre est anglais ou espagnol : leur table serait faite de la langue du voisin.
JAMAIS_LUES = set(" la tlh zzp ia ie vo sco xx gv xh bi wo gn oc co rm war ceb qu kha mfe br gd hmn".split(" "))


def _compter(ts: list[str]) -> dict:
    n = collections.Counter(g for t in ts for g in langue.trios(t))
    return {"defaut": PLANCHER, "groupes": {g: round(10 * math.log(k / n.total())) for g, k in n.most_common(GARDES) if k > 1}}


def table(par: dict[str, list]) -> dict[str, dict]:
    """Une langue à deux écritures (le serbe, l'ouzbek) a deux tables : sinon chacune paraîtrait deux fois trop rare.

    GDELT prend parfois un titre anglais pour du mannois ou du danois : après un premier calcul, les titres qui ressemblent
    plus à une autre langue sortent, et l'on recompte. Deux fois."""
    ecrits: dict[str, dict[str, list]] = collections.defaultdict(lambda: collections.defaultdict(list))
    for l, xs in sorted(par.items()):
        for t, site in xs[:PAR_LANGUE] if l not in JAMAIS_LUES else ():
            if langue.possible(l, t) and ((e := langue.table_de(langue.ecriture(t))) == "CJK" or langue.part(t, e) >= 0.92):
                ecrits[e][l].append((t, site))
    r: dict[str, dict] = {}
    for tour in range(3):
        r = {e: {l: _compter([t for t, _ in ts]) for l, ts in ls.items() if len(ts) >= max(TITRES, len(par[l]) // 50) and len({s for _, s in ts}) >= SITES} for e, ls in ecrits.items()}
        r = {e: ls for e, ls in r.items() if ls}
        langue.toutes = lambda r=r: r
        if tour < 2:
            for e, ls in ((e, ls) for e, ls in ecrits.items() if len(r.get(e, {})) > 1):
                for l, ts in ls.items():
                    if l in r.get(e, {}):
                        ls[l] = [(t, s) for t, s in ts if (p := langue.poids(t)) and p[l] >= max(v for k, v in p.items() if k == l or not {k, l} <= langue.SOEURS) - 5]
    return r


def principal() -> int:
    t = table(json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")))
    lignes = [f"{json.dumps(e)}: {{\n" + ",\n".join(f"{json.dumps(l)}: {json.dumps(d, ensure_ascii=False, separators=(',', ':'))}" for l, d in ls.items()) + "\n}" for e, ls in sorted(t.items())]
    langue.TOUTES.write_text("{\n" + ",\n".join(lignes) + "\n}\n", encoding="utf-8", newline="\n")
    print(langue.TOUTES.stat().st_size // 1024, "Ko", *(f"\n{e} : {' '.join(ls)}" for e, ls in t.items()))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
