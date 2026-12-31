"""Une dépêche reprise par quarante journaux compte quarante fois, mais ne prend qu'une place à l'écran.

Deux articles sont la même dépêche si leurs titres sont les mêmes, dans la même langue, sur les mêmes pays. On n'efface que ce qui ne change
rien au sens : la casse, la forme des guillemets et des tirets, le point final, le nom du journal posé au bout, et une étiquette connue
au début (« Direct : », « Vidéo - »). Un mot, un signe, un accent ou un chiffre de plus suffit à les séparer : dans le doute, ils restent séparés.
"""
import collections
import re
import unicodedata

_FORMES = str.maketrans({**dict.fromkeys("‘’‛`´ʼ", "'"), **dict.fromkeys("“”„‟«»‹›", '"'), **dict.fromkeys("‐‑‒–—―", "-"), "…": "...", "：": ":", "｜": "|"})
_BOUT = re.compile(r"^(.*\S)\s+[-|]\s+([^|]{2,40})$")
_ETIQUETTE = re.compile(r"^\s*[\[(]?(?:en )?(direct|live|breaking(?: news)?|urgent|alerte(?: info)?|vid[eé]o|watch|just in|update|última hora|en vivo|ao vivo|eilmeldung|ultim'?ora|son dakika|срочно|عاجل|快讯|速報|속보)[\])]?\s*[:|-]\s*(?=\S)", re.I)
_COLLEES = re.compile("[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")  # un signe y dit plus qu'une lettre
COURT = 12  # signes : « Météo » ou « Éditorial » chez deux journaux n'est pas une dépêche


def _nu(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texte.casefold()) if c.isalnum())


def forme(titre: str, site: str, media: str = "") -> str:
    """Le titre sans ce qui n'en change pas le sens."""
    t = " ".join(unicodedata.normalize("NFKC", titre).translate(_FORMES).split())
    t = _ETIQUETTE.sub("", t)
    if m := _BOUT.match(t):
        bout, noms = _nu(m[2]), {_nu(media), _nu(site), _nu(site.rsplit(".", 1)[0]), *map(_nu, site.split("."))}
        if len(bout) > 2 and bout in noms:
            t = m[1]
    return re.sub(r"(?<!\.)\.$|\.\.\.$", "", t).strip().casefold()


def grouper(articles: list[dict]) -> list[list[int]]:
    """Rend les groupes, chacun une liste de places dans « articles », du plus grand au plus petit.

    Un article porte « titre », « site », « l », et s'il le peut « media » et « pays », les pays que le premier juge y a vus."""
    groupes = collections.defaultdict(list)
    for i, a in enumerate(articles):
        f = forme(a["titre"], a["site"], a.get("media", ""))
        groupes[(a["l"], f, tuple(sorted(a.get("pays") or ()))) if len(f) >= (COURT // 2 if _COLLEES.search(f) else COURT) else i].append(i)
    return sorted(groupes.values(), key=lambda g: (-len(g), g[0]))
