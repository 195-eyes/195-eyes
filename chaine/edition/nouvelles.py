"""Les événements du jour : quels titres du monde entier racontent la même nouvelle, et quels pays n'en ont pas parlé.

    python chaine/edition/nouvelles.py sens <tranche.jsonl.gz> <vecteurs.npz> --modele <dossier> [--part 1/4] [--minutes 8]
    python chaine/edition/nouvelles.py ranger <mémoire> <tranche.jsonl.gz> <evenements.json> --heure 2026-12-31T09:00Z --quarts <quarts.json> --vecteurs <fichiers>

« sens » donne à chaque titre une place dans un espace de sens (sujets/evenements.py) ; plusieurs machines se partagent le travail.
« ranger » garde deux jours de titres dans sa mémoire (« <mémoire>.jsonl.gz » et « <mémoire>.npz »), groupe ceux du dernier jour, et écrit les événements.

Tous les articles comptent ici, même ceux qui ne nomment aucun pays : sans eux, on croirait qu'une presse s'est tue alors qu'elle a parlé.
Pour dire « presque pas un mot », le regroupement ne suffit pas, car il coupe souvent un événement en deux. On cherche donc, dans toute la
presse du pays et sur deux jours entiers, le moindre titre qui y ressemble de loin : un seul doute, et le site ne dit rien. L'événement doit être
né dans ces deux jours, sinon le pays a pu en parler avant ; et avoir douze heures, sinon ses journaux n'ont pas eu le temps.

Le fichier : « evenements », et « cherches », les pays où nous avons pu chercher une absence. Ailleurs, le site dit qu'il ne sait pas.

Un événement : « pays », ceux qui en parlent ; « articles », leurs adresses ; « sujets » ; « montrer », quinze articles de pays différents au
plus, le plus proche du centre d'abord ; « muets », les pays où presque rien n'y ressemble, avec tous leurs titres qui y ressemblent un peu, et
trois au moins : le grand modèle les lira tous, et s'il voit la même nouvelle dans un seul, il n'y a pas de silence. Un pays
dont un seul titre n'a pas pu être lu n'est jamais dit muet. Tant que la mémoire n'a pas lu chez GDELT les neuf dixièmes de ses vingt-quatre heures, aucun événement ;
chaque quart d'heure des quarante-huit, aucune absence.
"""
import argparse
import collections
import datetime
import hashlib
import json
import pathlib
import sys
import time

import numpy

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1])]
from edition import quarts  # noqa: E402
from edition.tranche import ouvrir, ranger  # noqa: E402
from registre import Registre  # noqa: E402
from sujets import evenements  # noqa: E402

HEURE = "%Y-%m-%dT%H:%MZ"
JOUR, MEMOIRE = 24, 48  # heures
PRESQUE = 0.9  # la part des vingt-quatre heures qu'il faut avoir lue pour comparer des titres ; pour une absence, il faut tout
NE, MUR = 6, 12  # heures : né au moins six heures après le début de la mémoire, et il y a douze heures au moins
PAQUET = 1024
COMPTE = 8       # pays qu'il faut pour qu'un groupe soit un événement du jour
PARTOUT = 30     # pays qu'il faut pour que le silence d'un autre se remarque
EVENEMENTS = 60  # au plus
# Sur 182 paires de titres qui racontent la même chose, 97 sur 100 se ressemblent au moins autant, d'une langue à l'autre.
LARGE = 0.40
MEDIAS, ARTICLES = 5, 100  # assez lu dans un pays pour parler d'une absence
MUET = 0.001     # la part de ses articles qui peut y ressembler de loin, au plus
RARE = 0.005     # un lieu nommé dans moins d'un article sur deux cents : tout titre qui le nomme est à relire, quel que soit son sujet
RELUS = 8        # et pas plus de titres que le grand modèle n'en relira : un titre ressemblant que personne n'a relu est un doute
ENTENDUS = 0.6   # il faut aussi que nous reconnaissions, dans sa presse, la plupart des grands événements : sinon, c'est peut-être nous qui sommes sourds
GARDES = ("u", "s", "de", "r", "l", "ti", "t", "k", "e")


def il_y_a(fin: datetime.datetime, heures: float) -> str:
    return (fin - datetime.timedelta(hours=heures)).strftime(HEURE)


def cle(a: dict) -> int:
    return int.from_bytes(hashlib.blake2b(f"{a['l']}\n{a['ti']}".encode(), digest_size=8).digest())


