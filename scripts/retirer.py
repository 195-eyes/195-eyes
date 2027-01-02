"""Retirer des titres du site, tout de suite et pour de bon.

    python scripts/retirer.py <adresse de l'article> [...]

Le dépôt est public : il ne garde qu'une empreinte de l'adresse, jamais l'adresse, le titre ni un nom.
Le titre et son lien quittent le site à la mise à jour suivante. Au bout de trente jours, l'empreinte ne sert plus : le menage l'efface.
"""
import datetime
import json
import pathlib
import sys

RACINE = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "chaine"), str(RACINE / "chaine/tri"), str(RACINE / "chaine/collecte")]
from edition.editer import RETRAITS, identite  # noqa: E402

GARDE = 30  # un titre vit huit jours ; un journal peut le republier un peu plus tard


def retirer(avant: dict[str, str], adresses: list[str], jour: str) -> dict[str, str]:
    limite = (datetime.date.fromisoformat(jour) - datetime.timedelta(days=GARDE)).isoformat()
    return dict(sorted(({i: j for i, j in avant.items() if j >= limite} | {identite({"u": u}): jour for u in adresses}).items()))


if __name__ == "__main__":
    avant = json.loads(RETRAITS.read_text(encoding="utf-8"))["titres"] if RETRAITS.exists() else {}
    r = retirer(avant, [u for u in sys.argv[1:] if u.startswith("https://")], datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d"))
    RETRAITS.write_text(json.dumps({"titres": r}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(r)} titres retirés dans la liste, dont {len(r.keys() - avant.keys())} nouveaux")
