"""Le robot des dossiers : chaque semaine, il relit chez Wikidata les noms d'un pays et ses dirigeants en fonction.

    python chaine/dossiers.py <noms-neufs.json>

Ce qui est neuf n'entre que dans ces trois cas réunis :
- il a été lu deux fois, le même mot : à un jour d'écart au moins pour un dirigeant, à six jours pour un nom. Une plaisanterie ne tient pas si longtemps ;
- un dirigeant est une personne, et sa fiche la nomme dans huit langues au moins ; un nom de pays n'est pas celui d'un autre ;
- aucun titre des examens, pour aucun pays, n'est moins bien jugé qu'avant par le premier juge. Les juges suivants ne font que retirer :
  si le premier ne perd rien, l'examen entier ne peut pas empirer.
Sinon, l'ancien reste, le fichier dit pourquoi, et la question se repose chaque semaine. Un nom de pays ajouté que Wikidata retire s'en va
aussitôt ; un nom de dirigeant corrigé se remplace en une semaine environ. Un poste vide, ou tenu par un conseil, garde l'ancien nom.

Douze pays au plus par passage, une fiche par seconde. La machine copie ensuite le fichier dans referentiel/, à côté du dépôt ; le premier juge le lit.
"""
import contextlib
import copy
import datetime
import json
import pathlib
import sys
import time

RACINE = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "chaine"), str(RACINE / "chaine/tri")]
import reseau  # noqa: E402
from juge1 import REFERENTIEL, Juge, formule  # noqa: E402
from referentiel import noms as fabrique  # noqa: E402

SEMAINE, JOUR = datetime.timedelta(days=6), datetime.timedelta(days=1)
DELAIS = {"dirigeant": JOUR, "nom": SEMAINE}
PAR_PASSAGE, LECTURE, EXAMEN = 12, 240, 300  # pays, secondes, secondes
VIDE = {"lus": {}, "attend": {}, "noms": {}, "refuses": {}}


def fiche(q: str) -> dict:
    (e,) = json.loads(reseau.lire(f"https://www.wikidata.org/wiki/Special:EntityData/{q}.json")[0])["entities"].values()
    return e


def etiquettes(e: dict) -> dict[str, list[str]]:
    r: dict[str, set[str]] = {}
    for l, v in fabrique.etiquettes(e).items():
        t = " ".join(v.split())
        if len(t) > 1 and not t.isdigit():
            r.setdefault(l.split("-")[0], set()).add(t)
    return {l: sorted(x) for l, x in sorted(r.items())}


def dirigeants(e: dict, lire=fiche, connus: dict[str, list[str]] | None = None) -> tuple[list[str], dict[str, list[str]]]:
    """Les personnes en fonction : leurs numéros, et leurs noms dans toutes les langues. Un conseil (la Suisse) ne compte pas, ni une fiche
    nommée dans peu de langues, sauf si la personne est déjà au dossier : elle n'en sort que si elle quitte son poste."""
    ids, r = [], {}
    for q in dict.fromkeys(v["id"] for p in ("P35", "P6") for v in fabrique.valeurs(e, p)):
        x = lire(q)
        noms = etiquettes(x)
        if "Q5" in [v.get("id") for v in fabrique.valeurs(x, "P31")] and (len([l for l in dict(x.get("labels") or {}) if l in fabrique.LANGUES]) >= 8 or any(plies(noms, l) & plies(connus or {}, l) for l in noms)):  # « mul » n'est pas une langue
            ids.append(q)
            for l, t in noms.items():
                r.setdefault(l, set()).update(t)
    return sorted(ids), {l: sorted(x) for l, x in sorted(r.items())}


def plies(noms: dict[str, list[str]], l: str) -> set[str]:
    return {formule(x) for x in noms.get(l, ())}


def en_plus(noms: dict[str, list[str]], connus: dict[str, list[str]]) -> dict[str, list[str]]:
    return {l: n for l, xs in noms.items() if (n := [x for x in xs if formule(x) not in plies(connus, l)])}


def en_commun(a: dict[str, list[str]], b: dict[str, list[str]]) -> dict[str, list[str]]:
    return {l: n for l, xs in a.items() if (n := [x for x in xs if formule(x) in plies(b, l)])}


def reunir(*tous: dict[str, list[str]]) -> dict[str, list[str]]:
    return {l: sorted({x for d in tous for x in d.get(l, ())}) for l in sorted({l for d in tous for l in d})}


def differe(a: dict[str, list[str]], b: dict[str, list[str]]) -> bool:
    return any(plies(a, l) != plies(b, l) for l in {*a, *b})