def sens(tranche, modele: pathlib.Path, part: int, parts: int, minutes: float) -> tuple[numpy.ndarray, numpy.ndarray]:
    """Un vecteur par titre différent de cette part, les médias reconnus d'abord. Ce qui n'a pas eu le temps n'en a pas."""
    vus: dict[int, dict] = {}
    for a in tranche:
        if (k := cle(a)) % parts == part - 1 and a["r"] >= vus.get(k, a)["r"]:
            vus[k] = a
    ordre, dire, depart, v = sorted(vus, key=lambda k: (-vus[k]["r"], k)), evenements.Sens(modele), time.monotonic(), []
    for i in range(0, len(ordre), PAQUET):
        if time.monotonic() - depart > 60 * minutes:
            break
        lot = [vus[k] for k in ordre[i:i + PAQUET]]
        v.append(numpy.rint(dire([a["ti"] for a in lot], [a["l"] for a in lot]) * 127).astype(numpy.int8))
    v = numpy.concatenate(v) if v else numpy.zeros((0, 1), numpy.int8)
    return numpy.array(ordre[:len(v)], numpy.uint64), v


class Memoire:
    """Deux jours de titres, avec leur vecteur."""

    def __init__(self, articles: list[dict], places: dict[int, int], v: numpy.ndarray, lus: list[str] = ()):
        self.articles, self.places, self.v, self.lus = articles, places, v, list(lus)  # « lus » : les quarts d'heure de GDELT entrés ici

    @classmethod
    def relire(cls, chemin: pathlib.Path) -> "Memoire":
        a, b = chemin.with_name(chemin.name + ".jsonl.gz"), chemin.with_name(chemin.name + ".npz")
        if not (a.exists() and b.exists()):
            return cls([], {}, numpy.zeros((0, 1), numpy.int8))
        with numpy.load(b) as m:
            return cls(list(ouvrir(a)), {int(k): n for n, k in enumerate(m["cles"])}, m["v"], m["lus"].tolist() if "lus" in m else [])

    def ajouter(self, tranche, lots: list[tuple[numpy.ndarray, numpy.ndarray]], fin: datetime.datetime, neufs: list[str] = (), connu=lambda _: True) -> None:
        """Les nouveaux entrent, ceux de plus de deux jours sortent. Un titre sans vecteur entre aussi : il rend son pays « sourd ».
        « connu » : un média exclu, ou qui vient de nous dire non, emporte tous ses titres."""
        self.lus = quarts.garder(self.lus, neufs, fin)
        for cles, v in lots:
            if len(cles):
                neufs = [n for n, k in enumerate(cles.tolist()) if k not in self.places]
                self.places |= {int(cles[n]): len(self.v) + i for i, n in enumerate(neufs)}
                self.v = numpy.concatenate((self.v, v[neufs])) if len(self.v) else v[neufs]
        debut, bout, vus = il_y_a(fin, MEMOIRE), il_y_a(fin, -1), set()
        xs = [*self.articles, *({k: a[k] for k in GARDES if k in a} | ({"p": sorted(a["p"])} if a.get("p") else {}) for a in tranche)]
        self.articles = [a for a in xs if debut <= a["t"] <= bout and connu(a["s"]) and a["u"] not in vus and not vus.add(a["u"])]
        ordre = [k for k in dict.fromkeys(cle(a) for a in self.articles) if k in self.places]
        self.v = self.v[[self.places[k] for k in ordre]] if ordre else numpy.zeros((0, 1), numpy.int8)
        self.places = {k: n for n, k in enumerate(ordre)}

    def garder(self, chemin: pathlib.Path) -> None:
        ranger(chemin.with_name(chemin.name + ".jsonl.gz"), self.articles)
        numpy.savez(chemin.with_name(chemin.name + ".npz"), cles=numpy.array(list(self.places), numpy.uint64), v=self.v, lus=numpy.array(self.lus, "U17"))

    def pleine(self, fin: datetime.datetime, heures: int = JOUR, part: float = 1.0) -> bool:
        """A-t-on lu chez GDELT cette part des dernières heures ? Les flux ne suffisent pas : ils ne sont qu'une petite partie de la presse."""
        return len(quarts.manquants(self.lus, fin, heures)) <= (1 - part) * heures * 4

    def vecteurs(self) -> numpy.ndarray:
        v = numpy.zeros((len(self.articles), self.v.shape[1]), numpy.float32)
        for n, a in enumerate(self.articles):
            if (k := self.places.get(cle(a))) is not None:
                v[n] = self.v[k]
        return v / 127

    def sourds(self) -> set[str]:
        """Les pays dont un titre au moins n'a pas pu être lu par le modèle : ce qu'il disait, nous ne le savons pas."""
        return {a["de"] for a in self.articles if cle(a) not in self.places}


