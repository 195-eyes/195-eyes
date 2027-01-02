"""Avant de publier : une source en panne, un pays qui s'emballe, un juge qui se trompe. On publie moins plutôt que faux, et jamais rien de figé pour un détail.

- Une source se compare à elle-même, à la même heure des jours d'avant.
- Un pays dont on parle soudain beaucoup passe si l'élan vient d'au moins cinq médias ; sinon il garde sa vue précédente, avec son heure.
- Un cas témoin mal jugé retire de l'affichage le pays concerné, jamais toute l'édition.
"""
import datetime
import statistics

EMBALLE, ARTICLES, MEDIAS = 3.0, 30, 5
GARDER = 24  # une vue gardée ne vit pas plus d'une journée


def source(vu: int, avant: list[int]) -> str:
    """« ok », « partiel » sous la moitié du volume habituel à cette heure, « absent » si rien n'est venu."""
    if not vu:
        return "absent"
    return "partiel" if len(avant) >= 3 and vu < statistics.median(avant) / 2 else "ok"


def emballes(edition: dict, avant: dict, medias: dict[str, int]) -> list[str]:
    """Les pays dont le compte triple d'une mise à jour à l'autre sans qu'au moins cinq médias le portent.
    « medias » : pour chaque pays, combien de médias ont écrit les articles nouveaux.
    Le compte est celui d'avant la relecture (« trouves ») : des titres que nous venons seulement de relire ne sont pas un élan."""
    return [p for p, v in edition["vues"].items() if "attente" not in v and (vu := v.get("trouves", 0)) >= ARTICLES and "trouves" in (a := avant["vues"].get(p, {}))
            and vu > EMBALLE * max(a["trouves"], ARTICLES / EMBALLE) and medias.get(p, 0) < MEDIAS]


def garder(edition: dict, preuves: dict, avant: dict, preuves_avant: dict, pays: list[str]) -> None:
    """Remet la vue précédente de ces pays, avec son heure et ses titres."""
    places = {t["id"]: n for n, t in enumerate(edition["titres"])}

    def deplacer(n: int) -> int:
        t = avant["titres"][n]
        if t["id"] not in places:
            places[t["id"]] = len(edition["titres"])
            edition["titres"].append(t)
        return places[t["id"]]

    for p in pays:
        v = avant["vues"][p]
        heure = v.get("heure", avant["heure"])
        if heure < _moins(edition["heure"], GARDER):
            continue  # trop vieille : mieux vaut la nouvelle, dont chaque titre a passé les trois juges
        if "attente" in v:  # la page d'avant disait « nous vérifions encore » : elle le redit
            edition["vues"][p] = {k: v[k] for k in ("attente", "trouves", "reste") if k in v} | {"heure": heure}  # ses absences portent les numéros d'une autre édition
            preuves.pop(p, None)
            continue
        # Un pays dont nous ne lisons plus rien aujourd'hui n'a plus sa place dans cette vue : le site refuserait l'édition entière.
        ici = {de: x | {"t": [deplacer(n) for n in x["t"]]} for de, x in v["parlent"].items() if de in edition["lus"]}
        neuve = {"heure": heure, "n": len(ici), "parlent": ici,
                 "cinq": {l: [deplacer(n) for n in ns] for l, ns in v["cinq"].items()}, "change": v["change"], **{k: v[k] for k in ("trouves", "reste") if k in v}}
        if "apart" in v:
            neuve["apart"] = v["apart"] | {"t": [deplacer(n) for n in v["apart"]["t"]]}
        edition["vues"][p] = neuve
        preuves[p] = {de: x for de, x in preuves_avant.get(p, {}).items() if de in ici}


def _moins(heure: str, heures: int) -> str:
    f = "%Y-%m-%dT%H:%MZ"
    return (datetime.datetime.strptime(heure, f) - datetime.timedelta(hours=heures)).strftime(f)


def retirer(edition: dict, preuves: dict, pays: list[str]) -> None:
    """Le site dit alors : « Nous vérifions encore nos sources sur ce pays. »"""
    for p in pays:
        edition["vues"][p] = {"attente": True}
        preuves.pop(p, None)


def oublier(edition: dict, preuves: dict, titre_parti, adresse_partie) -> None:
    """Ce qu'on nous a demandé de retirer ne revient pas par une vue d'avant : ni le titre, ni son lien."""
    partis = {n for n, t in enumerate(edition["titres"]) if titre_parti(t)}
    for v in edition["vues"].values():
        for l in (*(x["t"] for x in v.get("parlent", {}).values()), *v.get("cinq", {}).values(), v.get("apart", {}).get("t", [])):
            l[:] = [n for n in l if n not in partis]
    for x in edition.get("sujets", {}).values():
        x["t"][:] = [n for n in x["t"] if n not in partis]
    for par in preuves.values():
        for x in par.values():
            x["liste"] = [p for p in x["liste"] if not adresse_partie(p[2])]


def contester(edition: dict, preuves: dict, refuses: frozenset[str], identite) -> None:
    """Un titre que le contrôle refuse pour un pays quitte la vue d'avant de ce pays, et seulement celle-là. Le lien reste dans la preuve, sans le titre."""
    for pays, v in edition["vues"].items():
        for l in (*(x["t"] for x in v.get("parlent", {}).values()), *v.get("cinq", {}).values(), v.get("apart", {}).get("t", [])):
            l[:] = [n for n in l if f"{edition['titres'][n]['id']} {pays}" not in refuses]
    for pays, par in preuves.items():
        for x in par.values():
            for p in x["liste"]:
                if f"{identite({'u': p[2]})} {pays}" in refuses:
                    p[0] = ""


def nettoyer(edition: dict) -> None:
    """Les titres dont plus personne ne se sert s'en vont, et les places se resserrent."""
    listes = [l for v in edition["vues"].values() for l in (*(x["t"] for x in v.get("parlent", {}).values()), *v.get("cinq", {}).values(), v.get("apart", {}).get("t", []), *(i["t"] for i in v.get("inapercu", []) if isinstance(i, dict) and "t" in i))]
    listes += [x["t"] for x in edition.get("evenements", {}).values()] + [x["t"] for x in edition.get("sujets", {}).values()]
    uniques = [(x, "tete") for x in edition.get("evenements", {}).values()] + [(l, "t") for c in edition.get("comparer", []) for l in c["lignes"]]
    servis = sorted({n for l in listes for n in l} | {x[c] for x, c in uniques})
    places = {n: i for i, n in enumerate(servis)}
    for l in listes:
        l[:] = [places[n] for n in l]
    for x, c in uniques:
        x[c] = places[x[c]]
    edition["titres"] = [edition["titres"][n] for n in servis]
