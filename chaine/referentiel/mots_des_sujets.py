"""Fabrique le lexique des sujets : referentiel/sujets.json (leurs noms dans les six langues) et sujets-mots.json (les mots qui les trouvent).

    python chaine/referentiel/mots_des_sujets.py <dossier de travail>

Le dossier de travail reste hors du dépôt : il contient ce que quatre journées de presse ont appris. « notions.json » : les notions de
Wikidata vues dans les titres ; « sujets-1.tsv » : les notions communes choisies une par une ; « verifie.jsonl » : pour chaque mot, la réponse
d'un modèle sur six vrais titres au plus, « ce mot a-t-il ici ce sens ? ». Un mot entre s'il a ce sens au moins cinq fois sur six.
« ordinaire.json » : la part des articles qui parlent de chaque sujet un jour ordinaire, pour voir ce qui sort de l'ordinaire.
"""
import collections
import json
import pathlib
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "chaine"), str(RACINE / "chaine/tri"), str(RACINE / "chaine/referentiel")]
import notions  # noqa: E402
from sujets.lexique import cle  # noqa: E402

SITE = ("fr", "en", "es", "pt", "ar", "de")
PART, PEU = 0.8, 3
PROPRES = {"personne", "club", "stade", "oeuvre", "entreprise", "region", "lieu-habite", "ile", "lac", "cours-eau", "montagne", "chaine", "mer", "ocean", "golfe", "detroit", "baie", "aeroport", "ecole", "parti", "pays-ancien"}
# Des notions dont Wikidata mêle la famille à celle des œuvres ou des entreprises : elles restent des mots ordinaires.
AJOUTS = {"Q2736": "sport", "Q5377": "sport", "Q32112": "sport", "Q5369": "sport", "Q718": "sport", "Q5375": "sport", "Q1968": "sport", "Q131723": "economie", "Q276": "evenement", "Q458": "organisation", "Q7817": "organisation",
          "Q7164": "organisation", "Q17884": "societe"}
# Des mots justes sur leurs six titres, et pourtant dangereux : ils veulent dire autre chose dans beaucoup d'autres.
REFUS = {"ru": "атак стал сво", "en": "snow bill stock draft holiday fired congress house", "ro": "pest cere", "tr": "burs", "de": "fahr", "fr": "the", "it": "the", "es": "papa"}
# Les grands sujets : ils ont leur page et leur flux même un jour où l'on en parle peu.
GRANDS = ("Q35865 Q125928 Q11660 Q177626 Q198 Q134808 Q7944 Q12739 Q12802 Q40231 Q366 Q49389 Q169950 Q8068 Q4071928 Q12705 Q897 Q458 Q1065 Q7184 Q7817 Q5389 Q208383 Q19809 Q2736 Q484000 Q601401 Q49776 Q12078 Q8434 Q7283 "
          "Q11451 Q8161 Q8458 Q121359").split()


def part(reponses: str) -> float:
    return reponses.count("y") / len(reponses) if reponses else 0.0