def qui_en_parle(groupe: list[int], articles: list[dict], medias: dict[str, set]) -> list[str]:
    """Un pays raconte un événement comme il parle d'un autre pays : deux de ses médias, dont un reconnu, ou un seul si nous n'en lisons qu'un."""
    par = collections.defaultdict(dict)
    for i in groupe:
        a = articles[i]
        par[a["de"]][a["s"]] = a["r"]
    return sorted(p for p, m in par.items() if any(m.values()) and (len(m) >= 2 or len(medias[p]) == 1))


def les_evenements(articles: list[dict], v: numpy.ndarray, fin: datetime.datetime, sourds: set[str] | None = frozenset()) -> tuple[list[dict], list[str]]:
    """Les médias reconnus forment les groupes du dernier jour. Les autres n'y ajoutent que leur voix, s'ils sont tout près du centre. Les absences
    se cherchent dans toute la mémoire ; « sourds » à rien : on n'en cherche pas. Rend aussi les pays où l'on a cherché."""
    jour = {i for i, a in enumerate(articles) if a["t"] >= il_y_a(fin, JOUR)}
    # Un titre qui vise un vote en France n'entre dans aucun groupe. Il reste dans la recherche des absences : son pays a parlé.
    reconnus = [i for i in sorted(jour) if articles[i]["r"] and "e" not in articles[i]]
    if not reconnus:
        return [], []
    medias, lus = collections.defaultdict(set), collections.Counter()
    for a in (articles[i] for i in jour):
        medias[a["de"]].add(a["s"])
        lus[a["de"]] += 1
    retenus = []
    autres = numpy.array([i for i in sorted(jour) if not articles[i]["r"] and "e" not in articles[i]], int)
    for g in evenements.grouper([articles[i] for i in reconnus], v[reconnus]):
        g = [reconnus[i] for i in g]
        if len({articles[i]["de"] for i in g}) < COMPTE:
            break  # rangés du plus répandu au moins répandu
        g += autres[v[autres] @ centre(v, g, articles) >= evenements.CENTRE].tolist()
        if len(pays := qui_en_parle(g, articles, medias)) >= COMPTE:
            retenus.append((pays, g))
    retenus = sorted(retenus, key=lambda x: (-len(x[0]), -len(x[1]), x[1][0]))[:EVENEMENTS]
    assez = [p for p in sorted(medias) if len(medias[p]) >= MEDIAS and lus[p] >= ARTICLES and p not in sourds] if sourds is not None else []
    de = numpy.array([a["de"] for a in articles])
    nommes_partout = collections.Counter(p for a in articles for p in a.get("p") or ())
    loin, entendus, notes, ne, a_relire = {}, {}, {}, {}, {}  # pour chaque événement, combien d'articles de chaque pays y ressemblent, même de loin
    for n, (pays, g) in enumerate(retenus):
        notes[n] = v @ centre(v, g, articles)
        proches = notes[n] >= LARGE
        proches[g] = True
        entendus[n] = proches.copy()
        if len(pays) >= PARTOUT:  # le même sujet et le même lieu : à relire aussi, même si le modèle n'y voit pas de ressemblance
            quoi, ou = set(souvent(g, articles, "k")), set(souvent(g, articles, "p"))
            proches[[i for i, a in enumerate(articles) if not quoi.isdisjoint(a.get("k") or ()) and not ou.isdisjoint(a.get("p") or ())]] = True
            entendus[n] = proches.copy()  # un titre qui n'a que le lieu en commun ne prouve pas que nous entendons cette presse
            rares = {p for p in ou if nommes_partout[p] < RARE * len(articles)}
            proches[[i for i, a in enumerate(articles) if not rares.isdisjoint(a.get("p") or ())]] = True
        a_relire[n] = numpy.flatnonzero(proches)
        loin[n] = collections.Counter(de[proches].tolist())
        entendus[n] = set(de[entendus[n]].tolist())
        ne[n] = min(articles[i]["t"] for i in (*g, *numpy.flatnonzero(notes[n] >= evenements.CENTRE).tolist()))
    grands = [n for n, (pays, _) in enumerate(retenus) if len(pays) >= PARTOUT]
    assez = [p for p in assez if sum(p in entendus[n] for n in grands) >= ENTENDUS * len(grands)]

    def relus(p: str, proches: numpy.ndarray, note: numpy.ndarray) -> list[dict]:
        """Tous les titres de ce pays qui peuvent en parler, et trois au moins, les plus ressemblants d'abord."""
        ici = numpy.flatnonzero(de == p)
        suite = [*ici[numpy.argsort(-note[ici])[:3]].tolist(), *proches[de[proches] == p].tolist()]
        return [articles[i] for i in sorted(dict.fromkeys(suite), key=lambda i: -note[i])]
    r = []
    for n, (pays, g) in enumerate(retenus):
        nommes = {p for i in g for p in articles[i].get("p") or ()}
        x = {"pays": pays, "articles": [articles[i]["u"] for i in g], "sujets": souvent(g, articles, "k"),
             "montrer": [articles[i] for i in evenements.comparables(g, articles)]}
        if n in grands and il_y_a(fin, MEMOIRE - NE) <= ne[n] <= il_y_a(fin, MUR):
            x["muets"] = {p: relus(p, a_relire[n], notes[n]) for p in assez if p not in nommes and loin[n][p] <= min(RELUS, lus[p] * MUET)}
        r.append(x)
    return r, assez


