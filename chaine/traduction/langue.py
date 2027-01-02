"""Dans quelle langue ce titre est-il écrit ? Assez juste pour refuser une traduction restée dans une autre langue."""
import collections
import functools
import json
import pathlib
import re
import unicodedata

TABLE = pathlib.Path(__file__).resolve().parents[2] / "referentiel/langues.json"
_HORS = re.compile(r"[\W\d_]+")


@functools.cache
def table() -> dict[str, dict]:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def groupes(texte: str) -> list[str]:
    """Les groupes de trois lettres, mots séparés. Les mots tout en capitales (sigles) ne disent rien d'une langue, sauf si tout le titre est ainsi."""
    if sum(map(str.isupper, texte)) > sum(map(str.islower, texte)):
        texte = texte.lower()
    mots = [m for m in _HORS.split(unicodedata.normalize("NFC", texte)) if m and not (m.isupper() and len(m) > 1)]
    return [x[i:i + 3] for m in mots for x in [f" {m.casefold()} "] for i in range(len(x) - 2)]


@functools.lru_cache(4096)
def ecriture(texte: str) -> str:
    """L'écriture du titre : LATIN, ARABIC, CYRILLIC, CJK… Un titre thaï cite souvent des noms en lettres latines, presque jamais l'inverse."""
    n = collections.Counter(unicodedata.name(c, "?").split(" ")[0] for c in texte if c.isalpha())
    autres = [(k, x) for k, x in n.most_common() if k != "LATIN"]
    return autres[0][0] if autres and autres[0][1] * 10 >= n.total() * 3 else "LATIN" if n else ""


def part(texte: str, nom: str) -> float:
    """La part des lettres du titre dans une écriture donnée."""
    lettres = [c for c in texte if c.isalpha()]
    return sum(unicodedata.name(c, "?").startswith(nom) for c in lettres) / len(lettres) if lettres else 0.0


def scores(texte: str) -> dict[str, float]:
    """Pour chaque langue à lettres latines : moyenne par groupe de lettres. Le plus grand gagne."""
    g = groupes(texte)
    return {l: sum(d["groupes"].get(x, d["defaut"]) for x in g) / len(g) for l, d in table().items()} if g else {}


def deviner(texte: str) -> str:
    """Le code de la langue, « ar » pour l'écriture arabe, vide si on ne sait pas."""
    e = ecriture(texte)
    if e != "LATIN":
        return "ar" if e == "ARABIC" and possible("ar", texte) else ""
    s = scores(texte)
    return max(s, key=lambda l: s[l]) if s else ""


def est(texte: str, langue: str) -> bool:
    """Le titre est-il dans cette langue ? Une autre langue doit gagner nettement pour que ce soit non, plus encore s'il est court."""
    if langue == "ar":
        return part(texte, "ARABIC") >= 0.6 and possible("ar", texte)
    if part(texte, "LATIN") < 0.9:
        return False
    s = scores(texte)
    return bool(s) and s[langue] >= max(s.values()) - 0.1 - 6 / len(groupes(texte))


# Les langues qui ne s'écrivent pas en lettres latines. « sr », « uz », « az », « kk » et « ku » ont deux écritures.
ECRITURES = {e: set(ls.split()) for e, ls in {
    "CYRILLIC": "ru uk be bg mk sr kk ky tg mn uz tt ba cv ab os az bs", "ARABIC": "ar fa ur ps ku ckb sd ug pnb az", "HEBREW": "he yi", "GREEK": "el", "GEORGIAN": "ka", "ARMENIAN": "hy", "THAI": "th", "LAO": "lo",
    "KHMER": "km", "MYANMAR": "my shn", "ETHIOPIC": "am ti", "DEVANAGARI": "hi mr ne sa mai bho bh", "BENGALI": "bn as", "TAMIL": "ta", "TELUGU": "te", "KANNADA": "kn", "MALAYALAM": "ml", "GUJARATI": "gu", "GURMUKHI": "pa",
    "SINHALA": "si", "ORIYA": "or", "THAANA": "dv", "TIBETAN": "bo dz", "HANGUL": "ko", "CJK": "zh ja ko", "HIRAGANA": "ja", "KATAKANA": "ja"}.items()}
