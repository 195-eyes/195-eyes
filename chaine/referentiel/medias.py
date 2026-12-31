"""Fabrique referentiel/medias.json et referentiel/exclus.json : les médias lus et les sites écartés.

Le registre croise des listes indépendantes : Wikidata, les tables de GDELT, State Media Monitor et
des listes ouvertes de GitHub dont la licence permet la réutilisation. Un média est « reconnu » s'il
figure dans deux listes au moins, si l'une d'elles décrit une rédaction, et s'il n'est pas écarté.

    python chaine/referentiel/medias.py                 fabrique tout, avec les réponses déjà gardées
    python chaine/referentiel/medias.py --frais         relit tout en ligne
    python chaine/referentiel/medias.py --gal 20261215  relève un jour d'articles GDELT (domaines, langues)
    python chaine/referentiel/medias.py --croiser DOSSIER   part des articles GDELT couverte par le registre

Les réponses brutes restent hors du dépôt (variable MEDIAS_BRUT, sinon le dossier de travail local).
Le programme lit chaque robots.txt avant le site et ne fait qu'une requête par seconde et par site.
Il n'ouvre aucun article et n'écrit aucun nom de personne.
"""
import argparse
import collections
import csv
import dataclasses
import datetime
import functools
import gzip
import html
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import unicodedata
import urllib.parse

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "chaine"))
import registre as registre_lu  # noqa: E402
import reseau  # noqa: E402
import robots  # noqa: E402
from collecte import gal as gal_lu  # noqa: E402

BRUT = pathlib.Path(
    os.environ.get("MEDIAS_BRUT")
    or pathlib.Path(os.environ.get("LOCALAPPDATA", pathlib.Path.home() / ".cache")) / "195-eyes" / "etat" / "medias-brut"
)
MAXIMUM = 300 * 1024 * 1024
FRAIS = False


# ---------------------------------------------------------------- lecture polie

class Ferme(Exception):
    """Le robots.txt du site ferme cette adresse."""


@functools.cache
def _regles(hote: str) -> robots.Regles:
    return robots.regles(hote)


def permis(url: str) -> bool:
    u = urllib.parse.urlsplit(url)
    return _regles(u.netloc).permet((u.path or "/") + (f"?{u.query}" if u.query else ""))


def lire(url: str, nom: str, donnees: bytes | None = None, entetes: dict | None = None) -> bytes:
    """Rend la réponse gardée, sinon la lit en ligne si le robots.txt le permet, et la garde."""
    f = (BRUT / nom).resolve()
    if not f.is_relative_to(BRUT.resolve()):
        raise ValueError(f"nom de fichier refusé : {nom}")
    if f.exists() and not FRAIS:
        return f.read_bytes()
    if not permis(url):
        raise Ferme(url)
    for essai in range(6):
        try:
            contenu, _ = reseau.lire(url, MAXIMUM, delai=180, essais=1, entetes=entetes, donnees=donnees)
            break
        except reseau.Refus as e:
            if e.code not in (0, 429, 500, 502, 503, 504) or essai == 5:
                raise
            time.sleep(30 * (essai + 1))
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(contenu)
    return contenu


def github(depot: str, chemin: str) -> str:
    nom = f"gh/{depot.replace('/', '_')}/{re.sub(r'[^A-Za-z0-9._-]', '_', chemin)}"
    return lire(f"https://raw.githubusercontent.com/{depot}/HEAD/{urllib.parse.quote(chemin)}", nom).decode("utf-8-sig", "replace")


def arbre(depot: str) -> list[str]:
    d = json.loads(lire(f"https://api.github.com/repos/{depot}/git/trees/HEAD?recursive=1", f"gh/{depot.replace('/', '_')}/arbre.json"))
    return [x["path"] for x in d["tree"] if x["type"] == "blob"]


# ---------------------------------------------------------------- domaines

# Des plateformes et des portails : l'adresse d'un média chez eux n'est pas son nom de domaine.
PLATEFORMES = """facebook.com twitter.com x.com instagram.com youtube.com youtu.be t.me telegram.me vk.com tiktok.com linkedin.com
blogspot.com wordpress.com medium.com substack.com tumblr.com livejournal.com weebly.com wixsite.com wix.com issuu.com
archive.org google.com goo.gl play.google.com apple.com itunes.apple.com amazon.com wikipedia.org wikimedia.org wikidata.org
github.io github.com yahoo.com geocities.com angelfire.com tripod.com over-blog.com canalblog.com soundcloud.com spotify.com
tunein.com radio.net radio.garden mixcloud.com twitch.tv dailymotion.com vimeo.com linktr.ee gallica.bnf.fr loc.gov
chroniclingamerica.loc.gov nla.gov.au trove.nla.gov.au worldcat.org bnf.fr newspapers.com pressreader.com mail.ru
pluto.tv plex.tv samsung.com roku.com rakuten.tv tubi.tv tubitv.com xumo.com stirr.com filmon.com ustream.tv livestream.com
bit.ly weibo.com weixin.qq.com sites.google.com jimdo.com webnode.com squarespace.com free.fr angelfire.com
uol.com.br/blog msn.com aol.com live.com iheart.com audacy.com radio.com""".split()
PLATEFORMES = set(PLATEFORMES)


def parents(d: str):
    """Le domaine, puis ses domaines parents : a.b.co.uk, b.co.uk, co.uk."""
    morceaux = d.split(".")
    for i in range(len(morceaux) - 1):
        yield ".".join(morceaux[i:])


def domaine(url: str) -> tuple[str, int] | None:
    """Nom de domaine sans « www », et profondeur du chemin. Rien pour une plateforme."""
    url = url.strip().strip("<>")
    if "://" not in url:
        url = "http://" + url
    try:
        u = urllib.parse.urlsplit(url)
        h = (u.hostname or "").rstrip(".").lower()
    except ValueError:
        return None
    h = re.sub(r"^(www\d*|m|mobile|amp|wap)\.(?=[^.]+\.)", "", h)
    if not re.fullmatch(r"(?:[a-z0-9_](?:[a-z0-9_-]*[a-z0-9_])?\.)+[a-z][a-z0-9-]*[a-z0-9]", h):
        try:
            h = h.encode("idna").decode()
        except UnicodeError:
            return None
        if not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z][a-z0-9-]+", h):
            return None
    if any(p in PLATEFORMES for p in parents(h)):
        return None
    chemin = [x for x in u.path.split("/") if x and not re.fullmatch(r"(index|home|default|accueil|main)(\.\w+)?|[a-z]{2}(-[A-Za-z]{2})?", x)]
    return h, len(chemin)


# ---------------------------------------------------------------- pays

PAYS = [p["code"] for p in json.loads((RACINE / "referentiel" / "pays.json").read_text(encoding="utf-8"))["pays"]]
STATUT = {p["code"]: p["statut"] for p in json.loads((RACINE / "referentiel" / "pays.json").read_text(encoding="utf-8"))["pays"]}
NOMS_EN = {p["noms"]["en"]: p["code"] for p in json.loads((RACINE / "referentiel" / "pays.json").read_text(encoding="utf-8"))["pays"]}
# Codes absents du référentiel mais rattachés, en droit, à un pays qui y figure.
RATTACHES = {"RE": "FR", "GP": "FR", "MQ": "FR", "GF": "FR", "YT": "FR", "PM": "FR", "BL": "FR", "MF": "FR", "WF": "FR",
             "AX": "FI", "BQ": "NL", "SJ": "NO", "IC": "ES", "UK": "GB", "EL": "GR"}
METROPOLES = {"HK": "CN", "MO": "CN", "TW": "CN", "PR": "US", "GU": "US", "MP": "US", "VI": "US", "GL": "DK", "FO": "DK", "AW": "NL",
              "CW": "NL", "SX": "NL", "NC": "FR", "PF": "FR", "GI": "GB", "BM": "GB", "KY": "GB", "IM": "GB", "JE": "GB", "GG": "GB",
              "VG": "GB", "TC": "GB", "CK": "NZ", "XK": "RS", "EH": "MA", "PS": "IL"}
# Extensions vendues dans le monde entier : elles ne disent presque rien du pays.
EXT_LIBRES = set("tv co me io fm am ai cc ws to la ly gg nu su eu vc ag bz mn sc st im pw tk ml ga cf gq asia cd sh ac ms ps so gd".split())


def code_pays(c: str | None) -> str | None:
    c = (c or "").upper()
    c = RATTACHES.get(c, c)
    return c if c in STATUT else None


def extension(d: str) -> str | None:
    return code_pays(d.rsplit(".", 1)[-1]) if len(d.rsplit(".", 1)[-1]) == 2 else None


# Codes FIPS 10-4 de GDELT qui diffèrent de l'ISO ou qui prêtent à confusion.
FIPS = dict(x.split(":") for x in """AF:AF AL:AL AG:DZ AN:AD AO:AO AC:AG AR:AR AM:AM AA:AW AS:AU AU:AT AJ:AZ BF:BS BA:BH BG:BD BB:BB BO:BY BE:BE
BH:BZ BN:BJ BD:BM BT:BT BL:BO BK:BA BC:BW BR:BR VI:VG BX:BN BU:BG UV:BF BM:MM BY:BI CB:KH CM:CM CA:CA CV:CV CJ:KY CT:CF CD:TD CI:CL CH:CN CO:CO
CN:KM CF:CG CG:CD CW:CK CS:CR IV:CI HR:HR CU:CU UC:CW CY:CY EZ:CZ DA:DK DJ:DJ DO:DM DR:DO EC:EC EG:EG ES:SV EK:GQ ER:ER EN:EE ET:ET FO:FO FJ:FJ
FI:FI FR:FR FP:PF GB:GA GA:GM GZ:PS GG:GE GM:DE GH:GH GI:GI GR:GR GL:GL GJ:GD GQ:GU GT:GT GK:GG GV:GN PU:GW GY:GY HA:HT HO:HN HK:HK HU:HU IC:IS
IN:IN ID:ID IR:IR IZ:IQ EI:IE IM:IM IS:IL IT:IT JM:JM JA:JP JE:JE JO:JO KZ:KZ KE:KE KR:KI KN:KP KS:KR KV:XK KU:KW KG:KG LA:LA LG:LV LE:LB LT:LS
LI:LR LY:LY LS:LI LH:LT LU:LU MC:MO MK:MK MA:MG MI:MW MY:MY MV:MV ML:ML MT:MT RM:MH MR:MR MP:MU MX:MX FM:FM MD:MD MN:MC MG:MN MJ:ME MO:MA MZ:MZ
WA:NA NR:NR NP:NP NL:NL NC:NC NZ:NZ NU:NI NG:NE NI:NG CQ:MP NO:NO MU:OM PK:PK PS:PW PM:PA PP:PG PA:PY PE:PE RP:PH PL:PL PO:PT RQ:PR QA:QA RO:RO
RS:RU RW:RW SC:KN ST:LC VC:VC WS:WS SM:SM TP:ST SA:SA SG:SN RI:RS SE:SC SL:SL SN:SG NN:SX LO:SK SI:SI BP:SB SO:SO SF:ZA OD:SS SP:ES CE:LK SU:SD
NS:SR WZ:SZ SW:SE SZ:CH SY:SY TW:TW TI:TJ TZ:TZ TH:TH TT:TL TO:TG TN:TO TD:TT TS:TN TU:TR TX:TM TK:TC TV:TV UG:UG UP:UA AE:AE UK:GB US:US UY:UY
UZ:UZ NH:VU VT:VA VE:VE VM:VN VQ:VI WE:PS WI:EH YM:YE ZA:ZM ZI:ZW RB:RS YI:RS FG:FR GP:FR MB:FR MF:FR RE:FR SB:FR WF:FR""".split())


