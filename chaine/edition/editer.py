"""Les vingt-quatre dernières heures, d'une mise à jour à l'autre : ce qui compte, ce qui se montre, ce qu'il faut traduire.

    python chaine/edition/editer.py <état.jsonl.gz> --tranche <tranche.jsonl.gz> --notes <notes.json ...> --heure 2026-12-31T09:00Z --a-traduire <fichier.jsonl> [--parts 6]

Avec « --parts 6 », la liste à traduire est partagée entre six fichiers (« fichier-1.jsonl »…), les titres les plus utiles en tête de chacun.

L'état garde une ligne par article utile des vingt-quatre dernières heures, avec les réponses des deux juges ; les autres ne sont
que comptés, heure par heure. Au-delà de vingt-quatre heures, tout s'efface. Les résumés servent aux juges et n'entrent jamais dans l'état :
un titre qui attend son tour plus d'une mise à jour est jugé sur le titre seul.
"""
import argparse
import collections
import datetime
import functools
import hashlib
import json
import pathlib
import re
import sys
import urllib.parse

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "chaine"), str(RACINE / "chaine/tri")]
import doublons  # noqa: E402
from edition import garde, quarts  # noqa: E402
from edition.juger import empreinte  # noqa: E402
from edition.tranche import ouvrir, ranger  # noqa: E402
import juge3  # noqa: E402
import meme  # noqa: E402
import mots  # noqa: E402
from juge3 import GRAND  # noqa: E402
from lieux import Lieux  # noqa: E402
from registre import Registre  # noqa: E402

FENETRE = datetime.timedelta(hours=24)
HEURE = "%Y-%m-%dT%H:%MZ"
MONTRES = 3
RESERVE = 5  # des titres de plus, pour une langue où aucun des premiers n'a de traduction sûre
LANGUES = ("fr", "en", "es", "pt", "ar", "de")
LONGUEUR, MOTS = range(20, 161), 25  # un titre plus long n'est plus un « très court extrait » : il compte, et ne se montre pas
COMPARES = 6  # événements proposés à « Comparer » ; il en restera trois au plus, une fois relus
SEPT, EVENEMENTS = 7, 3  # « Comparer » : sept pays, trois événements au plus
PEU = 8       # titres relus pour un événement qui ne sert qu'à « Passé inaperçu »
EN_ATTENTE = {"pas relu", "pas de témoin"}  # le temps a manqué : ce n'est pas un refus
TETES, FAIT = 3, "fait"  # au plus trois titres essayés pour représenter un événement ; le nom de cette question dans l'état et dans la liste à voter
MAL_COMPRIS = 3  # un titre refusé dans trois langues a été mal compris : ses autres traductions ne se montrent pas non plus
# Mesuré sur 450 traductions jugées à l'aveugle : 28 justes sur 32 quand trois autres langues au moins le refusaient, 395 sur 418 sinon.
TROUS = 8     # quarts d'heure : au-delà de deux heures qui manquent sur vingt-quatre, le site le dit
CONTROLE = RACINE / "referentiel/controle.json"  # ce que le contrôle de chaque semaine refuse (edition/controle.py)
RETRAITS = RACINE / "referentiel/retraits.json"  # les empreintes des titres retirés à la demande de quelqu'un (scripts/retirer.py)
# Un titre passe si le second juge est au moins aussi sûr. Le second nombre : quand le premier juge avait un doute.
# Chaque cran (referentiel/seuils.json, seuils-examens.json) monte ces seuils pour un pays, après des erreurs constatées.
SEUILS = ((0.93, 0.95), (0.95, 0.965), (0.96, 0.97), (0.965, 0.975))
NET = 0.965  # au-dessus, l'accord du petit modèle suffit pour compter ; en dessous, un titre ne se montre pas
CERTAIN = 0.968  # le second juge ne monte guère plus haut (0,971) : le non du petit ne suffit plus, le grand tranche (juge3.SECOURS)
REGLE = 3  # change quand les réponses gardées ne veulent plus dire la même chose
COIN = 1  # la question posée au grand pour le coin « à part » : elle change, et toutes ses réponses se redemandent
SURLIGNE = 2  # les questions sur les mots qui changent : de même
A_PART = (0.96, 0.965, 0.97, 0.975)


def identite(a: dict) -> str:
    return hashlib.blake2b(a["u"].encode(), digest_size=9).hexdigest()


# Ce qui suit le « ? » d'une adresse. Un numéro désigne l'article ; une provenance (« source », « utm_… ») n'y change rien. Relevé sur quatre jours.
NUMERO = re.compile(r"(?:news|article|art|story|post|doc|s)?_?id|id_?(?:noticia|article|news)|[na]id|(?:article|art|news)?_?(?:no|num)|idx|p|cntn_cd")
PROVENANCE = re.compile(r"(?:utm|ga|mc|ed|at)_.*|(?:fp|ifr)-.*|_|_gl|[fg]bclid|gclid|(?:d|cm)?src|source|from|ref|referr?er|referrerpost|homepageposition|ctrack|oaid|hpid|int_campaign|cmpid|tpcc|ncid"
                        r"|fm|rand|cmpt_cd|page_cd|blck_no|srs_cd|newsall|focusid|amp|output|share|lang_from")


def jumeau(a: dict) -> str:
    """Ce qui fait qu'un article est le même sous deux adresses : le média, le chemin et le titre. « www. », « m. » ou « ?source=… » n'y changent rien.
    Un numéro différent reste un autre article. Et un titre très court est souvent celui du site, le même partout : alors tout ce qui n'est pas une provenance compte."""
    p = urllib.parse.urlsplit(a["u"])
    fin = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True) if NUMERO.fullmatch(k.lower()) or (len(a["ti"]) < 30 and not PROVENANCE.fullmatch(k.lower()))]
    return hashlib.blake2b(f"{a['s']}\n{urllib.parse.unquote(p.path).rstrip('/').removesuffix('/amp')}\n{a['ti']}\n{sorted(fin)}".encode(), digest_size=5).hexdigest()


