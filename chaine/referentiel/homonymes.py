"""Fabrique referentiel/homonymes.json : des noms qui contiennent celui d'un pays et parlent d'autre chose.

« Golfe d'Oman », « Michael Jordan », « l'État du Niger » au Nigeria, « l'encéphalite japonaise » : sans eux, le premier
juge y voit Oman, la Jordanie, le Niger et le Japon. Les noms viennent de Wikidata (domaine public), dans soixante langues ;
la règle, elle, est écrite ici, famille par famille.

    python chaine/referentiel/homonymes.py [--voir N]

Les réponses de Wikidata restent hors du dépôt (voir notions.py).
"""
import collections
import concurrent.futures
import functools
import json
import pathlib
import random
import re
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "chaine/referentiel"), str(RACINE / "chaine/tri")]
import notions  # noqa: E402
from juge1 import COLLEES, Juge, formule  # noqa: E402

# Une mer n'est pas le pays qui lui donne son nom, même quand elle le borde.
EAUX = ("mer", "golfe", "detroit", "ocean", "bras-de-mer", "courant")
# « L'Aigle de Bonelli » n'est pas une personne, « l'encéphalite japonaise » n'est pas le Japon.
VIVANT = ("espece", "race", "maladie")
# Une région, une école ou un club d'un autre pays : « New Mexico », « American University of Beirut », « Club América ».
LIEUX = ("region", "lieu-habite", "ecole", "club", "stade", "aeroport", "rue", "ile", "montagne", "chaine", "cours-eau", "lac", "baie")
CONNUES = 40  # une personne, ou un lieu, dont quarante langues parlent
# « South Lebanon » et « Indian Village » sont aussi des lieux aux États-Unis : dans la presse, c'est le Liban et l'Inde.
VAGUES = frozenset("""north south east west northern southern eastern western central upper lower new old great mount city town village head point camp territory island islands
state province coast border river valley port bay beach capital ciudad norte sur este oeste sul leste monte pueblo cidade vila nord sud est ouest mont ville cite village citta stadt dorf
berg norden suden osten westen nord sud ost west noord zuid oost stad dorp norra sodra ostra vastra miasto wies polnocny poludniowy северный южный восточный западный город село
север юг восток запад شمال جنوب شرق غرب مدينة جبل of the de la le les el los las do da der die das del di""".split())
ORIENTS = frozenset("东東西南北中上下大小新")
DE = re.compile(r"(^|\s)(of|de|du|des|d|del|della|di|do|da|von|van|der|av|af|al|al-)(\s(the|la|le|las|los|der|den|het))?\s?$")
# Un produit porte le nom du pays qui le fait et le vend : « 印度香米 », le riz basmati, reste une affaire de l'Inde.
SAUF = re.compile("covid|corona|香米|bas[mu]ati")
# Qui possède quoi y est disputé : le nom seul ne tranche rien, et on n'écarte personne.
DISPUTES = {frozenset(x) for x in (("RU", "UA"), ("IL", "PS"), ("CN", "TW"), ("RS", "XK"), ("MA", "EH"), ("CY", "TR"), ("GE", "RU"), ("AR", "FK"), ("KP", "KR"), ("IL", "SY"), ("AM", "AZ"), ("IN", "PK"), ("CN", "HK"), ("CN", "MO"))}
# Wikidata range souvent une île au pays dont elle dépend : pour nous, Tinian est aux Mariannes du Nord, pas aux États-Unis.
DEPEND = {"US": "AS GU MP PR VI", "FR": "BL GF GP MF MQ NC PF PM RE WF YT", "GB": "AI BM FK GG GI IM JE KY MS SH TC VG", "NL": "AW BQ CW SX", "DK": "FO GL", "CN": "HK MO", "AU": "CC CX NF", "NZ": "CK NU TK", "FI": "AX", "NO": "SJ"}
GARDES = {"TW"}  # le détroit de Taïwan : c'est bien de Taïwan qu'on parle


def pays_de(fichier: str, codes: dict[str, str]) -> dict[str, set]:
    r = collections.defaultdict(set)
    for x, p in notions.lignes(fichier):
        r[x].add(codes.get(p))
    return r