# ---------------------------------------------------------------- Wikidata

SPARQL = "https://qlever.dev/api/wikidata"
PREFIXES = """PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX wikibase: <http://wikiba.se/ontology#>
"""
# Racines des classes de presse, dans l'ordre où elles donnent le type.
RACINES = {
    "agence": ["Q192283"],
    "quotidien": ["Q1110794"],
    "radio ou télévision": ["Q14350", "Q1616075", "Q2001305", "Q15265344", "Q1126006", "Q1254874", "Q141683", "Q1061197"],
    "journal": ["Q11032", "Q1684600"],
    "en ligne": ["Q17232649", "Q1153191", "Q25434592", "Q1193236", "Q28933155", "Q498267"],
}
# Les magazines comptent s'ils portent cette classe même : leurs sous-classes mènent aux revues savantes.
MAGAZINES = {"Q41298", "Q12340140"}
# Ni presse générale, ni rédaction indépendante de l'institution qui publie.
HORS_PRESSE = {
    "agrégateur": ["Q498267", "Q28933155"],
    "faux site d'information": ["Q27881073"],
    "publication étudiante, officielle ou interne": ["Q738377", "Q2065227", "Q264238", "Q100282728", "Q20850562", "Q107227701", "Q6516740"],
    "agence de photos": ["Q860572"],
    "site spécialisé, sans information générale": ["Q72398691", "Q107667728", "Q4348600", "Q6942441", "Q1787375"],
    "revue savante": ["Q737498", "Q5633421"],
}
BASE = "?m wdt:P856 ?site . { ?m wdt:P31/wdt:P279* ?r . VALUES ?r { %s } } UNION { ?m wdt:P31 ?r . VALUES ?r { %s } }" % (
    " ".join("wd:" + q for l in RACINES.values() for q in l), " ".join("wd:" + q for q in sorted(MAGAZINES)))


def sparql(nom: str, requete: str) -> list[list[str]]:
    corps = urllib.parse.urlencode({"query": PREFIXES + requete}).encode()
    t = lire(SPARQL, f"wd/{nom}.tsv", corps, {"Accept": "text/tab-separated-values", "Content-Type": "application/x-www-form-urlencoded"}).decode("utf-8")
    lignes = [l.split("\t") for l in t.rstrip("\n").split("\n")[1:]]
    return [[_valeur(x) for x in l] for l in lignes]


def titres_wikidata() -> dict[tuple[str, str], set[str]]:
    """Titres de presse de Wikidata, avec ou sans site : (pays, nom simplifié) -> identifiants."""
    qs = " ".join("wd:" + q for l in RACINES.values() for q in l if q not in ("Q28933155", "Q498267"))
    r = collections.defaultdict(set)
    for lg in ("en", "mul", "fr", "es", "pt"):
        for q, iso, l in sparql(f"titres-{lg}", f'SELECT DISTINCT ?m ?iso ?l WHERE {{ ?m wdt:P31/wdt:P279* ?r . VALUES ?r {{ {qs} }} ?m wdt:P17/wdt:P297 ?iso . ?m rdfs:label ?l . FILTER(LANG(?l) = "{lg}") MINUS {{ ?m wdt:P576 ?f }} }}'):
            if (c := code_pays(iso)) and len(k := cle_nom(l.split("\x1f")[-1])) >= 5:
                r[c, k].add(q)
    return r


def _valeur(x: str) -> str:
    x = x.strip()
    if x.startswith("<"):
        return x.strip("<>").removeprefix("http://www.wikidata.org/entity/")
    m = re.match(r'"(.*)"(?:@([\w-]+)|\^\^.*)?$', x, re.S)
    if not m:
        return x
    v = m[1].replace('\\"', '"').replace("\\\\", "\\")
    return f"{m[2]}\x1f{v}" if m[2] else v


def wikidata() -> dict[str, dict]:
    """Les médias de Wikidata qui ont un site officiel, par identifiant."""
    m: dict[str, dict] = collections.defaultdict(lambda: collections.defaultdict(list))
    classes = {}
    for typ, qs in {**RACINES, **HORS_PRESSE}.items():
        classes[typ] = {l[0] for l in sparql("classe-" + "-".join(qs), "SELECT DISTINCT ?c WHERE { ?c wdt:P279* ?r . VALUES ?r { %s } }" % " ".join("wd:" + q for q in qs))}
    for q, c in sparql("p31", f"SELECT DISTINCT ?m ?c WHERE {{ {{ SELECT DISTINCT ?m WHERE {{ {BASE} }} }} ?m wdt:P31 ?c }}"):
        m[q]["classes"].append(c)
    for q, u in sparql("sites", f"SELECT DISTINCT ?m ?u WHERE {{ {{ SELECT DISTINCT ?m WHERE {{ {BASE} }} }} ?m wdt:P856 ?u }}"):
        m[q]["sites"].append(u)
    for cle, chemin in {"p17": "wdt:P17/wdt:P297", "p495": "wdt:P495/wdt:P297", "p159": "wdt:P159/wdt:P17/wdt:P297",
                        "p291": "wdt:P291/wdt:P17/wdt:P297", "langue": "(wdt:P407|wdt:P364|wdt:P2936)/wdt:P218", "fin": "wdt:P576|wdt:P2669",
                        "liens": "wikibase:sitelinks"}.items():
        for q, v in sparql(cle, f"SELECT DISTINCT ?m ?v WHERE {{ {{ SELECT DISTINCT ?m WHERE {{ {BASE} }} }} ?m {chemin} ?v }}"):
            m[q][cle].append(v)
    # Le Kosovo n'a pas de code ISO officiel ; les Pays-Bas et le Danemark ont deux éléments.
    for q, v in sparql("p17-autres", f"SELECT DISTINCT ?m ?v WHERE {{ {{ SELECT DISTINCT ?m WHERE {{ {BASE} }} }} ?m wdt:P17 ?v . VALUES ?v {{ wd:Q1246 wd:Q219060 wd:Q407199 wd:Q8646 wd:Q14773 wd:Q865 }} }}"):
        m[q]["p17"].append({"Q1246": "XK", "Q219060": "PS", "Q407199": "PS", "Q8646": "HK", "Q14773": "MO", "Q865": "TW"}[v])
    for q, l in sparql("noms", f"SELECT DISTINCT ?m ?l WHERE {{ {{ SELECT DISTINCT ?m WHERE {{ {BASE} }} }} ?m rdfs:label ?l }}"):
        if "\x1f" in l:
            m[q]["noms"].append(l)
    for q, l in sparql("alias", f"SELECT DISTINCT ?m ?l WHERE {{ {{ SELECT DISTINCT ?m WHERE {{ {BASE} }} }} ?m skos:altLabel ?l . FILTER(LANG(?l) IN (\"en\",\"fr\",\"es\",\"pt\",\"de\",\"mul\",\"it\",\"ru\")) }}"):
        m[q]["alias"].append(l.split("\x1f")[-1])
    # Propriétaire, maison mère ou éditeur : jamais une personne, jamais une famille.
    humains = "FILTER NOT EXISTS { ?o wdt:P31 wd:Q5 } FILTER NOT EXISTS { ?o wdt:P31/wdt:P279* wd:Q8436 }"
    for p in ("P127", "P749", "P123"):
        for q, o, l in sparql(p.lower(), f"SELECT DISTINCT ?m ?o ?l WHERE {{ {{ SELECT DISTINCT ?m WHERE {{ {BASE} }} }} ?m wdt:{p} ?o . ?o wdt:P31 ?t . ?o rdfs:label ?l . FILTER(LANG(?l) IN (\"en\",\"mul\",\"fr\",\"es\",\"pt\",\"de\")) {humains} }}"):
            m[q][p].append((o, l))
    for q, l in sparql("genre", f"SELECT DISTINCT ?m ?l WHERE {{ {{ SELECT DISTINCT ?m WHERE {{ {BASE} }} }} ?m wdt:P136 ?g . ?g rdfs:label ?l . FILTER(LANG(?l)=\"en\") }}"):
        m[q]["genre"].append(l.split("\x1f")[-1])
    # Beaucoup de quotidiens régionaux, allemands surtout, ne sont rangés que comme « périodique ».
    periodiques = set()
    for q, u in sparql("periodiques-adresses", "SELECT DISTINCT ?m ?u WHERE { ?m wdt:P31 wd:Q1002697 ; wdt:P856 ?u . MINUS { ?m wdt:P576 ?f } }"):
        if q not in m or q in periodiques:
            m[q]["sites"].append(u)
            periodiques.add(q)
    P = "?m wdt:P31 wd:Q1002697 ; wdt:P856 ?u ."
    for cle, chemin in {"p17": "wdt:P17/wdt:P297", "p495": "wdt:P495/wdt:P297", "p291": "wdt:P291/wdt:P17/wdt:P297", "langue": "wdt:P407/wdt:P218",
                        "liens": "wikibase:sitelinks", "classes": "wdt:P31", "noms": "rdfs:label"}.items():
        for q, v in sparql(f"periodiques-{cle}", f"SELECT DISTINCT ?m ?v WHERE {{ {P} ?m {chemin} ?v }}"):
            if q in periodiques:
                m[q][cle].append(v)
    for q in m:
        cs = set(m[q]["classes"])
        m[q]["type"] = next((t for t in RACINES if cs & classes[t]), "journal" if cs & MAGAZINES or q in periodiques else None)
        m[q]["hors"] = next((t for t in HORS_PRESSE if cs & classes[t]), None)
        m[q]["publique"] = bool(cs & {"Q1126006", "Q126368900", "Q126368951", "Q1802587", "Q116979266"})
        m[q]["magazine"] = m[q]["type"] == "journal" and not cs & classes["journal"]
    return {q: x for q, x in m.items() if x["type"] and x["hors"] != "revue savante"}


def nom_lisible(noms: list[str]) -> str:
    par = {}
    for n in noms:
        l, v = n.split("\x1f", 1)
        par.setdefault(l, v)
    for l in ("mul", "en", "fr", "es", "pt", "de", "it", "nl"):
        if l in par:
            return par[l]
    return next(iter(par.values()), "")


# ---------------------------------------------------------------- les autres listes

def opml(texte: str):
    for m in re.finditer(r"<outline\b([^>]*?)/?>", texte, re.S):
        a = {k: html.unescape(v) for k, v in re.findall(r'(\w+)="([^"]*)"', m[1])}
        if a.get("xmlUrl"):
            yield a


def liste_gdelt_pays() -> tuple[dict, dict]:
    """Tables domaine-pays de GDELT : 2015 (extension, couverture, enregistrement) et 2015-2021 (couverture)."""
    t15, t21 = {}, {}
    t = lire("https://data.gdeltproject.org/blog/multilingual-source-country-crossreferencing-dataset/DOMAINSBYCOUNTRY-ALLLANGUAGES.TXT", "gdelt/pays-2015.txt").decode("utf-8", "replace")
    for l in t.splitlines()[1:]:
        c = l.split("\t")
        if len(c) >= 2 and (d := domaine(c[0])):
            t15[d[0]] = FIPS.get(c[1])
    t = lire("https://blog.gdeltproject.org/wp-content/uploads/2021-news-outlets-by-countrycode-2015-2021.csv", "gdelt/pays-2015-2021.csv").decode("utf-8", "replace")
    comptes = collections.defaultdict(list)
    for l in csv.reader(io.StringIO(t)):
        if len(l) == 3 and l[2].isdigit() and (d := domaine(l[0])):
            comptes[d[0]].append((int(l[2]), FIPS.get(l[1])))
    for d, v in comptes.items():
        v.sort(key=lambda x: -x[0])
        t21[d] = (v[0][1], v[0][0] / sum(n for n, _ in v), sum(n for n, _ in v))
    return t15, t21


