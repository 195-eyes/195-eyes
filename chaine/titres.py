"""Nettoyer ce qui vient d'inconnus : titres, résumés, adresses."""
import collections
import html
import re
import unicodedata
import urllib.parse

# Caractères de contrôle, sauf la tabulation et les retours à la ligne, qui deviennent des espaces.
_CONTROLES = dict.fromkeys([*range(0x09), 0x0B, 0x0C, *range(0x0E, 0x20), *range(0x7F, 0xA0)])
# Caractères d'inversion du sens de lecture, invisibles, et privés.
_INTERDITS = re.compile("[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b\u200e\u200f\u202a-\u202e\u2060-\u206f"
                        "\u3164\ue000-\uf8ff\ufe00-\ufe0f\ufeff\uffa0\ufff0-\uffff]|[\U000e0000-\U0010ffff]")
_ESPACES = re.compile(r"\s+")
_BALISES = re.compile(r"<[^<>]{0,1000}>")
_SEPARATEUR = re.compile(r"\s+[|–—\-:·•«»]+\s+|(?<=\w)[–—\-]\s+(?=\S+$)|\s*[|｜]\s*|\s*_\s*(?=[^_]+$)")

LANGUES = {"iw": "he", "in": "id", "ji": "yi", "nn": "no", "nb": "no", "zh-hant": "zh", "zh-hans": "zh", "bh": "hi", "un": "", "mo": "ro"}


def sans_caches(texte: str) -> str:
    """Retire tout caractère qu'on ne voit pas ou qui peut tromper l'œil, et les moitiés de caractère isolées."""
    return _INTERDITS.sub("", texte.encode("utf-8", "ignore").decode("utf-8").translate(_CONTROLES))


def propre(texte: object, maximum: int) -> str:
    """Un texte sans balise, sans caractère caché, sur une ligne, de longueur bornée."""
    if not isinstance(texte, str):
        return ""
    t = texte[: maximum * 4]
    for _ in range(2):  # « &amp;quot; » arrive souvent codé deux fois
        t = html.unescape(t)
    for _ in range(4):
        t, n = _BALISES.subn(" ", t)
        if not n:
            break
    t = re.sub(r"[<>]", " ", t)
    t = _ESPACES.sub(" ", sans_caches(unicodedata.normalize("NFC", t))).strip()
    if len(t) > maximum:
        t = t[:maximum].rsplit(" ", 1)[0].rstrip(" ,;:–—-") + "…"
    return t


def langue(code: object) -> str:
    c = str(code or "").strip().lower()
    c = LANGUES.get(c, c)
    return c if re.fullmatch(r"[a-z]{2,3}", c) else ""


def domaine(hote: str) -> str:
    """Le nom du site, sans www ni majuscule, en écriture ASCII."""
    if len(hote) > 253:
        return ""
    h = hote.strip().strip(".").lower()
    try:
        h = h.encode("idna").decode("ascii")
    except UnicodeError:
        return ""
    court = re.sub(r"^(www\d?|m|amp|mobile)\.(?=[^.]+\.)", "", h)
    # « m.co.uk » reste entier : « co.uk » n'est le site de personne.
    h = h if re.fullmatch(r"(co|com|org|net|gov|ac|edu|or|ne|go)\.[a-z]{2}", court) else court
    return h if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", h) else ""


def adresse(url: object, site: str) -> str:
    """L'adresse de l'article si elle est en https et mène bien au site du média, sinon rien."""
    if not isinstance(url, str) or len(url) > 1500 or sans_caches(url) != url or re.search(r"[\s\"'<>\\`{}]", url):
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