@functools.lru_cache(1)
def _savoir() -> tuple:
    codes = {x["fiche"]: c for c, x in json.loads((RACINE / "referentiel/fiches.json").read_text(encoding="utf-8")).items()}
    famille = {n: {x for x, *_ in notions.lignes(f"famille-{n}")} for n in ("personne", "pays-ancien", *EAUX, *VIVANT, *LIEUX)}
    sites = {x: int(n) for x, n in notions.lignes("fiches")}
    juge = Juge(homonymes=False)  # sinon, il ne verrait plus les pays que le fichier d'avant lui cache
    for n in LIEUX:
        famille[n] = famille[n] - famille["pays-ancien"]
    personnes = {x for x in famille["personne"] if sites.get(x, 0) >= CONNUES}
    eaux, vivant, lieux = (set().union(*(famille[n] for n in ns)) for ns in (EAUX, VIVANT, LIEUX))
    return personnes, eaux, vivant, {x for x in lieux if sites.get(x, 0) >= CONNUES}, pays_de("pays-de", codes), pays_de("nationalite", codes), juge


def trop_vague(regle: str, langue: str, f: str, colle: bool, indices: list) -> bool:
    """Ce nom avalerait aussi de vrais titres sur le pays qu'il contient."""
    i = max(indices, key=lambda i: i.fin - i.debut)
    avant, apres = f[:i.debut], f[i.fin:]
    if SAUF.search(f):
        return True
    if colle:
        # Sans espaces, un seul signe de plus est souvent le début du mot suivant : « 伊朗日 » avalait « 伊朗日前宣布 » (l'Iran a annoncé).
        reste = (avant + apres).replace(" ", "")
        court = 2 if re.search("[\u3040-\u30ff\u3400-\u9fff]", f) else 5
        return len(reste) < court or 0 < len(apres) < court or set(reste) <= ORIENTS | {"海"}  # « 中国南海 » : la Chine et sa mer du Sud
    if langue == "vi" and len((avant + " " + apres).split()) < 2:
        return True  # sans ses accents, le crabe (« cua ») se confond avec « de » (« của »)
    if regle == "personne" and DE.search(avant):
        return True  # une reine « of the Netherlands » fait l'actualité des Pays-Bas
    return regle == "lieu" and set((avant + " " + apres).split()) <= VAGUES


def une_langue(langue: str) -> tuple[str, set[str], list]:
    personnes, eaux, vivant, lieux, ou, nationalite, juge = _savoir()
    noms, exemples = set(), []
    for sorte in ("nom", "autre"):
        for x, nom in notions.lignes(f"{sorte}-{langue}"):
            siens = None
            if x in eaux:
                regle, siens = "eaux", ou.get(x, set())
            elif sorte == "autre":
                continue
            elif x in personnes and (siens := nationalite.get(x, set()) - {None}):
                regle = "personne"
            elif x in vivant:
                regle = "vivant"
            elif x in lieux and (siens := ou.get(x, set())) and None not in siens:
                regle = "lieu"
            else:
                continue
            f = formule(nom)
            colle = bool(COLLEES.search(f))
            if (not colle and " " not in f) or len(f) > 60 or any((juge.colles if colle else juge.mots).get(l, {}).get(f) for l in (langue, "*")):
                continue
            indices = juge.indices(nom, langue)
            vus = {i.pays for i in indices}
            # La baie de Tokyo est au Japon ; le golfe d'Oman touche quatre pays.
            if not vus or regle == "eaux" and (vus & GARDES or siens and siens <= vus):
                continue
            if trop_vague(regle, langue, f, colle, indices) or regle == "vivant" and vus & ou.get(x, set()):
                continue
            siens = set(siens or ()) | {t for s in siens or () for t in DEPEND.get(s, "").split()}
            if regle in ("personne", "lieu") and (vus & siens or any(frozenset((a, b)) in DISPUTES for a in vus for b in siens)):
                continue
            noms.add(f)
            exemples.append((regle, langue, nom, " ".join(sorted(vus))))
    return langue, noms, exemples


def fabriquer() -> tuple[dict[str, set], list]:
    r, exemples = {}, []
    with concurrent.futures.ProcessPoolExecutor(4) as ex:
        for langue, noms, vus in ex.map(une_langue, notions.LANGUES):
            r[langue] = noms
            exemples += vus
            print(langue, len(noms), file=sys.stderr, flush=True)
    return r, exemples


def principal() -> int:
    r, exemples = fabriquer()
    corps = ",\n".join(f"{json.dumps(l)}: {json.dumps('|'.join(sorted(r[l])), ensure_ascii=False)}" for l in sorted(r) if r[l])
    (RACINE / "referentiel/homonymes.json").write_text("{\n" + corps + "\n}\n", encoding="utf-8", newline="\n")
    print(sum(map(len, r.values())), "noms,", len(r), "langues ;", dict(collections.Counter(e[0] for e in exemples)))
    if "--voir" in sys.argv:
        random.seed(5)
        for e in random.sample(exemples, min(len(exemples), int(sys.argv[sys.argv.index("--voir") + 1]))):
            print(*e, sep=" | ")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