def liste_newspaper() -> set[str]:
    return {d[0] for l in github("codelucas/newspaper", "newspaper/resources/misc/google_sources.txt").splitlines() if (d := domaine(l))}


def liste_lin() -> dict[str, float]:
    return {d[0]: float(l["pc1"]) for l in csv.DictReader(io.StringIO(github("hauselin/domain-quality-ratings", "data/domain_ratings.csv"))) if (d := domaine(l["domain"]))}


def liste_iptv() -> dict[str, dict]:
    r = {}
    for l in csv.DictReader(io.StringIO(github("iptv-org/database", "data/channels.csv"))):
        d = domaine(l["website"]) if l["website"] else None
        if not d or l["closed"] or d[1] > 1 or l["is_nsfw"].upper() == "TRUE":
            continue
        x = r.setdefault(d[0], {"nom": l["name"], "pays": collections.Counter(), "genres": set(), "proprio": set()})
        x["pays"][l["country"]] += 1
        x["genres"] |= set(filter(None, l["categories"].split(";")))
        x["proprio"] |= set(filter(None, l["owners"].split(";")))
    return r


def liste_locale() -> dict[str, dict]:
    r = {}
    for l in csv.DictReader(io.StringIO(github("yinleon/LocalNewsDataset", "data/local_news_dataset_2018.csv"))):
        d = domaine(l["website"] or l["domain"]) if (l["website"] or l["domain"]) else None
        if d and d[1] <= 1 and l["medium"] in ("Newspapers", "TV station"):
            r.setdefault(d[0], {"nom": l["name"], "pays": "US", "proprio": l["owner"], "support": l["medium"]})
    return r


def domaine_flux(url: str) -> tuple[str, int] | None:
    """Le nom de domaine du média à partir de l'adresse de son flux ; rien si le flux vit chez un tiers."""
    d = domaine(url)
    if not d or {"feedburner.com"} & set(parents(d[0])):
        return None
    h = re.sub(r"^(feeds?\d*|rss|newsrss|feedx)\.(?=[^.]+\.)", "", d[0]).replace("bbci.co.uk", "bbc.co.uk")
    return h, d[1]


def liste_flux() -> dict[str, dict[str, dict]]:
    """Trois listes de flux par pays et les éditeurs de Fundus : domaine -> nom, pays, langue, flux."""
    r = {"awesome-rss-feeds": {}, "hrafnagud": {}, "giti": {}, "fundus": {}}
    for f in arbre("plenaryapp/awesome-rss-feeds"):
        if f.startswith("countries/without_category/") and f.endswith(".opml"):
            n = f.rsplit("/", 1)[1][:-5]
            pays = {"Hong Kong SAR China": "HK", "Myanmar (Burma)": "MM"}.get(n) or NOMS_EN.get(n)
            for a in opml(github("plenaryapp/awesome-rss-feeds", f)):
                if d := domaine_flux(a["xmlUrl"]):
                    r["awesome-rss-feeds"].setdefault(d[0], {"nom": a.get("title") or a.get("text"), "pays": pays, "flux": a["xmlUrl"]})
    for f in arbre("mhus/hrafnagud-catalog-rss"):
        if f.endswith(".opml"):
            for a in opml(github("mhus/hrafnagud-catalog-rss", f)):
                if d := domaine_flux(a.get("htmlUrl") or a["xmlUrl"]):
                    r["hrafnagud"].setdefault(d[0], {"nom": a.get("text"), "pays": code_pays(a.get("country")), "langue": a.get("language"), "flux": a["xmlUrl"]})
    for f in json.loads(github("gitinamalive/giti-rss-registry", "data/feeds.json"))["feeds"]:
        d = domaine_flux(f.get("homepage") or f.get("publisherDomain") or f["url"])
        # Seulement les flux d'un pays et un seul, d'un éditeur de presse : le registre liste aussi des institutions.
        if d and len(f.get("publisherCountries") or f["countries"]) == 1 and f.get("sourceRole", "reporting") == "reporting" and not f.get("official"):
            r["giti"].setdefault(d[0], {"nom": f["publisher"], "pays": code_pays((f.get("publisherCountries") or f["countries"])[0]), "langue": f["language"], "flux": f["url"],
                                       "sur": bool(f.get("publisherCountries"))})
    for f in arbre("flairNLP/fundus"):
        m = re.fullmatch(r"src/fundus/publishers/(\w+)/__init__\.py", f)
        if m and m[1] not in ("shared", "international"):
            pays = code_pays({"uk": "GB", "ind": "IN", "isl": "IS"}.get(m[1], m[1]))
            for n, u in re.findall(r'Publisher\(\s*name="([^"]+)",\s*domain="([^"]+)"', github("flairNLP/fundus", f)):
                if pays and (d := domaine(u)):
                    r["fundus"].setdefault(d[0], {"nom": n, "pays": pays})
    return r


# ---------------------------------------------------------------- State Media Monitor

SMM_CLASSES = {
    "SC": "contrôlé par l'État", "CaPu": "public, ligne contrôlée par le pouvoir", "CaPr": "privé, ligne contrôlée par le pouvoir",
    "IP": "public indépendant", "ISF": "indépendant, financé par l'État", "ISFM": "public indépendant, financé et géré par l'État",
    "ISM": "indépendant, géré par l'État",
}
SMM_NON_INDEPENDANT = {"SC", "CaPu", "CaPr"}
ISO3 = {}


def cle_nom(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(the|el|la|le|les|al|los|las|o|a|de|del|da|do|of|and|et|y)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def smm() -> list[dict]:
    t = lire("https://zenodo.org/records/23863495/files/SMM_Global_Dataset_2026.csv?download=1", "smm/SMM_Global_Dataset_2026.csv").decode("utf-8-sig")
    return [l for l in csv.DictReader(io.StringIO(t)) if l["status_2026"] == "Active"]


# ---------------------------------------------------------------- GDELT : ce qui paraît vraiment

def _ajouter_gal(cumul: dict, lignes) -> int:
    """Compte les articles par domaine ; rend le nombre de ceux qui viennent d'une plateforme, laissés de côté."""
    plateformes = 0
    for l in lignes:
        try:
            a = json.loads(l)
        except ValueError:
            continue
        d = domaine(a.get("domain") or "")
        if not d:
            plateformes += 1
            continue
        x = cumul.setdefault(d[0], {"n": 0, "langues": {}, "nom": ""})
        x["n"] += 1
        x["langues"][a.get("lang") or "?"] = x["langues"].get(a.get("lang") or "?", 0) + 1
        x["nom"] = x["nom"] or (a.get("outletName") or "")[:80]
    return plateformes


def relever_gal(jour: str) -> None:
    """Un jour d'articles : on garde le compte par domaine et par langue, jamais un titre."""
    cumul, lus = {}, 0
    for h in range(24):
        for mn in (1, 2, 16, 17, 31, 32, 46, 47):
            url = f"https://data.gdeltproject.org/gdeltv3/gal/{jour}{h:02d}{mn:02d}00.gal.json.gz"
            try:
                _ajouter_gal(cumul, gal_lu.ouvrir(reseau.lire(url, delai=60)[0]).decode("utf-8", "replace").splitlines())
                lus += 1
            except reseau.Refus as e:
                if e.code != 404:
                    raise
    f = BRUT / "gal" / f"{jour}.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(cumul, ensure_ascii=False), encoding="utf-8")
    print(f"{jour} : {lus} fichiers, {sum(x['n'] for x in cumul.values())} articles, {len(cumul)} domaines")


def gal_dossier(dossier: pathlib.Path) -> tuple[dict, int]:
    cumul, plateformes = {}, 0
    for f in sorted(dossier.glob("*.gz")):
        with gzip.open(f, "rt", encoding="utf-8", errors="replace") as g:
            plateformes += _ajouter_gal(cumul, g)
    return cumul, plateformes


def gal() -> dict:
    cumul = {}
    for f in sorted((BRUT / "gal").glob("*.json")):
        for d, x in json.loads(f.read_text(encoding="utf-8")).items():
            y = cumul.setdefault(d, {"n": 0, "langues": collections.Counter(), "nom": x["nom"]})
            y["n"] += x["n"]
            y["langues"].update(x["langues"])
    return cumul


# ---------------------------------------------------------------- les exclusions

UE833 = "02014R0833-20261218"
UE2642 = "02024R2642-20261116"
ACM = "praktische-lijst-met-gesanctioneerde-websites-7-12-2026.pdf"
CELLAR = "https://publications.europa.eu/resource/celex/"

# Autres noms de domaine des mêmes médias, absents de la liste du régulateur : anciens sites et éditions locales.
MIROIRS = {
    "Sputnik": "radiosputnik.ru sputnik.md sputnik-abkhazia.ru sputnik-georgia.ru sputnik-ossetia.ru sputnikarmenia.ru sputnik-news.ee sputniknews.lv",
    "RT": "rtdeutsch.com rt-english.com",
    "RIA Novosti": "rian.ru",
    "Izvestija": "izvestia.ru",
    "REN TV": "ren-tv.com",
    "NTV/NTV Mir": "ntva.tv",
    "SouthFront": "southfront.org",
}
# Le régulateur donne des adresses sans dire de quel média : on ne rapproche que les noms qui se lisent dans l'adresse.
ANNEXE_XV = [
    ("Sputnik", r"sputnik"), ("RT", r"^rt\.(com|rs)$|^rt(arabic|de|news|enfrance)|^actualidad-rt|^(de|es|freede)rt\.|russiatoday|^rt-russian"),
    ("RIA Novosti", r"^ria(ru)?\."), ("Pervyi Kanal", r"^1tv(rus)?\."), ("NTV/NTV Mir", r"^ntv\."), ("REN TV", r"^ren\."),
    ("TV Centre International", r"^tvci?\."), ("Izvestija", r"^iz\."), ("Rossiiskaja Gazeta", r"^rg\."), ("Lenta", r"^lenta\."),
    ("EADaily / Eurasia Daily", r"^eadaily"), ("Fondsk", r"^fondsk"), ("NewsFront", r"^news-front"), ("RuBaltic", r"^rubaltic"),
    ("SouthFront", r"^southfront"), ("Strategic Culture Foundation", r"^strategic-culture"), ("Katehon", r"^katehon"), ("Tsargrad", r"^tsargrad"),
    ("New Eastern Outlook", r"^journal-neo"), ("Oriental Review", r"^orientalreview"), ("Voice of Europe", r"^voiceofeurope"),
    ("Krasnaya Zvezda / Tvzvezda", r"zvezda|^redstar"), ("Rossiya RTR / RTR Planeta", r"^rtr-planeta"), ("Rossiya 1", r"^rossi(y)?a1"),
]
# Médias et sites nommés avec leur adresse par le règlement 2024/2642 (gel des avoirs) : ce n'est pas une interdiction de diffuser.
UE2642_SITES = {
    "voiceofeurope.eu": "Voice of Europe", "thered.stream": "AFA Medya (RED)", "euromore.eu": "Euromore", "euroview.media": "Euromore",
    "fondfbr.ru": "Foundation to Battle Injustice", "bricspress.live": "BRICS Journalists Association", "cge.su": "Center for Geopolitical Expertise",
    "cge.evrazia.ru": "Center for Geopolitical Expertise", "tigerweb.ru": "Tigerweb", "pravfond.ru": "Pravfond",
}


def texte_pdf(url: str, nom: str) -> str:
    """Texte d'un PDF, par l'outil « pdftotext » livré avec Git ; la mise en page est gardée."""
    lire(url, nom)
    f = (BRUT / nom).with_suffix(".utf8.txt")
    if FRAIS or not f.exists():
        subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(BRUT / nom), str(f)], check=True)
    return f.read_text(encoding="utf-8")


