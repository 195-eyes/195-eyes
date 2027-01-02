"""Un même événement raconté dans cent langues : quels titres en parlent ?

    python chaine/sujets/evenements.py <modèle téléchargé> <dossier> <titres.jsonl.gz>   fige le modèle pour un processeur

    sens = Sens(dossier)
    vecteurs = sens(titres, langues)          un vecteur de sens par titre
    grouper(articles, vecteurs)               les événements, chacun une liste de places dans « articles »
    comparables(groupe, articles)             jusqu'à quinze titres de pays différents, le plus représentatif d'abord

Un groupe se tient autour d'un centre : chaque titre doit ressembler au centre, jamais seulement à son voisin. Sans cela, une
nouvelle en entraîne une autre, et de proche en proche tout se mélange. Deux groupes séparés valent mieux qu'un groupe faux.
"""
import collections
import concurrent.futures
import functools
import gzip
import hashlib
import heapq
import json
import math
import os
import pathlib
import shutil
import sys

import numpy

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "chaine"), str(RACINE / "chaine/tri")]
import doublons  # noqa: E402
from juge1 import COLLEES, MOT, plier  # noqa: E402
from traduction import nombres  # noqa: E402

LONGUEUR, LOT = 64, 16
PEU = 20  # une langue dont on a lu moins de titres que cela penche vers la moyenne de toutes
RUBRIQUE = 0.25  # chance d'être une rubrique, à partir de laquelle un titre n'est plus une nouvelle
LOIN = 0.40  # en dessous, deux titres ne sont même pas comparés
VOISIN = 0.56  # ressemblance demandée entre deux titres pour qu'ils soient essayés ensemble
# Ressemblance demandée avec le centre des autres titres, plus un supplément partagé entre leurs langues : à deux, il en faut plus qu'à cinquante.
CENTRE, PETIT = 0.72, 0.10
SANS_PAYS = 0.09  # personne ne nomme de pays : deux faits divers de deux pays se ressemblent vite, il en faut encore plus
FUSION = 0.80  # deux groupes dont les centres se ressemblent autant n'en font qu'un
PAYS, CONFLIT, NOMBRE = 0.05, 0.25, 0.03  # un pays ou un nombre en commun rapproche ; aucun en commun éloigne
FOULE = 0.05  # un pays que nomment ce jour-là plus de cinq titres sur cent ne rapproche pas : trop de nouvelles y tiennent
TOURS = 3
BLOC = 512
MONTRES = 15  # sept titres se montrent, les autres servent au visiteur qui change un pays
COURT, LONG = 20, 170  # caractères d'un titre qu'on peut montrer


class Sens:
    """Le vecteur de sens d'un titre, en huit bits sur le processeur."""

    def __init__(self, dossier: str | pathlib.Path, fils: int = 4):
        import ctranslate2  # noqa: PLC0415 — grouper n'en a pas besoin
        import tokenizers  # noqa: PLC0415

        d = pathlib.Path(dossier)
        # Quatre ouvriers d'un fil vont deux fois plus vite qu'un ouvrier de quatre fils : les titres sont courts.
        self.fils, self.encodeur = fils, ctranslate2.Encoder(str(d), device="cpu", compute_type="int8", inter_threads=fils, intra_threads=1)
        self.decoupe = tokenizers.Tokenizer.from_file(str(d / "tokenizer.json"))
        self.decoupe.enable_truncation(LONGUEUR)
        self.decoupe.no_padding()
        with numpy.load(d / "langues.npz") as m:
            self.moyennes = {l: m[l].astype(numpy.float32) for l in m.files}
        with numpy.load(d / "rubriques.npz") as m:
            self.rubriques = m["poids"], float(m["biais"])

    def __call__(self, titres: list[str], langues: list[str]) -> numpy.ndarray:
        """Un vecteur par titre ; un vecteur nul pour une rubrique (horoscope, météo, cours de l'or) : elle paraît partout chaque jour, et
        ne ressemble alors à rien."""
        v = self.centres(self.bruts(titres), langues)
        poids, biais = self.rubriques
        v[v @ poids + biais >= math.log(RUBRIQUE / (1 - RUBRIQUE))] = 0
        return v

    def centres(self, v: numpy.ndarray, langues: list[str]) -> numpy.ndarray:
        """Retire ce qui tient à la langue : sinon deux titres coréens se ressemblent parce qu'ils sont coréens."""
        autres = self.moyennes[""]
        return _unis(v - numpy.stack([self.moyennes.get(l, autres) for l in langues])) if langues else v

    def bruts(self, titres: list[str]) -> numpy.ndarray:
        uniques = {x: n for n, x in enumerate(dict.fromkeys(titres))}  # une dépêche revient mot pour mot
        jetons = [e.ids for e in self.decoupe.encode_batch(["query: " + " ".join(x.split()) for x in uniques])]
        ordre = sorted(range(len(jetons)), key=lambda n: len(jetons[n]))  # des titres de même longueur ensemble : pas de remplissage

        def lot(k: int) -> numpy.ndarray:
            m = [jetons[n] for n in ordre[k:k + LOT]]
            h = numpy.array(self.encodeur.forward_batch(m).last_hidden_state)
            n = numpy.array([len(x) for x in m])[:, None]
            return _unis((h * (numpy.arange(h.shape[1]) < n)[..., None]).sum(1) / n).astype(numpy.float32)

        with concurrent.futures.ThreadPoolExecutor(self.fils) as fils:
            v = list(fils.map(lot, range(0, len(ordre), LOT)))
        if not v:
            return numpy.zeros((0, len(self.moyennes[""])), numpy.float32)
        place = numpy.argsort(ordre)
        return numpy.concatenate(v)[place[[uniques[x] for x in titres]]]


