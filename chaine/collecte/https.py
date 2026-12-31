"""Les journaux que GDELT donne encore en « http » : lesquels répondent aussi en « https » ?

    python chaine/collecte/https.py <gal.jsonl.gz ou liste.json ...>

Le site ne montre que des liens « https ». Sans cette liste, il perdrait toute la presse iranienne et un tiers de la chinoise. Une seule demande
par site : son robots.txt. S'il répond, avec un certificat valable, ses adresses passent en « https » (collecte/gal.py), comme le fait un navigateur.
La liste, referentiel/https.json, ne contient que des noms de sites. Le programme ajoute, il ne retire rien, et ne travaille qu'une fois par jour.
"""
import concurrent.futures
import datetime
import gzip
import json
import pathlib
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import reseau  # noqa: E402
import robots  # noqa: E402
from registre import Registre  # noqa: E402

FICHIER = pathlib.Path(__file__).resolve().parents[2] / "referentiel/https.json"
ENSEMBLE = 24


def repond(hote: str) -> bool:
    """Ce site parle-t-il en « https » ? Un fichier absent ou refusé est encore une réponse ; un renvoi vers « http », une panne ou un mauvais certificat, non."""
    try:
        return ":clair" not in reseau.lire(f"https://{hote}/robots.txt", 512 * 1024, delai=20, essais=2, refuse=robots._autre_robots)[1]
    except reseau.Refus as e:
        return 400 <= e.code < 500
    except Exception:  # noqa: BLE001 — un site imprévu n'arrête pas les autres
        return False


def hotes(fichier: pathlib.Path, registre: Registre) -> set[str]:
    """Les sites connus dont une adresse est restée vide parce qu'elle était en « http »."""
    if fichier.suffix == ".json":
        return {h for d in json.loads(fichier.read_text(encoding="utf-8")) for h in (d, f"www.{d}")}
    r = set()
    with gzip.open(fichier, "rt", encoding="utf-8") as f:
        for a in map(json.loads, f):
            if not a["u"] and a.get("cle", "").startswith("http://") and registre.trouver(a["site"]):
                r.add((urllib.parse.urlsplit(a["cle"]).hostname or "").lower())
    return r - {""}


def principal() -> int:
    registre, jour = Registre(), datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d")
    d = json.loads(FICHIER.read_text(encoding="utf-8")) if FICHIER.exists() else {"sites": []}
    if d.get("jour") == jour:
        print("déjà revus aujourd'hui")
        return 0
    avant = set(d["sites"])
    neufs = sorted(set().union(*(hotes(pathlib.Path(f), registre) for f in sys.argv[1:])) - avant)
    with concurrent.futures.ThreadPoolExecutor(ENSEMBLE) as ex:
        bons = {h for h, oui in zip(neufs, ex.map(repond, neufs), strict=True) if oui}
    FICHIER.write_text(json.dumps({"jour": jour, "sites": sorted(avant | bons)}, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(neufs)} sites essayés, {len(bons)} répondent en https ; {len(avant | bons)} dans la liste")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