def principal() -> int:
    travail = pathlib.Path(sys.argv[1])
    connues = json.loads((travail / "notions.json").read_text(encoding="utf-8"))
    groupes, vers = {}, {}
    for l in (travail / "sujets-1.tsv").read_text(encoding="utf-8").splitlines():
        q, groupe, pareil = (l.split("\t") + ["", ""])[:3]
        groupes[q] = groupe
        if pareil:
            vers[q] = pareil
    groupes |= AJOUTS
    pays = {x["fiche"] for x in json.loads((RACINE / "referentiel/fiches.json").read_text(encoding="utf-8")).values()}
    mots: dict[str, dict[str, str]] = collections.defaultdict(dict)
    refuses: dict[str, set[str]] = collections.defaultdict(set)
    for l in (travail / "verifie.jsonl").read_text(encoding="utf-8").splitlines():
        langue, mot, q, _, reponses = json.loads(l)
        q = vers.get(q, q)
        familles = set(connues[q]["fam"]) if q in connues else set()
        bon = part(reponses) >= PART and (len(reponses) >= PEU or part(reponses) == 1 and len(mot) >= 6)
        if bon and q not in pays and mot not in REFUS.get(langue, "").split() and not (langue == "vi" and " " not in mot) and (q in groupes or familles & PROPRES):
            mots[langue][mot] = q
        else:
            refuses[langue].add(mot)
    vus = collections.Counter(q for ms in mots.values() for q in set(ms.values()))
    noms: dict[str, dict[str, str]] = collections.defaultdict(dict)
    autres: dict[str, dict[str, list[str]]] = collections.defaultdict(lambda: collections.defaultdict(list))
    for l in SITE:
        for q, nom in notions.lignes(f"nom-{l}"):
            if q in vus:
                noms[q][l] = nom
        for q, nom in notions.lignes(f"autre-{l}"):
            if q in vus and mots[l].get(cle(nom, l)) == q and len(nom) <= 60:
                autres[q][l].append(nom)
    # Un sujet a un nom dans les six langues. Un nom propre qu'une seule langue emploie n'est pas un sujet du monde.
    gardes = {q for q, n in vus.items() if len(noms[q]) == len(SITE) and (q in groupes or n >= 2)}
    ordinaire = json.loads(f.read_text(encoding="utf-8")) if (f := travail / "ordinaire.json").exists() else {}
    fiches = {}
    for q in sorted(gardes, key=lambda q: int(q[1:])):
        fiches[q] = {"noms": {l: noms[q][l] for l in SITE}} | ({"mots": {l: sorted(set(x))[:8] for l, x in autres[q].items()}} if autres[q] else {}) | ({"groupe": groupes[q]} if q in groupes else {"propre": 1}) | ({"grand": 1} if q in GRANDS else {}) | ({"part": ordinaire[q]} if ordinaire.get(q) else {})
    range_ = {}
    for l, ms in sorted(mots.items()):
        bons = {m: q for m, q in ms.items() if q in gardes}
        # Une expression plus longue qui n'est pas un sujet arrête la recherche : sans elle, « New York Times » donnerait New York.
        seuls = {tuple(m.split()) for m in bons}
        longues = set(refuses[l]) | {m for m, q in ms.items() if q not in gardes}
        if (f := travail / f"compte-{l}.tsv").exists():
            longues |= {x.split("\t", 1)[0] for x in f.read_text(encoding="utf-8").splitlines()}
        for m in longues - bons.keys():
            s = m.split()
            if len(s) > 1 and any(tuple(s[i:j]) in seuls for i in range(len(s)) for j in range(i + 1, len(s) + 1)):
                bons[m] = ""
        range_[l] = dict(sorted(bons.items()))
    dit = {"source": "Wikidata, domaine public (CC0), pris le 31 décembre 2026. Chaque mot a été essayé sur de vrais titres de presse."}
    sortie = RACINE / "referentiel"
    (sortie / "sujets.json").write_text('{\n "source": ' + json.dumps(dit["source"], ensure_ascii=False) + ',\n "sujets": {\n' + ",\n".join(f"  {json.dumps(q)}: {json.dumps(x, ensure_ascii=False)}" for q, x in fiches.items()) + "\n }\n}\n", encoding="utf-8", newline="\n")
    (sortie / "sujets-mots.json").write_text("{\n" + ",\n".join(f" {json.dumps(l)}: {json.dumps(ms, ensure_ascii=False, separators=(',', ':'))}" for l, ms in range_.items() if ms) + "\n}\n", encoding="utf-8", newline="\n")
    print(f"{len(fiches)} sujets, dont {sum('groupe' in x for x in fiches.values())} communs ; {sum(bool(q) for ms in range_.values() for q in ms.values())} mots en {len(range_)} langues ; "
          f"{sum(not q for ms in range_.values() for q in ms.values())} expressions qui arrêtent ; grands absents : {' '.join(q for q in GRANDS if q not in fiches) or 'aucun'}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