def _unis(v: numpy.ndarray) -> numpy.ndarray:
    return v / numpy.maximum(numpy.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _norme(v: numpy.ndarray) -> float:
    return math.sqrt(v.dot(v))  # sur un seul vecteur, dix fois plus vite que linalg.norm


class _Titres:
    """Une ligne par dépêche : ce qui se compare d'un titre à l'autre."""

    def __init__(self, articles: list[dict], vecteurs, tetes: list[list[int]]):
        self.v = _unis(numpy.asarray(vecteurs, numpy.float32)[[g[0] for g in tetes]])
        self.articles, self.tetes = articles, tetes
        self.media = [frozenset(articles[i]["de"] for i in g) for g in tetes]
        self.nommes = [frozenset(p for i in g for p in articles[i].get("p") or ()) for g in tetes]
        self.langue = [articles[g[0]]["l"] for g in tetes]
        codes = {p: n for n, p in enumerate(sorted({p for s in (*self.media, *self.nommes) for p in s}))}
        self.codes = codes
        c = collections.Counter(p for s in self.nommes for p in s)
        self.courants = frozenset(p for p, k in c.items() if k > max(10, FOULE * sum(map(bool, self.nommes))))
        self.b_nommes, self.b_media, self.b_courants = (self._bits(x, len(codes)) for x in (self.nommes, self.media, [self.courants]))

    @functools.lru_cache(None)  # noqa: B019
    def nombres(self, x: int) -> frozenset[int]:
        """Les nombres du titre : un bilan, une magnitude, un score. Ni un, ni l'année : ils sont partout."""
        a = self.articles[self.tetes[x][0]]
        return frozenset(v for m in nombres.lire(a["ti"], a["l"]) for v in m.valeurs if v > 1000 and not 1_990_000 <= v <= 2_040_000)

    def _bits(self, ensembles, n: int) -> numpy.ndarray:
        b = numpy.zeros((len(ensembles), max(n, 1)), bool)
        for i, s in enumerate(ensembles):
            for p in s:
                b[i, self.codes[p]] = True
        o = numpy.packbits(b, axis=1)
        return numpy.pad(o, ((0, 0), (0, -o.shape[1] % 8))).view(numpy.uint64)

    def pays(self, i, j) -> numpy.ndarray:
        """Un peu plus si les deux titres nomment un même pays, sauf s'il est partout ce jour-là ; bien moins s'ils en nomment et qu'aucun n'est commun.

        Un journal nomme rarement son propre pays : « le président » en France, « le président français » ailleurs."""
        ni, nj, mi, mj = self.b_nommes[i], self.b_nommes[j], self.b_media[i], self.b_media[j]
        commun, rare = (ni & nj).any(-1), (ni & nj & ~self.b_courants).any(-1)
        chez = (ni & mj).any(-1) | (nj & mi).any(-1)
        return numpy.where(rare, PAYS, numpy.where(commun | chez, 0.0, numpy.where(ni.any(-1) | nj.any(-1), -CONFLIT, 0.0)))


def _voisins(t: _Titres):
    """Pour chaque titre, ceux qui lui ressemblent assez, avec leur ressemblance."""
    n, i_, j_, c_ = len(t.v), [], [], []
    for d in range(0, n, BLOC):
        s = t.v[d:d + BLOC] @ t.v[d:].T
        a, b = numpy.nonzero(s >= LOIN)
        g = b > a
        a, b = a[g], b[g]
        i_.append(a + d)
        j_.append(b + d)
        c_.append(s[a, b])
    i, j, c = numpy.concatenate(i_), numpy.concatenate(j_), numpy.concatenate(c_)
    for k in range(0, len(i), 1 << 20):
        c[k:k + (1 << 20)] += t.pays(i[k:k + (1 << 20)], j[k:k + (1 << 20)])
    g = c >= LOIN
    i, j, c = numpy.concatenate((i[g], j[g])), numpy.concatenate((j[g], i[g])), numpy.concatenate((c[g], c[g]))
    o = numpy.argsort(i, kind="stable")
    i, j, c = i[o], j[o], c[o]
    return numpy.searchsorted(i, numpy.arange(n + 1)), j, c


class _Groupe:
    """Des titres autour d'un centre, et ce qu'ils disent ensemble : les pays et les nombres de l'événement."""

    def __init__(self, t: _Titres, m: list[int]):
        self.m, self.t, par = m, t, collections.defaultdict(list)
        for i in m:
            par[t.langue[i]].append(i)
        # Une voix par langue : quarante titres anglais ne décident pas seuls du centre.
        self.sommes = {l: (t.v[x].sum(0), len(x)) for l, x in par.items()}
        self.voix = {l: _unis(s) for l, (s, _) in self.sommes.items()}
        self.somme = numpy.sum(list(self.voix.values()), axis=0)
        self.pays = self._pays()
        c = collections.Counter(x for i in m for x in t.nombres(i))
        self.nombres = frozenset(x for x, k in c.items() if k >= max(2, len(m) * 0.08))

    def _pays(self) -> frozenset[str]:
        """Les pays que nomme au moins un tiers des titres, si assez de titres en nomment un. Le premier décide : les autres ne restent
        que si un titre les relie à lui. « Séisme au Japon » et « séisme au Pérou » ne font pas un séisme dans les deux pays."""
        t, qui = self.t, [i for i in self.m if self.t.nommes[i]]
        if len(qui) * 4 < len(self.m):
            return frozenset()
        c = collections.Counter(p for i in qui for p in t.nommes[i])
        chef = min(c, key=lambda p: (-c[p], p))
        lies = {p for i in qui if chef in t.nommes[i] or chef in t.media[i] for p in t.nommes[i] | (t.media[i] if chef in t.nommes[i] else frozenset())}
        return frozenset(p for p, k in c.items() if p == chef or k * 3 >= len(qui) and p in lies)

    def tiennent(self, xs: numpy.ndarray) -> list[int]:
        """Les titres qui ressemblent assez au centre des autres, les pays et les nombres aidant. Un titre ne vote pas pour lui-même."""
        t, n, dans, r = self.t, len(self.voix), set(self.m), []
        seuil = CENTRE + (0 if self.pays else SANS_PAYS)
        c = t.v[xs] @ _unis(self.somme)
        possible = c >= seuil - PAYS - NOMBRE
        for x, note in zip(xs[possible].tolist(), c[possible].tolist(), strict=True):
            autres = n
            if x in dans:
                l = t.langue[x]
                s, k = self.sommes[l]
                if n == k == 1:
                    r.append(x)
                    continue
                reste = self.somme - self.voix[l]
                if k > 1:
                    s = s - t.v[x]
                    reste += s / max(_norme(s), 1e-9)
                note, autres = float(t.v[x].dot(reste)) / max(_norme(reste), 1e-9), n - (k == 1)
            if note + self._indices(x) >= seuil + PETIT / autres:
                r.append(x)
        return r

    def _indices(self, x: int) -> float:
        t, r = self.t, 0.0
        if self.pays:
            commun = self.pays & t.nommes[x]
            r += PAYS if commun - t.courants else 0 if commun or self.pays & t.media[x] else -CONFLIT / 3 if not t.nommes[x] else -CONFLIT
        elif t.nommes[x]:
            r -= CONFLIT / 3
        if self.nombres and (n := t.nombres(x)):
            r += NOMBRE if n & self.nombres else -NOMBRE
        return r

    @property
    def centre(self) -> numpy.ndarray:
        return _unis(self.somme)


def grouper(articles: list[dict], vecteurs, depeches: list[list[int]] | None = None) -> list[list[int]]:
    """Rend tous les articles, groupés par événement, du plus répandu au moins répandu ; dans un groupe, le plus proche du centre d'abord."""
    if not articles:
        return []
    tetes = depeches or doublons.grouper([{"titre": a["ti"], "site": a["s"], "l": a["l"], "pays": list(a.get("p") or ())} for a in articles])
    t = _Titres(articles, vecteurs, tetes)
    debut, j, c = _voisins(t)
    n, pris = len(tetes), numpy.zeros(len(tetes), bool)

    def autour(i: int, seuil: float) -> numpy.ndarray:
        k = slice(debut[i], debut[i + 1])
        return j[k][(c[k] >= seuil) & ~pris[j[k]]]

    def poids(i: int) -> int:
        return len({p for x in (i, *autour(i, VOISIN).tolist()) for p in t.media[x]})

    file = [(-poids(i), i) for i in range(n) if debut[i + 1] > debut[i]]
    heapq.heapify(file)
    groupes = []
    while file:
        p, i = heapq.heappop(file)
        if pris[i]:
            continue
        q = -poids(i)
        if file and q > file[0][0] and q > p:
            heapq.heappush(file, (q, i))
            continue
        m = [i, *autour(i, VOISIN).tolist()]
        for _ in range(TOURS):
            if len(m) < 2:
                break
            g = _Groupe(t, m)
            garde = g.tiennent(numpy.unique(numpy.concatenate([numpy.array([i]), *(autour(x, VOISIN) for x in m)])))
            stable, m = set(garde) == set(m), garde
            if stable:
                break
        if len(m) >= 2:
            pris[m] = True
            groupes.append(_Groupe(t, m))
    groupes = _reunir(t, groupes)
    r = []
    for g in groupes:
        s = t.v[g.m] @ g.centre
        r.append([k for x in numpy.argsort(-s) for k in tetes[g.m[x]]])
    r += [tetes[x] for x in range(n) if not pris[x]]
    return sorted(r, key=lambda g: (-len({articles[k]["de"] for k in g}), -len(g), g[0]))


def _reunir(t: _Titres, groupes: list[_Groupe]) -> list[_Groupe]:
    """Deux groupes dont les centres se confondent sont le même événement. Le petit rejoint le grand, une seule fois : jamais de chaîne."""
    if not groupes:
        return []
    ordre = sorted(range(len(groupes)), key=lambda k: -len({p for x in groupes[k].m for p in t.media[x]}))
    centres = numpy.stack([groupes[k].centre for k in ordre])
    chef, rejoint = {}, collections.defaultdict(list)
    for a in range(len(ordre)):
        if a in chef:
            continue
        s = centres[a + 1:] @ centres[a]
        for b in (numpy.flatnonzero(s >= FUSION) + a + 1).tolist():
            ga, gb = groupes[ordre[a]], groupes[ordre[b]]
            if b not in chef and (ga.pays & gb.pays or not (ga.pays and gb.pays)):
                chef[b] = a
                rejoint[a].append(b)
        chef[a] = a
    return [_Groupe(t, [x for k in (a, *rejoint[a]) for x in groupes[ordre[k]].m]) if rejoint[a] else groupes[ordre[a]] for a in range(len(ordre)) if chef[a] == a]


@functools.cache
def _regions() -> dict[str, str]:
    r = json.loads((RACINE / "referentiel/regions.json").read_text(encoding="utf-8"))["regions"]
    return {p: n for n, ps in r.items() for p in ps}


def _mots(titre: str) -> tuple[str, ...]:
    p = plier(titre)
    # Le chinois ou le thaï n'ont pas d'espaces : signe par signe.
    return tuple("".join(MOT.findall(p)) if COLLEES.search(p) else MOT.findall(p))


def comparables(groupe: list[int], articles: list[dict], combien: int = MONTRES) -> list[int]:
    """Les titres à mettre côte à côte : un par pays, d'un média reconnu, le plus de langues et de régions possible.

    Les pays dont parle l'événement passent devant : leur regard est celui qui diffère le plus. À égalité, le titre le plus proche du
    centre du groupe l'emporte."""
    nommes = collections.Counter(p for i in groupe for p in articles[i].get("p") or ())
    concernes = {p for p, k in nommes.most_common(3) if k * 5 >= len(groupe)}
    reste, vus = [], set()
    for rang, i in enumerate(groupe):
        a = articles[i]
        mots = (a["l"], _mots(a["ti"]))
        if a.get("r") and a.get("de") and COURT <= len(a["ti"]) <= LONG and mots not in vus:  # la même dépêche mot pour mot n'est pas un autre regard
            vus.add(mots)
            reste.append((rang / len(groupe), i))
    choisis, langues, regions = [], collections.Counter(), collections.Counter()
    while reste and len(choisis) < combien:
        def cout(x: tuple[float, int]) -> tuple[float, int]:
            a = articles[x[1]]
            return 2 * langues[a["l"]] + regions[_regions().get(a["de"])] - 2 * (a["de"] in concernes) + x[0], x[1]

        i = min(reste, key=cout)[1]
        choisis.append(i)
        langues[articles[i]["l"]] += 1
        regions[_regions().get(articles[i]["de"])] += 1
        reste = [x for x in reste if articles[x[1]]["de"] != articles[i]["de"]]
    return choisis


def _apprendre(v: numpy.ndarray, y: numpy.ndarray, frein: float = 3.0) -> tuple[numpy.ndarray, float]:
    """Une régression logistique, par la méthode de Newton : ce qui sépare une rubrique d'une nouvelle."""
    x, w = numpy.c_[v, numpy.ones(len(v))].astype(numpy.float64), numpy.zeros(v.shape[1] + 1)
    retenue = numpy.diag([frein] * v.shape[1] + [1e-6])
    for _ in range(12):
        q = 1 / (1 + numpy.exp(-x @ w))
        w -= numpy.linalg.solve(x.T @ (x * (q * (1 - q))[:, None]) + retenue, x.T @ (q - y) + retenue @ w)
    return w[:-1].astype(numpy.float32), float(w[-1])


def figer(source: pathlib.Path, cible: pathlib.Path, titres: list[dict]) -> None:
    """Huit bits, la moyenne de chaque langue sur de vraies journées, ce qui trahit une rubrique, une empreinte par fichier.

    Un titre porte « ti », « l », et « x » si l'on sait : 1 pour une rubrique, 0 pour une nouvelle."""
    import ctranslate2  # noqa: PLC0415 — la conversion demande aussi torch et transformers, absents des machines du site

    ctranslate2.converters.TransformersConverter(str(source)).convert(str(cible), quantization="int8", force=True)
    shutil.copy(source / "tokenizer.json", cible / "tokenizer.json")
    numpy.savez(cible / "langues.npz", **{"": numpy.zeros(1, numpy.float16)})
    numpy.savez(cible / "rubriques.npz", poids=numpy.zeros(1), biais=-9)
    sens, par = Sens(cible, max(4, (os.cpu_count() or 4) // 2)), collections.defaultdict(list)
    v = sens.bruts([a["ti"] for a in titres])
    for n, a in enumerate(titres):
        par[a["l"]].append(n)
    tout = v.mean(0)
    sens.moyennes = {l: (v[m].sum(0) + PEU * tout) / (len(m) + PEU) for l, m in par.items()} | {"": tout}
    numpy.savez(cible / "langues.npz", **{l: m.astype(numpy.float16) for l, m in sens.moyennes.items()})
    su = [n for n, a in enumerate(titres) if "x" in a]
    poids, biais = _apprendre(sens.centres(v, [a["l"] for a in titres])[su], numpy.array([titres[n]["x"] for n in su]))
    numpy.savez(cible / "rubriques.npz", poids=poids, biais=biais)
    empreintes = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(cible.iterdir()) if f.name != "empreintes.json"}
    (cible / "empreintes.json").write_text(json.dumps(empreintes, indent=1) + "\n", encoding="utf-8")


def principal() -> int:
    source, cible, titres = map(pathlib.Path, sys.argv[1:4])
    with gzip.open(titres, "rt", encoding="utf-8") as f:
        figer(source, cible, [json.loads(l) for l in f])
    print(sum(f.stat().st_size for f in cible.iterdir()) // 10**6, "Mo")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
