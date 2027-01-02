"""Ce que 195 Eyes a consommé depuis un jour, et s'il faut ralentir.

    python chaine/compteurs.py <compteurs.json>

Deux compteurs : les heures de machine chez GitHub, d'après les durées de nos propres étapes, et les appels calculés chez Cloudflare,
que les autres projets du propriétaire partagent. À 60 % de la part d'un compteur, la machine passe à la version sobre (edition/horaire.py) :
une mise à jour sur deux. Elle revient à son rythme sous 50 %.
"""
import datetime
import json
import os
import pathlib
import sys
import urllib.request

DEPOT = "https://api.github.com/repos/195-eyes/195-eyes/actions"
CLOUDFLARE = "https://api.cloudflare.com/client/v4/graphql"
# Notre part par jour. GitHub ne compte pas les minutes d'un dépôt public : ce plafond-là, nous nous le donnons.
PARTS = {"heures de machine": 48.0, "appels calculés": 15_000.0}
SOBRE, NORMAL = 0.6, 0.5
JOUR = datetime.timedelta(days=1)
APPELS = "query($c:String!,$d:Time!){viewer{accounts(filter:{accountTag:$c}){workersInvocationsAdaptive(limit:1000,filter:{datetime_geq:$d}){dimensions{scriptName}sum{requests}}}}}"


def _json(url: str, tetes: dict, corps: dict | None = None) -> dict:
    r = urllib.request.Request(url, json.dumps(corps).encode() if corps else None, {"User-Agent": "195-eyes", "Content-Type": "application/json"} | tetes)
    with urllib.request.urlopen(r, timeout=30) as f:  # noqa: S310 — adresses figées
        return json.load(f)


def _date(t: str) -> datetime.datetime:
    return datetime.datetime.fromisoformat(t)


def heures(maintenant: datetime.datetime, lire) -> float:
    total = 0.0
    for c in lire(f"{DEPOT}/runs?per_page=100&created=%3E{(maintenant - JOUR).strftime('%Y-%m-%dT%H:%M:%SZ')}")["workflow_runs"]:
        for j in lire(f"{DEPOT}/runs/{c['id']}/jobs?per_page=100")["jobs"]:
            if j.get("started_at"):
                fin = _date(j["completed_at"]) if j.get("completed_at") else maintenant
                total += max(0.0, (fin - _date(j["started_at"])).total_seconds())
    return total / 3600


def appels(reponse: dict) -> int:
    return sum(x["sum"]["requests"] for x in reponse["data"]["viewer"]["accounts"][0]["workersInvocationsAdaptive"] if x["dimensions"]["scriptName"].startswith("195-eyes"))


def bilan(lus: dict[str, float | None], avant: dict) -> dict:
    """Un compteur illisible ne compte pas ; si aucun ne se lit, rien ne change. Sinon une panne de compteur garderait la version sobre pour toujours."""
    parts = {k: round(v / PARTS[k], 3) for k, v in lus.items() if v is not None}
    haut = max(parts.values(), default=None)
    sobre = avant.get("sobre", False) if haut is None else haut >= (NORMAL if avant.get("sobre") else SOBRE)
    return {"lus": {k: v if v is None else round(v, 1) for k, v in lus.items()}, "parts": parts, "sobre": sobre}


def principal() -> int:
    maintenant, f = datetime.datetime.now(datetime.UTC), pathlib.Path(sys.argv[1])
    lus: dict[str, float | None] = dict.fromkeys(PARTS)
    try:
        lus["heures de machine"] = heures(maintenant, lambda u: _json(u, {"Authorization": f"Bearer {os.environ['JETON']}"}))
    except (OSError, ValueError, KeyError):
        print("::warning::heures de machine : non lues")
    try:
        # L'horloge appelle deux fois par heure : zéro veut dire que cette clé ne la voit pas, pas que rien ne tourne.
        lus["appels calculés"] = appels(_json(CLOUDFLARE, {"Authorization": f"Bearer {os.environ['CLOUDFLARE_CLE_ALERTES']}"},
                                              {"query": APPELS, "variables": {"c": os.environ["CLOUDFLARE_COMPTE"], "d": (maintenant - JOUR).strftime("%Y-%m-%dT%H:%M:%SZ")}})) or None
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        print("::warning::appels calculés : non lus")
    else:
        if lus["appels calculés"] is None:
            print("::warning::appels calculés : zéro, donc non lus ; cette clé ne voit sans doute pas l'horloge")
    r = bilan(lus, json.loads(f.read_text(encoding="utf-8")) if f.exists() else {})
    f.write_text(json.dumps({"le": maintenant.strftime("%Y-%m-%dT%H:%MZ")} | r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(" ; ".join(f"{k} : " + ("non lu" if v is None else f"{v} ({r['parts'][k]:.0%} de notre part)") for k, v in r["lus"].items()), "; version sobre" if r["sobre"] else "")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
