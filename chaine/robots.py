"""Ce qu'un site permet à notre robot : robots.txt (RFC 9309), signaux d'usage, réserve de fouille (TDMRep).

Un « peut-être » vaut « non » : un fichier illisible ou un site muet ferme tout ce que nous voulions y lire.
"""
import dataclasses
import difflib
import functools
import json
import re
import urllib.parse
import zlib

import reseau

TAILLE = 512 * 1024
_LIBRES = re.compile(r"[A-Za-z0-9._~-]")
_SIMPLE = re.compile(r"[A-Za-z0-9._~/*$?=&+,;:@!-]*")


def _forme(chemin: str) -> str:
    """« /caf%c3%a9 » et « /café » sont la même adresse ; « %2F » et « / » non."""
    if _SIMPLE.fullmatch(chemin):
        return chemin
    code = urllib.parse.quote(chemin, safe="".join(chr(c) for c in range(33, 127)))
    return re.sub("%([0-9A-Fa-f]{2})", lambda m: c if _LIBRES.fullmatch(c := chr(int(m[1], 16))) else m[0].upper(), code)


def _droit(chemin: str) -> str:
    """L'adresse sans détour : « /a/%2e%2e//feed/ » vaut « /feed/ »."""
    avant, question, apres = chemin.partition("?")
    r: list[str] = []
    for m in avant.split("/"):
        if m == "..":
            r = r[:-1]
        elif m and m != ".":
            r.append(m)
    return "/" + "/".join(r) + ("/" if r and avant.endswith(("/", "/.", "/..")) else "") + question + apres


def _colle(motif: str, chemin: str) -> bool:
    """« * » vaut n'importe quoi, « $ » la fin. Sans expression régulière : un motif piégé ne coûte rien."""
    entier = motif.endswith("$")
    debut, *suite = motif.removesuffix("$").split("*")
    if not chemin.startswith(debut):
        return False
    ou = len(debut)
    if not suite:
        return not entier or len(chemin) == ou
    for m in suite[:-1]:
        if (i := chemin.find(m, ou)) < 0:
            return False
        ou = i + len(m)
    if entier:
        return len(chemin) - len(suite[-1]) >= ou and chemin.endswith(suite[-1])
    return chemin.find(suite[-1], ou) >= 0


@dataclasses.dataclass(frozen=True, slots=True)
class Regles:
    lignes: tuple[tuple[bool, str], ...] = ()
    nomme: bool = False  # le site a écrit une règle pour nous, par notre nom
    signaux: tuple[tuple[str, str], ...] = ()
    lu: bool = True
    reserve: bool = False  # l'en-tête de la réponse réserve la fouille

    def permet(self, chemin: str) -> bool:
        """La règle la plus longue l'emporte ; à égalité, la permission."""
        if not self.lu:
            return False
        try:
            chemin = _forme(chemin)
        except ValueError:
            return False  # une adresse impossible à écrire
        # « //feed » et « /a/../feed » mènent au même endroit que « /feed » : il faut la permission pour les deux écritures.
        return all(max(((len(m), oui) for oui, m in self.lignes if _colle(m, c)), default=(0, True))[1] for c in {chemin, _droit(chemin)})

    @property
    def usage(self) -> bool:
        """Faux si le site refuse que ses contenus soient cherchés ou donnés à une machine qui lit et traduit. Seul un « yes » clair permet."""
        return not any((cle in ("search", "ai-input") or "\ufffd" in cle) and val not in ("yes", "y") for cle, val in self.signaux)

    @property
    def nous_refuse(self) -> bool:
        """Le journal ne veut pas de nous, et il l'a dit par notre nom : ses titres disparaissent aussi."""
        return self.nomme and not self.permet("/")


def _est_nous(agent: str) -> bool:
    """« 195EyesBot/1.0 », « 195 Eyes » ou « Mozilla/5.0 (compatible; 195EyesBot) » : on ne chipote pas sur l'orthographe d'un refus."""
    return "195eyes" in re.sub(r"[^a-z0-9]", "", agent.lower())


def _noms(val: str) -> list[str]:
    return re.split("[ ,;|]", val)


def _pour_tous(noms: list[str]) -> bool:
    """« * », « *, GPTBot », « *bot », « all », ou rien du tout : tout le monde, donc nous."""
    return not any(noms) or any(n in ("all", "any") or "*" in n and _colle(n, "195eyesbot") for n in (re.sub(r"[^a-z0-9*]", "", n.lower()) for n in noms))


