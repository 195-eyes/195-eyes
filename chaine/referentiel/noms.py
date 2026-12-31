"""Fabrique referentiel/noms/XX.json : comment un pays est nommé dans toutes les langues lues.

Source : Wikidata (domaine public). Pour chaque pays et territoire : ses noms, ses habitants, sa
capitale, ses régions, ses grandes villes, ses institutions et ses dirigeants en fonction. Les réponses
sont gardées hors du dépôt, pour ne jamais demander deux fois la même chose le même jour.

    python chaine/referentiel/noms.py <dossier de cache> [codes]
"""
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

RACINE = pathlib.Path(__file__).resolve().parents[2]
AGENT = "195EyesBot/1.0 (https://195-eyes.com/robot; contact@195-eyes.com)"
# Les langues que GDELT lit vraiment, plus celles des pays peu couverts.
LANGUES = """en es zh pt de it fr ru ar tr el nl vi ja ko sq da ro uk sr pl et id hr bg sv fi cs hu sk sl lt lv no nb he fa hi bn ta te
ml mr gu kn pa ur ne si th my km lo ms tl az hy ka kk ky uz tg tk mn be mk bs is ga cy eu ca gl mt sw am so ti om ha yo ig zu xh st tn
sn rw rn mg af ht ps ku ckb sd dv dz bo ug tt eo lb fo kl qu ay gn sm to fj mi zh-hans zh-hant pt-br""".split()
# Là où le code du pays mène à plusieurs fiches, celle que nous voulons dire.
FICHES = {"PS": "Q219060", "VA": "Q237", "NL": "Q55", "DK": "Q35", "CN": "Q148", "TW": "Q865", "XK": "Q1246", "EH": "Q6250"}
LIENS = {"P36": "capitale", "P150": "region", "P35": "dirigeant", "P6": "dirigeant", "P194": "institution",
         "P208": "institution", "P209": "institution", "P1304": "institution"}
# Ville, grande ville, ville d'un million d'habitants, bourg, capitale, commune, métropole.
TYPES = "Q1549591 Q515 Q1637706 Q3957 Q5119 Q1093829 Q748149 Q747074 Q262166 Q42744322 Q2074737 Q3184121 Q15284 Q484170 Q494721 Q200250 Q208511".split()
SORTES = ("nom", "variante", "habitant", "capitale", "region", "ville", "institution", "dirigeant")

VILLES = """SELECT ?c ?p ?h WHERE {{ ?c wdt:P31 wd:{type} ; wdt:P1082 ?h ; wdt:P17 ?p . FILTER(?h > {mini}) }}"""


def lire(url: str, donnees: dict | None = None) -> dict:
    corps = urllib.parse.urlencode(donnees).encode() if donnees else None
    for essai in range(5):
        time.sleep(1)  # une demande par seconde, au plus
        try:
            r = urllib.request.Request(url, data=corps, headers={"user-agent": AGENT, "accept": "application/sparql-results+json, application/json"})  # noqa: S310
            with urllib.request.urlopen(r, timeout=45) as f:  # noqa: S310
                return json.load(f)
        except (OSError, ValueError) as e:
            attente = str((getattr(e, "headers", None) or {}).get("retry-after", ""))
            print(f"  nouvel essai ({type(e).__name__})", flush=True)
            time.sleep(min(int(attente), 60) if attente.isdigit() else 3 * 2**essai)
    raise RuntimeError("Wikidata ne répond pas")


def requete(texte: str) -> list[dict]:
    r = lire("https://query.wikidata.org/sparql", {"query": texte})
    return [{k: v["value"].rsplit("/", 1)[-1] for k, v in b.items()} for b in r["results"]["bindings"]]


