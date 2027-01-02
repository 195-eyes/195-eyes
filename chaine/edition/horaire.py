"""Quelles heures lire maintenant ? De la fin de la dernière tranche jusqu'à il y a dix minutes, vingt-quatre heures au plus.

    python chaine/edition/horaire.py <état.jsonl.gz> [compteurs.json]    # écrit heure, debut, fin et faire (oui ou non) dans GITHUB_OUTPUT

Une mise à jour sautée se rattrape seule : la suivante lit plus d'heures. Deux départs trop proches : le second n'a rien à faire.
Quand un quota s'approche (compteurs.py), une mise à jour sur deux.
"""
import datetime
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from edition.editer import FENETRE, HEURE, Fenetre  # noqa: E402

RETARD = datetime.timedelta(minutes=10)  # GDELT publie ses fichiers quelques minutes après l'heure
MINIMUM, SOBRE = datetime.timedelta(hours=1), datetime.timedelta(hours=5)
GAL = "%Y%m%d%H%M"


def sobre(f: pathlib.Path) -> bool:
    try:
        return bool(json.loads(f.read_text(encoding="utf-8")).get("sobre"))
    except (OSError, ValueError):
        return False


def horaire(dernier: str, maintenant: datetime.datetime, lent: bool = False) -> dict[str, str]:
    fin = maintenant - RETARD
    fin = fin.replace(minute=fin.minute // 15 * 15, second=0, microsecond=0)
    debut = fin - FENETRE
    if dernier:
        debut = max(debut, datetime.datetime.strptime(dernier, HEURE).replace(tzinfo=datetime.UTC))
    return {"heure": fin.strftime(HEURE), "debut": debut.strftime(GAL), "fin": fin.strftime(GAL), "faire": "oui" if fin - debut >= (SOBRE if lent else MINIMUM) else "non"}


if __name__ == "__main__":
    r = horaire(Fenetre.relire(pathlib.Path(sys.argv[1])).heure, datetime.datetime.now(datetime.UTC), len(sys.argv) > 2 and sobre(pathlib.Path(sys.argv[2])))
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a", encoding="utf-8") as f:
        f.writelines(f"{k}={v}\n" for k, v in r.items())
    print(r)
