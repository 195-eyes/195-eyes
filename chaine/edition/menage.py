"""Les comptages gardent quatre cents jours, puis un fichier par mois. Ils ne gonflent jamais le dépôt.

    python chaine/edition/menage.py <dossier des comptages> <2026-12-31>

Un mois se réduit seulement quand tous ses jours ont plus de quatre cents jours : des sommes, et combien de jours y sont.
"""
import collections
import datetime
import json
import pathlib
import re
import sys

JOURS = 400


def _ajouter(somme, x) -> None:
    """Additionne deux arbres de nombres de la même forme."""
    for k, v in x.items():
        if isinstance(v, dict):
            _ajouter(somme.setdefault(k, {}), v)
        elif isinstance(v, list):
            somme[k] = [a + b for a, b in zip(somme.get(k, [0] * len(v)), v, strict=True)]
        else:
            somme[k] = somme.get(k, 0) + v


def reduire(dossier: pathlib.Path, jour: str) -> list[str]:
    """Les mois réduits. Le fichier du mois est écrit avant que ses jours s'effacent."""
    limite = datetime.date.fromisoformat(jour) - datetime.timedelta(days=JOURS)
    mois = collections.defaultdict(list)
    for f in sorted(dossier.glob("*.json")):
        if re.fullmatch(r"\d{4}-\d\d-\d\d", f.stem):
            mois[f.stem[:7]].append(f)
    faits = []
    for m, fichiers in mois.items():
        fin = (datetime.date.fromisoformat(f"{m}-28") + datetime.timedelta(days=4)).replace(day=1)
        if fin > limite:
            continue
        somme: dict = {}
        for f in fichiers:
            x = json.loads(f.read_text(encoding="utf-8"))
            if "reste" in x:  # sur un mois : combien de jours cette presse a attendu sa relecture
                x["reste"] = {p: dict.fromkeys(de, 1) for p, de in x["reste"].items()}
            _ajouter(somme, x)
        (dossier / f"{m}.json").write_text(json.dumps({"jours": len(fichiers)} | somme, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
        for f in fichiers:
            f.unlink()
        faits.append(m)
    return faits


if __name__ == "__main__":
    print(f"mois réduits : {' '.join(reduire(pathlib.Path(sys.argv[1]), sys.argv[2])) or 'aucun'}")
