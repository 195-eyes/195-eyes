"""Le robot des dossiers : chaque semaine, il relit chez Wikidata les noms d'un pays et ses dirigeants en fonction.

    python chaine/dossiers.py <noms-neufs.json>

Un dossier rafraîchi ne remplace l'ancien que dans ces trois cas réunis :
- le changement a été vu deux fois : à un jour d'écart au moins pour un dirigeant, à six jours pour un nom. Une plaisanterie ne tient pas si longtemps ;
- un dirigeant est une personne, nommée dans huit langues au moins ; un nom de pays n'est pas déjà celui d'un autre ;
- aucun titre des examens, pour aucun pays, n'est moins bien jugé qu'avant par le premier juge. Les juges suivants ne font que retirer :
  si le premier ne perd rien, l'examen entier ne peut pas empirer.
Sinon, l'ancien dossier reste, et le fichier dit pourquoi.

Douze pays au plus par passage : cinq minutes de lecture au pire, une fiche par seconde. La machine copie ensuite le fichier dans
referentiel/, à côté du dépôt ; le premier juge le lit.
"""
import contextlib
import copy
import datetime
import json
import pathlib
import sys

RACINE = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "chaine"), str(RACINE / "chaine/tri")]
import reseau  # noqa: E402
from juge1 import REFERENTIEL, Juge, formule  # noqa: E402
from referentiel.noms import LANGUES, valeurs  # noqa: E402

SEMAINE, JOUR = datetime.timedelta(days=6), datetime.timedelta(days=1)
PAR_PASSAGE = 12
VIDE = {"lus": {}, "ids": {}, "attend": {}, "noms": {}, "refuses": {}}


def fiche(q: str) -> dict:
    (e,) = json.loads(reseau.lire(f"https://www.wikidata.org/wiki/Special:EntityData/{q}.json")[0])["entities"].values()
    return e


def etiquettes(e: dict) -> dict[str, list[str]]:
    r: dict[str, set[str]] = {}
    for l, v in e.get("labels", {}).items():
        t = " ".join(v["value"].split())
        if l in LANGUES and len(t) > 1 and not t.isdigit():
            r.setdefault(l.split("-")[0], set()).add(t)
    return {l: sorted(x) for l, x in sorted(r.items())}


def dirigeants(ids: list[str], lire=fiche) -> dict[str, list[str]]:
    """Les noms des personnes en fonction, dans toutes les langues. Un conseil (la Suisse) ou une fiche nommée dans peu de langues ne compte pas."""
    r: dict[str, set[str]] = {}
    for q in ids:
        e = lire(q)
        noms = etiquettes(e)
        if "Q5" not in [v.get("id") for v in valeurs(e, "P31")] or len(noms) < 8:
            continue
        for l, x in noms.items():
            r.setdefault(l, set()).update(x)
    return {l: sorted(x) for l, x in sorted(r.items())}


def neuf(code: str, e: dict, garde: dict, lire=fiche) -> tuple[dict, list[str]]:
    """Ce qui diffère du dossier en service : les noms en plus, et les dirigeants s'ils ont changé."""
    avant = json.loads((REFERENTIEL / "noms" / f"{code}.json").read_text(encoding="utf-8")) | garde["noms"].get(code, {})
    connus = {(l, formule(x)) for s in ("nom", "variante") for l, xs in avant.get(s, {}).items() for x in xs}
    change = {}
    if plus := {l: n for l, xs in etiquettes(e).items() if (n := [x for x in xs if (l, formule(x)) not in connus])}:
        change["nom"] = {l: sorted({*avant["nom"].get(l, ()), *plus.get(l, ())}) for l in sorted({*avant["nom"], *plus})}
    ids = list(dict.fromkeys(v["id"] for p in ("P35", "P6") for v in valeurs(e, p)))
    if ids and ids != garde["ids"].get(code):
        d = dirigeants(ids, lire)
        # Rien de neuf si tous ces noms sont déjà dans le dossier.
        if not {formule(x) for xs in d.values() for x in xs} <= {formule(x) for xs in avant["dirigeant"].values() for x in xs}:
            change["dirigeant"] = d
    return change, ids


def deja_pris(juge: Juge, code: str, noms: dict[str, list[str]]) -> str:
    """Un nom de pays que ce référentiel donne déjà à un autre (« Congo », « Géorgie ») ne s'ajoute pas tout seul."""
    for l, xs in noms.items():
        for x in xs:
            autres = {p for p, sorte in juge.mots.get(l, {}).get(formule(x), ()) if sorte == "nom"} - {code}
            if autres and not {p for p, sorte in juge.mots[l][formule(x)] if sorte == "nom"} >= {code}:
                return f"le nom {l} est déjà celui de {' '.join(sorted(autres))}"
    return ""


