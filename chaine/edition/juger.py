"""Le second juge passe sur une part de la tranche. Plusieurs machines se partagent le travail.

    python chaine/edition/juger.py <tranche.jsonl.gz> <sortie.json> --modele <dossier> [<dossier> ...] [--part 1/4] [--minutes 12]

Deux articles qui ont le même titre, le même résumé et le même pays ne sont jugés qu'une fois. Ce qui n'a pas pu être jugé à temps
n'a pas de réponse : ce titre ne compte pas et ne se montre pas. Les médias reconnus passent d'abord. Avec deux modèles, on fait la moyenne.

Chaque machine juge aussi des cas témoins inventés (referentiel/temoins.json), dont la réponse est connue. S'il se trompe sur l'un d'eux,
le pays concerné est retiré de l'affichage : ils sont rendus sous « faux ».
Le même modèle, en huit bits, ne répond pas tout à fait pareil d'un processeur à l'autre : un cas au bord accuserait un pays selon la machine.
Un cas témoin se garde donc seulement s'il est tranché nettement sur les deux sortes de machines de GitHub et sur un ordinateur ordinaire.
"""
import argparse
import hashlib
import json
import pathlib
import sys
import time

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parents[1] / "tri")]
from edition.tranche import ouvrir  # noqa: E402

PAQUET = 256
SUR = 0.93
TEMOINS = pathlib.Path(__file__).resolve().parents[2] / "referentiel/temoins.json"


def empreinte(question: str, texte: str) -> str:
    return hashlib.blake2b(f"{question}\n{texte}".encode(), digest_size=9).hexdigest()


def travail(articles, part: int, parts: int) -> list[tuple[str, str, str]]:
    """Les questions de cette machine, sans doublon, les plus utiles d'abord."""
    r: dict[str, tuple[int, str, str]] = {}
    for a in articles:
        for _, q in a.get("p", {}).values():
            e = empreinte(q, a["x"])
            if int(e, 16) % parts == part - 1 and r.get(e, (0,))[0] <= a["r"]:
                r[e] = (a["r"], q, a["x"])
    return [(e, q, x) for e, (_, q, x) in sorted(r.items(), key=lambda y: (-y[1][0], y[0]))]


def moyenne(juges: list, paires: list[tuple[str, str]]) -> list[tuple[float, ...]]:
    return [tuple(sum(v) / len(juges) for v in zip(*r, strict=True)) for r in zip(*(j.juger(paires) for j in juges), strict=True)]


def temoins_faux(juges: list, temoins: list[dict]) -> list[str]:
    """Les pays dont un cas témoin est mal jugé. Un témoin : « pays », « q », « t », et « oui », vrai ou faux."""
    s = moyenne(juges, [(x["q"], x["t"]) for x in temoins]) if temoins else []
    return sorted({x["pays"] for x, (_, _, oui) in zip(temoins, s, strict=True) if (oui >= SUR) != x["oui"]})


def principal() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("tranche")
    p.add_argument("sortie")
    p.add_argument("--modele", nargs="+", required=True)
    p.add_argument("--part", default="1/1")
    p.add_argument("--minutes", type=float, default=12)
    o = p.parse_args()
    import juge2  # noqa: PLC0415 — ses dépendances ne servent qu'ici

    part, parts = map(int, o.part.split("/"))
    a_faire, depart = travail(ouvrir(pathlib.Path(o.tranche)), part, parts), time.monotonic()
    juges, notes = [juge2.Juge2(m) for m in o.modele], {}
    faux = temoins_faux(juges, json.loads(TEMOINS.read_text(encoding="utf-8"))["cas"][part - 1::parts]) if TEMOINS.exists() else []
    for i in range(0, len(a_faire), PAQUET):
        if time.monotonic() - depart > 60 * o.minutes:
            break
        lot = a_faire[i:i + PAQUET]
        notes |= {e: [round(v, 4) for v in s] for (e, *_), s in zip(lot, moyenne(juges, [(q, x) for _, q, x in lot]), strict=True)}
    pathlib.Path(o.sortie).write_text(json.dumps({"notes": notes, "faux": faux}, separators=(",", ":")), encoding="utf-8")
    print(f"{len(notes)} questions jugées sur {len(a_faire)} en {(time.monotonic() - depart) / 60:.1f} min ; témoins mal jugés : {' '.join(faux) or 'aucun'}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