def noter(a: dict, notes: dict[str, list[float]]) -> dict:
    """L'article, avec les réponses du second juge pour chaque pays nommé : [non, à part, oui]. Sans réponse, le pays disparaît."""
    p = {}
    for pays, (sur, q) in a.get("p", {}).items():
        if s := notes.get(empreinte(q, a["x"])):
            p[pays] = [sur, round(s[2], 3), round(s[1], 3)]
    r = {k: v for k, v in a.items() if k not in ("p", "x")}
    return r | {"p": p} if p else r


class Fenetre:
    """Vingt-quatre heures de presse. « articles » : ceux qui servent. « lus » : combien on en a lu, par média et par heure."""

    def __init__(self, articles: list[dict] = (), lus: dict | None = None, tiers: dict | None = None):
        self.articles = {a["u"]: a for a in articles}
        self.lus: dict[str, dict[str, int]] = lus or {}  # « DE exemple.de 1 » → {heure: nombre}
        self.tiers: dict[str, float] = tiers or {}  # la réponse du troisième juge : « identité pays » → sûreté
        self.cotes: dict[str, float] = {}  # la même chose pour « à part »
        self.petits: dict[str, float] = {}  # « identité pays » → ce que le petit modèle a dit, et que le grand n'a pas encore tranché
        self.memes: dict[str, float] = {}  # « identité identité » → la sûreté que deux titres racontent le même événement ; « identité fait » → que ce titre raconte un fait précis
        self.mots: dict[str, dict] = {}  # identité → {"m": les mots qui disent ce qui s'est passé, "r": ceux de chaque traduction} (tri/mots.py)
        self.autres: dict[str, float] = {}  # « identité identité » → la sûreté que ces mots disent autre chose
        self.traductions: dict[str, dict] = {}  # identité → {"t": {...}, "r": {...}}
        self.prives: dict[str, int] = {}  # identité → 1 si le titre expose une personne privée, 0 sinon
        self.heure = ""  # la fin de la dernière tranche lue : la suivante commence là
        self.volumes: dict[str, dict[str, float]] = {}  # source → {heure: articles par heure}, sur huit jours
        self.faux: list[str] = []  # les pays dont un cas témoin vient d'être mal jugé
        self.vus: dict[str, set[str]] = {}  # heure → les articles déjà comptés : un flux redonne les mêmes pendant deux jours
        self.quarts: list[str] = []  # les quarts d'heure de GDELT vraiment lus, sur deux jours

    def ajouter(self, tranche, notes: dict) -> int:
        n, deja = 0, set(map(jumeau, self.articles.values())).union(*self.vus.values())
        # L'adresse principale d'un journal passe avant ses copies (« cdn. », « ?source=… ») : c'est elle que le lecteur ouvrira.
        for a in sorted(tranche, key=lambda a: (urllib.parse.urlsplit(a["u"]).hostname not in (a["s"], f"www.{a['s']}"), "?" in a["u"])):
            ici = {identite(a)[:10], jumeau(a)}
            if a["u"] in self.articles or ici & deja:
                continue
            n += 1
            deja |= ici
            self.vus.setdefault(a["t"][:13], set()).update(ici)
            heures = self.lus.setdefault(f"{a['de']} {a['s']} {a['r']}", {})
            heures[a["t"][:13]] = heures.get(a["t"][:13], 0) + 1
            b = noter(a, notes)
            if "p" in b or "k" in b:
                self.articles[a["u"]] = b
        return n

    def vieillir(self, fin: datetime.datetime) -> None:
        debut = (fin - FENETRE).strftime(HEURE)
        self.articles = {u: a for u, a in self.articles.items() if a["t"] >= debut}
        gardees = {k: {h: n for h, n in hs.items() if h >= debut[:13]} for k, hs in self.lus.items()}
        self.lus = {k: hs for k, hs in gardees.items() if hs}
        self.vus = {h: x for h, x in self.vus.items() if h >= debut[:13]}
        vus = {identite(a) for a in self.articles.values()}
        self.traductions = {i: t for i, t in self.traductions.items() if i in vus}
        self.tiers = {k: v for k, v in self.tiers.items() if k.split()[0] in vus}
        self.cotes = {k: v for k, v in self.cotes.items() if k.split()[0] in vus}
        self.prives = {i: q for i, q in self.prives.items() if i in vus}
        self.petits = {k: v for k, v in self.petits.items() if k.split()[0] in vus}

    def oublier_les_questions(self) -> None:
        """Une fois les événements accueillis : les réponses qui ne servent plus à personne s'en vont."""
        vus = {identite(a) for a in self.articles.values()}
        self.memes = {k: v for k, v in self.memes.items() if k.split()[0] in vus}
        self.mots = {i: v for i, v in self.mots.items() if i in vus}
        self.autres = {k: v for k, v in self.autres.items() if vus.issuperset(k.split())}

    def compter(self, sources: dict[str, int], fin: datetime.datetime, neufs: list[str] | None = None) -> None:
        """Ce que chaque source vient de donner, ramené à une heure : une mise à jour sautée ne fausse pas la comparaison.
        « neufs » : les quarts d'heure de GDELT lus cette fois. Les flux, eux, donnent toujours leurs deux derniers jours."""
        debut = datetime.datetime.strptime(self.heure, HEURE).replace(tzinfo=datetime.UTC) if self.heure else fin - FENETRE
        duree = max(1.0, min(FENETRE, fin - debut).total_seconds() / 3600)
        for s, n in sources.items():
            v = self.volumes.setdefault(s, {})
            v[fin.strftime(HEURE)] = round(n / (1 if s == "flux" else len(neufs) / 4 if neufs and s == "gdelt" else duree), 2)
            limite = (fin - datetime.timedelta(days=8)).strftime(HEURE)
            self.volumes[s] = {h: x for h, x in v.items() if h >= limite}
        self.heure = fin.strftime(HEURE)
        if neufs is not None:
            self.quarts = quarts.garder(self.quarts, neufs, fin)

    def sources(self) -> dict[str, str]:
        """Chaque source, comparée à elle-même à la même heure des jours d'avant, à une heure et demie près."""
        ici = datetime.datetime.strptime(self.heure, HEURE)
        r = {}
        for s, v in sorted(self.volumes.items()):
            ecarts = {h: (ici - datetime.datetime.strptime(h, HEURE)).total_seconds() / 3600 for h in v}
            r[s] = garde.source(v.get(self.heure, 0), [v[h] for h, e in ecarts.items() if e > 12 and min(e % 24, 24 - e % 24) <= 1.5])
        if r.get("gdelt") == "ok" and self.quarts and len(quarts.manquants(self.quarts, ici)) > TROUS:
            r["gdelt"] = "partiel"
        return r

    def recevoir(self, lignes) -> int:
        """Les réponses du troisième juge et les traductions, langue par langue. Ce que personne n'a eu le temps de confirmer sera redemandé."""
        n = 0
        for x in lignes:
            if "mots" in x:
                self.mots |= x["mots"]
                self.autres |= x["autres"]
                continue
            self.tiers |= {f"{x['id']} {p}": v for p, v in x.get("v", {}).items()}
            self.cotes |= {f"{x['id']} {p}": v for p, v in x.get("w", {}).items()}
            self.memes |= {f"{x['id']} {i}": v for i, v in x.get("m", {}).items()}
            self.petits = {k: v for k, v in self.petits.items() if not k.startswith(f"{x['id']} ")} | {f"{x['id']} {p}": v for p, v in x.get("e", {}).items()}
            if "q" in x:
                self.prives[x["id"]] = x["q"]
            refus = {l: r for l, r in x["r"].items() if r not in EN_ATTENTE}
            if x["t"] or refus:
                avant = self.traductions.get(x["id"], {"t": {}, "r": {}})
                self.traductions[x["id"]] = comprises(avant["t"] | x["t"], avant["r"] | refus)
                n += 1
        return n

    def par_pays(self) -> dict[str, dict]:
        """Ce que nous lisons de chaque pays : médias, médias reconnus, articles."""
        r: dict[str, dict] = {}
        for k, hs in self.lus.items():
            de, _, reconnu = k.split()
            x = r.setdefault(de, {"medias": 0, "reconnus": 0, "articles": 0})
            x["medias"] += 1
            x["reconnus"] += int(reconnu)
            x["articles"] += sum(hs.values())
        return r

    @classmethod
    def relire(cls, chemin: pathlib.Path) -> "Fenetre":
        f = cls()
        for x in ouvrir(chemin) if chemin.exists() else ():
            if "u" in x:
                f.articles[x["u"]] = x
            else:
                f.lus, f.tiers, f.traductions, f.faux = x["lus"], x["tiers"], x["traductions"], x["faux"]
                f.traductions = {i: comprises(**y) for i, y in f.traductions.items()}
                f.prives, f.heure, f.volumes, f.cotes = x["prives"], x["heure"], x["volumes"], x["cotes"] if x.get("coin") == COIN else {}  # une réponse à l'ancienne question ne vaut plus
                f.petits = x.get("petits", {})
                if x.get("regle") != REGLE:  # une vieille réponse ne dit pas si le titre peut se montrer : le grand doit encore le dire, ou tout se redemande
                    f.tiers = {k: juge3.ATTEND if v == juge3.MONTRE else v for k, v in f.tiers.items() if v < GRAND or v == juge3.MONTRE}
                f.memes, f.quarts = x.get("memes", {}), x.get("quarts", [])
                f.mots, f.autres = (x["mots"], x["autres"]) if x.get("surligne") == SURLIGNE else ({}, {})
                f.vus = {h: {s[i:i + 10] for i in range(0, len(s), 10)} for h, s in x.get("vus", {}).items()}
        return f

    def quitter(self, registre) -> int:
        """Un média que le registre ne connaît plus (exclu, ou qui vient de nous dire non) emporte tous ses articles, et n'est plus compté comme lu."""
        avant = len(self.articles)
        self.articles = {u: a for u, a in self.articles.items() if registre.trouver(a["s"])}
        self.lus = {k: hs for k, hs in self.lus.items() if registre.trouver(k.split()[1])}
        return avant - len(self.articles)

    def sans_vote(self) -> "Fenetre":
        """La même fenêtre, sans un seul article qui vise un vote en France."""
        f = Fenetre([a for a in self.articles.values() if "e" not in a], self.lus, self.tiers)
        f.traductions, f.prives, f.faux, f.heure, f.volumes, f.cotes = self.traductions, self.prives, self.faux, self.heure, self.volumes, self.cotes
        f.memes, f.quarts, f.petits, f.mots, f.autres = self.memes, self.quarts, self.petits, self.mots, self.autres
        return f

    def garder(self, chemin: pathlib.Path) -> None:
        ranger(chemin, [{"regle": REGLE, "coin": COIN, "lus": self.lus, "tiers": self.tiers, "cotes": self.cotes, "petits": self.petits, "memes": self.memes, "surligne": SURLIGNE, "mots": self.mots, "autres": self.autres, "traductions": self.traductions, "prives": self.prives, "faux": self.faux, "heure": self.heure, "volumes": self.volumes,
                         "quarts": self.quarts, "vus": {h: "".join(sorted(x)) for h, x in sorted(self.vus.items())}}, *self.articles.values()])


