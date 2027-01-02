"""Le registre des médias : qui publie, de quel pays, et peut-on l'afficher ?

On compte tout ce qu'on peut lire ; on n'affiche que des médias reconnus ; un site exclu n'est ni l'un ni l'autre.
"""
import collections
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
    etat: dict | None = None
    listes: tuple[str, ...] = ()
    pourquoi: str = ""
    conditions_lues_le: str | None = None

    @property
    def etiquette(self) -> dict[str, str]:
        """Ce que le lecteur doit savoir de qui possède ce média. Neutre, et toujours tiré d'une source citée par la page Méthode."""
        source = (self.etat or {}).get("source", "")
        lisible = self.groupe and self.groupe[0].isupper() and len(self.groupe) <= 90
        if lisible and (source.startswith("Wikidata, propriétaire") or "appartient à un parti ou à un mouvement" in self.pourquoi):
            return {"proprio": self.groupe}  # une administration, une armée, un parti, un mouvement : nous donnons son nom, sans rien ajouter
        # « * » : un média privé, dont State Media Monitor dit seulement que la ligne est contrôlée. Le site ne dit pas que l'État le possède.
        return {"etat": self.pays + "*" * (self.etat.get("controle", "").startswith("privé"))} if source else {}


def compacter(reconnus: list[dict]) -> str:
    """Une ligne par média, sans les cases vides : le fichier se relit et se compare sans peine."""
    lignes = [json.dumps({k: v for k, v in m.items() if v not in (None, [], "", False) and k not in ("adresse", "reconnu")}, ensure_ascii=False, separators=(",", ":")) for m in reconnus]
    return "[\n" + ",\n".join(lignes) + "\n]\n"


def _parents(site: str) -> list[str]:
    morceaux = site.lower().rstrip(".").split(".")
    return [".".join(morceaux[i:]) for i in range(len(morceaux) - 1)]


class Registre:
    def __init__(self, racine: pathlib.Path = REFERENTIEL):
        self.medias = {}
        for pays, domaines in json.loads((racine / "inscrits.json").read_text(encoding="utf-8")).items():
            self.medias |= {d: Media(d, pays) for d in domaines.split()}
        agences = json.loads((racine / "agences.json").read_text(encoding="utf-8")) if (racine / "agences.json").exists() else {}
        for m in json.loads((racine / "medias.json").read_text(encoding="utf-8")):
            statut = agences.get(m["domaine"], {})
            if statut.get("statut") == "entreprise d'État":
                m["etat"] = {"controle": "propriété publique", "source": statut["source"]}
            # Une agence peut appartenir à une partie d'un conflit. Si personne ne dit à qui elle est, elle compte, mais ne se montre pas.
            reconnu = m.get("type") != "agence" or bool(m.get("etat") or m.get("groupe") or statut)
            self.medias[m["domaine"]] = Media(**{**m, "langues": tuple(m.get("langues", ())), "listes": tuple(m.get("listes", ()))}, reconnu=reconnu)
        self.exclus = {x["domaine"] for x in json.loads((racine / "exclus.json").read_text(encoding="utf-8"))["sites"]}
        # Ceux qui nous ont dit non par notre nom, relus chaque jour (collecte/refus.py), et ceux qu'une liste officielle vient
        # d'interdire, relue chaque semaine (listes.py). Ces fichiers ne sont pas dans le dépôt.
        for f in ("refus.json", "listes.json"):
            if (racine / f).exists():
                self.exclus |= json.loads((racine / f).read_text(encoding="utf-8"))["sites"].keys()

        self._du_pays = self._langues_par_pays()

    def _langues_par_pays(self) -> dict[str, tuple[str, ...]]:
        """Les langues d'au moins un dixième des médias de chaque pays, parmi ceux dont on connaît la langue."""
        vues, combien = collections.defaultdict(collections.Counter), collections.Counter()
        for m in self.medias.values():
            vues[m.pays].update(m.langues)
            combien[m.pays] += bool(m.langues)
        return {p: tuple(sorted(l for l, n in c.items() if n * 10 >= combien[p])) for p, c in vues.items()}

    def langues_du_pays(self, pays: str) -> tuple[str, ...]:
        return self._du_pays.get(pays, ())

    def langues(self, m: Media) -> tuple[str, ...]:
        """Les langues d'un média ; si le registre ne les connaît pas, celles de la presse de son pays."""
        return m.langues or self._du_pays.get(m.pays, ())

    @functools.lru_cache(maxsize=100_000)  # noqa: B019
    def trouver(self, site: str) -> Media | None:
        """Le média de ce site, ou de celui qui le porte (« fr.exemple.com »). Rien s'il est exclu ou inconnu."""
        return None if self.exclu(site) else next((self.medias[p] for p in _parents(site) if p in self.medias), None)

    def exclu(self, site: str) -> bool:
        return any(p in self.exclus for p in _parents(site))