def du_depot(code: str) -> dict:
    return json.loads((REFERENTIEL / "noms" / f"{code}.json").read_text(encoding="utf-8"))


def revoir(code: str, e: dict, r: dict, maintenant: datetime.datetime, lire=fiche) -> dict:
    """Compare la fiche au dossier en service. Range ce qui doit encore attendre ; rend ce qui a assez attendu : {sorte: le dossier neuf}."""
    depot, neufs = du_depot(code), r["noms"].get(code, {})
    avant, attend, prets = r["attend"].pop(code, {}), {}, {}

    def patienter(sorte: str, quoi, memes: bool) -> bool:
        depuis = avant[sorte]["depuis"] if memes else maintenant.isoformat()
        if maintenant - datetime.datetime.fromisoformat(depuis) >= DELAIS[sorte]:
            return True
        attend[sorte] = {"depuis": depuis, "quoi": quoi}
        return False

    # Les noms : ceux du dépôt restent toujours ; ceux que la machine a ajoutés restent tant que Wikidata les donne.
    lus, connus = etiquettes(e), reunir(depot["nom"], depot.get("variante", {}))
    if "nom" in neufs:
        neufs["nom"] = reunir(depot["nom"], en_commun(en_plus(neufs["nom"], connus), lus))
        if not en_plus(neufs["nom"], connus):
            del neufs["nom"]
    actuels = neufs.get("nom", depot["nom"])
    if plus := en_plus(lus, reunir(actuels, connus)):
        vus = en_commun(avant["nom"]["quoi"], plus) if "nom" in avant else {}
        if patienter("nom", vus or plus, bool(vus)):
            prets["nom"] = reunir(actuels, vus)
    # Les dirigeants : toute différence se propose, même dans une seule langue. Un chef très connu cacherait sinon le départ de l'autre.
    actuels, deja = neufs.get("dirigeant", depot["dirigeant"]), avant.get("dirigeant", {})
    ids, noms = dirigeants(e, lire, actuels)
    if ids and differe(noms, actuels):
        memes = deja.get("quoi") == ids
        surs = en_commun(noms, deja["noms"]) if memes else {}
        if patienter("dirigeant", ids, memes):
            if surs and differe(surs, actuels):
                prets["dirigeant"] = surs
        else:
            attend["dirigeant"]["noms"] = surs or noms
    if attend:
        r["attend"][code] = attend
    if not neufs:
        r["noms"].pop(code, None)
    for sorte in DELAIS:
        if sorte not in attend and sorte not in prets:
            r["refuses"].pop(f"{code} {sorte}", None)
    return prets


def deja_pris(juge: Juge, code: str, noms: dict[str, list[str]]) -> dict[tuple[str, str], str]:
    """Un nom de pays que ce référentiel donne déjà à un autre (« Congo », « Géorgie ») ne s'ajoute pas tout seul : {(langue, nom): à qui}."""
    r = {}
    for l, xs in noms.items():
        for x in xs:
            if autres := {a.pays for a in juge.juger(x, "", l) if a.pays != code and any(i.sorte in ("nom", "sur", "variante") for i in a.indices)}:
                r[l, x] = " ".join(sorted(autres))
    return r


def examiner(juge: Juge, motif: str = "*") -> dict[tuple[str, int], tuple]:
    """Chaque titre de chaque examen : sa réponse attendue, si le premier juge dit oui, s'il le dit sans aucun doute, et les autres pays qu'il y voit."""
    r = {}
    for f in sorted((REFERENTIEL / "examens").glob(f"{motif}.json")):
        for i, x in enumerate(json.loads(f.read_text(encoding="utf-8"))["titres"]):
            vus = {a.pays: a for a in juge.juger(x["t"], x.get("d", ""), x["l"])}
            a = vus.pop(f.stem, None)
            r[f.stem, i] = (x["r"], bool(a and a.oui), bool(a and a.sur), frozenset(c for c, a in vus.items() if a.oui))
    return r


def pire(avant: dict, apres: dict) -> list[str]:
    """Les pays dont un titre d'examen est moins bien jugé : un vrai perdu, un piège qui passe mieux qu'avant, ou un autre pays qui s'y invite."""
    return sorted({c for (c, i), (r, oui, sur, autres) in apres.items()
                   if ((oui, sur) > avant[c, i][1:3] if r == "non" else (oui, sur) < avant[c, i][1:3]) or autres - avant[c, i][3]})