NOUS = "\n"  # aucun site ne peut écrire ce nom-là
LONGUE = 4096  # une règle plus longue n'est pas une règle : on ne la lit pas, et le fichier ferme tout
# Des retours à la ligne perdus : « User-agent: * Disallow: / » tient deux lignes en une.
_COUPE = re.compile(r"\\[nr]|</?[a-z]{1,10} ?/?>|(?<=.)(?=(?:user-?agent|disallow|sitemap|crawl-delay|content-signal|content-usage) ?:)|(?<=[ */])(?<!dis )(?<!not )(?=allow ?:)", re.I)
# « Disallow: all », « .* », « ./ » : des façons fausses, et claires, de dire « tout ».
_TOUT = {"all", "any", "\\", "/\\", "/*/", "%2f", "/%2f", ".*", "/.*", "./", "*.*", "/*.*", "*."}
_SITE = re.compile(r"https?://[^/]*|//[^/]+\.[^/]+", re.I)
_BORDS = " ;,\"'“”«»"
_TETE = re.compile(r"[A-Za-z _-]*")
_COURTS = {"agent", "agents", "robot", "robots", "bot", "bots", "crawler", "crawlers", "spider"}


@functools.lru_cache(4096)
def _cle(mot: str) -> str:
    """« Dissallow », « Disalllow », « Disallowed », « User-agents » : une faute dans un refus reste un refus. Une faute dans une permission n'en est pas une."""
    m = re.sub(r"[^a-z]", "", mot.lower())
    if m == "allow":
        return "allow"
    if m in ("contentsignal", "contentsignals", "contentusage"):
        return "signal"
    if not 4 < len(m) < 16:
        return ""
    if m.startswith("disal") or m.endswith("allow"):  # « Disal », « Not allow »
        return "disallow"
    if difflib.SequenceMatcher(None, m, "disallow").ratio() >= 0.8:
        return "disallow"
    return "agent" if difflib.SequenceMatcher(None, m, "useragent").ratio() >= 0.8 else ""


def _ligne(ligne: str) -> tuple[str, str]:
    """Le mot et sa valeur, dans une ligne aux espaces déjà réduits. « Disallow / », « Disallow = / », « User-agent 195EyesBot » se lisent : ce sont des refus, eux aussi."""
    tete = _TETE.match(ligne)[0]
    if ligne[len(tete):len(tete) + 1] in (":", "=", ";") and not (" " in tete.strip() and _cle(tete.split(" ")[0])) and (cle := _cle(tete)):
        return cle, ligne[len(tete):].lstrip(":=; ").strip(_BORDS)
    if ligne[len(tete):len(tete) + 1] in (":", "=") and (tete.strip().lower() in _COURTS or tete.strip().lower().endswith("agent")):  # « Agent: * » ouvre un groupe pour tous : ce n'est pas la suite du groupe d'avant
        return "court", ligne[len(tete):].lstrip(":= ").strip(_BORDS)
    if ligne[:1] in ("/", "*"):  # une adresse seule, sous un « Disallow: » laissé vide
        return "disallow", ligne
    if ligne[len(tete):len(tete) + 1] in ("/", "*") and _cle(tete) == "disallow":
        return "disallow", ligne[len(tete):].strip(_BORDS)
    mots = ligne.split(" ")
    for n in (1, 2) if mots[1:] and mots[1].isalpha() else (1,):
        val = " ".join(mots[n:]).strip(_BORDS)
        cle = _cle("".join(mots[:n])) if val else ""
        # Sans deux-points, une phrase (« Agents below are blocked ») n'ouvre pas un groupe.
        if cle == "disallow" or cle == "agent" and (" " not in val and not val.endswith(":") or _est_nous(val) or _pour_tous(_noms(val))):
            return cle, val
    return "", ""