def fiches(ids: list[str], quoi: str, cache: pathlib.Path, lot: int) -> dict[str, dict]:
    f = cache / f"fiches-{quoi.replace('|', '-')}.json"
    garde = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    manque = [i for i in dict.fromkeys(ids) if i not in garde]
    for n in range(0, len(manque), lot):
        d = lire("https://www.wikidata.org/w/api.php", {
            "action": "wbgetentities", "format": "json", "props": quoi, "ids": "|".join(manque[n:n + lot])})
        if "entities" not in d:
            raise RuntimeError(f"Wikidata refuse : {d.get('error', {}).get('code')}")
        for i, e in d["entities"].items():
            garde[i] = {
                "nom": {k: v["value"] for k, v in e.get("labels", {}).items() if k in LANGUES},
                "variante": {k: [x["value"] for x in v] for k, v in e.get("aliases", {}).items() if k in LANGUES},
                "habitant": [(v["language"], v["text"]) for v in valeurs(e, "P1549") if v["language"] in LANGUES],
                "liens": {p: [v["id"] for v in valeurs(e, p)] for p in LIENS},
            }
        f.write_text(json.dumps(garde, ensure_ascii=False), encoding="utf-8")
        print(f"  {quoi} : {min(n + lot, len(manque))} sur {len(manque)}", flush=True)
    return garde


def valeurs(fiche: dict, propriete: str) -> list[dict]:
    """Les valeurs en vigueur : ni périmées, ni terminées ; la préférée seule s'il y en a une."""
    tout = [c for c in fiche.get("claims", {}).get(propriete, []) if c["rank"] != "deprecated" and "datavalue" in c["mainsnak"]]
    if propriete != "P1549":
        tout = [c for c in tout if "P582" not in c.get("qualifiers", {})]
        tout = [c for c in tout if c["rank"] == "preferred"] or tout
    return [c["mainsnak"]["datavalue"]["value"] for c in tout]


def plus_grandes(cache: pathlib.Path) -> dict[str, list[str]]:
    """Pour chaque fiche de pays, ses trente plus grandes villes."""
    f = cache / "villes.json"
    if not f.exists():
        habitants: dict[tuple[str, str], float] = {}
        for t in TYPES:
            for b in requete(VILLES.format(type=t, mini=5000)):
                k = (b["p"], b["c"])
                habitants[k] = max(habitants.get(k, 0), float(b["h"]))
            print(f"  villes, type {t} : {len(habitants)}", flush=True)
        par: dict[str, list[str]] = {}
        for (p, c), _ in sorted(habitants.items(), key=lambda x: -x[1]):
            par.setdefault(p, []).append(c)
        f.write_text(json.dumps({p: v[:30] for p, v in par.items()}), encoding="utf-8")
    return json.loads(f.read_text(encoding="utf-8"))


def principal() -> int:
    cache = pathlib.Path(sys.argv[1])
    cache.mkdir(parents=True, exist_ok=True)
    pays = {p["code"]: p for p in json.loads((RACINE / "referentiel/pays.json").read_text(encoding="utf-8"))["pays"]}
    codes = sys.argv[2:] or list(pays)
    f = cache / "identifiants.json"
    if not f.exists():
        f.write_text(json.dumps({b["iso"]: b["p"] for b in requete("SELECT ?iso ?p WHERE { ?p wdt:P297 ?iso }")} | FICHES), encoding="utf-8")
    ids = json.loads(f.read_text(encoding="utf-8"))
    base = fiches([ids[c] for c in codes], "labels|aliases|claims", cache, 10)
    villes = plus_grandes(cache)
    autres = [i for c in codes for i in villes.get(ids[c], []) + [x for v in base[ids[c]]["liens"].values() for x in v]]
    lies = fiches(autres, "labels|aliases", cache, 50)
    sortie = RACINE / "referentiel/noms"
    sortie.mkdir(exist_ok=True)
    for c in codes:
        b = base[ids[c]]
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
        for sorte, qs in [("ville", villes.get(ids[c], []))] + [(LIENS[p], v) for p, v in b["liens"].items()]:
            for q in qs:
                for l, t in lies[q]["nom"].items():
                    poser(sorte, l, t)
        propre = {"code": c, "fiche": ids[c], **{s: {l: sorted(v) for l, v in sorted(m.items())} for s, m in r.items()}}
        (sortie / f"{c}.json").write_text(json.dumps(propre, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(codes)} dossiers de noms écrits")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