@functools.lru_cache(1)
def retraits() -> frozenset[str]:
    return frozenset(json.loads(RETRAITS.read_text(encoding="utf-8"))["titres"]) if RETRAITS.exists() else frozenset()


def retire(u: str) -> bool:
    """Ce titre a-t-il été retiré à la demande de quelqu'un ? Le même article sous une autre adresse (« www. », « m. », « /amp », « &utm_source=… ») ne le
    fait pas revenir. Le dépôt ne garde qu'une empreinte : si l'adresse retirée portait elle-même une provenance, l'adresse nue n'est pas reconnue."""
    return bool(u) and _retire(u, retraits())


@functools.lru_cache(None)
def _retire(u: str, liste: frozenset[str]) -> bool:
    """La même question revient pour chaque pays et chaque page : une seule réponse par adresse."""
    if not liste:
        return False
    p = urllib.parse.urlsplit(u)
    nu = re.sub(r"^(?:www|m|mobile|amp|cdn)\.", "", p.netloc)
    hotes = {p.netloc, nu, *(f"{x}.{nu}" for x in ("www", "m", "mobile", "amp", "cdn"))}
    fins = {p.query, "", "&".join(x for x in p.query.split("&") if not PROVENANCE.fullmatch(x.partition("=")[0].lower()))}
    court = re.sub(r"/amp$", "", p.path.rstrip("/"))
    return any(identite({"u": urllib.parse.urlunsplit(p._replace(netloc=h, query=q, path=c))}) in liste for h in hotes for q in fins for c in {p.path, *(x + y for x in (p.path.rstrip("/"), court) for y in ("", "/", "/amp", "/amp/"))})