DEUX = {"sr", "uz", "az", "kk", "ku", "bs"}
# Les lettres qui départagent des langues voisines. Une lettre « jamais » suffit à dire non.
_RUSSE, _SLAVE = "ыэё", "іїєґўјљњћђџѓќѕ"
JAMAIS = {l: frozenset(x) for l, x in {
    "ru": _SLAVE + "әғқңөұүһҳҷӣӯ", "uk": "ыэёъўјљњћђџѓќѕәғқңөұүһҳҷӣӯ", "be": "ищъїєґјљњћђџѓќѕәғқңөұүһҳҷӣӯ", "bg": _RUSSE + _SLAVE + "әғқңөұүһҳҷӣӯ", "mk": _RUSSE + "йщъьюяіїєґўћђәғқңөұүһҳҷӣӯ", "sr": _RUSSE + "йщъьюяіїєґўѓќѕәғқңөұүһҳҷӣӯ",
    "kk": "їєґўјљњћђџѓќѕҳҷӣӯ", "ky": "іїєґўјљњћђџѓќѕәғқұһҳҷӣӯ", "tg": "іїєґўјљњћђџѓќѕәңөұүһыщ", "mn": "іїєґўјљњћђџѓќѕәғқңұһҳҷӣӯ", "uz": "іїєґјљњћђџѓќѕәңөұүһҷӣӯыщ",
    "zh": "".join(map(chr, range(0x3041, 0x30FB))),  # un seul signe du syllabaire japonais, et ce n'est pas du chinois
    "ar": "کیٹڈڑںےہھټډړږښڼېۍګڕڵۆێەۇۈۋڭ", "fa": "ٹڈڑںےہھټډړږښڼېۍګڕڵۆێەۇۈۋڭةىإ", "ur": "ټډړږښڼېۍګڕڵۆێەۇۈۋڭةىإ", "ps": "ٹڈڑںےہھڕڵۆێەۇۈۋڭ", "ckb": "ٹڈڑںےہھټډړږښڼېۍګۇۈۋڭةىيكإ", "ug": "ٹڈڑںےټډړږښڼۍګڕڵێةىكإ"}.items()}
_LATINES = re.compile(r"[a-zà-ÿ]+")


def possible(langue: str, texte: str) -> bool:
    """Cette langue peut-elle s'écrire avec les lettres de ce titre ?"""
    e = ecriture(texte)
    if e == "LATIN":
        return langue in DEUX or not any(langue in ls for ls in ECRITURES.values())
    if langue not in ECRITURES.get(e, ()):
        return False
    t = _LATINES.sub("", unicodedata.normalize("NFC", texte).casefold())
    if langue == "ar" and sum(c in t for c in "پچژگ") > 1:  # un journal arabe écrit parfois « گ » ou « پ » dans un nom étranger, pas deux de ces lettres
        return False
    return JAMAIS.get(langue, frozenset()).isdisjoint(t)


# Pour le titre d'un flux : plus de cent langues, comparées entre elles. Des nombres seulement : jamais un titre, jamais un mot entier.
TOUTES = TABLE.with_name("langues-flux.json")
_MOT = re.compile("[^\\W\\d_]+(?:[\u0300-\u036f\u0610-\u065f\u0670\u0900-\u0dff\u0e31-\u0e4e\u0eb1-\u0ebc\u0f71-\u0fbc\u102b-\u109f\u17b4-\u17d3]+[^\\W\\d_]*)*")
_CLAVIER = str.maketrans("يك", "یک")  # un journal persan tape parfois avec un clavier arabe
# Les écarts qu'il faut : entre deux langues du journal ; avec une langue qui n'est pas à lui ; pour une langue que seul le flux annonce ; que personne n'annonce.
ENTRE_SIENNES, AILLEURS, ANNONCEE, SEULE = 4.0, 5.0, 10.0, 20.0
SOEURS = {"bs", "hr", "sr"}  # presque la même langue : le titre seul ne dit pas laquelle
VOISINES = (SOEURS, {"es", "gl"}, {"id", "ms"}, {"sr", "mk"})  # un titre court passe facilement pour l'autre
NETTE = 4.0  # « trois mille fois plus probable »


@functools.cache
def toutes() -> dict[str, dict]:
    """{écriture: {langue: {"defaut", "groupes"}}}"""
    return json.loads(TOUTES.read_text(encoding="utf-8"))


def trios(texte: str) -> list[str]:
    """Comme « groupes », pour toutes les écritures : les voyelles posées sur une lettre restent avec elle."""
    if sum(map(str.isupper, texte)) > sum(map(str.islower, texte)):
        texte = texte.lower()
    mots = [m for m in _MOT.findall(unicodedata.normalize("NFC", texte).translate(_CLAVIER)) if not (m.isupper() and m != m.lower() and len(m) > 1)]
    return [x[i:i + 3] for m in mots for x in [f" {m.casefold()} "] for i in range(len(x) - 2)]


def table_de(e: str) -> str:
    """Le japonais mêle trois écritures dans un même titre : une seule table."""
    return "CJK" if e in ("HIRAGANA", "KATAKANA") else e


