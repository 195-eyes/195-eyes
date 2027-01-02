"""Le robot des listes : il relit les listes officielles et dit à la chaîne ce qui a changé.

    python chaine/listes.py <listes.json>

- Les médias interdits (annexe XV du règlement 833/2014, annexes I et V du règlement 2024/2642), chaque semaine, chez l'Office des
  publications de l'Union : la dernière version consolidée, puis les actes parus depuis, qu'elle ne contient pas encore.
  Un nom que le dépôt ne connaît pas fait sortir tout média du registre qui lui ressemble ; dans le doute, il sort aussi.
- Les votes en France, nationaux et locaux, chaque semaine, dans les données ouvertes du Journal officiel : le décret qui convoque les électeurs.
- Les noms de pays d'Unicode CLDR, chaque mois : le robot dit ce qui diffère, et ne change rien.

Le robot ajoute, il ne retire jamais : ni un site, ni une date. Pour corriger une erreur, une personne met à jour `exclus.json`, puis
efface la ligne. Une liste illisible garde ce qu'on savait, et se signale. La machine copie le fichier dans referentiel/, à côté du
dépôt ; le registre et le silence le lisent.
"""
import contextlib
import copy
import datetime
import functools
import html
import io
import json
import pathlib
import re
import sys
import tarfile
import unicodedata
import urllib.parse

import reseau
import robots
from edition import silence
from referentiel.pays import COURTS, SOURCE
from registre import REFERENTIEL, Media, Registre

SEMAINE, MOIS = datetime.timedelta(days=6), datetime.timedelta(days=27)
VIDE = {"lectures": {}, "non_lues": {}, "sites": {}, "votes": [], "noms": [], "disparus": {}, "a_relire": {}}


@functools.cache
def _regles(hote: str) -> robots.Regles:
    return robots.regles(hote)