@functools.lru_cache(1)
def refuses() -> frozenset[str]:
    """« identité pays » : le contrôleur n'est pas d'accord avec les juges."""
    return frozenset(json.loads(CONTROLE.read_text(encoding="utf-8"))["retires"]) if CONTROLE.exists() else frozenset()


@functools.cache
def langues_sures() -> frozenset[str] | None:
    """Les langues de départ dont les traductions ont réussi leur examen. Sans le fichier, aucune langue n'est écartée."""
    f = RACINE / "referentiel/langues-montrees.json"
    return frozenset(json.loads(f.read_text(encoding="utf-8"))["montrees"]) if f.exists() else None


def court(a: dict) -> bool:
    """Un titre assez court pour un écran, dans une langue que nous traduisons bien. Les autres sont comptés, pas montrés."""
    sures = langues_sures()
    return len(a["ti"]) in LONGUEUR and len(a["ti"].split()) <= MOTS and (sures is None or a.get("l") in sures)


def comprises(t: dict[str, str], r: dict[str, str]) -> dict[str, dict]:
    """Les traductions d'un titre et ses refus. Trop de refus : aucune ne se montre, et plus aucune n'est demandée."""
    return {"t": t, "r": r} if len(r) < MAL_COMPRIS else {"t": {}, "r": dict.fromkeys(LANGUES, "mal compris ailleurs") | r}


def mal_compris(f: Fenetre, a: dict) -> bool:
    """Il compte toujours, et se montre dans sa langue d'origine si c'est l'une des nôtres ; mais un autre titre doit prendre sa place."""
    return len(f.traductions.get(identite(a), {}).get("r", ())) >= MAL_COMPRIS


def montrable(f: Fenetre, a: dict) -> bool:
    """Ce titre peut se montrer : un média reconnu, un titre court, relu, qui n'expose personne, et que personne ne nous a demandé de retirer."""
    i = identite(a)
    return bool(a["r"]) and court(a) and f.prives.get(i) == 0 and not retire(a["u"])


def crans() -> dict[str, int]:
    """De combien les juges sont plus sévères pour un pays : après un piège passé à son examen, et après des erreurs vues par le contrôle de la semaine."""
    r: dict[str, int] = {}
    for f in (RACINE / "referentiel/seuils-examens.json", RACINE / "referentiel/seuils.json"):
        for pays, cran in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}).items():
            r[pays] = max(cran, r.get(pays, 0))
    return r


def est_oui(a: dict, pays: str, cran: int = 0) -> bool:
    sur, oui, _ = a.get("p", {}).get(pays, (0, 0, 0))
    return oui >= SEUILS[cran][0 if sur else 1]


def est_net(a: dict, pays: str) -> bool:
    """Le second juge est si sûr que l'accord du petit modèle suffit pour compter ce titre."""
    return a.get("p", {}).get(pays, (0, 0, 0))[1] >= NET


def est_a_part(a: dict, pays: str, cran: int = 0) -> bool:
    return a.get("p", {}).get(pays, (0, 0, 0))[2] >= A_PART[cran]


def regards(f: Fenetre, niveaux: dict[str, int] | None = None) -> tuple[dict, dict]:
    """Pour chaque pays regardé, les articles de chaque pays qui en parle, et à côté ceux qui sont « à part ».

    Un article que le troisième juge a refusé ne compte plus. Un pays parle d'un autre si deux de ses médias le font, dont un reconnu ;
    ou un seul, reconnu, quand nous n'en lisons qu'un. Il reste à le confirmer : voir « ouverts »."""
    niveaux = crans() if niveaux is None else niveaux
    lus, oui, part = f.par_pays(), collections.defaultdict(lambda: collections.defaultdict(list)), collections.defaultdict(lambda: collections.defaultdict(list))
    for a in f.articles.values():
        i = identite(a) if a.get("p") else ""
        for pays in a.get("p", ()):
            if f"{i} {pays}" in refuses():
                continue
            if est_oui(a, pays, niveaux.get(pays, 0)):
                if f.tiers.get(f"{i} {pays}", 1.0) >= GRAND:
                    oui[pays][a["de"]].append(a)
            elif est_a_part(a, pays, niveaux.get(pays, 0)) and f.cotes.get(f"{i} {pays}", 1.0) >= juge3.A_PART:
                part[pays][a["de"]].append(a)
    parlent: dict[str, dict] = {}
    for pays, par in oui.items():
        for de, xs in par.items():
            medias = {a["s"] for a in xs}
            if any(a["r"] for a in xs) and (len(medias) >= 2 or lus.get(de, {"medias": 0})["medias"] == 1):
                parlent.setdefault(pays, {})[de] = xs
    return parlent, {p: dict(d) for p, d in part.items()}


def confirme(f: Fenetre, a: dict, pays: str) -> bool:
    """Le troisième juge a lu ce titre, et il est d'accord. Le contrôleur n'a rien dit contre."""
    return f"{identite(a)} {pays}" not in refuses() and f.tiers.get(f"{identite(a)} {pays}", 0.0) >= GRAND


