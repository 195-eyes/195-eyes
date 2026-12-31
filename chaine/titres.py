"""Nettoyer ce qui vient d'inconnus : titres, résumés, adresses."""
import collections
import html
import re
import unicodedata
import urllib.parse

# Caractères de contrôle, d'inversion du sens de lecture, invisibles, et privés.
_INTERDITS = re.compile("[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f\u00ad\u061c\u200b\u200e\u200f\u202a-\u202e\u2060-\u2069\ufeff\ufff0-\uffff\ue000-\uf8ff]")
_ESPACES = re.compile(r"\s+")
_BALISES = re.compile(r"<[^<>]{0,200}>")
_SEPARATEUR = re.compile(r"\s+[|–—\-:·•«»]+\s+|\s*[|｜]\s*|\s*_\s*(?=[^_]+$)")

LANGUES = {"iw": "he", "in": "id", "ji": "yi", "nn": "no", "nb": "no", "zh-hant": "zh", "zh-hans": "zh", "bh": "hi", "un": "", "mo": "ro"}


def propre(texte: object, maximum: int) -> str:
    """Un texte sans balise, sans caractère caché, sur une ligne, de longueur bornée."""
    if not isinstance(texte, str):
        return ""
    t = texte[: maximum * 4]
    for _ in range(2):  # « &amp;quot; » arrive souvent codé deux fois
        t = html.unescape(t)
    t = _BALISES.sub(" ", t)
    t = _ESPACES.sub(" ", _INTERDITS.sub("", unicodedata.normalize("NFC", t))).strip()
    if len(t) > maximum:
        t = t[:maximum].rsplit(" ", 1)[0].rstrip(" ,;:–—-") + "…"
    return t


def langue(code: object) -> str:
    c = str(code or "").strip().lower()
    c = LANGUES.get(c, c)
    return c if re.fullmatch(r"[a-z]{2,3}", c) else ""


def domaine(hote: str) -> str:
    """Le nom du site, sans www ni majuscule, en écriture ASCII."""
    h = hote.strip().strip(".").lower()
    try:
        h = h.encode("idna").decode("ascii")
    except UnicodeError:
        return ""
    h = re.sub(r"^(www\d?|m|amp|mobile)\.(?=[^.]+\.)", "", h)
    return h if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", h) else ""


def adresse(url: object, site: str) -> str:
    """L'adresse de l'article si elle est en https et mène bien au site du média, sinon rien."""
    if not isinstance(url, str) or len(url) > 1500 or _INTERDITS.search(url) or re.search(r"[\s\"'<>\\`{}]", url):
        return ""
    try:
        p = urllib.parse.urlsplit(url)
        hote, port = p.hostname, p.port
    except ValueError:
        return ""
    if p.scheme != "https" or not hote or p.username or p.password or port not in (None, 443):
        return ""
    d = domaine(hote)
    return url if d and (d == site or d.endswith("." + site) or site.endswith("." + d)) else ""


def _cle(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", t).casefold() if c.isalnum())


def enseignes(articles: list[dict]) -> dict[str, set[str]]:
    """Les bouts de titre qui reviennent chez un même média : « … | The Example Times ».

    Un journal qui met son nom dans ses titres ferait croire que tous parlent de son pays.
    """
    vus: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    total: collections.Counter = collections.Counter()
    for a in articles:
        total[a["site"]] += 1
        for bout in {_cle(b) for b in _bouts(a["titre"])}:
            vus[a["site"]][bout] += 1
    return {s: {b for b, n in c.items() if b and n >= 3 and n >= total[s] * 0.2} for s, c in vus.items()}


def _bouts(titre: str) -> list[str]:
    m = _SEPARATEUR.split(titre)
    return [m[0], m[-1]] if len(m) > 1 else []


def sans_enseigne(titre: str, media: str, site: str, connus: set[str]) -> str:
    """Retire le nom du média au début ou à la fin du titre, jamais plus de la moitié du titre."""
    noms = {_cle(media), _cle(site), _cle(site.rsplit(".", 1)[0])} - {""}
    for _ in range(3):
        coupes = list(_SEPARATEUR.finditer(titre))
        if not coupes:
            break
        fin, debut = titre[coupes[-1].end():], titre[: coupes[0].start()]
        if _est_enseigne(fin, noms, connus) and coupes[-1].start() >= 8:
            titre = titre[: coupes[-1].start()].rstrip()
        elif _est_enseigne(debut, noms, connus) and len(titre) - coupes[0].end() >= 8:
            titre = titre[coupes[0].end():].lstrip()
        else:
            break
    return titre


def _est_enseigne(bout: str, noms: set[str], connus: set[str]) -> bool:
    c = _cle(bout)
    return bool(c) and (c in connus or c in noms or any(len(c) >= 5 and len(n) >= 5 and (c in n or n in c) and len(bout) <= 45 for n in noms))
