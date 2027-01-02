"""Quelques heures de presse, nettoyées : de quel pays vient chaque article, quels pays il nomme, quels sujets.

    python chaine/edition/tranche.py <sortie.jsonl.gz> <gal.jsonl.gz> [flux.jsonl.gz ...]

Une ligne par article d'un média connu, dont on sait la langue : « u » son adresse, « s » le média, « de » son pays, « r » s'il est reconnu, « l » sa langue,
« ti » son titre, « t » son heure, « k » ses sujets, « e » s'il vise un vote en France (silence.py). S'il nomme un autre pays : « p », pour chacun, ce qu'il faut au second juge,
et « x », le titre et son résumé. Le résumé s'arrête là : il ne sert qu'au tri.
À côté, « <sortie>.sources.json » : combien d'articles chaque source a donnés. Le journal ne montre que des nombres.
"""
import collections
import concurrent.futures
import functools
import gzip
import json
import pathlib
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "chaine"), str(RACINE / "chaine/tri")]
from edition import silence  # noqa: E402
from juge1 import Juge  # noqa: E402
from question import question, texte  # noqa: E402
from registre import Registre  # noqa: E402
from traduction import langue  # noqa: E402

LOT = 1500
SOURCES = {"gal": "gdelt"}  # le nom que le site connaît, quand le fichier en a un autre


@functools.lru_cache(1)
def _outils() -> tuple:
    noms = {p["code"]: p["noms"]["en"] for p in json.loads((RACINE / "referentiel/pays.json").read_text(encoding="utf-8"))["pays"]}
    try:
        from sujets.lexique import Lexique  # noqa: PLC0415 — le lexique des sujets peut manquer : le tri marche sans lui
        lexique = Lexique()
    except (ImportError, FileNotFoundError):
        lexique = None
    return Juge(), Registre(), noms, lexique


def lire(a: dict) -> dict | None:
    juge, registre, noms, lexique = _outils()
    m = registre.trouver(a["site"])
    if not m or not (l := langue.corriger(a["titre"], a["l"], m.langues, registre.langues_du_pays(m.pays))):
        return None
    x = {"u": a["u"], "s": m.domaine, "de": m.pays, "r": int(m.reconnu), "l": l, "ti": a["titre"], "t": a["t"]}
    if lexique and (k := lexique.sujets(a["titre"], l)):
        x["k"] = k
    vus = [v for v in juge.juger(a["titre"], a["resume"], l) if v.oui]
    if silence.vise(texte(a["titre"], a["resume"]), l, {m.pays, *(v.pays for v in vus)}):
        x["e"] = 1
    if p := {v.pays: [int(v.sur), question(noms[v.pays], v)] for v in vus if v.pays != m.pays}:
        x |= {"p": p, "x": texte(a["titre"], a["resume"])}
    return x


def _lot(articles: list[dict]) -> list[dict]:
    return [x for a in articles if (x := lire(a))]


def ouvrir(chemin: pathlib.Path):
    with gzip.open(chemin, "rt", encoding="utf-8") as f:
        yield from map(json.loads, f)


def ranger(chemin: pathlib.Path, lignes) -> int:
    """Écrit à côté, puis remplace : une coupure ne laisse jamais un demi-fichier."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    essai, n = chemin.with_name(chemin.name + ".partiel"), 0
    with gzip.open(essai, "wt", encoding="utf-8", newline="\n") as f:
        for n, x in enumerate(lignes, 1):  # noqa: B007
            f.write(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n")
    essai.replace(chemin)
    return n


def source(fichier: str) -> str:
    nom = pathlib.PurePath(fichier.replace("\\", "/")).name.split("-")[0].split(".")[0]
    return SOURCES.get(nom, nom)


def principal() -> int:
    vus, sources = {}, collections.Counter()
    for f in map(pathlib.Path, sys.argv[2:]):
        for a in ouvrir(f):
            # Le même article dans GDELT et dans un flux : on garde le premier.
            if a["u"] and a["u"] not in vus:
                vus[a["u"]] = a
                sources[source(f.name)] += 1
    articles = list(vus.values())
    with concurrent.futures.ProcessPoolExecutor() as ex:
        lignes = [x for r in ex.map(_lot, [articles[i:i + LOT] for i in range(0, len(articles), LOT)]) for x in r]
    ranger(pathlib.Path(sys.argv[1]), lignes)
    pathlib.Path(sys.argv[1] + ".sources.json").write_text(json.dumps({n: sources[n] for n in sorted({source(f) for f in sys.argv[2:]})}), encoding="utf-8")
    print(f"{len(articles)} articles {dict(sources)} ; {len(lignes)} de médias connus, {len({x['de'] for x in lignes})} pays ; {sum(len(x.get('p', ())) for x in lignes)} fois un autre pays est nommé")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