def se_montre(f: Fenetre, a: dict, pays: str) -> bool:
    """Le second juge, le petit modèle et le grand sont tous très sûrs. Un titre qui en a fait hésiter un compte, mais ne se montre pas."""
    return confirme(f, a, pays) and f.tiers[f"{identite(a)} {pays}"] >= juge3.MONTRE


def a_relire(f: Fenetre, a: dict, pays: str) -> bool:
    """Ce titre attend une réponse : personne ne l'a lu, ou le grand doit encore dire s'il en est très sûr. Sa langue et sa longueur n'y changent rien :
    un titre que nous ne savons pas montrer ouvre l'œil comme un autre. Sinon, une presse compterait moins parce que nous la traduisons mal."""
    v = f.tiers.get(f"{identite(a)} {pays}")
    return v is None or (v == juge3.ATTEND and est_net(a, pays))


def ouvert(f: Fenetre, xs: list[dict], pays: str) -> bool:
    """Un œil s'ouvre sur un titre très sûr, ou sur deux titres de deux médias quand ils ont fait hésiter. Deux copies d'une dépêche
    comptent pour deux médias, mais le petit modèle ne peut pas les accepter seul : il donnerait deux fois le même avis. Le grand doit en avoir lu une.
    Ici, le même titre suffit à faire une copie, même très court, même si un résumé nomme un pays de plus : dans le doute, l'œil attend."""
    oui = [a for a in xs if a["r"] and confirme(f, a, pays)]
    return any(se_montre(f, a, pays) for a in oui) or (len({a["s"] for a in oui}) >= 2 and (any(f.tiers[f"{identite(a)} {pays}"] != juge3.ATTEND for a in oui) or len({doublons.forme(a["ti"], a["s"]) for a in oui}) >= 2))


def depeche(a: dict, reprises: dict[str, tuple[int, int]]) -> int | str:
    """Le numéro de sa dépêche ; à défaut, son adresse : ce titre n'est repris de personne."""
    return reprises.get(a["u"], (a["u"], 1))[0]


def qui_ouvrirait(f: Fenetre, xs: list[dict], pays: str, reprises: dict[str, tuple[int, int]], lues: set[tuple]) -> list[dict]:
    """Les titres à lire d'abord pour qu'un œil fermé s'ouvre vite : il en faut deux, de deux médias, où le second juge est très sûr. L'accord du petit
    modèle suffit alors, et il répond plus vite que le grand. Rien s'il n'y en a pas assez : le chemin ordinaire s'en charge.

    Deux avis séparés, sinon rien : deux copies d'une dépêche n'en font qu'un, et une dépêche déjà lue (« lues ») n'en donne pas un second.
    Seulement des titres qui peuvent se montrer : le grand les lira ensuite, et l'œil se referme s'il les refuse."""
    deja = {a["s"] for a in xs if a["r"] and confirme(f, a, pays)}
    libres = [a for a in xs if a["s"] not in deja and est_net(a, pays) and (depeche(a, reprises), pays) not in lues]
    r: dict[str, dict] = {}
    for a in ranger_titres(libres, pays, reprises):
        r.setdefault(a["s"], a)
    return [*r.values()][:2 - len(deja)] if len(deja) + len(r) >= 2 else []


def confirme_a_part(f: Fenetre, a: dict, pays: str) -> bool:
    return f.cotes.get(f"{identite(a)} {pays}", 0.0) >= juge3.A_PART


def ouverts(f: Fenetre, parlent: dict) -> dict:
    """Un œil ne s'ouvre que si les trois juges sont d'accord sur des articles de médias reconnus. Les autres attendent."""
    r = {pays: {de: xs for de, xs in par.items() if ouvert(f, xs, pays)} for pays, par in parlent.items()}
    return {pays: par for pays, par in r.items() if par}


def en_suspens(f: Fenetre, parlent: dict, vus: dict) -> dict[str, set[str]]:
    """Pour chaque pays, les presses qui parlent peut-être de lui, et dont un titre attend encore sa relecture. Ce n'est pas « rien » : on ne sait pas.
    Quand tout est relu sans que l'œil s'ouvre, on sait : nous n'avons rien trouvé de sûr. Un titre retiré ne fait attendre personne."""
    def attend(a: dict, pays: str) -> bool:
        return bool(a["r"] and a["u"]) and a_relire(f, a, pays) and not retire(a["u"])
    return {pays: reste for pays, par in parlent.items() if (reste := {de for de, xs in par.items() if de not in vus.get(pays, ()) and any(attend(a, pays) for a in xs)})}


def depeches(f: Fenetre) -> dict[str, tuple[int, int]]:
    """Pour chaque adresse : le numéro de sa dépêche, et combien de médias l'ont reprise."""
    xs = list(f.articles.values())
    r = {}
    for n, g in enumerate(doublons.grouper([{"titre": a["ti"], "site": a["s"], "l": a["l"], "pays": sorted(a.get("p", ()))} for a in xs])):
        medias = len({xs[i]["s"] for i in g})
        r |= {xs[i]["u"]: (n, medias) for i in g}
    return r


def ranger_titres(xs: list[dict], pays: str, reprises: dict[str, tuple[int, int]], note: int = 1, tous: bool = False) -> list[dict]:
    """Les titres montrables d'un pays sur un autre : les plus sûrs, puis les plus repris ; un par dépêche, de médias différents si possible.
    « tous » : même ceux qui ne se montrent pas, trop longs, dans une langue que nous traduisons mal, ou repris d'une dépêche. Ils se comptent."""
    bons = [a for a in xs if a["r"] and a["u"] and (tous or court(a)) and not retire(a["u"])]
    bons.sort(key=lambda a: (note == 1 and not est_net(a, pays), -min(20, reprises.get(a["u"], (0, 1))[1]), -round(a["p"][pays][note], 2), a["t"], a["u"]))
    r, vues, medias, reste = [], set(), set(), []
    for a in bons:
        d = a["u"] if tous else reprises.get(a["u"], (a["u"], 1))[0]
        if d in vues:
            continue
        vues.add(d)
        (reste if a["s"] in medias else r).append(a)
        medias.add(a["s"])
    return r + reste