def _jour(f: pathlib.Path) -> str:
    return datetime.date.fromtimestamp(f.stat().st_mtime).isoformat()


def _html_texte(s: str) -> str:
    s = re.sub(r"(?i)</(p|div|td|tr|table|h\d|li)>|<br[^>]*>", "\n", s)
    return re.sub(r"[ \t\xa0]+", " ", html.unescape(re.sub(r"<[^>]+>", "", s)))


# Adresses nommées dans les deux rapports d'EU DisinfoLab sur les réseaux favorables à l'Inde.
_BNN = "Le rapport décrit plus de 470 sites locaux qui se recopient, sans établir pourquoi la société les relaie ; seules les adresses qu'il nomme sont ici."
INDE = {
    "Indian Chronicles": ("disinfolab-265", None, "eptoday.com 4newsagency.com timesofgeneva.com newyorkmorningtelegraph.com thedublingazette.com timesofportugal.com"),
    "Indian Chronicles (suite)": ("disinfolab-chronicles", None, "eptoday.eu europeanparliamenttoday.com euchronicle.com euoutlook.com eureports.com europeinnews.com eufreenews.com eunewsagency.com "
                                  "maldivesaffairs.com maldivescurrent.com gilgitnews.net gilgitpost.net gilgittimes.com balochnews.com balochistantoday.org khalistanfm.net radiokhalistan.net "
                                  "southasiarevealed.com southasiadiary.com perspectivesouthasia.com"),
    "Big News Network": ("disinfolab-chronicles", _BNN, "bignewsnetwork.com bignewsnetwork.net indiasnews.net zimbabwenews.net fijinews.net northkoreatimes.com vancouverstar.com phoenixherald.com "
                         "cambodiantimes.com russiaherald.com sierraleonetimes.com"),
    "World News Network (worldnewsnetwork.net)": ("disinfolab-chronicles", None, "worldnewsnetwork.net"),
}


def exclus() -> dict:
    """Les sites écartés de tout, avec la source officielle de chacun."""
    sortie: dict[str, dict] = {}
    sources = {}

    def source(cle, titre, adresse, fichier):
        sources[cle] = {"titre": titre, "adresse": adresse, "lu_le": _jour(BRUT / fichier)}

    def ajouter(d, motif, entite, cle, precision=None):
        d = d.strip().lower().rstrip(".")
        if not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z][a-z0-9-]+", d):
            raise ValueError(f"adresse illisible dans {cle} : {d!r}")
        x = sortie.setdefault(d, {"domaine": d, "motif": motif, "entite": entite, "sources": []})
        if cle not in x["sources"]:
            x["sources"].append(cle)
        if precision:
            x["precision"] = precision

    # 1. L'annexe XV donne des noms, jamais des adresses.
    t = _html_texte(lire(CELLAR + UE833, f"ue/{UE833}-eng.html", None, {"Accept": "application/xhtml+xml", "Accept-Language": "eng"}).decode("utf-8"))
    bloc = t[t.index("List of legal persons, entities or bodies referred to in article 2f"):]
    bloc = bloc[:bloc.index("ANNEX XVI")]
    noms = [l.strip() for l in bloc.splitlines()[1:] if l.strip() and not l.strip().startswith("▼")]
    source("ue-833", "Règlement (UE) no 833/2014, article 2 septies et annexe XV, version consolidée du 18 décembre 2026",
           "https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:" + UE833, f"ue/{UE833}-eng.html")
    # 2. Le régulateur néerlandais publie les adresses, sous-domaines compris.
    t = texte_pdf("https://www.acm.nl/system/files/documents/" + ACM, "rapports/acm.pdf")
    source("acm", "Autoriteit Consument en Markt (Pays-Bas), liste pratique des sites des médias sanctionnés, version du 7 décembre 2026",
           "https://www.acm.nl/system/files/documents/" + ACM, "rapports/acm.pdf")
    interdites = re.findall(r"^\s*(?:\d+\s+)?((?:[a-z0-9-]+\.)+[a-z]+)\s+\d+-\d+-20\d\d\s", t, re.M)
    if len(interdites) < 200:
        raise ValueError(f"{len(interdites)} adresses dans la liste du régulateur : elle a changé de forme")
    for d in interdites:
        entite = next((n for n, rx in ANNEXE_XV if re.search(rx, d)), None)
        ajouter(d, "interdit de diffusion dans l'Union européenne", entite, "acm",
                None if entite else "Cité par le régulateur ; l'entité de l'annexe XV n'est pas précisée.")
        sortie[d]["sources"].insert(0, "ue-833")
    for entite, ds in MIROIRS.items():
        for d in ds.split():
            ajouter(d, "interdit de diffusion dans l'Union européenne", entite, "ue-833", "Autre adresse du même média, absente de la liste du régulateur : rapprochement fait par 195 Eyes.")
    # 3. Le règlement voisin sur les menaces hybrides : son annexe V (interdiction de diffuser) est encore vide.
    t = _html_texte(lire(CELLAR + UE2642, f"ue/{UE2642}-eng.html", None, {"Accept": "application/xhtml+xml", "Accept-Language": "eng"}).decode("utf-8"))
    source("ue-2642", "Règlement (UE) 2024/2642, annexe I, version consolidée du 16 novembre 2026",
           "https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:" + UE2642, f"ue/{UE2642}-eng.html")
    for d, entite in UE2642_SITES.items():
        if d not in t.lower():
            raise ValueError(f"{d} n'est plus dans le règlement 2024/2642")
        ajouter(d, "sanctionné par l'Union européenne pour manipulation de l'information", entite, "ue-2642")
    # 4. Les réseaux de faux sites décrits par des rapports officiels.
    dep = "VIGINUM-FR/Rapports-Techniques"
    for cle, chemin, titre, reseau in (
        ("viginum-rrn", "202306 - RRN/NDD_RRN.csv", "VIGINUM, « RRN : une campagne numérique de manipulation de l'information complexe et persistante », juin 2023, liste des noms de domaine", "RRN (Doppelgänger)"),
        ("viginum-pk", "202402 - Portal Kombat/20241227_SGDSN_VIGINUM_NP_TLP-CLEAR_Portal-Kombat-domains.csv", "VIGINUM, « Portal Kombat », février 2024, liste des noms de domaine du 27 décembre 2024", "Portal Kombat (réseau Pravda)"),
    ):
        for l in github(dep, chemin).splitlines()[1:]:
            if l.strip(", "):
                ajouter(l.split(",")[0].replace("[.]", ".").removeprefix("www."), "réseau de faux sites d'information", reseau, cle)
        source(cle, titre, f"https://github.com/{dep}/blob/main/{urllib.parse.quote(chemin)}", f"gh/{dep.replace('/', '_')}/{chemin.replace('/', '_')}")
    u = "https://www.sgdsn.gouv.fr/files/2025-05/20250507_TLP-CLEAR_NP_SGDSN_VIGINUM_Rapport%20technique_Storm-1516.pdf"
    t = texte_pdf(u, "rapports/storm.pdf")
    source("viginum-storm", "VIGINUM, « Analyse du mode opératoire informationnel russe Storm-1516 », mai 2025, annexe 6.2 (CopyCop)", u, "rapports/storm.pdf")
    bloc = t[t.rindex("6.2 Noms de domaine liés à CopyCop"):t.rindex("6.3 Comptes et médias tiers impliqués")]
    # Une adresse est coupée par la mise en page du rapport ; on la recolle.
    bloc = bloc.replace("xn--wochenberblick-berlin-", " ").replace("eic.de ", " ").replace("eic.de\n", "\n") + " xn--wochenberblick-berlin-eic.de "
    for d in re.findall(r"(?<![\w.-])((?:[a-z0-9-]+\.)+[a-z]{2,6})(?![\w.-])", bloc):
        ajouter(d, "réseau de faux sites d'information", "CopyCop (Storm-1516)", "viginum-storm")
    u = "https://www.sgdsn.gouv.fr/files/files/Publications/20260206_NP_TLP-CLEAR_SGDSN_VIGINUM_Fiche-Technique-Storm-1516_0.pdf"
    texte_pdf(u, "rapports/storm2026.pdf")
    source("viginum-storm-2026", "VIGINUM, fiche technique Storm-1516 du 6 février 2026", u, "rapports/storm2026.pdf")
    ajouter("france-soir.net", "réseau de faux sites d'information", "CopyCop (Storm-1516)", "viginum-storm-2026")
    u = "https://www.sgdsn.gouv.fr/files/files/viginum/Publications/20261027_TLP-CLEAR_NP_SGDSN_VIGINUM_Rapport-technique_Globus.pdf"
    texte_pdf(u, "rapports/globus.pdf")
    source("viginum-globus", "VIGINUM, « GlobUs : structure d'influence et d'ingérence informationnelle russe en Afrique », octobre 2026", u, "rapports/globus.pdf")
    ajouter("globus.expert", "structure d'influence décrite par un rapport officiel", "GlobUs", "viginum-globus")
    u = "https://www.justice.gov/d9/2024-09/doppelganger_affidavit_9.4.24.pdf"
    t = texte_pdf(u, "rapports/doj.pdf")
    source("doj", "Ministère de la Justice des États-Unis, déclaration sous serment du 4 septembre 2024, pièces A-1 à A-9 (32 noms de domaine saisis)", u, "rapports/doj.pdf")
    saisis = set()
    for m in re.finditer(r"With respect to ((?:[a-z0-9-]+\.[a-z]+,?\s+)+)\(“SUBJECT", t):
        saisis |= set(re.findall(r"[a-z0-9-]+\.[a-z]+", m[1]))
    if len(saisis) != 32:
        raise ValueError(f"{len(saisis)} noms saisis au lieu de 32")
    for d in saisis:
        ajouter(d, "réseau de faux sites d'information", "RRN (Doppelgänger)", "doj")
    u = "https://www.disinfo.eu/wp-content/uploads/2022/09/Doppelganger-1.pdf"
    t = texte_pdf(u, "rapports/doppel.pdf")
    source("disinfolab", "EU DisinfoLab, « Doppelganger, media clones serving Russian propaganda », septembre 2022", u, "rapports/doppel.pdf")
    # Trois adresses sont tronquées dans le rapport : la forme entière est dans la liste de VIGINUM.
    entiers = {"bild.eu": "bild.eu.com", "rbk.kiev": "rbk.kiev.ua", "theguardian.co": "theguardian.co.com"}
    for d in set(re.findall(r"(?<![\w.-])((?:[A-Za-z0-9-]+(?:\[\.\]|\.))*[A-Za-z0-9-]+\[\.\][a-z]+)", t)):
        d = d.replace("[.]", ".").lower()
        ajouter(entiers.get(d, d), "réseau de faux sites d'information", "RRN (Doppelgänger)", "disinfolab")
    u = "https://www.disinfo.eu/publications/uncovered-265-coordinated-fake-local-media-outlets-serving-indian-interests/"
    t = _html_texte(lire(u, "rapports/inde2019.html").decode("utf-8"))
    source("disinfolab-265", "EU DisinfoLab, « Uncovered: 265 coordinated fake local media outlets serving Indian interests », novembre 2019", u, "rapports/inde2019.html")
    u = "https://www.disinfo.eu/wp-content/uploads/2020/12/Indian-chronicles_FULLREPORT.pdf"
    t += texte_pdf(u, "rapports/inde2020f.pdf")
    source("disinfolab-chronicles", "EU DisinfoLab, « Indian Chronicles », décembre 2020, rapport complet (un droit de réponse est publié par EU DisinfoLab en janvier 2021)", u, "rapports/inde2020f.pdf")
    # Le rapport donne le nom des réseaux et quelques adresses seulement : on ne devine pas les autres.
    for reseau, (cle, precision, ds) in INDE.items():
        for d in ds.split():
            if d not in t.lower():
                raise ValueError(f"{d} n'est pas dans le rapport {cle}")
            ajouter(d, "réseau de faux sites d'information", reseau, cle, precision)
    u = "https://citizenlab.ca/research/paperwall-chinese-websites-posing-as-local-news-outlets-with-pro-beijing-content/"
    t = _html_texte(lire(u, "rapports/citizenlab.html").decode("utf-8"))
    source("citizenlab-paperwall", "Citizen Lab (université de Toronto), « PAPERWALL », février 2024, annexe des 123 domaines confirmés ; repris par EU DisinfoLab", u, "rapports/citizenlab.html")
    bloc = t[t.rindex("Confirmed Domains"):]
    bloc = bloc[:bloc.index("Targeted Countries")]
    paperwall = set(re.findall(r"(?:[a-z0-9-]+(?:\[\.\]|\.))*[a-z0-9-]+\[\.\][a-z]+", bloc))
    if len(paperwall) != 123:
        raise ValueError(f"{len(paperwall)} domaines PAPERWALL au lieu de 123")
    for d in paperwall:
        ajouter(d.replace("[.]", "."), "réseau de faux sites d'information", "PAPERWALL", "citizenlab-paperwall")
    return {
        "lu_le": max(s["lu_le"] for s in sources.values()),
        "sources": sources,
        "annexe_xv": noms,
        "sites": [sortie[d] for d in sorted(sortie)],
    }