def examiner(juge: Juge, motif: str = "*") -> dict[tuple[str, int], tuple[str, bool, bool]]:
    """Chaque titre de chaque examen : sa réponse attendue, si le premier juge dit oui, et s'il le dit sans aucun doute."""
    r = {}
    for f in sorted((REFERENTIEL / "examens").glob(f"{motif}.json")):
        for i, x in enumerate(json.loads(f.read_text(encoding="utf-8"))["titres"]):
            a = next((a for a in juge.juger(x["t"], x.get("d", ""), x["l"]) if a.pays == f.stem), None)
            r[f.stem, i] = (x["r"], bool(a and a.oui), bool(a and a.sur))
    return r


def pire(avant: dict, apres: dict) -> list[str]:
    """Les pays dont un titre d'examen est moins bien jugé : un vrai perdu, ou un piège qui passe mieux qu'avant."""
    return sorted({c for (c, i), (r, oui, sur) in apres.items()
                   if ((oui, sur) > avant[c, i][1:] if r == "non" else (oui, sur) < avant[c, i][1:])})


def passer(r: dict, prets: dict[str, dict], jour: str) -> None:
    """Les changements confirmés, tous ensemble ; si l'un d'eux abîme un examen, chacun à son tour."""
    actuel = Juge(neufs=r["noms"])
    for c in [c for c in prets if "nom" in prets[c]]:
        if raison := deja_pris(actuel, c, prets[c]["nom"]):
            r["refuses"][c] = {"jour": jour, "raison": raison}
            del prets[c]
    if not prets:
        return
    avant = examiner(actuel)
    for lot in ([prets] if len(prets) == 1 else [prets, *({c: x} for c, x in prets.items())]):
        essai = r["noms"] | {c: r["noms"].get(c, {}) | x for c, x in lot.items()}
        if touches := pire(avant, apres := examiner(Juge(neufs=essai))):
            if len(lot) == 1:
                r["refuses"][next(iter(lot))] = {"jour": jour, "raison": f"examen moins bon : {' '.join(touches)}"}
            continue
        r["noms"], avant = essai, apres
        for c in lot:
            r["refuses"].pop(c, None)
        if len(lot) == len(prets):
            return


def rafraichir(r: dict, maintenant: datetime.datetime, lire=fiche, examen=passer) -> dict:
    r = copy.deepcopy(VIDE) | r
    fiches = json.loads((REFERENTIEL / "fiches.json").read_text(encoding="utf-8"))
    age = lambda c: maintenant - datetime.datetime.fromisoformat(r["lus"][c]) if c in r["lus"] else datetime.timedelta.max  # noqa: E731
    tour = sorted((c for c in fiches if age(c) >= (JOUR if c in r["attend"] else SEMAINE)), key=lambda c: (c not in r["attend"], -age(c).total_seconds(), c))[:PAR_PASSAGE]
    prets = {}
    for c in tour:
        try:
            change, ids = neuf(c, lire(fiches[c]["fiche"]), r, lire)
        except (reseau.Refus, OSError, ValueError, KeyError) as e:
            r["refuses"][c] = {"jour": maintenant.date().isoformat(), "raison": f"fiche pas lue : {type(e).__name__}"}
            r["lus"][c] = (maintenant - SEMAINE + JOUR).isoformat()  # elle repasse demain, sans prendre la place des autres
            continue
        r["lus"][c] = maintenant.isoformat()
        attendait = r["attend"].pop(c, None)
        if not change:
            r["ids"][c] = ids
            r["refuses"].pop(c, None)
        elif attendait and attendait["change"] == change and maintenant - datetime.datetime.fromisoformat(attendait["depuis"]) >= (SEMAINE if "nom" in change else JOUR):
            prets[c], r["ids"][c] = change, ids
        else:
            r["attend"][c] = {"depuis": attendait["depuis"] if attendait and attendait["change"] == change else maintenant.isoformat(), "change": change}
    if prets:
        examen(r, prets, maintenant.date().isoformat())
    return r


def principal() -> int:
    sortie = pathlib.Path(sys.argv[1])
    avant = {}
    with contextlib.suppress(FileNotFoundError, ValueError):
        avant = json.loads(sortie.read_text(encoding="utf-8"))
    r = rafraichir(avant, datetime.datetime.now(datetime.UTC).replace(microsecond=0))
    temp = sortie.with_name(sortie.name + ".neuf")
    temp.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    temp.replace(sortie)
    print(f"{len(r['lus'])} dossiers relus, {len(r['attend'])} changements à confirmer, {len(r['noms'])} dossiers rafraîchis, {len(r['refuses'])} refusés ou pas lus")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
