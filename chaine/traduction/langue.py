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
    "ar": "کیٹڈڑںےہھټډړږښڼېۍګڕڵۆێەۇۈۋڭ", "fa": "ٹڈڑںےہھټډړږښڼېۍګڕڵۆێەۇۈۋڭةىإ", "ur": "ټډړږښڼېۍګڕڵۆێەۇۈۋڭةىإ", "ps": "ٹڈڑںےہھڕڵۆێەۇۈۋڭ", "ckb": "ٹڈڑںےہھټډړږښڼېۍګۇۈۋڭةىيكإ", "ug": "ٹڈڑںےټډړږښڼۍګڕڵێةىكإ"}.items()}
# Entre deux langues possibles, un titre assez long qui ne montre aucune de ces lettres n'est pas dans cette langue.
PROPRES = {l: frozenset(x) for l, x in {"uk": "іїєґ", "be": "ўіы", "ru": "ыэёиь", "kk": "әғқңөұүһі", "sr": "јљњћђџ", "mk": "јљњџѓќѕ", "bg": "ъщия",
                                        "fa": "پچژگکی", "ur": "ٹڈڑںےہھ", "ps": "ټډړږښڼېۍګ", "ckb": "ڕڵۆێە", "ug": "ۇۆۈۋېەڭ"}.items()}
LONG = 25  # lettres
# Le hindi écrit « में » ou « का » à part ; le népali colle « मा » ou « को » au mot.
MOTS = {"hi": re.compile(r"(?<!\S)(का|की|के|में|है|हैं|ने|से|और|को|पर|नहीं)(?!\S)"), "ne": re.compile(r"\S\S(मा|को|ले|बाट|लाई|हरू|का|सम्म|ँदै|िँदै)(?!\S)|(?<!\S)(छ|छन्|र|भयो|गर्ने|गरे|लागि|थियो)(?!\S)"),
        "mr": re.compile(r"\S\S(च्या|चा|ची|चे|ला|मध्ये|साठी|वर|ने|ांना)(?!\S)|(?<!\S)(आहे|आणि|नाही|आहेत)(?!\S)")}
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


def departager(langues: list[str], texte: str) -> list[str]:
    """Entre des langues de même écriture, celles que les lettres propres ou les petits mots du titre permettent encore."""
    t = _LATINES.sub("", unicodedata.normalize("NFC", texte).casefold())
    if sum(map(str.isalpha, t)) >= LONG:
        langues = [l for l in langues if l not in PROPRES or not PROPRES[l].isdisjoint(t)]
    comptes = {l: len(MOTS[l].findall(t)) for l in langues if l in MOTS}
    if len(comptes) > 1 and (haut := max(comptes.values())) and list(comptes.values()).count(haut) == 1:
        return [l for l in langues if comptes.get(l) == haut]
    return langues


def du_titre(titre: str, annonce: str, connues: tuple[str, ...]) -> str:
    """La langue d'un titre, d'après ses lettres, ce que le flux annonce et ce que le registre sait du journal. Vide si on n'est pas sûr."""
    siennes = [l for l in connues if possible(l, titre)]
    if len(siennes) > 1:
        siennes = departager(siennes, titre)
    devinee, savoir = deviner(titre), {*table(), "ar"}
    if annonce in siennes and annonce != "en" and (annonce not in savoir or est(titre, annonce)):
        return annonce  # beaucoup de sites laissent « en-US » par défaut : « en » ne prouve rien
    if devinee in siennes:
        return devinee
    proches, autres = [l for l in siennes if l in savoir and est(titre, l)], [l for l in siennes if l not in savoir]
    if len(proches) + len(autres) == 1:
        return (proches or autres)[0]
    if siennes and (proches or autres):
        return ""
    # Une langue que le registre ne connaît pas à ce journal : celle qu'il annonce, si le titre le confirme ; ou la seule possible.
    if annonce and possible(annonce, titre) and (annonce not in savoir or annonce == devinee):
        return annonce
    seules = ECRITURES.get(e := ecriture(titre), set())
    if e != "LATIN":
        return next(iter(seules)) if len(seules) == 1 else ""
    return devinee if len(groupes(titre)) >= 30 and [l for l in savoir if est(titre, l)] == [devinee] else ""