# Une rubrique au bout d'un titre (« … | International », « … - Altre news ») ne dit rien de l'article. La liste est fermée : « - CNN » ou
# « - СМИ » disent qui parle, et les couper ferait d'une affirmation un fait. « Opinion » et « Analyse » restent aussi,
# comme les continents (« Sommet Chine - Afrique »).
RUBRIQUES = frozenset(_cle(x) for x in """
News, World, World News, International, International News, National, National News, Nation, Politics, Business, Business News, Company Business News, Economy,
Latest News, Latest News Headlines, Latest News & Updates, Breaking News, Breaking News & Top Stories, Live Feed & Top Stories, Top Stories, Today News, News 24/7,
Search Results, Topic, Latest news videos and opinion, Monde, Actualités, Politique, Économie, Société, Mundo, Noticias, Internacional, Nacional, Política, Economía, Actualidad,
Otras noticias, Últimas noticias, Notícias, Economia, Mundo e Ciência, Últimas Notícias, Nachrichten, Nachrichten aus aller Welt, Politik, Wirtschaft, Wirtschaft Regional, Ausland, Inland, Welt, Panorama,
Notizie, Altre news, Ultima ora, Mondo, Politica, Esteri, Cronaca, Nieuws, Buitenland, Binnenland, Nyheder, Udland, Verden, Nyheter, Utrikes, Världen, Utenriks, Uutiset, Ulkomaat, Maailma,
Wiadomości, Świat, Polityka, Gospodarka, Zprávy, Svět, Zahraničí, Domácí, Správy, Zahraničie, Svet, Hírek, Külföld, Belföld, Világ, Știri, Externe, Lume, Internațional,
Svijet, Vijesti, Vesti, Novice, Politika, Свет, Вести, Политика, Свят, Новини, Политика, Икономика, Світ, Політика, Економіка, В мире, Новости, Экономика, Общество, Бизнес,
Κόσμος, Ειδήσεις, Πολιτική, Οικονομία, Διεθνή, Dünya, Dış Haberler, Gündem, Haberler, Haber, Siyaset, Ekonomi, Dunia, Berita, Internasional, Nasional, Thế giới, Thời sự, Quốc tế,
العالم, أخبار, الأخبار, آخر الأخبار, سياسة, اقتصاد, دولي, الدولي, الوطني, عربي ودولي, عرب وعالم, اخبار, جهان, بین الملل, בעולם, חדשות, देश, विदेश, दुनिया, বিশ্ব, আন্তর্জাতিক,
国际, 國際, 国内, 國內, 政治, 财经, 財經, 产经, 產經, 经济, 經濟, 社会, 社會, 两岸, 兩岸, 全球, 世界, 新闻, 新聞, 要闻, 要聞, 即時, 地方, 生活, 国際, 経済, 海外, ニュース, 全国のニュース, 全国・海外のニュース,
국제, 정치, 경제, 사회, 세계, 뉴스
""".split(","))


def enseignes(articles: list[dict], lieux: frozenset[str] = frozenset()) -> dict[str, set[str]]:
    """Les bouts de titre qui reviennent chez un même média : « … | The Example Times ».

    Un journal qui met son nom dans ses titres ferait croire que tous parlent de son pays. Mais « Maroc : … » qui
    revient souvent est une rubrique : un bout qui nomme un pays ne part que s'il est dans presque tous les titres.
    """
    vus: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    total: collections.Counter = collections.Counter()
    for a in articles:
        total[a["site"]] += 1
        for bout in {_cle(b) for b in _bouts(a["titre"])}:
            vus[a["site"]][bout] += 1
    return {s: {b for b, n in c.items() if b and (n >= 5 and n >= total[s] * 0.6 if _nomme(b, lieux) else n >= 3 and n >= total[s] * 0.2)}
            for s, c in vus.items()}


def _nomme(cle: str, lieux: frozenset[str]) -> bool:
    """Ce bout de titre contient-il le nom d'un pays ? Les noms très courts doivent être seuls."""
    return cle in lieux or any(cle[i:j] in lieux for i in range(len(cle)) for j in range(i + 5, min(len(cle), i + 24) + 1))


def _bouts(titre: str) -> list[str]:
    m = _SEPARATEUR.split(titre)
    return [m[0], m[-1]] if len(m) > 1 else []


def sans_enseigne(titre: str, media: str, site: str, connus: set[str], lieux: frozenset[str] = frozenset()) -> str:
    """Retire le nom du média au début ou à la fin du titre, et la rubrique à la fin. Il reste toujours huit caractères, et au moins la
    moitié du titre quand le bout n'est pas exactement le nom du média."""
    noms = {_cle(media), _cle(site), _cle(site.rsplit(".", 1)[0])} - {""}
    entier = len(titre)
    for _ in range(3):
        coupes = list(_SEPARATEUR.finditer(titre))
        if not coupes:
            break
        for fin, bout, reste in ((True, titre[coupes[-1].end():], titre[: coupes[-1].start()].rstrip()), (False, titre[: coupes[0].start()], titre[coupes[0].end():].lstrip())):
            c = _cle(bout)
            exact = c in noms or c in connus or fin and c in RUBRIQUES
            # « … | Exemple Maroc » chez « Exemple Maroc Info » est une enseigne ; « … | Maroc » est une rubrique.
            proche = len(bout) <= 45 and len(c) >= 5 and any(len(n) >= 5 and (c in n or n in c) and (not _nomme(c, lieux) or (c in n and c not in lieux and len(c) * 2 >= len(n))) for n in noms)
            if c and ((exact and len(reste) >= 8) or (proche and len(reste) * 2 >= entier)):
                titre = reste
                break
        else:
            break
    return titre
