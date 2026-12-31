"""Le registre des médias : qui publie, de quel pays, et peut-on l'afficher ?

On compte tout ce qu'on peut lire ; on n'affiche que des médias reconnus ; un site exclu n'est ni l'un ni l'autre.
"""
import dataclasses
import functools
import json
import pathlib

REFERENTIEL = pathlib.Path(__file__).resolve().parents[1] / "referentiel"


@dataclasses.dataclass(frozen=True, slots=True)
class Media:
    domaine: str
    pays: str
    nom: str = ""
    reconnu: bool = False
    langues: tuple[str, ...] = ()
    type: str = "en ligne"
    groupe: str | None = None
    flux: str | None = None
    etat: str | None = None
    listes: tuple[str, ...] = ()
    pourquoi: str = ""
    conditions_lues_le: str | None = None


def compacter(reconnus: list[dict]) -> str:
    """Une ligne par média, sans les cases vides : le fichier se relit et se compare sans peine."""
    lignes = [json.dumps({k: v for k, v in m.items() if v not in (None, [], "", False) and k not in ("adresse", "reconnu")}, ensure_ascii=False, separators=(",", ":")) for m in reconnus]
    return "[\n" + ",\n".join(lignes) + "\n]\n"


class Registre:
    def __init__(self, racine: pathlib.Path = REFERENTIEL):
        self.medias = {}
        for pays, domaines in json.loads((racine / "inscrits.json").read_text(encoding="utf-8")).items():
            self.medias |= {d: Media(d, pays) for d in domaines.split()}
        for m in json.loads((racine / "medias.json").read_text(encoding="utf-8")):
            self.medias[m["domaine"]] = Media(**{**m, "langues": tuple(m.get("langues", ())), "listes": tuple(m.get("listes", ()))}, reconnu=True)
        self.exclus = {x["domaine"] for x in json.loads((racine / "exclus.json").read_text(encoding="utf-8"))["sites"]}

    @functools.lru_cache(maxsize=100_000)  # noqa: B019
    def trouver(self, site: str) -> Media | None:
        """Le média de ce site, ou de celui qui le porte (« fr.exemple.com »). Rien s'il est exclu ou inconnu."""
        morceaux = site.lower().rstrip(".").split(".")
        parents = [".".join(morceaux[i:]) for i in range(len(morceaux) - 1)]
        if any(p in self.exclus for p in parents):
            return None
        return next((self.medias[p] for p in parents if p in self.medias), None)
