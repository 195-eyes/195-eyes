"""Les agences de presse dont notre registre ne connaît pas le propriétaire : ce que Wikidata dit de leur statut.

    python chaine/referentiel/agences.py

Écrit `referentiel/agences.json`. La règle est la même pour toutes, sans choix politique : une agence dont personne ne dit à qui elle est
peut appartenir à une partie d'un conflit. Ses articles comptent, ses titres ne se montrent pas (registre.py).
"""
import json
import pathlib
import re
import urllib.parse
import urllib.request

REFERENTIEL = pathlib.Path(__file__).resolve().parents[2] / "referentiel"
AGENT = "195EyesBot/1.0 (+https://195-eyes.com/robot)"
QUESTION = """SELECT DISTINCT ?u ?m ?p ?o ?ol WHERE { ?m wdt:P31/wdt:P279* wd:Q192283 ; wdt:P856 ?u . VALUES ?p { wdt:P127 wdt:P749 wdt:P1454 wdt:P137 }
 ?m ?p ?o . ?o rdfs:label ?ol . FILTER(LANG(?ol) = "en") }"""
ETAT = "Q270791"  # entreprise d'État
MUET = re.compile(r"company|news agency|limited", re.I)


def ranger(medias: list[dict], lignes: list[tuple[str, str, str, str, str]]) -> dict:
    """`lignes` : adresse, objet, propriété, valeur, nom de la valeur. « Société anonyme » ne dit pas à qui elle est ; « coopérative », si."""
    sans = {m["domaine"] for m in medias if m.get("type") == "agence" and not m.get("etat") and not m.get("groupe")}
    r = {}
    for u, objet, p, valeur, nom in sorted(lignes):
        d = re.sub(r"^www\.", "", urllib.parse.urlsplit(u).hostname or "")
        if d in sans and not (p == "P1454" and MUET.search(nom)):
            x = r.setdefault(d, {"source": f"Wikidata, {objet}, {p}", "statut": "connu"})
            if valeur == ETAT:
                x.update(source=f"Wikidata, {objet}, {p}", statut="entreprise d'État")
    return r


if __name__ == "__main__":
    d = urllib.request.Request("https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": QUESTION, "format": "json"}), headers={"User-Agent": AGENT})
    with urllib.request.urlopen(d, timeout=90) as f:
        trouve = json.load(f)["results"]["bindings"]
    bout = lambda b, k: b[k]["value"].rsplit("/", 1)[-1]  # noqa: E731
    r = ranger(json.loads((REFERENTIEL / "medias.json").read_text(encoding="utf-8")), [(b["u"]["value"], bout(b, "m"), bout(b, "p"), bout(b, "o"), b["ol"]["value"]) for b in trouve])
    (REFERENTIEL / "agences.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(r), "agences au statut connu, dont", sum(x["statut"] != "connu" for x in r.values()), "à un État")
