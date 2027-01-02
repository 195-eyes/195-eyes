"""Fabrique referentiel/noms/XX.json : comment un pays est nommé dans toutes les langues lues.

Source : Wikidata (domaine public). Pour chaque pays et territoire : ses noms, ses habitants, sa
capitale, ses régions, ses grandes villes, ses institutions et ses dirigeants en fonction. Les réponses
sont gardées hors du dépôt. Les fiches à lire sont dans referentiel/fiches.json : on passe par la seule adresse que
le robots.txt de Wikidata ouvre aux robots, Special:EntityData, une fiche par seconde. Les fiches des pays sont relues
chaque semaine, car un dirigeant change ; les autres noms ne changent presque jamais.

    python chaine/referentiel/noms.py <dossier de cache> [codes]
"""
import json
import pathlib
import sys
import time

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "chaine"))
import reseau  # noqa: E402

# Les langues que GDELT lit vraiment, plus celles des pays peu couverts.
LANGUES = """en es zh pt de it fr ru ar tr el nl vi ja ko sq da ro uk sr pl et id hr bg sv fi cs hu sk sl lt lv no nb he fa hi bn ta te
ml mr gu kn pa ur ne si th my km lo ms tl az hy ka kk ky uz tg tk mn be mk bs is ga cy eu ca gl mt sw am so ti om ha yo ig zu xh st tn
sn rw rn mg af ht ps ku ckb sd dv dz bo ug tt eo lb fo kl qu ay gn sm to fj mi zh-hans zh-hant pt-br""".split()
# Wikidata range sous « mul » un nom écrit pareil partout, et l'enlève de chaque langue : il vaut pour celles qui s'écrivent en lettres latines.
LATINES = frozenset("""en es pt de it fr nl vi tr sq da ro pl et id hr sv fi cs hu sk sl lt lv no nb tl bs is ga cy eu ca gl mt sw so om ha yo ig zu xh st tn
sn rw rn mg af ht eo lb fo kl qu ay gn sm to fj mi""".split())
LIENS = {"P36": "capitale", "P150": "region", "P35": "dirigeant", "P6": "dirigeant", "P194": "institution",
         "P208": "institution", "P209": "institution", "P1304": "institution"}
SEMAINE, AN = 7 * 86400, 365 * 86400
SORTES = ("nom", "variante", "habitant", "capitale", "region", "ville", "institution", "dirigeant")


def etiquettes(e: dict) -> dict[str, str]:
    tout = {l: v["value"] for l, v in dict(e.get("labels") or {}).items()}
    return {**(dict.fromkeys(LATINES, tout["mul"]) if "mul" in tout else {}), **{l: t for l, t in tout.items() if l in LANGUES}}


def fiches(ids: list[str], cache: pathlib.Path, age: int) -> dict[str, dict]:
    """Les fiches demandées, relues seulement si la copie gardée est plus vieille que « age » secondes."""
    f = cache / "fiches.json"
    garde = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    manque = [i for i in dict.fromkeys(ids) if time.time() - garde.get(i, {}).get("lu", 0) > age]
    for n, i in enumerate(manque, 1):
        contenu, _ = reseau.lire(f"https://www.wikidata.org/wiki/Special:EntityData/{i}.json")
        (e,) = json.loads(contenu)["entities"].values()  # une fiche fusionnée revient sous son nouveau numéro
        garde[i] = {
            "nom": etiquettes(e),
            "variante": {k: [x["value"] for x in v] for k, v in e.get("aliases", {}).items() if k in LANGUES},
            "habitant": [(v["language"], v["text"]) for v in valeurs(e, "P1549") if v["language"] in LANGUES],
            "liens": {p: [v["id"] for v in valeurs(e, p)] for p in LIENS},
            "lu": int(time.time()),
        }
        if n % 50 == 0 or n == len(manque):
            f.write_text(json.dumps(garde, ensure_ascii=False), encoding="utf-8")
            print(f"  {n} fiches sur {len(manque)}", flush=True)
    return garde


def valeurs(fiche: dict, propriete: str) -> list[dict]:
    """Les valeurs en vigueur : ni périmées, ni terminées ; la préférée seule s'il y en a une."""
    tout = [c for c in dict(fiche.get("claims") or {}).get(propriete, []) if c["rank"] != "deprecated" and "datavalue" in c["mainsnak"]]
    if propriete != "P1549":
        tout = [c for c in tout if "P582" not in c.get("qualifiers", {})]
        tout = [c for c in tout if c["rank"] == "preferred"] or tout
    return [c["mainsnak"]["datavalue"]["value"] for c in tout]


def principal() -> int:
    cache = pathlib.Path(sys.argv[1])
    cache.mkdir(parents=True, exist_ok=True)
    pays = {p["code"]: p for p in json.loads((RACINE / "referentiel/pays.json").read_text(encoding="utf-8"))["pays"]}
    codes = sys.argv[2:] or list(pays)
    ids = json.loads((RACINE / "referentiel/fiches.json").read_text(encoding="utf-8"))
    base = fiches([ids[c]["fiche"] for c in codes], cache, SEMAINE)
    autres = [i for c in codes for i in ids[c]["villes"] + [x for v in base[ids[c]["fiche"]]["liens"].values() for x in v]]
    lies = fiches(autres, cache, AN)
    sortie = RACINE / "referentiel/noms"
    sortie.mkdir(exist_ok=True)
    for c in codes:
        b = base[ids[c]["fiche"]]
        r: dict[str, dict[str, set]] = {s: {} for s in SORTES}

        def poser(sorte: str, langue: str, texte: str) -> None:
            t = " ".join(texte.split())
            if len(t) > 1 and not t.isdigit():
                r[sorte].setdefault(langue.split("-")[0], set()).add(t)

        for l, t in b["nom"].items():
            poser("nom", l, t)
        for l, m in b["variante"].items():
            for t in m:
                poser("variante", l, t)
        for l, t in b["habitant"]:
            poser("habitant", l, t)
        for sorte, qs in [("ville", ids[c]["villes"])] + [(LIENS[p], v) for p, v in b["liens"].items()]:
            for q in qs:
                for l, t in lies[q]["nom"].items():
                    poser(sorte, l, t)
        propre = {"code": c, "fiche": ids[c]["fiche"], **{s: {l: sorted(v) for l, v in sorted(m.items())} for s, m in r.items()}}
        (sortie / f"{c}.json").write_text(json.dumps(propre, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(codes)} dossiers de noms écrits")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