def la_tete(f: Fenetre, e: dict) -> dict | None:
    """Le titre qui représente un événement : le plus proche du centre qui ne s'est pas montré trop vague.
    Rien si les trois premiers le sont tous : ce n'est pas un événement, c'est un sujet."""
    return next((a for a in candidats(e) if un_fait(f, a) is not False), None)


def candidats(e: dict) -> list[dict]:
    """Les trois titres qui peuvent représenter un événement : ils se montrent en haut de la page, donc dans une langue que nous traduisons bien, et sans viser un vote en France."""
    return [a for a in e["montrer"] if "e" not in a and court(a)][:TETES]


def un_fait(f: Fenetre, a: dict) -> bool | None:
    """Ce titre raconte-t-il un fait précis ? Rien si le grand modèle n'a pas encore répondu."""
    s = f.memes.get(f"{identite(a)} {FAIT}")
    return None if s is None else s >= meme.PRECIS


def accords(f: Fenetre, e: dict, connu=lambda site: True) -> list[dict]:
    """Un titre par pays, relié à la tête par le grand modèle ; celui qui représente l'événement d'abord. Trop peu d'accords : c'était un mélange, il disparaît."""
    tete = la_tete(f, e)
    if not tete or not un_fait(f, tete):
        return []
    lus = [(a, s) for a in e["montrer"] if "e" not in a and connu(a["s"]) and (s := meme_evenement(f, a, tete)) is not None]
    oui = sorted((a for a, s in lus if s >= meme.SUR), key=lambda a: (a["u"] != tete["u"], not un_fait(f, a)))
    return oui if len(oui) >= 3 and len(oui) * 2 >= len(lus) else []


def confirmes(f: Fenetre, e: dict, connu=lambda site: True) -> list[dict]:
    """Ceux qui peuvent se montrer. Le premier se montre en tête : lui aussi doit raconter un fait précis, même quand la vraie tête ne peut pas se montrer."""
    oui = [a for a in accords(f, e, connu) if montrable(f, a) and not mal_compris(f, a)]
    return oui if oui and un_fait(f, oui[0]) else []


def meme_evenement(f: Fenetre, a: dict, tete: dict) -> float | None:
    """La sûreté que ces deux titres racontent le même événement. Rien si le grand modèle n'a pas encore répondu."""
    return 1.0 if a["u"] == tete["u"] else f.memes.get(f"{identite(a)} {identite(tete)}")


def a_surligner(f: Fenetre, evenements: list[dict]) -> list[dict]:
    """Une ligne par événement que « Comparer » montrera : ses titres, et ce que le grand a déjà dit de leurs mots. Rien à demander : pas de ligne."""
    if not mots.PROUVE:
        return []
    r = []
    for xs in [xs for xs in (confirmes(f, e) for e in evenements) if len({a["de"] for a in xs}) >= SEPT][:EVENEMENTS]:
        x = {"id": f"mots {identite(xs[0])}", "pour": [], "part": [], "mots": [mots_de(f, a) for a in xs]}
        x["autres"] = {k: v for k, v in f.autres.items() if {y["id"] for y in x["mots"]}.issuperset(k.split())}
        if mots.manque(x["mots"], x["autres"]):
            r.append(x)
    return r


def mots_de(f: Fenetre, a: dict) -> dict:
    i = identite(a)
    return {"id": i, "l": a["l"], "ti": a["ti"], "t": f.traductions.get(i, {}).get("t", {})} | f.mots.get(i, {})


def retenus(f: Fenetre, evenements: list[dict]) -> list[tuple[dict, list[dict]]]:
    """Les événements qu'on fait relire, et pour chacun les titres à relier à sa tête : tous pour « Comparer », quelques-uns s'il ne sert qu'à dire une absence.
    Un événement trop vague ne prend la place de personne."""
    r, n = [], 0
    for e in evenements:
        if not la_tete(f, e):
            continue
        n += 1
        if n <= COMPARES or e.get("muets"):
            essais, lignes = candidats(e), [a for a in e["montrer"] if "e" not in a]
            r.append((e, lignes if n <= COMPARES else [a for k, a in enumerate(lignes) if k < PEU or a in essais]))
    return r


def accueillir(f: Fenetre, evenements: list[dict]) -> tuple[list[dict], list[tuple[dict, dict | None]]]:
    """Les titres des événements entrent dans l'état. Rend ceux qu'on voudrait montrer, puis les questions : ce titre et cette tête, est-ce le même événement ?
    Sans tête, la question est : ce titre raconte-t-il un fait précis ?"""
    a_dire, questions = [], []
    debut = (datetime.datetime.strptime(f.heure, HEURE) - FENETRE).strftime(HEURE) if f.heure else ""
    for e, lignes in retenus(f, evenements):
        tete, muets = la_tete(f, e), e.get("muets", {})
        for a in (*lignes, *(a for xs in muets.values() for a in xs)):
            # Un titre de l'avant-veille sert à chercher une absence. Il ne compte plus pour un sujet.
            f.articles.setdefault(a["u"], {k: v for k, v in a.items() if k != "p" and (k != "k" or a["t"] >= debut)})
        a_dire += [f.articles[a["u"]] for a in lignes if a["r"] and court(a)]
        # Les trois sont interrogés d'un coup : si la tête est trop vague, ou n'a pas de traduction sûre dans une langue, sa remplaçante est déjà connue.
        questions += [(f.articles[a["u"]], None) for a in candidats(e) if un_fait(f, a) is None]
        questions += [(f.articles[a["u"]], tete) for a in (*lignes, *(a for xs in muets.values() for a in xs)) if a["u"] != tete["u"]]
    return a_dire, [(a, tete) for a, tete in questions if not tete or f"{identite(a)} {identite(tete)}" not in f.memes]


