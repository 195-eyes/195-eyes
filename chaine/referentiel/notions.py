"""Prend dans Wikidata les notions connues d'au moins 25 langues, leurs familles, leurs pays et leurs noms en soixante langues.

    python chaine/referentiel/notions.py

La copie de QLever répond aux grandes questions que le service de Wikidata refuse. Wikidata est dans le domaine public (CC0).
Les réponses restent hors du dépôt (variable NOTIONS_BRUT, sinon le dossier de travail local) ; une réponse gardée n'est pas redemandée.
"""
import os
import pathlib
import re
import sys
import time
import urllib.parse
from collections.abc import Iterator

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "chaine"))
import reseau  # noqa: E402

BRUT = pathlib.Path(os.environ.get("NOTIONS_BRUT") or pathlib.Path(os.environ.get("LOCALAPPDATA", pathlib.Path.home() / ".cache")) / "195-eyes/etat/sujets")
QLEVER = "https://qlever.dev/api/wikidata"
PREFIXES = ("PREFIX wikibase: <http://wikiba.se/ontology#> PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wd: <http://www.wikidata.org/entity/> "
            "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX skos: <http://www.w3.org/2004/02/skos/core#> ")
CONNUE = "?x wikibase:sitelinks ?s . FILTER(?s >= 25) "
LANGUES = ("en fr es pt ar de ru it tr zh id nl pl uk ja ko fa sr hr bs ro el hu cs sv da fi nb sk sl bg mk sq lt lv et he hi bn ta te ml mr gu kn pa ur ne si th my km lo ms vi az hy ka kk ky uz "
           "mn ca gl eu is sw af am so mt").split()
FAMILLES = {
    "personne": "Q5", "mer": "Q165", "golfe": "Q1322134", "detroit": "Q37901", "ocean": "Q9430", "baie": "Q39594", "bras-de-mer": "Q1210950", "courant": "Q180592", "espece": "Q16521",
    "maladie": "Q12136", "race": "Q38829", "region": "Q56061", "lieu-habite": "Q486972", "ecole": "Q2385804", "club": "Q847017", "stade": "Q483110", "aeroport": "Q1248784", "rue": "Q79007",
    "ile": "Q23442", "montagne": "Q8502", "chaine": "Q46831", "cours-eau": "Q355304", "lac": "Q23397", "oeuvre": "Q17537576", "entreprise": "Q4830453", "organisation": "Q43229",
    "evenement": "Q1656682", "concept": "Q151885", "maladie-epidemie": "Q3241045", "sport": "Q349", "produit": "Q2424752", "ambassade": "Q3917681", "pays-ancien": "Q3024240", "prenom": "Q202444",
    "wikimedia": "Q17379835", "date": "Q205892", "nombre": "Q11563", "langue": "Q34770", "peuple": "Q41710", "religion": "Q9174", "arme": "Q728", "vehicule": "Q42889", "loi": "Q820655",
    "prix": "Q618779", "competition": "Q13406554", "guerre": "Q198", "parti": "Q7278",
}


def questions() -> dict[str, str]:
    r = {"fiches": f"SELECT ?x ?s WHERE {{ {CONNUE}}}", "pays-de": f"SELECT ?x ?p WHERE {{ {CONNUE}?x wdt:P17 ?p }}", "nationalite": f"SELECT ?x ?p WHERE {{ {CONNUE}?x wdt:P27 ?p }}"}
    r |= {f"famille-{n}": f"SELECT DISTINCT ?x WHERE {{ {CONNUE}?x wdt:P31/wdt:P279* wd:{q} }}" for n, q in FAMILLES.items()}
    r |= {f"nom-{l}": f'SELECT ?x ?l WHERE {{ {CONNUE}?x rdfs:label ?l . FILTER(LANG(?l) = "{l}") }}' for l in LANGUES}
    return r | {f"autre-{l}": f'SELECT ?x ?l WHERE {{ {CONNUE}?x skos:altLabel ?l . FILTER(LANG(?l) = "{l}") }}' for l in LANGUES}


def prendre(nom: str, question: str) -> None:
    f = BRUT / f"{nom}.tsv"
    if f.exists():
        return
    corps = urllib.parse.urlencode({"query": PREFIXES + question}).encode()
    for essai in range(8):
        try:
            contenu, _ = reseau.lire(QLEVER, 80 * 1024 * 1024, delai=100, essais=1, donnees=corps, entetes={"Accept": "text/tab-separated-values"})
            break
        except reseau.Refus:
            if essai == 7:
                raise
            time.sleep(30 * (essai + 1))
    BRUT.mkdir(parents=True, exist_ok=True)
    f.with_suffix(".neuf").write_bytes(contenu)
    f.with_suffix(".neuf").replace(f)
    print(nom, contenu.count(b"\n"), flush=True)
    time.sleep(6)


def _valeur(x: str) -> str:
    if x.startswith("<"):
        return x.rsplit("/", 1)[-1][:-1]
    m = re.match(r'"(.*)"(?:@[\w-]+|\^\^.*)?$', x, re.S)
    return m[1].replace('\\"', '"').replace("\\\\", "\\") if m else x


def lignes(nom: str) -> Iterator[list[str]]:
    f = BRUT / f"{nom}.tsv"
    if not f.exists():
        print(f"il manque {nom}", file=sys.stderr)
        return
    with f.open(encoding="utf-8") as g:
        next(g)
        for l in g:
            yield [_valeur(x) for x in l.rstrip("\n").split("\t")]


def principal() -> int:
    for nom, question in questions().items():
        prendre(nom, question)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