# ---------------------------------------------------------------- le registre

INFO = re.compile(r"\b(news|talk|information|current affairs|public broadcasting|public radio|journalis|politic)", re.I)
SOCIETE = re.compile(r"\b(inc|corp|corporation|llc|ltd|limited|group|groupe|grupo|gruppo|gruppe|media|medios|television|televisi[oó]n|tv|radio|s\.?a\.?|gmbh|ag|plc|bv|"
                     r"communications?|broadcasting|broadcasters?|network|company|co|holdings?|government|ministry|university|foundation|press|publishing|newspapers?|"
                     r"gannett|sinclair|tribune|nexstar|hearst|meredith|tegna|gray|scripps|mcclatchy|lee enterprises|enterprises|cbs|nbc|abc|fox|univision|telemundo)\b", re.I)
NOM_LISTE = {"wikidata": "Wikidata", "gdelt": "GDELT", "smm": "State Media Monitor", "newspaper": "newspaper", "lin2023": "Lin et al. 2023",
             "iptv-org": "iptv-org", "localnews": "LocalNewsDataset", "awesome-rss-feeds": "awesome-rss-feeds", "hrafnagud": "hrafnagud-catalog-rss",
             "giti": "giti-rss-registry", "fundus": "Fundus"}
# Une adresse comme « /index.html », « /fr/ » ou « /noticias/ » est encore la page d'accueil du site.
ACCUEIL = re.compile(r"https?://[^/]+/(?:(?:index|home|default|inicio|principal|portal|main|web|site|noticias|news|newsroom|nachrichten|nyheder|nyheter|actualites?|"
                     r"arabic|english|eng?|fr|es|ar|de|pt|ru|it|uk|uz|newspaper|epaper|archives?|periodico|features|stream|journal-numerique[\w-]*|\d{4})(?:[/._?#-]|$)|[?#]|$)", re.I)
# Vérifiées une par une : la page donnée par Wikidata est bien celle du journal qui porte le site.
ADRESSES_SURES = {"advertiser.ie", "sangbadpratidin.in", "panapress.com", "corrierealpi.gelocal.it", "nuovavenezia.gelocal.it", "windycitymediagroup.com",
                  "radionz.co.nz", "janmabhumidaily.com", "miningweekly.com", "pragnews.com", "focusdailynews.com", "lerepublicain.net"}
# Vus à la main dans les articles de GDELT : le nom de domaine d'un vrai journal, repris par quelqu'un d'autre, ou un portail.
REFUS = {
    "landmarkhotels.com.ng": "site d'un hôtel",
    "usccb.org": "conférence d'évêques", "natgeotv.com": "chaîne documentaire", "nationalgeographic.com": "magazine et chaîne documentaire",
    "riafan.ru": "a cessé de paraître en 2023",
    "ruptly.tv": "agence vidéo du groupe RT, non nommée à l'annexe XV",
    "rbth.com": "édité par TV-Novosti, la société de RT, non nommé à l'annexe XV",
    "78.ru": "chaîne du groupe Izvestia, dont le journal est interdit de diffusion, non nommée à l'annexe XV",
    "rusvesna.su": "site de propagande de guerre, sans rédaction identifiée",
    "anna-news.info": "site de propagande de guerre, sans rédaction identifiée",
    "jw.org": "organisation religieuse, pas un média", "tdameritrade.com": "courtier en bourse, pas un média",
    "asanajournal.com": "magazine de yoga, sans information générale", "nature.com": "revue scientifique",
}
# Le site d'une institution, dont une radio ou une chaîne n'est qu'une page.
REFUS |= dict.fromkeys("""
    gov.bm gov.bw nyc.gov austintexas.gov houstontx.gov montgomerycountymd.gov bsu.edu mssu.edu uwyo.edu uagrm.edu.bo fiji.gov.fj guatemala.gob.gt congreso.gob.gt
    asamblea.go.cr asamblea.gob.pa asamblea.gob.sv asambleanacional.gob.ve cms.ba.gov.br jne.gob.pe senado.gov.co cdi.gob.mx nzonair.govt.nz
""".split(), "site d'une institution")
# Les institutions qui réunissent plusieurs pays, et tous leurs services : leur siège ne fait pas d'elles une presse nationale.
INSTITUTION = re.compile(r"(^|\.)(europa\.eu|un\.org|tibet\.net|[a-z0-9-]+\.int)$")
# Titres que Wikidata décrit sans leur adresse actuelle, rapprochés un par un : même nom, même pays, et une adresse
# déjà relevée par GDELT en 2015 ou en 2021. Homonymes écartés : ellitoral.com.ar (Corrientes, et non Santa Fe),
# elmanana.com, jornalagora.com.br. Écarté aussi : digbycourier.ca, dont l'activité ne ressemble pas à celle d'un hebdomadaire local.
RAPPROCHES = {
    "telegraf.al": "Q18712995", "diariopopular.com.ar": "Q1209139", "cairnspost.com.au": "Q3520178", "singletonargus.com.au": "Q17028509",
    "southernhighlandnews.com.au": "Q17055399", "bendigoadvertiser.com.au": "Q4887076", "moreechampion.com.au": "Q21072712",
    "gleninnesexaminer.com.au": "Q19873731", "armidaleexpress.com.au": "Q19870768", "tenterfieldstar.com.au": "Q19879942",
    "cootamundraherald.com.au": "Q17986656", "wellingtontimes.com.au": "Q17035376", "lance.com.br": "Q2749177", "diariodaregiao.com.br": "Q10267598",
    "jornalcruzeiro.com.br": "Q5190345", "visaooeste.com.br": "Q10392041", "tribunademinas.com.br": "Q10384597", "oglobo.globo.com": "Q970729",
    "niagarafallsreview.ca": "Q16938526", "timminspress.com": "Q7806799", "standard-freeholder.com": "Q5172012", "thetelegram.com": "Q7768278",
    "tachles.ch": "Q2386805", "domradio.de": "Q1238657", "radiohamburg.de": "Q878050", "radiodresden.de": "Q1526760", "hsfo.dk": "Q12317249",
    "diariodecadiz.es": "Q3254948", "huelvainformacion.es": "Q5904154", "osterbottenstidning.fi": "Q3365092", "vasabladet.fi": "Q3354076",
    "midilibre.fr": "Q1465340", "ilfordrecorder.co.uk": "Q56036898", "stratfordobserver.co.uk": "Q7621974", "somersetlive.co.uk": "Q85802013",
    "glas-slavonije.hr": "Q1286940", "newstalk.com": "Q13653071", "midwestradio.ie": "Q6840914", "globes.co.il": "Q2350278",
    "navhindtimes.in": "Q2262113", "ilgazzettino.it": "Q902507", "makfax.com.mk": "Q3406435", "sintesis.mx": "Q87119344", "eldictamen.mx": "Q110629569",
    "cuartopoder.mx": "Q87119370", "lavozdemichoacan.com.mx": "Q6465909", "lajornadadeoriente.com.mx": "Q87116329", "helg.no": "Q1761965",
    "fiskeribladet.no": "Q11969030", "polskieradio.pl": "Q1067189", "diariodominho.pt": "Q10267638", "romaniaregional.ro": "Q7281013",
    "nyheter24.se": "Q10604690", "nynashamnsposten.se": "Q10604870", "posttoday.com": "Q17127230", "unian.info": "Q2095222", "larazon.net": "Q11687743",
}
# Pays et territoires peu couverts : titres que Wikidata range parmi les périodiques, ou sans leur pays ou leur adresse.
PETITS = {
    "dailypost.vu": ("Q6304408", "Vanuatu Daily Post", "VU", "quotidien"), "lnc.nc": ("Q3234264", "Les Nouvelles calédoniennes", "NC", "quotidien"),
    "ladepeche.pf": ("Q3208485", "La Dépêche de Tahiti", "PF", "quotidien"), "bvibeacon.com": ("Q4836823", "The BVI Beacon", "VG", "journal"),
    "liberianobserver.com": ("Q6541130", "Liberian Observer", "LR", "journal"), "nation.sc": ("Q7458945", "Seychelles Nation", "SC", "journal"),
    "vaterland.li": ("Q201139", "Liechtensteiner Vaterland", "LI", "journal"), "macaodaily.com": ("Q5491013", "Macao Daily News", "MO", "quotidien"),
    "hojemacau.com.mo": ("Q10883989", "Hoje Macau", "MO", "journal"), "macaudailytimes.com.mo": ("Q6722698", "Macau Daily Times", "MO", "quotidien"),
    "times.co.sz": ("Q11897338", "Times of Eswatini", "SZ", "journal"), "spsrasd.info": ("Q7399503", "Sahara Press Service", "EH", "agence"),
    "dimma.fo": ("Q905548", "Dimmalætting", "FO", "journal"), "tcweeklynews.com": ("Q7855494", "Turks and Caicos Weekly News", "TC", "journal"),
    "fijisun.com.fj": ("Q5448141", "Fiji Sun", "FJ", "quotidien"), "bondia.ad": ("Q4893119", "Bondia", "AD", "journal"),
    "thevoicebw.com": ("Q7772963", "The Voice", "BW", "journal"), "thenational.com.pg": ("Q2413016", "The National", "PG", "journal"),
    "sosmediasburundi.org": ("Q120799780", "SOS Médias Burundi", "BI", "en ligne"),
}
# Médias d'un groupe cité par State Media Monitor, sous un nom que le rapprochement automatique ne voit pas.
ETAT_A_LA_MAIN = {
    "cgtn.com": "SMM-0438", "arabic.cgtn.com": "SMM-0438", "espanol.cgtn.com": "SMM-0438", "francais.cgtn.com": "SMM-0438", "russian.cgtn.com": "SMM-0438",
    "sb.by": "SMM-0186", "trtspor.com.tr": "SMM-0119", "samadubai.ae": "SMM-0252", "myanmaritv.com": "SMM-0509", "lagostelevision.com": "SMM-0412",
    "iha.com.tr": "SMM-0117", "tv7.ir": "SMM-0202", "tasnimnews.com": "SMM-0209", "jomhourieslami.com": "SMM-0205", "cctvplus.com": "SMM-0438",
    "cankaoxiaoxi.com": "SMM-0451", "news.by": "SMM-0188", "tvr.by": "SMM-0188", "7dney.by": "SMM-0187", "tvcubana.icrt.cu": "SMM-0566", "cvi.icrt.cu": "SMM-0566",
    "canalhabana.icrt.cu": "SMM-0566", "radiohc.cu": "SMM-0566", "kpl.gov.la": "SMM-0501", "lerenovateur.org.la": "SMM-0504", "pna.gov.ph": "SMM-0516",
    "sanews.gov.za": "SMM-0375", "amna.gr": "SMM-0036", "oneworld.press": "SMM-0127", "beijingreview.com.cn": "SMM-0437", "japanese.beijingreview.com.cn": "SMM-0437",
    "bjreview.com": "SMM-0437", "htv.com.vn": "SMM-0528", "tuoitre.vn": "SMM-0528", "tuoitrenews.vn": "SMM-0528",
    "pbcjamaica.org": "SMM-0572", "canal4.com.ni": "SMM-0608", "radionacional.com.ar": "SMM-0612",
}
# Propriétaire public ou politique d'après Wikidata, quand State Media Monitor ne dit rien : on dit le fait, sans juger la ligne.
GROUPE_PUBLIC = re.compile(r"^government\b|^gouvernement|ministry of|minist[eèé]r(e|io) d|council of ministers|cabinet of ministers|city council|municipality|prefecture$|"
                           r"committee of the chinese communist|communist youth union|revolutionary guard|armed forces|intendencia de|affairs office|federation of trade unions|"
                           r"confederation of labour|political warfare bureau|^national assembly$|chamber of deputies|of the state duma|ministry of defen[cs]e", re.I)