def _chemins(cle: str, val: str) -> list[str]:
    """Les adresses d'une ligne. Un refus se lit largement : « https://site/a » vaut « /a », « /a, /b » en refuse deux. Une permission, à la lettre."""
    if not val:
        return []
    if cle == "allow":
        return [val.rstrip("*") or "/"] if val[0] in "/*" else []
    r = []
    for v in (val, val.split(" ")[0], *re.split(r" ?[,;] ?(?=[/*])| (?=[/*]|https?:)", val)):
        if u := _SITE.match(v):
            v = v[u.end():]
        if v[:1] == "^":  # une expression régulière : « ^/.*$ »
            v = v[1:].rstrip("$")
        if v[:1] != "*":
            v = "/" + v.lstrip("/")
        r.append(v if v.strip("*") and v[1:].lower() not in _TOUT and v not in _TOUT else "/*")  # plus long que « Allow: / » : le refus l'emporte
    return list(dict.fromkeys(r))


def comprendre(texte: str) -> Regles:
    """Seuls comptent les groupes écrits pour nous et pour tous. Un groupe par en-tête : on les réunit à la fin."""
    groupes: dict[str, list[list[tuple[str, str]]]] = {NOUS: [], "*": []}
    ouverts: dict[str, list[tuple[str, str]]] = {}
    orphelins: list[tuple[str, str]] = []  # des refus écrits avant tout « User-agent » : ils visent tout le monde
    en_tete, vu, doute = False, False, False
    # Un commentaire et des espaces en trop ne disent rien.
    propres = (" ".join(l.lstrip("\ufeff").split("#", 1)[0].replace("：", ":").split()) for l in texte.splitlines())
    for ligne, coupee in ((m, len(ms) > 1) for ms in map(_COUPE.split, propres) for m in ms):
        ligne = ligne.strip()
        cle, val = _ligne(ligne[:LONGUE])
        if cle and len(ligne) > LONGUE:
            return Regles(lu=False)
        if cle == "allow" and (coupee or doute or not vu):
            continue  # une permission mal placée, ou écrite sur une ligne coupée (« Allow: /<lang>/a »), n'en est pas une
        if cle == "court":
            # « Robots: noindex », « Crawler: slow » : est-ce un en-tête ou une remarque ? Les refus qui suivent comptent encore pour nous, plus les permissions.
            doute = not (_est_nous(val) or _pour_tous(_noms(val)))
            if doute:
                continue
            cle = "agent"
        elif cle == "agent":
            doute = coupee  # « User-agent: <AutreRobot> » : le nom est perdu, on ne sait plus à qui va la permission
        if cle == "agent":
            if not en_tete:
                ouverts = {}
            en_tete = vu = True
            agent = NOUS if _est_nous(val) else "*" if _pour_tous(_noms(val)) else val
            if agent in groupes and agent not in ouverts:
                ouverts[agent] = []
                groupes[agent].append(ouverts[agent])
        elif cle:
            # « /café » écrit dans un autre alphabet : on lit jusqu'au premier signe illisible, et la permission, elle, tombe.
            if "\ufffd" in val and cle != "signal":
                cle, val = ("", "") if cle == "allow" else (cle, val.split("\ufffd")[0] or "/")
            en_tete = en_tete and cle == "signal"
            for g in ouverts.values() if vu else (orphelins,):
                if cle:
                    g.extend((cle, v) for v in ([val] if cle == "signal" else _chemins(cle, val)))
    notres = [*(groupes[NOUS] or groupes["*"]), orphelins]
    # Certains hébergeurs collent « Allow: / » devant le fichier du site. Si le site, lui, ferme tout, c'est lui qu'on écoute.
    ferme = any((("disallow", "/") in g or ("disallow", "/*") in g) and ("allow", "/") not in g for g in notres)
    lignes = [x for g in notres for x in g if not (ferme and x == ("allow", "/"))]
    return Regles(
        tuple(dict.fromkeys((cle == "allow", _forme(val)) for cle, val in lignes if val and cle != "signal")),
        bool(groupes[NOUS]),
        tuple((c.replace("_", "-"), v) for cle, val in lignes if cle == "signal" for c, _, v in (x.partition("=") for x in re.split("[,; ]+", re.sub(r"\bai (?=input|train)", "ai-", re.sub(" ?[=:] ?", "=", val.lower()))))),
    )


def entete_reserve(tetes: dict) -> bool:
    """La réserve de fouille du W3C, ou « noai » : ce site ne veut pas être lu par une machine comme la nôtre."""
    return any(x.strip() != "0" for x in tetes.get("tdm-reservation", "0").split(",")) or bool(re.search(r"\bnoai\b", tetes.get("x-robots-tag", ""), re.I))


