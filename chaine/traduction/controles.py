"""Les contrôles automatiques d'un titre traduit. Un seul échec, et le titre n'est pas montré : on prend le suivant.

    refus(original, langue, traduction, vers, juge)  →  liste des raisons, vide si tout va bien

`juge` est le premier juge du tri : il lit les pays nommés des deux côtés. Ce module ne demande aucun modèle. La retraduction comparée à l'original se fait ailleurs, avec les mêmes règles.
"""
import re
import sys
import unicodedata

if __package__ in (None, ""):
    import pathlib

    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from titres import sans_caches
from traduction import langue as langues
from traduction import negation, nombres, pays

MAXIMUM = 260
_LARGES = re.compile(r"[\u1100-\u11ff\u2e80-\ua4cf\uac00-\ud7af\uf900-\ufaff]")
_MOT = re.compile(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*")
# Ce qu'un modèle ajoute quand il commente au lieu de traduire.
_BAVARD = re.compile(r"^\s*(?:translation|traduction|traducción|tradução|übersetzung|الترجمة|here is|voici|note|nota|anmerkung)\s*[:：(]|\b(?:background information|source text|as an ai|en tant qu['’]ia)\b", re.I)
_BALISE = re.compile(r"<[^>]{0,60}>|[{}\\]|https?://|\*\*|^#|\[[^\]]*\]\(")
_FERMANTS = {"(": ")", "[": "]", "«": "»", "“": "”"}


def largeur(texte: str) -> int:
    """Une longueur comparable entre écritures : un caractère chinois, japonais ou coréen en vaut deux et demi."""
    n = len(_LARGES.findall(texte))
    return round(len(texte) + 1.5 * n)


def _boucle(texte: str) -> bool:
    """Le modèle s'est-il mis à se répéter ?"""
    m = [x.casefold() for x in _MOT.findall(texte)]
    if any(a == b == c for a, b, c in zip(m, m[1:], m[2:])):
        return True
    suites = [tuple(m[i:i + 4]) for i in range(len(m) - 3)]
    return len(suites) - len(set(suites)) >= 2


# « Nous nous retirons », « the plan that that court refused » : ces doublons-là sont corrects.
_DOUBLES = {"nous", "vous", "that", "had", "die", "der", "das", "بي", "إن"}
# Les mots de quelqu'un : trois au moins entre guillemets. Un nom seul (« Rheinmetall », « اليونيفيل ») porte des guillemets dans certaines langues, pas dans d'autres.
_CITE = re.compile(r"(?<!\w)[\"“„‟″«»「『《＂](\s?\w[^\"“”„‟″«»」』》＂]*)")
_GUILLEMET = re.compile(r"[\"“”„‟″«»「」『』《》＂]|(?<!\w)[‘']|''")


def _cite(texte: str) -> bool:
    return any(len(m[1].split()) >= 3 or largeur(m[1]) >= 20 for m in _CITE.finditer(texte))


def _double(texte: str) -> bool:
    """« Poutine nie nie » : le même mot deux fois de suite."""
    m = list(_MOT.finditer(texte))
    return any(a[0].casefold() == b[0].casefold() and texte[a.end():b.start()] == " " and a[0].casefold() not in _DOUBLES for a, b in zip(m, m[1:]))


def _paires(texte: str) -> bool:
    """Les parenthèses et les guillemets s'ouvrent et se ferment."""
    return all(texte.count(a) == texte.count(b) for a, b in _FERMANTS.items() if a != "“" or "„" not in texte)


_SIGLE = re.compile(r"\b[A-ZÀ-Þ]{4,}(?:-[A-ZÀ-Þ]{2,})*\b")


def _reste(original: str, langue: str, traduction: str, vers: str, juge) -> list[str]:
    """Un mot du titre d'origine resté tel quel : « Csádban » en allemand, « BiH » en portugais. Une ville, elle, garde souvent son nom. Ou un sigle que l'original n'a pas."""
    r = []
    mots = {m for m in _MOT.findall(original) if len(m) > 2}
    for m in _MOT.findall(traduction):
        if m in mots and langue != vers and any(i.sorte not in ("ville", "region") for i in juge.indices(m, langue)) and not juge.indices(m, vers):
            r.append("pays resté dans l'autre langue")
            break
    # Un titre écrit dans un autre alphabet n'a pas de sigle à comparer lettre à lettre, sauf quand il est très long : un nom de parti deviné.
    if not original.isupper() and any("-" in s and s not in original for s in _SIGLE.findall(traduction)):
        r.append("sigle deviné")
    return r


def _etrangeres(texte: str, vers: str) -> bool:
    """Une lettre d'une autre écriture : « duтки », « 市長 ». Les lettres latines sont permises dans un titre arabe."""
    permises = ("ARABIC", "LATIN", "FEMININE", "MASCULINE") if vers == "ar" else ("LATIN", "FEMININE", "MASCULINE")
    return any(c.isalpha() and not unicodedata.name(c, "?").startswith(permises) for c in texte)


def refus(original: str, langue: str, traduction: str, vers: str, juge=None) -> list[str]:
    o, t = original.strip(), traduction.strip()
    if not t:
        return ["vide"]
    if "\n" in t or sans_caches(t) != t:
        return ["plusieurs lignes ou caractère caché"]
    r = []
    if _BAVARD.search(t) and not _BAVARD.search(o) or _BALISE.search(t) and not _BALISE.search(o):
        r.append("le modèle commente")
    a, b = largeur(o), largeur(t)
    if len(t) > MAXIMUM or b > 2.4 * a + 25 or b < 0.42 * a - 8:
        r.append("longueur")
    if not langues.est(t, vers) or _etrangeres(t, vers):
        r.append("langue")
    elif vers != "ar" and len(t) > 30 and unicodedata.normalize("NFKC", t).casefold() == unicodedata.normalize("NFKC", o).casefold() and langue != vers:
        r.append("pas traduit")
    if _boucle(t) and not _boucle(o) or _double(t) and not _double(o):
        r.append("répétition")
    if not _paires(t) and _paires(o):
        r.append("guillemet ou parenthèse")
    if _cite(o) and not _GUILLEMET.search(t):
        r.append("citation perdue")  # sans ses guillemets, la phrase de quelqu'un devient celle du journal
    if juge:
        r += _reste(o, langue, t, vers, juge)
    return r + nombres.ecarts(o, langue, t, vers) + negation.ecarts(o, langue, t, vers) + (pays.ecarts(juge, o, langue, t, vers) if juge else [])
