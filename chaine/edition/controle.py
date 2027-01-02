"""Le contrôle de chaque semaine : un modèle d'une autre famille rejuge des titres que le site montre. Un désaccord retire le titre ; trop de désaccords
rendent les juges plus sévères pour ce pays.

    python chaine/edition/controle.py tirer <état.jsonl.gz> <contrôle.json> <sortie.jsonl> --heure 2026-12-31T09:00Z
    python chaine/edition/controle.py juger <sortie.jsonl> <réponses.json> --serveur llama-server --modele controleur.gguf [--minutes 30]
    python chaine/edition/controle.py ranger <contrôle.json> <seuils.json> <réponses.json>

Une fois par jour, un septième des pays : ceux qu'on n'a pas contrôlés depuis le plus longtemps. Le contrôleur se trompe aussi : on a mesuré
combien de fois il refuse un titre juste (« erreur_troisieme », dans referentiel/mesures.json), et ces désaccords-là ne comptent pas contre le pays.
« contrôle.json » est public : des empreintes, des dates et des nombres, jamais un titre.
"""
import argparse
import datetime
import json
import pathlib
import random
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parents[1] / "tri")]
from edition import editer  # noqa: E402
from edition.editer import HEURE, identite  # noqa: E402

PAR_PAYS, PAR_JOUR, SEMAINE = 5, 32, 6  # trente-deux pays par jour, et jamais le même avant six jours : deux cent vingt en une semaine
SUITE, TROP = 40, 2  # les derniers titres contrôlés d'un pays, et les désaccords qu'on y accepte
REFUS = 0.10  # en dessous de cette sûreté, le contrôleur n'est pas d'accord. Mesuré le 2 janvier 2027 : il refuse 3 titres justes sur 100, et 84 hors sujet sur 100
GARDE = 9  # jours : un titre n'en vit que huit
TOTAL = 30  # jours de chiffres, pour la page « Méthode »


def lire(chemin: pathlib.Path) -> dict:
    vide = {"le": "", "pays": {}, "retires": {}, "jours": {}}
    return vide | json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else vide


def tirer(f: editer.Fenetre, c: dict, jour: str) -> list[dict]:
    """Les titres à contrôler aujourd'hui, au hasard parmi ceux que le site montre. Rien si c'est déjà fait."""
    if c["le"] == jour:
        return []
    limite = (datetime.date.fromisoformat(jour) - datetime.timedelta(days=SEMAINE)).isoformat()
    parlent, _ = editer.regards(f)
    reprises, hasard, montres = editer.depeches(f), random.Random(jour), {}  # noqa: S311 — un tirage, pas un secret
    for pays, par in editer.ouverts(f, parlent).items():
        xs = [a for de in par.values() for a in editer.ranger_titres([a for a in de if editer.se_montre(f, a, pays) and editer.montrable(f, a)], pays, reprises)[:editer.MONTRES]]
        if xs and c["pays"].get(pays, {}).get("le", "") <= limite:
            montres[pays] = xs
    tour = sorted(montres, key=lambda p: (c["pays"].get(p, {}).get("le", ""), hasard.random()))[:PAR_JOUR]
    return [{"id": identite(a), "pays": p, "l": a["l"], "titre": a["ti"]} for p in sorted(tour) for a in hasard.sample(montres[p], min(PAR_PAYS, len(montres[p])))]