def souvent(g: list[int], articles: list[dict], quoi: str) -> list[str]:
    """Les trois sujets (« k ») ou pays nommés (« p ») les plus fréquents du groupe, s'ils sont dans un article sur cinq."""
    return [k for k, m in collections.Counter(k for i in g for k in articles[i].get(quoi) or ()).most_common(3) if m * 5 >= len(g)]


def centre(v: numpy.ndarray, g: list[int], articles: list[dict]) -> numpy.ndarray:
    """Le centre d'un groupe, une voix par langue."""
    par = collections.defaultdict(list)
    for i in g:
        par[articles[i]["l"]].append(i)
    c = sum(s / max(1e-9, float(numpy.linalg.norm(s))) for s in (v[x].sum(0) for x in par.values()))
    return c / max(1e-9, float(numpy.linalg.norm(c)))


def principal() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("quoi", choices=("sens", "ranger"))
    p.add_argument("fichiers", nargs="+")
    p.add_argument("--modele")
    p.add_argument("--part", default="1/1")
    p.add_argument("--minutes", type=float, default=8)
    p.add_argument("--heure")
    p.add_argument("--vecteurs", nargs="*", default=[])
    p.add_argument("--quarts", help="les quarts d'heure de GDELT lus cette fois (collecte/gal.py)")
    o = p.parse_args()
    fichiers, depart = [pathlib.Path(f) for f in o.fichiers], time.monotonic()
    if o.quoi == "sens":
        cles, v = sens(ouvrir(fichiers[0]), pathlib.Path(o.modele), *map(int, o.part.split("/")), o.minutes)
        numpy.savez(fichiers[1], cles=cles, v=v)
        print(f"{len(cles)} titres différents lus en {time.monotonic() - depart:.0f} s")
        return 0
    lots = []
    for f in o.vecteurs:
        with numpy.load(f) as m:
            lots.append((m["cles"], m["v"]))
    memoire = Memoire.relire(fichiers[0])
    fin, registre = datetime.datetime.strptime(o.heure, HEURE), Registre()
    memoire.ajouter(ouvrir(fichiers[1]), lots, fin, quarts.lire(o.quarts), registre.trouver)
    memoire.garder(fichiers[0])
    sourds = memoire.sourds() if memoire.pleine(fin, MEMOIRE) else None
    r, cherches = les_evenements(memoire.articles, memoire.vecteurs(), fin, sourds) if memoire.pleine(fin, JOUR, PRESQUE) and len(memoire.v) else ([], [])
    fichiers[2].write_text(json.dumps({"cherches": cherches, "evenements": r}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(memoire.articles)} titres, {len(memoire.sourds())} pays lus en partie seulement, {len(r)} événements, dont {sum('muets' in x for x in r)} dans {PARTOUT} pays ou plus, {len(cherches)} pays où chercher une absence ; {time.monotonic() - depart:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
