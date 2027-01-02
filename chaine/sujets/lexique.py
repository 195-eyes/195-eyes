"""Les sujets d'un titre : inflation, vaccin, Netflix… Un sujet est une notion de Wikidata, et chaque mot du lexique a été essayé sur de vrais titres.

Le lexique ne connaît que ce qui est public (referentiel/sujets.json, sujets-mots.json). Un mot qui n'y est pas ne donne rien :
aucune page ne se construit autour d'un particulier.
"""
import functools
import json
import pathlib
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "chaine/tri")]
from juge1 import COLLEES, DEVANT, FAMILLE, FINALES_PAR_LANGUE, MAJUSCULES, MOT, formule, plier  # noqa: E402

LONG, COLLE = 6, 16  # six mots au plus ; seize signes au plus dans une écriture sans espaces
VOYELLES = "aeiouyаеиоуыэюяьйіїєαειουη"


@functools.lru_cache(maxsize=200_000)
def racine(mot: str, langue: str) -> str:
    """Le mot sans sa terminaison : « inflacji » et « inflacja » donnent la même chose. Un mot court reste entier."""
    if langue in ("ar", "fa", "ur") and len(mot) > 4 and mot.startswith("ال"):
        return mot[2:]
    if langue not in FAMILLE or len(mot) < 5:
        return mot
    for f in reversed(FINALES_PAR_LANGUE[langue]):
        if mot.endswith(f) and len(mot) - len(f) >= 4:
            mot = mot[:-len(f)]
            break
    return mot[:-1] if len(mot) >= 5 and mot[-1] in VOYELLES else mot


def cle(nom: str, langue: str) -> str:
    """La forme sous laquelle un nom est rangé dans le lexique."""
    f = formule(nom)
    return f if COLLEES.search(f) else " ".join(racine(m, langue) for m in f.split())


class Lexique:
    def __init__(self, dossier: pathlib.Path = RACINE / "referentiel"):
        # {langue: {mot rangé: sujet}} ; vide pour une expression plus longue qui n'est pas un sujet : « New York Times » n'est pas New York.
        self.mots: dict[str, dict[str, str]] = json.loads((dossier / "sujets-mots.json").read_text(encoding="utf-8"))
        self.fiches: dict[str, dict] = json.loads((dossier / "sujets.json").read_text(encoding="utf-8"))["sujets"]
        self.propres = {q for q, x in self.fiches.items() if x.get("propre")}

    def sujets(self, titre: str, langue: str) -> list[str]:
        """Les sujets que ce titre nomme. L'expression la plus longue l'emporte."""
        if not (connus := self.mots.get(langue)):
            return []
        r: dict[str, None] = {}
        plie = plier(titre)
        if COLLEES.search(plie):
            texte, i = plie.replace(" ", ""), 0
            while i < len(texte):
                n = next((k for k in range(min(COLLE, len(texte) - i), 1, -1) if texte[i:i + k] in connus), 0)
                if n:
                    r[connus[texte[i:i + n]]] = None
                i += n or 1
        else:
            bruts, plis = MOT.findall(titre.replace("’", "'")), MOT.findall(plie)
            capitales = [m[:1].isupper() for m in bruts] if len(bruts) == len(plis) else [True] * len(plis)
            # Un nom propre porte sa majuscule, sauf dans un titre écrit tout en capitales, où elle ne dit rien : alors on se tait.
            criard = langue in MAJUSCULES and sum(m.isupper() and len(m) > 1 for m in bruts) > len(bruts) / 2
            # À l'inverse, un mot ordinaire en majuscule à côté d'un autre fait partie d'un nom : « la société Water Group » ne parle pas d'eau.
            # Un titre où presque chaque mot en porte une, à l'anglaise, n'en dit rien.
            parle = langue in MAJUSCULES and langue != "de" and sum(capitales[1:]) <= len(capitales) * 0.5
            racines, i = [racine(m, langue) for m in plis], 0
            while i < len(racines):
                n = 0
                for k in range(min(LONG, len(racines) - i), 0, -1):
                    c = " ".join(racines[i:i + k])
                    if c not in connus:
                        c = next((c[len(v):] for v in DEVANT.get(langue, ()) if c.startswith(v) and c[len(v):] in connus), "")
                    if c:
                        q, n = connus[c], k
                        if q in self.propres:
                            bon = langue not in MAJUSCULES or capitales[i] and not criard
                        else:
                            bon = not (parle and i and capitales[i] and (capitales[i - 1] and i > 1 or any(capitales[i + k:i + k + 1])))
                        if bon:
                            r[q] = None
                        break
                i += n or 1
        r.pop("", None)
        return list(r)