def passer(r: dict, prets: dict[str, dict], jour: str, garder=lambda r: None) -> None:
    """Tous les changements prêts, ensemble ; si l'un d'eux abîme un examen, chacun à son tour. Un nom refusé ne retient pas un dirigeant, et un nom déjà pris ne retient pas les autres.
    Ce qui n'a pas eu le temps se repose la semaine suivante, et ce qui est entré est gardé aussitôt."""
    fin, actuel, lots = time.monotonic() + EXAMEN, Juge(neufs=r["noms"]), []
    for c, x in prets.items():
        for sorte, quoi in x.items():
            if sorte == "nom" and (pris := deja_pris(actuel, c, en_plus(quoi, r["noms"].get(c, {}).get("nom") or du_depot(c)["nom"]))):
                r["refuses"][f"{c} nom"] = {"jour": jour, "raison": "déjà le nom d'un autre : " + ", ".join(f"{l} {q}" for (l, _), q in list(pris.items())[:9])}
                quoi = {l: n for l, xs in quoi.items() if (n := [x for x in xs if (l, x) not in pris])}  # noqa: PLW2901
                if not en_plus(quoi, r["noms"].get(c, {}).get("nom") or du_depot(c)["nom"]):
                    continue
            lots.append((c, sorte, quoi))
    if not lots:
        return
    avant = examiner(actuel)
    for lot in [lots, *([x] for x in lots if len(lots) > 1)]:
        if time.monotonic() > fin:
            r["refuses"][" ".join(lot[0][:2])] = {"jour": jour, "raison": "le temps a manqué"}
            continue
        essai = copy.deepcopy(r["noms"])
        for c, sorte, quoi in lot:
            essai.setdefault(c, {})[sorte] = quoi
        apres = examiner(Juge(neufs=essai))
        if touches := pire(avant, apres):
            if len(lot) == 1:
                r["refuses"][" ".join(lot[0][:2])] = {"jour": jour, "raison": f"examen moins bon : {' '.join(touches[:9])}"}
            continue
        r["noms"], avant = essai, apres
        for c, sorte, _ in lot:
            if not r["refuses"].get(f"{c} {sorte}", {}).get("raison", "").startswith("déjà"):
                r["refuses"].pop(f"{c} {sorte}", None)
        garder(r)
        if len(lot) == len(lots):
            return


def rafraichir(r: dict, maintenant: datetime.datetime, lire=fiche, examen=passer, garder=lambda r: None) -> dict:
    r = copy.deepcopy(VIDE) | r
    fiches = json.loads((REFERENTIEL / "fiches.json").read_text(encoding="utf-8"))

    def age(c: str) -> datetime.timedelta:
        return maintenant - datetime.datetime.fromisoformat(r["lus"][c]) if c in r["lus"] else datetime.timedelta.max
    tour = sorted((c for c in fiches if age(c) >= (JOUR if c in r["attend"] else SEMAINE)), key=lambda c: (c not in r["attend"], -age(c).total_seconds(), c))[:PAR_PASSAGE]
    prets, fin = {}, time.monotonic() + LECTURE
    for c in tour:
        if time.monotonic() > fin:
            break
        try:
            x = revoir(c, lire(fiches[c]["fiche"]), essai := copy.deepcopy(r), maintenant, lire)
        except (reseau.Refus, OSError, ValueError, LookupError, TypeError, AttributeError) as e:  # une fiche cassée n'arrête pas les autres
            r["refuses"][f"{c} fiche"] = {"jour": maintenant.date().isoformat(), "raison": f"pas lue : {type(e).__name__}"}
            r["lus"][c] = (maintenant if c in r["attend"] else maintenant - SEMAINE + JOUR).isoformat()  # elle repasse demain
            continue
        r = essai
        r["lus"][c] = maintenant.isoformat()
        r["refuses"].pop(f"{c} fiche", None)
        if x:
            prets[c] = x
    garder(r)
    if prets:
        examen(r, prets, maintenant.date().isoformat(), garder)
    return r


def principal() -> int:
    sortie, avant = pathlib.Path(sys.argv[1]), None
    with contextlib.suppress(FileNotFoundError, ValueError):
        avant = json.loads(sortie.read_text(encoding="utf-8"))

    def garder(r: dict) -> None:
        temp = sortie.with_name(sortie.name + ".neuf")
        temp.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        temp.replace(sortie)
    avant = {k: v for k, v in avant.items() if k in VIDE and isinstance(v, dict)} if isinstance(avant, dict) else {}  # une partie abîmée se refait
    r = rafraichir(avant, datetime.datetime.now(datetime.UTC).replace(microsecond=0), garder=garder)
    garder(r)
    print(f"{len(r['lus'])} dossiers relus, {len(r['attend'])} à confirmer, {len(r['noms'])} rafraîchis, {len(r['refuses'])} refusés ou pas lus")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