GROUPE_PARTI = re.compile(r"\bpart(y|ei|i|ido)\b|hezbollah|sinn féin|shiv sena|sverigedemokraterna|die linke", re.I)
ADRESSE_ETAT = re.compile(r"(^|\.)(gov|gouv|gob|go|mil|govt)\.[a-z]{2}(\.[a-z]{2})?$")
# Propriétaire laissé vide : Wikidata y met une personne ou une affaire qui porte son nom.
SANS_GROUPE = {"pupia.tv", "sbr.com.sg"}
# Pays tranchés à la main, quand les sources se contredisent ou se trompent ensemble : celui où la rédaction est établie.
RELUS = json.loads((RACINE / "referentiel/medias-pays.json").read_text(encoding="utf-8"))  # relus un par un ; sans pays : la rédaction n'a pas de siège prouvé
PAYS_TRANCHES = {
    "aljazeera.com.tr": ("QA", "chaîne du Qatar"), "almomento.net": ("DO", "journal de Saint-Domingue"), "diariolibre.com": ("DO", "journal de Saint-Domingue"),
    "teletica.com": ("CR", "télévision de San José"), "elfinancierocr.com": ("CR", "journal de San José"), "botasot.info": ("XK", "journal du Kosovo"),
    "runrun.es": ("VE", "site de Caracas"), "srna.rs": ("BA", "agence de la République serbe de Bosnie"), "timesca.com": ("KG", "rédaction de Bichkek"),
    "elle.com": ("US", "édition américaine"), "caixin.com": ("CN", "groupe de Pékin"), "caixinglobal.com": ("CN", "groupe de Pékin"),
    "asiatimes.com": ("HK", "rédaction de Hong Kong"), "hkcna.hk": ("HK", "agence de Hong Kong"), "parisstaronline.com": ("CA", "journal de Paris, en Ontario"),
    "indiawest.com": ("US", "journal de Californie"), "quamiekta.com": ("US", "journal bengali des États-Unis"), "meed.com": ("AE", "rédaction de Dubaï"),
    "theconversation.com": ("AU", "fondé à Melbourne ; une édition par pays"), "de.euronews.com": ("FR", "édition allemande d'une chaîne de Lyon"),
    "arabic.euronews.com": ("FR", "édition arabe d'une chaîne de Lyon"), "fourfourtwo.com": ("GB", "magazine de Londres"),
    "burmese.dvb.no": ("MM", "rédaction birmane"), "meduza.io": ("LV", "rédaction russe établie à Riga"), "theins.ru": ("LV", "rédaction russe établie à Riga"),
    "rferl.org": ("US", "média financé par les États-Unis, rédaction à Prague"), "meydan.tv": ("DE", "rédaction azerbaïdjanaise établie à Berlin"),
    "sudantribune.com": ("FR", "rédaction soudanaise établie à Paris"), "alquds.com": ("PS", "journal de Jérusalem-Est"),
    "litaliano.it": ("AR", "journal italien de Buenos Aires"), "losandes.com.pe": ("PE", "journal de Puno"), "gbc.gi": ("GI", "radio-télévision publique de Gibraltar"),
    "digitaljournal.com": ("CA", "rédaction de Toronto"), "theartnewspaper.com": ("GB", "rédaction de Londres"), "womenshealthmag.com": ("US", "édition américaine"),
    "thelocal.com": ("SE", "groupe de Stockholm"), "mirrorspectator.com": ("US", "journal arménien du Massachusetts"),
}
SANS_SIEGE = {d: raison for d, (pays, raison) in RELUS.items() if not pays}
PAYS_TRANCHES = {d: x for d, x in PAYS_TRANCHES.items() if d not in RELUS} | {d: (pays, raison) for d, (pays, raison) in RELUS.items() if pays}


def relu_a_la_main(d: str) -> tuple[str, str] | None:
    """« amharic.voanews.com » suit « voanews.com », sauf s'il a été relu pour lui-même."""
    if d in SANS_SIEGE:
        return None
    return PAYS_TRANCHES.get(d) or next((tuple(RELUS[p]) for p in parents(d) if RELUS.get(p, (None,))[0]), None)


def ajoutes(interdits: dict) -> dict[str, dict]:
    """Les médias de medias-ajoutes.json. Un site interdit ou refusé n'y entre pas, même écrit à la main."""
    bannis, r = {x["domaine"] for x in interdits["sites"]}, {}
    for d, x in json.loads((RACINE / "referentiel/medias-ajoutes.json").read_text(encoding="utf-8")).items():
        if any(p in bannis or p in REFUS for p in parents(d)) or len({urllib.parse.urlsplit(u).hostname for u in x["sources"]}) < 2 or not x["etabli"]:
            continue
        r[d] = {"domaine": d, "nom": x["nom"], "pays": x["pays"], "langues": x["langues"], "type": x["type"], "groupe": x["groupe"], "adresse": f"https://{d}/", "flux": None, "reconnu": True,
                "listes": ["relu à la main"], "pourquoi": f"cherché à la main, deux sources indépendantes : {', '.join(x['sources'])} ; pays : siège relu à la main ; {x['etabli']}", "etat": None, "conditions_lues_le": None}
    return r


def langues_des_pays() -> dict[str, set]:
    r = collections.defaultdict(set)
    for iso, l in sparql("langues-pays", "SELECT DISTINCT ?iso ?l WHERE { ?p wdt:P297 ?iso . ?p wdt:P37/wdt:P218 ?l }"):
        if c := code_pays(iso):
            r[c].add(l)
    return r


def apparier_smm(w: dict, iso: dict) -> tuple[dict, dict]:
    """Rapproche State Media Monitor de Wikidata, pays par pays, par le nom : média lui-même, ou propriétaire."""
    par_pays = collections.defaultdict(lambda: collections.defaultdict(set))
    acronymes = collections.defaultdict(lambda: collections.defaultdict(set))
    # Un ancien nom ou un surnom ne suffit pas pour une chaîne d'un groupe : une chaîne vendue garde son ancien nom en alias.
    vrais = collections.defaultdict(lambda: collections.defaultdict(set))
    for q, x in w.items():
        for c in {code_pays(c) for c in x["p17"]} - {None}:
            titres = {n.split("\x1f")[-1] for n in x["noms"]}
            for n in titres:
                vrais[c][cle_nom(n)].add(q)
            for n in titres | set(x["alias"]):
                if len(k := cle_nom(n)) >= 5:
                    par_pays[c][k].add(q)
                if re.fullmatch(r"[A-ZÀ-Ý0-9-]{3,8}", n):
                    acronymes[c][n].add(q)
    direct, proprio = {}, collections.defaultdict(dict)
    for e in smm():
        c = code_pays(iso.get(e["iso3"]))
        if not c:
            continue
        noms = [re.sub(r"\s*\([^)]*\)", "", e["entity"]).strip()] + re.findall(r"\(([^)]*)\)", e["entity"])
        actifs = [a.strip(" .") for a in re.split(r"[;:,|]| and | & ", re.sub(r"\([^)]*\)", "", e["main_assets"] or ""))]
        for rang, liste in ((0, noms), (1, actifs)):
            for n in liste:
                k = cle_nom(n)
                if rang == 0:
                    trouves = acronymes[c].get(n, set()) if re.fullmatch(r"[A-ZÀ-Ý0-9-]{3,8}", n) else par_pays[c].get(k, set()) if len(k) >= 5 else set()
                else:
                    trouves = vrais[c].get(k, set()) if len(k) >= 7 or re.fullmatch(r"[A-ZÀ-Ý0-9-]{3,8}", n) else set()
                    if len(trouves) > 1:
                        continue  # deux chaînes du même nom dans le même pays : on n'étiquette aucune des deux
                for q in trouves:
                    if q not in direct or rang < direct[q][0]:
                        direct[q] = (rang, e)
        for n in noms:
            if len(k := cle_nom(n)) >= 3:
                proprio[c][k] = e
    return direct, proprio


def voisins_d_interdits(w: dict, bannis: set[str]) -> dict[str, str]:
    """Les autres adresses d'une fiche Wikidata qui porte aussi une adresse interdite : souvent le même média, parfois un
    vandalisme. On ne publie pas l'accusation : ces sites, et ce qu'ils portent, ne sont pas reconnus. Ils attendent d'être
    relus, puis écrits dans MIROIRS."""
    r = {}
    for q, x in w.items():
        ds = [d for s in x["sites"] if (d := domaine(s))]
        if any(bannis & set(parents(d)) for d, _ in ds):
            r |= {d: q for d, profondeur in ds if profondeur <= 1}
    return r


