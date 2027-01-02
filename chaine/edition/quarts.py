"""Quels quarts d'heure de GDELT avons-nous vraiment lus ? Une heure passée n'est pas une heure lue.

GDELT range ses fichiers par quart d'heure. Chaque mise à jour demande ceux des vingt-quatre dernières heures qui manquent encore, et
note ceux qui sont arrivés entiers. Un quart manqué se redemande donc tout seul, et tant qu'il manque, personne n'est dit muet.
"""
import datetime
import json
import pathlib

FORME = "%Y-%m-%dT%H:%MZ"
QUART = datetime.timedelta(minutes=15)
GARDE = 48  # heures


def entre(debut: datetime.datetime, fin: datetime.datetime) -> list[str]:
    d, r = debut.replace(minute=debut.minute // 15 * 15, second=0, microsecond=0), []
    while d + QUART <= fin:
        r.append(d.strftime(FORME))
        d += QUART
    return r


def manquants(lus, fin: datetime.datetime, heures: int = 24) -> list[str]:
    lus = set(lus)
    return [q for q in entre(fin - datetime.timedelta(hours=heures), fin) if q not in lus]


def garder(lus, neufs, fin: datetime.datetime) -> list[str]:
    limite = (fin - datetime.timedelta(hours=GARDE)).strftime(FORME)
    return sorted(q for q in {*lus, *neufs} if limite <= q)


def lire(fichier) -> list[str]:
    f = pathlib.Path(fichier) if fichier else None
    return json.loads(f.read_text(encoding="utf-8")) if f and f.exists() else []
