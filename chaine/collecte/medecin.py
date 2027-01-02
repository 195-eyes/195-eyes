"""Le médecin des flux : une fois par semaine, il cherche où sont passés les flux qui ne donnent plus rien.

    python chaine/collecte/medecin.py <santé.json>

Un flux vide pendant une semaine est peut-être en vacances ; au-delà, on retourne à l'accueil du même journal, avec les mêmes permissions
et les mêmes refus, pour y lire sa nouvelle adresse. Le médecin n'inscrit jamais un journal de plus : accepter des conditions demande une personne.
Le fichier de santé vit dans la branche des comptages ; la lecture des flux s'en sert (collecte/flux.py).
"""
import concurrent.futures
import dataclasses
import datetime
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from collecte import flux  # noqa: E402
from registre import Registre  # noqa: E402

PATIENCE = datetime.timedelta(days=6)
LE = "_le"  # le jour de la dernière visite, dans le fichier de santé


def soigner(x: dict, avant: dict, G: Registre, maintenant: datetime.datetime, lire=flux.lire_un, chercher=flux.chercher) -> dict:
    """La santé d'un flux : rien s'il va bien, sinon depuis quand il se tait, et sa nouvelle adresse si nous l'avons trouvée."""
    actuel = x | ({"flux": avant["flux"]} if "flux" in avant else {})
    garde = {"flux": avant["flux"]} if "flux" in avant else {}
    raison, articles = lire(actuel, G, maintenant)
    if articles:
        return garde
    jour = maintenant.strftime("%Y-%m-%d")
    depuis = avant.get("muet", jour)
    r = garde | {"muet": depuis, "raison": raison or "aucun article récent"}
    m = G.trouver(x["domaine"])
    if not m or maintenant.date() - datetime.date.fromisoformat(depuis) < PATIENCE:
        return r
    vu = chercher(dataclasses.replace(m, langues=G.langues(m)), [x["flux"]], maintenant, frozenset({m.domaine}))
    if vu["verdict"] == "à lire" and vu["flux"]:
        return {"flux": vu["flux"]["u"]} if vu["flux"]["u"] != x["flux"] else {}
    return r


def principal() -> int:
    maintenant, f = datetime.datetime.now(datetime.UTC), pathlib.Path(sys.argv[1])
    avant = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if LE in avant and maintenant.date() - datetime.date.fromisoformat(avant[LE]) < PATIENCE:
        print("le médecin est passé cette semaine")
        return 0
    G = Registre()
    liste = json.loads(flux.FICHIER.read_text(encoding="utf-8"))["flux"]
    with concurrent.futures.ThreadPoolExecutor(flux.ENSEMBLE) as ex:
        r = {x["domaine"]: s for x, s in zip(liste, ex.map(lambda x: soigner(x, avant.get(x["domaine"], {}), G, maintenant), liste), strict=True) if s}
    f.write_text(json.dumps({LE: maintenant.strftime("%Y-%m-%d")} | r, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(liste)} flux ; {sum('muet' in s for s in r.values())} muets, {sum('flux' in s and 'muet' not in s for s in r.values())} retrouvés ailleurs")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