DATEE = re.compile(r"/(19|20)\d\d([/-]\d{1,2}){1,2}(?!\d)|/(19|20)\d{6}(?!\d)")
ACCUEIL = re.compile(r"(/[a-z]{2,3}([-_][a-z]{2,4})?)?(/(home|index|accueil|inicio|main|default|news|portal)(\.\w{2,5})?)?", re.I)
PERDUE = re.compile(r"(^|[/_-])(4\d\d|(page-?)?not-?found|introuvable|error|erreur|fehler)\b", re.I)
ABSENT = "pas de fichier"


def _texte(contenu: bytes) -> str | None:
    """Le fichier en lettres. Rien s'il ne se lit pas : un refus écrit dans une forme inconnue reste un refus."""
    if contenu[:2] == b"\x1f\x8b":
        z = zlib.decompressobj(31)
        try:
            contenu = z.decompress(contenu, TAILLE)
        except zlib.error:
            return None
        if z.unconsumed_tail or z.unused_data or not z.eof:
            return None
    texte = contenu.decode("utf-16" if contenu[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "replace")
    return None if "\0" in texte or texte.count("\ufffd") * 10 > len(texte) else texte


def _autre_robots(url: str) -> str:
    """Un renvoi vers une autre page que « robots.txt » n'est pas suivi : ce pourrait être un article, que le site nous interdit."""
    return "" if urllib.parse.urlsplit(url).path.casefold().endswith("/robots.txt") else "une autre page"


def _autre_reserve(url: str) -> str:
    """Où mène le renvoi de « tdmrep.json » ? À un fichier de réserve : on le lit. À l'accueil, à une page d'erreur ou à un article au nom proche : il n'y en a pas. Ailleurs : on ne sait pas."""
    u = urllib.parse.urlsplit(url)
    chemin, question = u.path.casefold().rstrip("/"), u.query.casefold()
    if chemin.endswith(".json"):
        return ""
    if DATEE.search(chemin):
        return "une autre page" if "tdm" in chemin else ABSENT
    if "tdm" in chemin or "tdm" in question:
        return ""
    return ABSENT if ACCUEIL.fullmatch(chemin) or PERDUE.search(chemin) else "une autre page"


def regles(hote: str) -> Regles:
    try:
        brut, tetes = reseau.lire(f"https://{hote}/robots.txt", TAILLE, delai=20, essais=2, refuse=_autre_robots)
        contenu = reseau.ouvrir(brut, tetes, TAILLE)
    except reseau.Refus as e:
        # Un fichier absent n'interdit rien ; un refus, une panne ou un fichier énorme ferme tout.
        return Regles(lu=e.code in (404, 410))
    texte = _texte(contenu)
    return dataclasses.replace(Regles(lu=False) if texte is None else comprendre(texte), reserve=entete_reserve(tetes))


def reserve(texte: str, chemin: str) -> bool:
    """Le fichier TDMRep du site garde-t-il cette adresse pour lui ?"""
    try:
        d = json.loads(texte)
    except (ValueError, RecursionError):
        return not texte.lstrip("\ufeff \t\r\n").startswith("<")  # une page « introuvable » n'est pas une réserve ; un fichier cassé, peut-être
    if not isinstance(d, list) or not all(isinstance(x, dict) for x in d):
        return True
    try:
        chemin = _forme(chemin)  # les deux écritures, comme dans « permet »
        return any(str(x.get("tdm-reservation")) != "0" and _colle(_forme(l if isinstance(l := x.get("location"), str) else "/"), c) for x in d for c in {chemin, _droit(chemin)})
    except ValueError:
        return True  # une adresse impossible à écrire : le doute protège le site


def reserve_du_site(hote: str, chemin: str, doute: bool | None = True) -> bool | None:
    """« doute » : la réponse quand le site est en panne. Pour lire, c'est un refus ; pour retirer un journal du site, on attend qu'il réponde."""
    try:
        contenu = reseau.ouvrir(*reseau.lire(f"https://{hote}/.well-known/tdmrep.json", 4 * TAILLE, delai=20, essais=2, refuse=_autre_reserve), 4 * TAILLE)
    except reseau.Refus as e:
        # Beaucoup de sites répondent 403, ou renvoient vers l'accueil, pour un fichier qu'ils n'ont pas.
        return doute if e.code not in (400, 403, 404, 410) and not str(e).endswith(ABSENT) else False
    return reserve(contenu.decode("utf-8", "replace"), chemin)