def _ferme(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    return "" if _regles(p.hostname or "").permet(p.path + (f"?{p.query}" if p.query else "")) else "robots.txt"


def lire(url: str, **entetes: str) -> bytes:
    if motif := _ferme(url):
        raise reseau.Refus(motif)
    return reseau.lire(url, entetes=entetes, refuse=_ferme)[0]


def _depot(nom: str) -> dict:
    return json.loads((REFERENTIEL / nom).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- les médias interdits

CELLAR = "https://publications.europa.eu/"
QUESTION = """PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
SELECT DISTINCT ?c WHERE {{ ?b cdm:resource_legal_id_celex "{}"^^<http://www.w3.org/2001/XMLSchema#string> .
{{ ?w cdm:act_consolidated_consolidates_resource_legal ?b }} UNION {{ ?w cdm:resource_legal_amends_resource_legal ?b }}
?w cdm:resource_legal_id_celex ?c }}"""
INTERDIT = "interdit de diffusion dans l'Union européenne"
GEL = "nommé à l'annexe I du règlement (UE) 2024/2642 (gel des avoirs)"
# Pour chaque règlement : son numéro CELEX, son numéro dans les textes, et l'annexe des interdits de diffusion.
REGLEMENTS = {"ue-833": ("32014R0833", "833/2014", "XV"), "ue-2642": ("32024R2642", "2024/2642", "V")}
ENTETE = re.compile(r"list of|name\b|date of|identifying|statement of|▼|►|\[|\W*$|[\d.\s]*$", re.I)


def texte(page: bytes) -> str:
    """Une ligne par paragraphe ou par case, sans ligne vide."""
    s = re.sub(r"(?i)</(p|div|td|tr|table|h\d|li)>|<br[^>]*>", "\n", page.decode("utf-8"))
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t\xa0]+", " ", html.unescape(re.sub(r"<[^>]+>", "", s)))).strip() + "\n"


def acte(celex: str) -> str:
    """Le texte anglais : c'est celui que lit exclus.json, et les noms y sont en lettres latines."""
    return texte(lire(f"{CELLAR}resource/celex/{celex}", accept="application/xhtml+xml", **{"accept-language": "eng"}))


def versions(celex: str) -> tuple[str, list[str]]:
    """La dernière version consolidée, et tous les règlements qui ont modifié celui-ci."""
    url = f"{CELLAR}webapi/rdf/sparql?" + urllib.parse.urlencode({"query": QUESTION.format(celex), "format": "application/sparql-results+json"})
    # Plusieurs machines répondent à cette adresse, et certaines ont des jours de retard : on demande huit fois, on garde tout.
    tous = {x["c"]["value"] for _ in range(8) for x in json.loads(lire(url))["results"]["bindings"]}
    return max(c for c in tous if re.fullmatch(rf"0{celex[1:]}-\d{{8}}", c)), sorted(c for c in tous if re.fullmatch(r"3\d{4}R\d{4}", c))


def _lignes(bloc: str) -> list[str]:
    return [n for l in bloc.split("\n") if not ENTETE.match(l) and (n := l.strip(" ‘’“”.;"))]


def _noms(bloc: str) -> dict[str, tuple]:
    return {n: (INTERDIT, n, ()) for n in _lignes(bloc)}


def entites(t: str) -> dict[str, tuple]:
    """Les sociétés de l'annexe I : pour chacune, tous ses noms, et l'adresse de ses sites."""
    m = re.search(r"B\.\s*Legal persons, entities and bodies", t)
    r = {}
    for e in re.split(r"(?m)^‘?\d+\.\n", re.split(r"(?m)^ANNEX ", t[m.end():])[0])[1:] if m else ():
        nom, *suite = e.strip().split("\n")
        autres = [l for l in suite[:6] if re.match(r"\W*(a\.?k\.?a|russian:|french:|translit)", l, re.I)]
        sites = re.findall(r"((?:[a-z0-9-]+\.)+[a-z]{2,})(?:/\S*)?", " ".join(l for l in suite if l.startswith("Website")).lower())
        r[nom.strip(" ‘’;")] = (GEL, " / ".join([nom, *autres]), tuple(d.removeprefix("www.") for d in sites))
    return r


def consolide(t: str, annexe: str) -> dict[str, tuple]:
    m = re.search(rf"(?ms)^ANNEX {annexe}\n(List of legal persons, entities or bodies .*?)(?=^ANNEX |^\(\n|\Z)", t)
    if not m:
        raise ValueError(f"l'annexe {annexe} a changé de forme")
    return _noms(m[1])


def ajoutes(t: str, numero: str, annexe: str) -> dict[str, tuple] | None:
    """Les noms qu'un acte ajoute à l'annexe. Rien (None) s'il la modifie d'une façon que nous ne savons pas lire."""
    ici = rf"Annex {annexe} (?:to|of) Regulation \(EU\) (?:No )?{numero}"
    r = _noms("\n".join(re.findall(rf"(?ms)(?:{ici}[^\n]*:\n[‘“]|^[‘“]ANNEX {annexe}\n)(.*?)[’”][.;]*\n(?![‘“])", t)))
    touche = re.search(rf"{ici}[^\n]*(?:amended|added|replaced)|\bAnnex {annexe} is (?:amended|replaced)|added as Annex {annexe}\b", t)
    return r if r or not touche else None


CYRILLIQUE = str.maketrans(dict(zip("абвгдезиклмнопрстуфыэ", "abvgdeziklmnoprstufie", strict=True)) | {
    "ж": "zh", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ь": "", "ю": "iu", "я": "ia"})
SOCIETE = frozenset("the llc ltd jsc pjsc inc ooo ano oao zao gmbh".split())


@functools.cache
def _mots(s: str) -> tuple[str, ...]:
    """« Izvestija », « Izvestia » et « Известия » s'écrivent pareil : lettres latines, sans accent, i pour j et y, sans lettre double."""
    s = "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c)).translate(CYRILLIQUE)
    return tuple(re.sub(r"([^\W\d])\1+", r"\1", re.sub("[jy]", "i", m)) for m in re.findall(r"[^\W_]+", s) if m not in SOCIETE)


def ressemblent(noms: str, medias: list[Media], large: bool = True) -> dict[str, str]:
    """Les médias que ces noms peuvent désigner, et comment : « même nom », ou « nom proche » si « large »."""
    formes = [m for f in re.split(r"[/(),:;]|\s[-–]|[-–]\s|\ba\.?k\.?a\b\.?|\b(?:Russian|French|Transliteration)\b", noms) if (m := _mots(f)) and len("".join(m)) > 1]
    r = {}
    for m in medias:
        site = m.domaine.split(".")
        site = "".join(_mots(site[-3] if len(site) > 2 and site[-2] in reseau.SECONDS else site[-2]))
        nom, groupe = _mots(m.nom), _mots(m.groupe or "")
        for f in formes:
            colle, n = "".join(f), len(f)
            if colle in (site, "".join(nom)):
                r[m.domaine] = "même nom"
            elif large and (any(g[i:i + n] == f for g in (nom, groupe) for i in range(len(g))) or len(colle) > 4 and site.startswith(colle) or len(nom) > 1 and f[:len(nom)] == nom):
                r.setdefault(m.domaine, "nom proche")
    return r


def interdits(r: dict, jour: str, cle: str) -> str:
    celex, numero, annexe = REGLEMENTS[cle]
    depot, gel = _depot("exclus.json"), entites if cle == "ue-2642" else lambda _: {}
    derniere, actes = versions(celex)
    t = acte(derniere)
    lus = consolide(t, annexe) | gel(t)
    relue = depot["sources"][cle]["adresse"].rpartition(":")[2]  # la version que le dépôt a prise en compte
    if cle == "ue-833":
        connus = _noms("\n".join(depot["annexe_xv"]))
    else:
        v = t if relue == derniere else acte(relue)
        connus = consolide(v, annexe) | gel(v)
    if len(connus.keys() & lus.keys()) < len(connus) / 2:
        raise ValueError(f"{len(lus)} noms lus, {len(connus)} connus : la liste a changé de forme")
    revoir = []
    for a in actes:
        if f"{int(a[6:])}/{a[1:5]}" in t or f"{a[1:5]}/{int(a[6:])}" in t:
            continue  # la version consolidée le contient déjà
        try:
            v = acte(a)
        except reseau.Refus as e:
            revoir.append(f"{a} modifie le règlement {numero}, et ne se lit pas encore ({e})")
            continue
        plus = ajoutes(v, numero, annexe)
        if plus is None:
            revoir.append(f"{a} modifie l'annexe {annexe} du règlement {numero}, sans nom lisible")
        lus |= (plus or {}) | gel(v)
    deja, medias = {x["domaine"] for x in depot["sites"]}, list(Registre().medias.values())
    for nom, (motif, noms, sites) in lus.items():
        if connus.get(nom) == (motif, noms, sites):
            continue
        # Un texte qui donne l'adresse lève le doute : on n'y ajoute que les médias du même nom.
        trouves = ressemblent(noms, medias, large=not sites) | dict.fromkeys(sites, "adresse du texte officiel")
        for d in sorted(trouves.keys() - deja):
            r["sites"].setdefault(d, {"nom": nom, "motif": motif, "lien": trouves[d], "source": cle, "depuis": jour})
        revoir.append(f"{nom} : nom nouveau, {motif} ; sites écartés : {sum(x['nom'] == nom for x in r['sites'].values())}")
    for nom in connus.keys() - lus.keys():
        r["disparus"].setdefault(nom, {"source": cle, "depuis": jour})
    r["a_relire"][cle] = {x: r["a_relire"].get(cle, {}).get(x, jour) for x in revoir}
    return derniere


# ---------------------------------------------------------------- les votes en France

JO = "https://echanges.dila.gouv.fr/OPENDATA/JORF/"
MOIS_FR = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
# Le titre du décret dit tout : « d'un député (3e circonscription…) », les sénateurs, une seule commune ou une province ne sont pas
# un vote de tout le pays. Le renouvellement de toutes les communes, de tous les départements ou de toutes les régions en est un.
VOTE = re.compile(r"convocation des (?:électeurs|collèges électoraux) .{0,60}?élection (?:du (?P<Présidentielle>Président de la République)|(?P<Législatives>des députés)|des représentants\b.*?(?P<Européennes>Parlement européen))"
                  r"|(?P<Référendum>portant organisation (?:du|d.un) référendum|décid\w+ de soumettre .* au référendum)|portant (?P<Dissolution>dissolution de l.Assemblée nationale)"
                  r"|(?P<Locales>(?:renouvellement (?:général |intégral )?des|élections? des) (?:conseils|conseillers) (?:municipaux|départementaux|régionaux))", re.I)
LOCAL = re.compile(r"circonscription|\blocal\b|partielle|complémentaire|canton|(?:la|les) communes? d", re.I)
SECOND = {"Présidentielle": 14, "Législatives": 7, "Locales": 7}  # Constitution, article 7 ; Code électoral, article L. 56
AVANCE = datetime.timedelta(days=200)


def _clair(xml: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", xml))).strip()


def decrets(archive: bytes) -> dict[str, dict]:
    """Les décrets d'un jour qui appellent tout le pays à voter : leur titre, leur date, et le texte de leurs articles."""
    r = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r|gz") as t:
        for m in t:
            if not m.isfile() or "/article/" not in m.name or m.size > 5_000_000:
                continue
            brut = t.extractfile(m).read()
            if not re.search("convocation des|référendum|dissolution de".encode(), brut):
                continue
            x = brut.decode("utf-8", "replace")
            titre, publie = re.search(r"(?s)<TITRE_TXT[^>]*>(.*?)</TITRE_TXT>", x), re.search(r'<TEXTE cid="(\w+)" date_publi="([\d-]{10})"[^>]* nature="DECRET"', x)
            if titre and publie and (v := VOTE.search(titre := _clair(titre[1]))) and not LOCAL.search(titre):
                d = r.setdefault(publie[1], {"nom": v.lastgroup, "titre": titre, "publie": publie[2], "texte": ""})
                d["texte"] += " " + _clair(" ".join(re.findall(r"(?s)<BLOC_TEXTUEL>(.*?)</BLOC_TEXTUEL>", x)))
    return r


def dimanches(d: dict) -> list[datetime.date]:
    """Les dimanches à venir que nomme le décret. S'il n'en nomme qu'un, la loi donne le second tour."""
    publie = datetime.date.fromisoformat(d["publie"])
    r = set()
    for j, m, a in re.findall(rf"\b(\d{{1,2}})(?:er)? ({'|'.join(MOIS_FR)}) (\d{{4}})\b", d["texte"].lower()):
        with contextlib.suppress(ValueError):
            r.add(datetime.date(int(a), MOIS_FR.index(m) + 1, int(j)))
    r = {x for x in r if x.weekday() == 6 and publie < x <= publie + AVANCE}
    if len(r) == 1 and d["nom"] in SECOND:
        r |= {x + datetime.timedelta(days=SECOND[d["nom"]]) for x in r}
    return sorted(r)


def votes(r: dict, jour: str, cle: str) -> str:
    depot = _depot("elections-france.json")
    connus = {p[1] for v in [*depot["votes"], *r["votes"]] for x in [v, *v.get("possibles", ())] for p in x["silence"] or ()}
    vus = sorted(set(re.findall(r'href="(JORF_\d{8}-\d{6}\.tar\.gz)"', lire(JO).decode("latin-1"))))
    if not vus:
        raise ValueError("aucun Journal officiel dans la liste")
    dix = datetime.date.fromisoformat(depot["lu_le"]) - datetime.timedelta(days=10)
    dernier = r["lectures"].get(cle, {}).get("version") or f"JORF_{dix:%Y%m%d}"
    revoir = r["a_relire"].setdefault(cle, {})
    if vus[0] > dernier:
        revoir.setdefault(f"des Journaux officiels manquent entre {dernier[5:13]} et {vus[0][5:13]}", jour)
    for f in vus:
        if f <= dernier:
            continue
        for d in decrets(lire(JO + f)).values():
            if d["publie"] < f"{dix}":
                continue  # un vieux décret, que l'administration a corrigé
            if not (jours := dimanches(d)):
                revoir.setdefault(f"{d['titre']} : aucune date lisible", jour)
            for x in jours:
                silences = [silence.paris(x - datetime.timedelta(days=1), 0).strftime(silence.HEURE), silence.paris(x, 20).strftime(silence.HEURE)]
                if silences[1] not in connus:
                    connus.add(silences[1])
                    r["votes"].append({"nom": d["nom"], "date": str(x), "silence": [silences], "decret": d["titre"], "depuis": jour})
        # Chaque jour lu reste lu, même si le suivant ne répond pas.
        r["lectures"][cle] = {"le": r["lectures"].get(cle, {}).get("le", ""), "version": f}
    return vus[-1]


# ---------------------------------------------------------------- les noms de pays

VERSION = "https://registry.npmjs.org/cldr-core/latest"


def noms(r: dict, _jour: str, _cle: str) -> str:
    v = json.loads(lire(VERSION))["version"]
    if not re.fullmatch(r"\d+(\.\d+)+", v):
        raise ValueError("version de CLDR illisible")
    pays, ecarts = _depot("pays.json"), []
    for l in pays["langues"]:
        t = json.loads(lire(SOURCE.format(v=v, l=l)))["main"][l]["localeDisplayNames"]["territories"]
        for p in pays["pays"]:
            c = p["code"]
            n = t.get(COURTS.get(c, c)) or t.get(c, "")
            if (n.replace("\u2019", "'") if l == "fr" else n) != p["noms"][l]:
                ecarts.append({"code": c, "langue": l, "ici": p["noms"][l], "cldr": n})
    r["noms"] = ecarts
    return v


# ----------------------------------------------------------------

LISTES = {"ue-833": (SEMAINE, interdits), "ue-2642": (SEMAINE, interdits), "journal-officiel": (SEMAINE, votes), "cldr": (MOIS, noms)}


def relire(r: dict, cle: str, aujourdhui: datetime.date) -> None:
    """Relit une liste si son heure est venue. Quoi qu'il arrive, ce qu'on savait reste."""
    patience, lecture = LISTES[cle]
    le, jour = r["lectures"].get(cle, {}).get("le"), str(aujourdhui)
    if le and aujourdhui - datetime.date.fromisoformat(le) < patience:
        return
    try:
        version = lecture(r, jour, cle)
    except Exception as e:  # noqa: BLE001 — une liste illisible n'arrête ni les autres, ni la chaîne
        r["non_lues"][cle] = {"depuis": r["non_lues"].get(cle, {}).get("depuis", jour), "raison": str(e) or type(e).__name__}
    else:
        r["lectures"][cle] = {"le": jour, "version": version}
        r["non_lues"].pop(cle, None)


def principal() -> int:
    sortie = pathlib.Path(sys.argv[1])
    r = copy.deepcopy(VIDE) | (json.loads(sortie.read_text(encoding="utf-8")) if sortie.exists() else {})
    for cle in LISTES:
        relire(r, cle, datetime.datetime.now(datetime.UTC).date())
        neuf = sortie.with_name(sortie.name + ".neuf")
        neuf.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        neuf.replace(sortie)  # après chaque liste : ce qui est lu est gardé, même si la suite est coupée
    print(f"{len(r['sites'])} sites écartés, {len(r['votes'])} votes en plus, {len(r['noms'])} noms de pays qui diffèrent ; "
          f"à relire : {sum(map(len, r['a_relire'].values()))} ; listes non lues : {', '.join(r['non_lues']) or 'aucune'}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