def a_traduire(f: Fenetre, parlent: dict, part: dict, reprises: dict, plus: list[dict] = (), resumes: dict[str, str] | None = None, questions: list[tuple[dict, dict | None]] = (), lieux=None) -> list[dict]:
    """Les titres à vérifier et à traduire, les plus utiles d'abord : ceux de « plus » (événements), puis le premier titre de chaque
    couple de pays, puis le deuxième, puis un titre « à part » par couple. « vers » : les langues qui lui manquent encore."""
    rangs: dict[str, tuple] = {}
    pour: dict[str, set] = collections.defaultdict(set)
    cote: dict[str, set] = collections.defaultdict(set)

    langues: dict[str, set] = collections.defaultdict(set)

    def demander(a: dict, pays: str | None, rang: tuple, ou: dict[str, set] = pour, vers=LANGUES) -> None:
        i = identite(a)
        rangs[i] = min(rangs.get(i, rang), rang)
        vus[i] = a
        langues[i].update(vers)
        if pays:
            ou[i].add(pays)
    vus: dict[str, dict] = {}
    oui: dict[str, dict] = {}
    ouvre: dict[str, set] = collections.defaultdict(set)
    for n, a in enumerate(plus):
        demander(a, None, (0, n))
    severes = crans()
    lues = {(depeche(a, reprises), p) for a in f.articles.values() if a.get("p") for i in (identite(a),) for p in a["p"] if f"{i} {p}" in f.tiers or f"{i} {p}" in f.petits}
    vides = {*parlent} - {*ouverts(f, parlent)}  # un pays dont rien n'est encore confirmé passe avant les autres : sa page attend
    for pays, par in parlent.items():
        # Une page vide reçoit d'abord un titre, du regard le plus sûr et le plus fourni ; puis un autre. Une page ouverte n'est pas pressée.
        ordre = {de: k for k, de in enumerate(sorted(par, key=lambda de, par=par, pays=pays: (not any(est_net(a, pays) for a in par[de]), -len(par[de]), de)))} if pays in vides else {}
        for de, xs in par.items():
            libres = [a for a in xs if "e" not in a] or xs  # pendant un silence électoral, les autres ne seront plus là pour ouvrir l'œil
            ouverte = ouvert(f, libres, pays)
            # Un titre qui n'attend plus rien et ne se montrera pas a fini son travail. La même dépêche, chez un autre média, peut prendre sa place,
            # mais seulement si l'œil est encore fermé : sinon, dix copies demanderaient dix fois la même chose.
            faites = {reprises.get(a["u"], (a["u"], 1))[0] for a in libres if (confirme(f, a, pays) and not a_relire(f, a, pays) if ouverte else se_montre(f, a, pays))}
            suite = ranger_titres([a for a in xs if se_montre(f, a, pays) or (a_relire(f, a, pays) and reprises.get(a["u"], (a["u"], 1))[0] not in faites)], pays, reprises)

            def rang(n: int, a: dict, de=de, pays=pays, ordre=ordre) -> tuple:
                return (1 + n, pays not in vides, ordre.get(de, 0), -reprises.get(a["u"], (0, 1))[1], de, pays)
            suite = [a for a in suite if (est_net(a, pays) or not ouverte) and not (mal_compris(f, a) and se_montre(f, a, pays))]  # œil ouvert, un titre qui ne se montrera jamais ne sert plus à rien
            if not ouverte and not any("e" not in a or libres is xs for a in suite):  # rien à montrer, mais ce regard se compte : il faut le vérifier aussi
                restent = [[a for a in ranger_titres(ys, pays, reprises, tous=True) if a_relire(f, a, pays)] for ys in (libres, xs)]
                for n, a in enumerate((restent[0] or restent[1])[:2]):
                    demander(a, pays, rang(n, a), vers=())
            if any("e" in a for a in suite) and (a := next((a for a in suite if "e" not in a), None)):  # pendant un silence électoral, lui seul restera
                demander(a, pays, rang(0, a))
            if not ouverte and not severes.get(pays):  # un pays surveillé attend toujours le grand
                for n, a in enumerate(qui_ouvrirait(f, libres, pays, reprises, lues)):
                    demander(a, pays, rang(n, a), vers=())
                    ouvre[identite(a)].add(pays)
            manque = set(LANGUES)  # les langues où ce couple n'a encore aucun titre à montrer
            for n, a in enumerate(suite[:MONTRES + RESERVE]):
                if n < MONTRES or manque:
                    demander(a, pays, rang(n, a), vers=LANGUES if n < MONTRES else manque)
                if montrable(f, a) and se_montre(f, a, pays):
                    manque -= {a["l"], *f.traductions.get(identite(a), {}).get("t", ())}
    for pays, par in part.items():
        for de, xs in par.items():
            for a in ranger_titres([a for a in xs if not mal_compris(f, a)], pays, reprises, 2)[:1]:
                demander(a, pays, (2.5, True, 0, -reprises.get(a["u"], (0, 1))[1], de, pays), cote)
    resumes, hauts = resumes or {}, severes  # un pays où l'on a constaté des erreurs : le grand y relit tout
    for i in rangs:  # le petit a déjà dit oui : seul le grand doit encore répondre
        oui[i] = {p: juge3.NET for p in pour[i] if f.tiers.get(f"{i} {p}") == juge3.ATTEND and a_relire(f, vus[i], p)}
    votes = {i: (sorted(p for p in pour[i] if p in oui[i] or f"{i} {p}" not in f.tiers), sorted(p for p in cote[i] if f"{i} {p}" not in f.cotes)) for i in rangs}
    # Un titre qui expose quelqu'un ne se montre jamais, donc ne se traduit plus ; mais il compte encore pour un pays où personne ne l'a relu.
    vers = {i: [] if f.prives.get(i) == 1 else [l for l in LANGUES if l in langues[i] and l != vus[i]["l"] and not any(l in x for x in f.traductions.get(i, {}).values())] for i in rangs}
    ailleurs = {identite(a) for a in plus} | {i for i, a in vus.items() if any(se_montre(f, a, p) or confirme_a_part(f, a, p) for p in a.get("p", ()))}
    lignes = [{"id": i, "l": vus[i]["l"], "titre": vus[i]["ti"], "resume": resumes.get(vus[i]["u"], ""), "pour": votes[i][0], "part": votes[i][1], "vers": vers[i],
               **({"ouvre": o} if (o := [p for p in votes[i][0] if p in ouvre[i]]) else {}), **({"net": net} if (net := [p for p in votes[i][0] if est_net(vus[i], p)]) else {}), **({"certain": certain} if (certain := [p for p in votes[i][0] if vus[i]["p"][p][1] >= CERTAIN]) else {}), **({"haut": haut} if (haut := [p for p in votes[i][0] if hauts.get(p)]) else {}), **({"petit": petit} if (petit := oui[i] | {p: f.petits[f"{i} {p}"] for p in [*votes[i][0], "?"] if f"{i} {p}" in f.petits}) else {}), **({} if court(vus[i]) else {"muet": 1}), **({"sur": 1} if i in ailleurs else {}), **({"q": f.prives[i]} if i in f.prives else {})}
              for i in sorted(rangs, key=rangs.get) if (vers[i] or i not in f.prives or any(votes[i]))]
    for x in lignes if lieux else ():  # ce que nos dossiers savent d'un lieu, quand le titre ne nomme pas le pays (tri/lieux.py)
        if dits := {p: d for p in x["pour"] if (d := lieux(x["titre"], x["resume"], x["l"], p))}:
            x["lieux"] = dits
    # Le même événement ? La question va avec le titre s'il est déjà dans la liste ; sinon elle vient seule, et rien n'est à traduire.
    connues = {x["id"]: x for x in lignes}
    seules = []
    for a, tete in questions:
        i = identite(a)
        if i not in connues:
            seules.append(connues.setdefault(i, {"id": i, "l": a["l"], "titre": a["ti"], "pour": [], "part": [], "vers": [], "seule": 1}))
        if tete:
            connues[i].setdefault("meme", []).append([identite(tete), tete["l"], tete["ti"]])
        else:
            connues[i][FAIT] = 1
    return seules + lignes


