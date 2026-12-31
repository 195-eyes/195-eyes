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
    """Les groupes de trois lettres, mots séparés. Les mots tout en capitales (sigles) ne disent rien d'une langue."""
    mots = [m for m in _HORS.split(unicodedata.normalize("NFC", texte)) if m and not (m.isupper() and len(m) > 1)]
    return [x[i:i + 3] for m in mots for x in [f" {m.casefold()} "] for i in range(len(x) - 2)]


def ecriture(texte: str) -> str:
    """L'écriture la plus présente : LATIN, ARABIC, CYRILLIC, CJK…"""
    n = collections.Counter(unicodedata.name(c, "?").split(" ")[0] for c in texte if c.isalpha())
    return n.most_common(1)[0][0] if n else ""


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
        return "ar" if e == "ARABIC" else ""
    s = scores(texte)
    return max(s, key=lambda l: s[l]) if s else ""


def est(texte: str, langue: str) -> bool:
    """Le titre est-il dans cette langue ? Une autre langue doit gagner nettement pour que ce soit non, plus encore s'il est court."""
    if langue == "ar":
        return part(texte, "ARABIC") >= 0.6
    if part(texte, "LATIN") < 0.9:
        return False
    s = scores(texte)
    return bool(s) and s[langue] >= max(s.values()) - 0.1 - 6 / len(groupes(texte))


# Les langues qui ne s'écrivent pas en lettres latines. « sr », « uz », « az », « kk » et « ku » ont deux écritures.
ECRITURES = {e: set(ls.split()) for e, ls in {
    "CYRILLIC": "ru uk be bg mk sr kk ky tg mn uz tt ba cv ab os az bs", "ARABIC": "ar fa ur ps ku ckb sd ug pnb az", "HEBREW": "he yi", "GREEK": "el", "GEORGIAN": "ka", "ARMENIAN": "hy", "THAI": "th", "LAO": "lo",
    "KHMER": "km", "MYANMAR": "my shn", "ETHIOPIC": "am ti", "DEVANAGARI": "hi mr ne sa mai bho", "BENGALI": "bn as", "TAMIL": "ta", "TELUGU": "te", "KANNADA": "kn", "MALAYALAM": "ml", "GUJARATI": "gu", "GURMUKHI": "pa",
    "SINHALA": "si", "ORIYA": "or", "THAANA": "dv", "TIBETAN": "bo dz", "HANGUL": "ko", "CJK": "zh ja ko", "HIRAGANA": "ja", "KATAKANA": "ja"}.items()}
DEUX = {"sr", "uz", "az", "kk", "ku", "bs"}


def possible(langue: str, texte: str) -> bool:
    """Cette langue peut-elle s'écrire avec les lettres de ce titre ?"""
    e = ecriture(texte)
    if e == "LATIN":
        return langue in DEUX or not any(langue in ls for ls in ECRITURES.values())
    return langue in ECRITURES.get(e, ())


def du_titre(titre: str, annonce: str, connues: tuple[str, ...]) -> str:
    """La langue d'un titre, d'après ses lettres, ce que le flux annonce et ce que le registre sait du journal. Vide si on n'est pas sûr."""
    siennes = [l for l in connues if possible(l, titre)]
    devinee, savoir = deviner(titre), {*table(), "ar"}
    if annonce in siennes and (len(siennes) == 1 or annonce not in savoir or annonce == devinee):
        return annonce
    if len(siennes) == 1 and not (siennes[0] in savoir and annonce == devinee and not est(titre, siennes[0])):
        return siennes[0]
    if len(siennes) > 1:
        autres = [l for l in siennes if l not in savoir]
        return devinee if devinee in siennes else autres[0] if len(autres) == 1 else annonce if annonce in autres else ""
    return annonce if annonce and possible(annonce, titre) and (annonce not in savoir or annonce == devinee) else ""
