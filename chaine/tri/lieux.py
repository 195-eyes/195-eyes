"""Ce que nos dossiers savent d'un titre qui nomme un lieu ou une institution, mais pas le pays : « canton de vaud = a region ».

Les deux modèles connaissent le monde, mais pas Carriacou ni Philipsburg : sans ce savoir, ils disaient « non » à de vrais titres, surtout sur les petits pays.
Un titre refusé a donc une seconde chance : le grand seul répond, avec cette ligne, et avec plus d'exigence (juge3.LIEU). Le petit, lui, se
trompe même avec elle."""
import functools
import json
import pathlib
import re

from juge1 import REFERENTIEL, Juge, formule

SORTES = {"capitale": "the capital", "ville": "a city", "region": "a region", "institution": "an institution", "dirigeant": "a leader in office"}  # la plus parlante d'abord
NOMMENT = {"nom", "habitant", "adjectif", "variante"}
PAYS = re.compile(r"(?:le |ancien )?(?:nom|pays|adjectif|sigle)\b")  # « nom officiel », « nom du pays en albanais » : le dossier dit que le pays est nommé


@functools.lru_cache(None)
def _dits(pays: str, racine: pathlib.Path = REFERENTIEL) -> dict[str, str]:
    d = json.loads((racine / f"pieges/{pays}.json").read_text(encoding="utf-8"))
    return {formule(x["mot"]): x["quoi"] for x in d["surs"]} | {formule(x["mot"]): x["sens"] for x in d["metonymes"]}


class Lieux:
    def __init__(self, juge: Juge | None = None):
        self.juge = juge

    def __call__(self, titre: str, resume: str, langue: str, pays: str) -> str:
        """Trois lieux au plus. Rien si le pays est nommé, si le premier juge a un doute, ou s'il ne voit rien."""
        self.juge = self.juge or Juge()  # dix secondes à charger : seulement si une question se pose
        a = next((a for a in self.juge.juger(titre, resume, langue) if a.pays == pays), None)
        if a is None or a.doutes:
            return ""
        vus: dict[str, str] = {}
        for x in sorted(a.indices, key=lambda x: (x.resume, x.debut, [*SORTES, x.sorte].index(x.sorte))):
            dit = SORTES.get(x.sorte) or _dits(pays).get(formule(x.forme))
            if x.sorte in NOMMENT or not dit or PAYS.match(dit):
                return ""
            vus.setdefault(x.forme, dit)
        return "; ".join(f"{f} = {d}" for f, d in list(vus.items())[:3])