def partager(liste: list[dict], parts: int) -> list[list[dict]]:
    """La même liste entre plusieurs machines, à tour de rôle : les titres les plus utiles sont en tête chez chacune.
    Les questions sur un même événement vont à la même machine, qui ne relit pas la tête de l'événement à chaque fois."""
    sortie: list[list[dict]] = [[] for _ in range(parts)]
    chez: dict[str, list[dict]] = {}
    for x in liste:
        la = min(sortie, key=len)
        if x.get("meme") or x.get(FAIT):
            la = chez.setdefault(x["meme"][0][0] if x.get("meme") else x["id"], la)
        la.append(x)
    return sortie


def histoire(dossier: pathlib.Path, jour: str, combien: int = 30) -> list[dict | None]:
    """Les comptages des jours d'avant, du plus ancien au plus récent ; rien à la place d'un jour qui manque."""
    fin, r = datetime.date.fromisoformat(jour), []
    for n in range(combien, 0, -1):
        f = dossier / f"{fin - datetime.timedelta(days=n)}.json"
        r.append(json.loads(f.read_text(encoding="utf-8")) if f.exists() else None)
    return r


def principal() -> int:
    from edition import themes  # noqa: PLC0415 — les sujets se servent de ce programme
    p = argparse.ArgumentParser()
    p.add_argument("etat")
    p.add_argument("--tranche", required=True)
    p.add_argument("--notes", nargs="+", required=True)
    p.add_argument("--heure", required=True)
    p.add_argument("--a-traduire", required=True)
    p.add_argument("--parts", type=int, default=0)
    p.add_argument("--comptages", help="les jours d'avant : ce qui est ordinaire, et ce qui ne l'est pas")
    p.add_argument("--evenements", help="ce que nouvelles.py a trouvé")
    p.add_argument("--quarts", help="les quarts d'heure de GDELT lus cette fois (collecte/gal.py)")
    o = p.parse_args()
    f, notes, faux = Fenetre.relire(pathlib.Path(o.etat)), {}, set()
    for n in o.notes:
        x = json.loads(pathlib.Path(n).read_text(encoding="utf-8"))
        notes |= x["notes"]
        faux |= set(x["faux"])
    f.faux = sorted(faux)
    tranche = list(ouvrir(pathlib.Path(o.tranche)))
    nouveaux = f.ajouter(tranche, notes)
    f.quitter(Registre())
    fin = datetime.datetime.strptime(o.heure, HEURE).replace(tzinfo=datetime.UTC)
    f.vieillir(fin)
    f.compter(json.loads(pathlib.Path(o.tranche + ".sources.json").read_text(encoding="utf-8")), fin, quarts.lire(o.quarts) if o.quarts else None)
    parlent, part = regards(f)
    reprises, passe = depeches(f), histoire(pathlib.Path(o.comptages), o.heure[:10]) if o.comptages else []
    evenements = json.loads(pathlib.Path(o.evenements).read_text(encoding="utf-8"))["evenements"] if o.evenements else []
    montrer, questions = accueillir(f, evenements)
    f.oublier_les_questions()
    liste = a_surligner(f, evenements) + a_traduire(f, parlent, part, reprises, [*montrer, *themes.a_demander(f, reprises, passe)], questions=questions, resumes={a["u"]: a["x"].removeprefix(a["ti"]).removeprefix(" — ") for a in tranche if "x" in a}, lieux=Lieux())
    cible = pathlib.Path(o.a_traduire)
    cible.parent.mkdir(parents=True, exist_ok=True)
    for n, part_de in enumerate(partager(liste, o.parts) if o.parts else [liste]):
        (cible.with_name(f"{cible.stem}-{n + 1}{cible.suffix}") if o.parts else cible).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in part_de), encoding="utf-8", newline="\n")
    f.garder(pathlib.Path(o.etat))
    print(f"{nouveaux} articles nouveaux, {len(f.articles)} gardés ; {len(parlent)} pays regardés, {sum(map(len, parlent.values()))} couples ; {len(liste)} titres à traduire")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