def ranger(c: dict, reponses: dict, erreur: float) -> tuple[dict, dict[str, int]]:
    """Le nouveau contrôle et les crans des pays. « reponses » : le jour, et [identité, pays, sûreté] pour chaque titre relu."""
    jour, lus = reponses["jour"], reponses["lus"]
    if jour <= c["le"]:  # une étape relancée : ces réponses sont déjà comptées
        return c, {p: x["cran"] for p, x in sorted(c["pays"].items()) if x["cran"]}
    limite = (datetime.date.fromisoformat(jour) - datetime.timedelta(days=GARDE)).isoformat()
    total = (datetime.date.fromisoformat(jour) - datetime.timedelta(days=TOTAL)).isoformat()
    r = {"le": jour, "pays": {p: dict(x) for p, x in c["pays"].items()}, "retires": {k: v for k, v in c["retires"].items() if v >= limite}, "jours": {j: x for j, x in c["jours"].items() if j >= total}}
    non = 0
    for i, pays, sur in lus:
        x = r["pays"].setdefault(pays, {"suite": "", "cran": 0})
        refuse = sur < REFUS
        non += refuse
        x["le"], x["suite"] = jour, (x["suite"] + "01"[refuse])[-SUITE:]
        if refuse:
            r["retires"][f"{i} {pays}"] = jour
    for pays in {p for _, p, _ in lus}:
        x = r["pays"][pays]
        # Ce que l'erreur du contrôleur explique à elle seule ne compte pas contre le pays.
        de_trop = x["suite"].count("1") - erreur * len(x["suite"])
        if de_trop > TROP:
            x["cran"], x["suite"] = min(x["cran"] + 1, len(editer.SEUILS) - 1), ""  # on recommence à compter : les prochains titres passent par des juges plus sévères
        elif x["cran"] and len(x["suite"]) == SUITE and de_trop <= 0:
            x["cran"], x["suite"] = x["cran"] - 1, ""
    if lus:
        r["jours"][jour] = [len(lus), non]
    return r, {p: x["cran"] for p, x in sorted(r["pays"].items()) if x["cran"]}


def juger(xs: list[dict], modele, fin: float) -> list[list]:
    reponses = modele.suites([[(n, x | {"resume": ""}, [x["pays"]])] for n, x in enumerate(xs)], fin, lambda m, a, pays, case: m.voter(a, pays, case, tous=True), cases=1)  # sa sûreté a été mesurée avec tous les pièges
    return [[xs[n]["id"], pays, v[0]] for (n, pays), v in sorted(reponses.items()) if v is not None]


def principal() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("geste", choices=["tirer", "juger", "ranger"])
    p.add_argument("fichiers", nargs="+", type=pathlib.Path)
    p.add_argument("--heure")
    p.add_argument("--serveur")
    p.add_argument("--modele")
    p.add_argument("--minutes", type=float, default=30)
    o = p.parse_args()
    if o.geste == "tirer":
        etat, controle, sortie = o.fichiers
        jour = datetime.datetime.strptime(o.heure, HEURE).strftime("%Y-%m-%d")
        xs = tirer(editer.Fenetre.relire(etat), lire(controle), jour)
        if xs:
            sortie.parent.mkdir(parents=True, exist_ok=True)
            sortie.write_text("".join(json.dumps(x | {"jour": jour}, ensure_ascii=False) + "\n" for x in xs), encoding="utf-8", newline="\n")
        print(f"{len(xs)} titres à contrôler, de {len({x['pays'] for x in xs})} pays")
    elif o.geste == "juger":
        import time  # noqa: PLC0415
        from traduction.traduire import Modele  # noqa: PLC0415 — le serveur ne sert qu'ici
        entree, sortie = o.fichiers
        xs = [json.loads(x) for x in entree.read_text(encoding="utf-8").splitlines()]
        with Modele(o.serveur, o.modele) as m:
            lus = juger(xs, m, time.time() + 60 * o.minutes)
        if not lus:
            raise SystemExit("le contrôleur n'a répondu à rien : ce sera pour la prochaine mise à jour")
        sortie.write_text(json.dumps({"jour": xs[0]["jour"], "lus": lus}), encoding="utf-8")
        print(f"{len(lus)} titres relus sur {len(xs)}, {sum(s < REFUS for _, _, s in lus)} désaccords")
    else:
        controle, seuils, reponses = o.fichiers
        erreur = json.loads((editer.RACINE / "referentiel/mesures.json").read_text(encoding="utf-8"))["erreur_troisieme"] / 100
        c, crans = ranger(lire(controle), json.loads(reponses.read_text(encoding="utf-8")), erreur)
        for f, x in ((controle, c), (seuils, crans)):
            f.write_text(json.dumps(x, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(f"{len(c['retires'])} titres retirés ; seuils montés : {' '.join(crans) or 'aucun'}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