def poids(texte: str) -> dict[str, float]:
    """Pour chaque langue possible de cette écriture : la vraisemblance du titre. Un écart de quatre veut dire « trois mille fois plus probable »."""
    g, e = trios(texte), ecriture(texte)
    return {l: sum(d["groupes"].get(x, d["defaut"]) for x in g) / 20 for l, d in toutes().get(table_de(e), {}).items() if e == "LATIN" or possible(l, texte)} if g else {}


# Les créoles n'ont pas de table, et leurs titres ressemblent au français ou à l'espagnol. Deux de ces petits mots, qui n'existent ni dans l'un ni dans l'autre, les trahissent.
CREOLES = frozenset("nan ak yo yon pou ap gen mwen ayisyen peyi lapolis premye minis prezidan gouvènman demisyon eleksyon lekòl moun fanm bann ena enn zot ta pa cu ku bo pabow awe mester hende tin dje dji pabo riba aki".split())


def creole(titre: str) -> bool:
    return len(set(_HORS.split(titre.casefold())) & CREOLES) >= 2


def du_titre(titre: str, annonce: str, connues: tuple[str, ...]) -> str:
    """La langue d'un titre, d'après ses lettres, ce que le flux annonce et ce que le registre sait du journal. Vide si l'on n'est pas sûr.

    Les langues attendues d'abord. Si le titre ressemble nettement plus à une autre, on se tait, sauf s'il est long et très clair."""
    if part(titre, "LATIN") < 0.92 if ecriture(titre) == "LATIN" else part(titre, "LATIN") > 0.5:
        return ""  # deux écritures mêlées : le nom du site en anglais derrière un titre en télougou, ou l'inverse
    if creole(titre):
        return ""
    # Beaucoup de sites laissent « en-US » par défaut : « en » ne prouve rien si le registre dit autre chose.
    siennes = {l for l in {*connues, *([annonce] if annonce and (annonce != "en" or not connues) else [])} if possible(l, titre)}
    p = poids(titre)
    if p and annonce in siennes - p.keys():
        return ""  # le flux annonce une langue que notre table ignore : elle ressemblerait à sa voisine
    seules = ECRITURES.get(ecriture(titre), set())
    if len(siennes) == 1 and not siennes & p.keys() and (len(seules) == 1 or seules and not p):
        return next(iter(siennes))  # une langue que notre table ignore : seule son écriture la prouve
    if not p:
        return next(iter(seules)) if len(seules) == 1 else ""
    tete = max(p, key=p.get)
    if siennes & p.keys():
        x, *suite = sorted(siennes & p.keys(), key=p.get, reverse=True)
        if p[tete] - p[x] < AILLEURS:
            proches = {x, *(y for y in suite if p[x] - p[y] < ENTRE_SIENNES)}
            if siennes - p.keys() and any(p[x] - v < ENTRE_SIENNES for l, v in p.items() if l != x):
                return ""  # le journal écrit aussi dans une langue que notre table ignore : il faut que celle-ci soit claire
            return x if len(proches) == 1 else annonce if annonce in proches <= SOEURS else ""
    return tete if all(p[tete] - v >= (ANNONCEE if tete == annonce else SEULE) for l, v in p.items() if l != tete) else ""


def corriger(titre: str, dite: str, connues: tuple[str, ...], du_pays: tuple[str, ...]) -> str:
    """La langue que GDELT donne à un titre, sauf si ses lettres disent nettement autre chose : il prend chaque jour des centaines de titres
    américains pour du danois. « du_pays » : les langues habituelles de la presse de ce pays. Vide si l'on ne sait pas."""
    if dite in ("zh", "ja"):
        return "ja" if sum(unicodedata.name(c, "?").startswith(("HIRAGANA", "KATAKANA")) for c in titre) > 1 else dite
    p, attendues = poids(titre), tuple(dict.fromkeys((*connues, *du_pays)))
    if dite not in p:
        return dite if dite and (not p or possible(dite, titre)) else du_titre(titre, "", attendues)
    proches = {dite}.union(*(v for v in VOISINES if dite in v))
    lue = du_titre(titre, dite, connues or du_pays)
    if lue and lue not in proches and lue in {*attendues, "fr", "en", "es", "pt", "de", "ar"}:
        return lue
    if dite in du_pays:
        return dite
    d_ici = max((l for l in du_pays if l in p), key=p.get, default="")
    if d_ici and d_ici not in proches and p[d_ici] - p[dite] >= NETTE:
        return d_ici
    if dite in connues and dite != "da":  # le registre aussi tient ses langues de GDELT, et le danois y est souvent faux
        return dite
    return dite if max(p.values()) - max(p[l] for l in proches if l in p) < NETTE else ""