def registre(interdits: dict) -> tuple[list[dict], dict]:
    w, iptv, flux = wikidata(), liste_iptv(), liste_flux()
    t15, t21 = liste_gdelt_pays()
    papier, lin, locale, vus = liste_newspaper(), liste_lin(), liste_locale(), gal()
    iso3 = dict(sparql("iso3", "SELECT DISTINCT ?a ?b WHERE { ?p wdt:P298 ?a ; wdt:P297 ?b }"))
    parle = langues_des_pays()
    territoires = collections.defaultdict(set)
    codes = " ".join(f'"{c}"' for c, s in STATUT.items() if s == "territoire")
    for q, c in sparql("territoires", f"SELECT DISTINCT ?m ?iso WHERE {{ {{ SELECT DISTINCT ?m WHERE {{ {BASE} }} }} ?m (wdt:P17|wdt:P131|wdt:P159|wdt:P495|wdt:P291)/wdt:P131* ?t . ?t wdt:P297 ?iso . VALUES ?iso {{ {codes} }} }}"):
        territoires[q].add(c)
    smm_direct, smm_proprio = apparier_smm(w, iso3)
    suivis = {e["smm_id"]: e for e in smm()}
    # State Media Monitor écrit parfois l'adresse elle-même parmi les titres du groupe.
    adresses = {}
    for e in suivis.values():
        for a in re.findall(r"\b((?:[a-z0-9-]+\.)+[a-z]{2,6})\b", (e["main_assets"] or "").lower()):
            adresses.setdefault(a.removeprefix("www."), e)
    titres = titres_wikidata()
    ecartes = {x["domaine"] for x in interdits["sites"]}
    voisins = voisins_d_interdits(w, {x["domaine"] for x in interdits["sites"] if x["motif"].startswith("interdit de diffusion")})
    aujourdhui = datetime.date.today().isoformat()

    # Un élément de Wikidata par nom de domaine : l'adresse la plus courte, puis le plus connu.
    candidats = collections.defaultdict(list)
    for q, x in w.items():
        for s in x["sites"]:
            if (d := domaine(s)) and d[1] <= 1:
                mort = any(v[:10] < aujourdhui for v in x["fin"] if v[:1].isdigit())
                candidats[d[0]].append((d[1], mort, -int((x["liens"] or ["0"])[0]), q, s))
    choisi = {}
    for d, c in candidats.items():
        c.sort()
        if c[0][0] == 1 and (len({x[3] for x in c}) > 1 or not (ACCUEIL.match(c[0][4]) or d in ADRESSES_SURES)):
            continue  # une page chez un éditeur, une institution ou un groupe : l'adresse n'est pas celle du média
        choisi[d] = c[0]

    domaines = set(choisi) | set(PETITS) | set(RAPPROCHES) | set().union(*(set(v) for v in flux.values())) | set(vus)
    domaines |= {d for d in locale if d in t15 or d in t21 or d in papier or d in lin}
    domaines |= {d for d, x in iptv.items() if x["genres"] & {"news", "general", "business", "public", "legislative"} and (d in t15 or d in t21 or d in vus or d in papier)}

    sortie, journal, attente = [], collections.defaultdict(list), []
    for d in sorted(domaines):
        if any(p in ecartes for p in parents(d)):
            journal["écartés"].append(d)
            continue
        cand = choisi.get(d)
        q = cand[3] if cand else None
        x = w[q] if q else {}
        # Wikidata décrit parfois le journal sans donner son adresse, ou avec l'ancienne : le même titre,
        # dans le même pays, dit par une liste tenue à la main, vaut présence.
        meme_titre = None
        if d in PETITS:
            q, x, cand, meme_titre = None, {}, None, PETITS[d][1]
        elif d in RAPPROCHES:
            q, meme_titre = (RAPPROCHES[d], None) if RAPPROCHES[d] in w else (None, RAPPROCHES[d])
            x = w[q] if q else {}
        elif not q:
            for n in ("hrafnagud", "giti", "fundus", "awesome-rss-feeds", "localnews"):
                y = locale.get(d) if n == "localnews" else flux[n].get(d)
                if y and y["nom"] and len(titres.get((y["pays"], cle_nom(y["nom"])), ())) == 1:
                    meme_titre = y["nom"]
                    break
        # Dans quelles listes figure-t-il ?
        listes = []
        if (q and x["hors"] is None) or meme_titre:
            listes.append("wikidata")
        lu = vus.get(d)
        if lu or d in t15 or (d in t21 and t21[d][2] >= 50):
            listes.append("gdelt")
        etatique = (0, suivis[ETAT_A_LA_MAIN[d]]) if d in ETAT_A_LA_MAIN else (0, adresses[d]) if d in adresses else smm_direct.get(q) if q else None
        if etatique:
            listes.append("smm")
        for n, l in (("newspaper", papier), ("localnews", locale), *flux.items()):
            if d in l:
                listes.append(n)
        if d in lin:  # la présence compte, pas la note : juger la qualité d'un journal n'est pas notre rôle
            listes.append("lin2023")
        tele = iptv.get(d)
        tele_info = bool(tele and tele["genres"] & {"news", "general", "business", "public", "legislative"})
        if tele_info:
            listes.append("iptv-org")

        # De quel pays ?
        voix, preuves, ext = collections.Counter(), collections.defaultdict(list), extension(d)

        def voter(pays, poids, qui):
            if pays:
                voix[pays] += poids
                preuves[pays].append(qui)

        if q:
            # Une marque qui a un site par pays : chaque extension est une édition nationale.
            autres = {extension(e[0]) for v in x["sites"] if (e := domaine(v))}
            if ext and d.rsplit(".", 1)[-1] not in EXT_LIBRES and len(autres) > 1:
                voter(ext, 12, "édition nationale")
            for cle, poids in (("p17", 6), ("p159", 4), ("p495", 3), ("p291", 2)):
                cs = {code_pays(c) for c in x[cle]} - {None}
                for c in sorted(cs):
                    voter(c, poids / len(cs), "Wikidata")
            # Deux fiches pour une même adresse : l'autre a aussi voix au chapitre.
            for _, _, _, autre, _ in [c for c in candidats[d] if c[0] == 0 and c[3] != q][:3]:
                cs = {code_pays(c) for c in w[autre]["p17"]} - {None}
                for c in sorted(cs):
                    voter(c, 6 / len(cs), "Wikidata, autre fiche")
            for c in sorted(territoires.get(q, ())):
                if ext == c or not ({code_pays(v) for v in x["p17"]} - {None, METROPOLES.get(c), c}):
                    voter(c, 9, "Wikidata")
        if etatique:
            voter(code_pays(iso3.get(etatique[1]["iso3"])), 5, "State Media Monitor")
        if d in locale:
            voter("US", 5, "LocalNewsDataset")
        for n in ("fundus", "awesome-rss-feeds", "hrafnagud", "giti"):
            if d in flux[n]:
                # giti donne parfois le pays couvert et non celui de l'éditeur.
                voter(flux[n][d]["pays"], 4 if flux[n][d].get("sur", True) else 3, NOM_LISTE[n] if flux[n][d].get("sur", True) else "pays couvert selon giti")
        if tele and len(tele["pays"]) <= 2:
            voter(code_pays(tele["pays"].most_common(1)[0][0]), 3, "iptv-org")
        relu = relu_a_la_main(d)
        fort = max(voix.values(), default=0) >= 3 or d in PETITS or bool(relu)
        # La table de 2015 part de l'extension : elle n'apporte rien quand elle dit la même chose qu'elle.
        if t15.get(d) != ext:
            voter(t15.get(d), 1.5, "GDELT")
        if d in t21 and t21[d][1] >= 0.4:
            voter(t21[d][0], 2 if t21[d][1] >= 0.6 else 1.5, "GDELT")
        # Sans autre source, GDELT suffit s'il dit deux fois la même chose, et nettement.
        if d in t21 and t21[d][1] >= 0.6 and t15.get(d) == t21[d][0] != ext:
            voter(t21[d][0], 0.1, "GDELT, deux relevés")
        libre = ext is not None and d.rsplit(".", 1)[-1] in EXT_LIBRES
        if ext:
            voter(ext, 0.4 if libre else 2.5, "extension du domaine")
        if not fort and lu and ext and not libre and set(lu["langues"]) & parle.get(ext, set()):
            voter(ext, 0.5, "langue des articles")
        # GDELT range la Palestine avec Israël, et les territoires avec leur métropole : le plus précis l'emporte.
        for petit, grand in [*METROPOLES.items(), ("PS", "IL")]:
            autres = [p for p in preuves[petit] if p != "GDELT"]
            if autres and voix[grand] and (petit != "PS" or set(preuves[grand]) <= {"GDELT", "GDELT, deux relevés"}) and "édition nationale" not in preuves[grand] and voix[petit] >= 4:
                voix[petit] += voix.pop(grand)
        if d in PETITS:
            voter(PETITS[d][2], 100, "Wikidata")
        if relu:
            voter(relu[0], 100, relu[1])
        if not voix:
            continue
        (pays, score), *suite = sorted(voix.items(), key=lambda v: (-v[1], v[0]))[:2]
        qui = list(dict.fromkeys(preuves[pays]))
        # L'extension seule ne prouve rien.
        if set(qui) <= {"extension du domaine"} or (not fort and len(qui) < 2):
            journal["pays inconnu"].append(d)
            continue
        if suite and suite[0][1] >= 0.75 * score:
            journal["pays disputé"].append((d, pays, preuves[pays], suite[0][0], preuves[suite[0][0]]))
            pays_sur = False
        else:
            pays_sur = True

        # GDELT et giti disent parfois le pays dont un média parle, et non celui où il est établi : seuls, ils ne prouvent rien.
        pays_prouve = bool(relu) or bool(set(qui) - {"GDELT", "GDELT, deux relevés", "pays couvert selon giti", "extension du domaine", "langue des articles"}) or (
            "extension du domaine" in qui and not libre and len(qui) >= 2)

        # Quel type, quel nom, quel groupe ?
        typ = x.get("type") if q else PETITS[d][3] if d in PETITS else None
        if not typ:
            typ = "radio ou télévision" if tele_info or "tv" in (locale.get(d, {}).get("support") or "").lower() else "journal" if d in locale else "en ligne"
        nom = nom_lisible(x["noms"]) if q else meme_titre if d in PETITS else ""
        nom = nom or next((flux[n][d]["nom"] for n in ("fundus", "hrafnagud", "giti", "awesome-rss-feeds") if d in flux[n] and flux[n][d]["nom"]), "")
        nom = nom or (tele or {}).get("nom") or (locale.get(d) or {}).get("nom") or d
        groupe = None
        if q:
            for p in ("P127", "P749", "P123"):
                par = collections.defaultdict(list)
                for o, l in x[p]:
                    par[o].append(l)
                noms_g = sorted(nom_lisible(v) for v in par.values())
                if noms_g:
                    groupe = noms_g[0]
                    break
        if not groupe:
            pistes = list((tele or {}).get("proprio", ())) + [(locale.get(d) or {}).get("proprio") or ""]
            groupe = next((p for p in sorted(pistes) if p and SOCIETE.search(p)), None)

        if d in SANS_GROUPE:
            groupe = None
        # « Une personne / Sa société » : seule la société est écrite.
        if groupe and "/" in groupe:
            groupe = next((g for g in map(str.strip, groupe.split("/")) if SOCIETE.search(g)), None)
        # Contrôlé par un État, selon State Media Monitor : le média, son groupe, ou un titre du même nom.
        e = etatique[1] if etatique else None
        for n in (groupe, nom):
            if not e and n and len(k := cle_nom(re.sub(r"\s*\([^)]*\)", "", n))) >= 3:
                e = smm_proprio[pays].get(k)
        if e and not etatique and cle_nom(nom) in smm_proprio[pays]:
            listes.append("smm")
        etat, independant = None, ""
        if e:
            groupe = re.sub(r"\s*\([^)]*\)", "", e["entity"]).strip()
            if e["class_2026"] in SMM_NON_INDEPENDANT:
                etat = {"controle": SMM_CLASSES[e["class_2026"]], "source": f"State Media Monitor 2026, {e['smm_id']}"}
            else:
                independant = SMM_CLASSES[e["class_2026"]]

        elif groupe and GROUPE_PUBLIC.search(groupe):
            etat = {"controle": "propriété publique", "source": f"Wikidata, propriétaire ou éditeur : {groupe}"}
        elif groupe and GROUPE_PARTI.search(groupe):
            independant = f"appartient à un parti ou à un mouvement politique, {groupe}, selon Wikidata"
        elif ADRESSE_ETAT.search(d):
            etat = {"controle": "propriété publique", "source": "adresse réservée aux services de l'État"}

        # Reconnu ou non, et pourquoi.
        decrit = [n for n in ("wikidata", "smm", "fundus", "localnews", "awesome-rss-feeds", "hrafnagud", "giti", "iptv-org") if n in listes]
        presse = [n for n in listes if n in ("newspaper", "lin2023", "localnews", "fundus", "awesome-rss-feeds", "hrafnagud", "giti", "smm")]
        manque = []
        if d in REFUS:
            manque.append(REFUS[d])
        if q and x["hors"]:
            manque.append(x["hors"])
        if INSTITUTION.search(d) or (re.search(r"(^|\.)(gov|gouv|gob|govt|mfa|president|parliament|un)\.", d + ".") and typ == "en ligne"):
            manque.append("site d'une institution")
        if cand and cand[1] and not (lu and lu["n"] >= 20 and set(listes) & {"hrafnagud", "giti", "fundus", "smm", "iptv-org"}):
            manque.append("a cessé de paraître selon Wikidata")
        if len(listes) < 2:
            manque.append("une seule liste" if listes else "aucune liste")
        if not decrit:
            manque.append("rédaction non identifiée")
        elif typ == "radio ou télévision" and not (presse or tele_info or x.get("publique") or any(INFO.search(g) for g in x.get("genre", ()))):
            manque.append("radio ou télévision sans preuve d'information")
        elif x.get("magazine") and not presse:
            manque.append("magazine sans preuve d'information générale")
        if not pays_sur:
            manque.append("pays disputé")
        elif not pays_prouve or d in SANS_SIEGE:
            manque.append(f"pays non prouvé, {SANS_SIEGE[d]}" if d in SANS_SIEGE else "pays non prouvé")
        if v := next((p for p in parents(d) if p in voisins), None):
            manque.append("même fiche Wikidata qu'un site interdit")
            journal["à relire : même fiche qu'un site interdit"].append((d, voisins[v]))
        reconnu = not manque
        if not reconnu and not (q and "wikidata" in listes) and lu and (d in t21 or d in t15):
            for k in (cle_nom(lu["nom"]), cle_nom(d.split(".")[0])):
                if titres.get((pays, k)):
                    journal["titres à rapprocher"].append((pays, lu["n"], d, lu["nom"], sorted(titres[pays, k])[:3]))
                    break
        # Une radio ou une télévision que personne d'autre ne cite ne dit rien de la presse d'un pays.
        if not reconnu and typ == "radio ou télévision" and not lu and not set(listes) - {"wikidata", "iptv-org", "gdelt"}:
            journal["radios et télévisions laissées de côté"].append(d)
            continue
        if not reconnu and cand and cand[1] and not lu:
            journal["titres disparus"].append(d)
            continue
        if not reconnu and x.get("magazine") and not lu:
            journal["magazines laissés de côté"].append(d)
            continue
        # Une extension nationale et la bonne langue ne font pas un journal : le plombier du coin les a aussi.
        if not reconnu and not set(listes) - {"gdelt"}:
            journal["dans aucune liste de presse"].append(d)
            continue
        if not reconnu and ("site d'une institution" in manque or ADRESSE_ETAT.search(d)):
            journal["sites d'institutions"].append(d)
            continue
        # Ni reconnu, ni lu : il ne sert à rien, sauf dans un pays où l'on cherche encore des titres.
        if not reconnu and not lu:
            attente.append(len(sortie))

        langues = sorted({l for l in x.get("langue", ()) if re.fullmatch(r"[a-z]{2,3}", l)}) if q else []
        langues = langues or sorted({flux[n][d]["langue"][:2] for n in ("hrafnagud", "giti") if d in flux[n] and flux[n][d].get("langue")})
        if lu:
            total = sum(lu["langues"].values())
            vues = [l for l, n in lu["langues"].items() if re.fullmatch(r"[a-z]{2,3}", l) and n >= max(2, total * 0.15)]
            langues = sorted(set(langues) | set(vues)) if total >= 5 else langues or sorted(vues)
        dit = f"pays : {', '.join(qui)}".replace("GDELT, GDELT, deux relevés", "GDELT, deux relevés")
        if reconnu:
            pourquoi = f"{len(listes)} listes, rédaction décrite par {', '.join(NOM_LISTE[n] for n in decrit)} ; {dit}"
        else:
            pourquoi = f"{', '.join(dict.fromkeys(manque))} ; {dit}"
        if independant:
            pourquoi += f" ; {independant}" + ("" if "Wikidata" in independant else " (State Media Monitor 2026)")
        if lu:
            pourquoi += " ; vu dans GDELT en décembre 2026"
        sortie.append({
            "domaine": d, "nom": re.sub(r"\s+", " ", nom).strip()[:120], "pays": pays, "langues": langues, "type": typ, "groupe": groupe,
            "adresse": f"https://{d}/", "flux": None, "reconnu": reconnu, "listes": listes, "pourquoi": pourquoi, "etat": etat,
            "conditions_lues_le": None,
        })
    par_pays = collections.Counter(m["pays"] for m in sortie if m["reconnu"])
    inutiles = {i for i in attente if par_pays[sortie[i]["pays"]] >= 10}
    journal["ni reconnus ni lus"] = [sortie[i]["domaine"] for i in sorted(inutiles)]
    sortie = [m for i, m in enumerate(sortie) if i not in inutiles]
    # Des pays où les listes ne connaissent presque rien : quelques médias cherchés à la main, avec deux sources indépendantes chacun.
    deja, neufs = {m["domaine"] for m in sortie if m["reconnu"]}, ajoutes(interdits)
    sortie = sorted([m for m in sortie if m["domaine"] in deja or m["domaine"] not in neufs] + [m for d, m in neufs.items() if d not in deja], key=lambda m: m["domaine"])
    # Une édition ou une rubrique appartient au même groupe que le site qui la porte.
    table = {m["domaine"]: m for m in sortie}
    for m in sortie:
        haut = next((p for p in list(parents(m["domaine"]))[1:] if p in table), None)
        if haut and table[haut]["pays"] == m["pays"]:
            m["groupe"] = m["groupe"] or table[haut]["groupe"]
            m["etat"] = m["etat"] or table[haut]["etat"]
    return sortie, journal


# ---------------------------------------------------------------- les comptes

def trouver(table: dict, d: str) -> str | None:
    return next((p for p in parents(d) if p in table), None)


def croiser(medias: list[dict], interdits: dict, cumul: dict, plateformes: int) -> dict:
    table, ecartes = {m["domaine"]: m for m in medias}, {x["domaine"]: x for x in interdits["sites"]}
    r, manquants, tus = collections.Counter({"articles": plateformes, "articles de plateformes, laissés de côté": plateformes}), [], []
    for d, x in cumul.items():
        r["articles"] += x["n"]
        r["domaines"] += 1
        if trouver(ecartes, d):
            r["articles exclus"] += x["n"]
        elif t := trouver(table, d):
            r["articles du registre"] += x["n"]
            r["domaines du registre"] += 1
            if table[t]["reconnu"]:
                r["articles de médias reconnus"] += x["n"]
                r["domaines reconnus"] += 1
            else:
                tus.append((x["n"], d))
        else:
            manquants.append((x["n"], d))
    return {"comptes": dict(r), "part du registre": round(r["articles du registre"] / r["articles"], 3),
            "part des médias reconnus": round(r["articles de médias reconnus"] / r["articles"], 3),
            "manquants": [f"{d} {n}" for n, d in sorted(manquants, reverse=True)[:100]],
            "au registre mais non reconnus": [f"{d} {n}" for n, d in sorted(tus, reverse=True)[:100]]}


def bilan(medias: list[dict]) -> dict:
    onu = [c for c in PAYS if STATUT[c] != "territoire"]
    rec = [m for m in medias if m["reconnu"]]
    par, groupes, sans = collections.Counter(m["pays"] for m in rec), collections.defaultdict(set), collections.Counter()
    for m in rec:
        if m["groupe"]:
            groupes[m["pays"]].add(cle_nom(m["groupe"]) or m["groupe"])
        else:
            sans[m["pays"]] += 1
    tous = collections.Counter(m["pays"] for m in medias)
    return {
        "medias": len(medias), "reconnus": len(rec),
        "pays avec un média reconnu": sum(par[c] > 0 for c in onu), "pays avec un média": sum(tous[c] > 0 for c in onu),
        "territoires avec un média reconnu": sum(par[c] > 0 for c in PAYS if STATUT[c] == "territoire"),
        "pays avec trois groupes connus et différents": sum(len(groupes[c]) >= 3 for c in onu),
        "pays avec trois médias de groupes différents ou inconnus": sum(len(groupes[c]) + sans[c] >= 3 for c in onu),
        "sans média reconnu": [c for c in PAYS if not par[c]], "sans aucun média": [c for c in PAYS if not tous[c]],
        "types": dict(collections.Counter(m["type"] for m in rec)), "contrôlés par un État": sum(m["etat"] is not None for m in medias),
        "contrôlés et reconnus": sum(m["etat"] is not None for m in rec), "groupe connu": sum(m["groupe"] is not None for m in rec),
        "vus dans GDELT": sum("vu dans GDELT" in m["pourquoi"] for m in rec),
        "par pays": dict(par.most_common()),
        "listes": dict(collections.Counter(l for m in medias for l in m["listes"]).most_common()),
    }


def ecrire(nom: str, tete: dict, cle: str, lignes: list[dict]) -> None:
    """Une ligne par entrée : le fichier se relit et se compare sans peine."""
    morceaux = [f' {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False, indent=1).replace(chr(10), chr(10) + " ")}' for k, v in tete.items()]
    morceaux.append(f' "{cle}": [\n  ' + ",\n  ".join(json.dumps(x, ensure_ascii=False) for x in lignes) + "\n ]")
    (RACINE / "referentiel" / nom).write_text("{\n" + ",\n".join(morceaux) + "\n}\n", encoding="utf-8", newline="\n")


def ranger(medias: list[dict]) -> None:
    """Les médias reconnus, un par ligne ; des autres, seulement le domaine et le pays, pour compter."""
    (RACINE / "referentiel/medias.json").write_text(registre_lu.compacter([m for m in medias if m["reconnu"]]), encoding="utf-8", newline="\n")
    autres = collections.defaultdict(list)
    for m in medias:
        if not m["reconnu"]:
            autres[m["pays"]].append(m["domaine"])
    lignes = ",\n".join(f"{json.dumps(p)}: {json.dumps(' '.join(sorted(d)))}" for p, d in sorted(autres.items()))
    (RACINE / "referentiel/inscrits.json").write_text("{\n" + lignes + "\n}\n", encoding="utf-8", newline="\n")


def principal() -> int:
    global FRAIS
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--frais", action="store_true")
    a.add_argument("--gal", nargs="+", metavar="AAAAMMJJ")
    a.add_argument("--croiser", type=pathlib.Path, metavar="DOSSIER")
    o = a.parse_args()
    FRAIS = o.frais
    if o.gal:
        for j in o.gal:
            relever_gal(j)
        return 0
    if o.croiser:
        medias = [dataclasses.asdict(m) for m in registre_lu.Registre().medias.values()]
        interdits = json.loads((RACINE / "referentiel" / "exclus.json").read_text(encoding="utf-8"))
        print(json.dumps(croiser(medias, interdits, *gal_dossier(o.croiser)), ensure_ascii=False, indent=1))
        return 0
    interdits = exclus()
    medias, journal = registre(interdits)
    sites = interdits.pop("sites")
    ecrire("exclus.json", interdits, "sites", sites)
    ranger(medias)
    b = bilan(medias)
    (BRUT / "bilan.json").write_text(json.dumps({"bilan": b, "journal": journal}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in b.items() if k != "par pays"}, ensure_ascii=False, indent=1))
    print({k: len(v) for k, v in journal.items()}, len(sites), "sites exclus")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
