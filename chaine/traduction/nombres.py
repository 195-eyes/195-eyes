"""Une traduction garde-t-elle les nombres de l'original ? « 5億 », « five hundred million » et « 500 millions » sont égaux.

Le doute vaut « non » : un titre dont un chiffre a changé, ou qu'on ne sait pas lire, n'est pas montré.
"""
import dataclasses
import functools
import json
import pathlib
import re
import unicodedata

TABLE = pathlib.Path(__file__).resolve().parents[2] / "referentiel/nombres.json"
_ESPACES = "\u0020\u00a0\u202f\u2009\u2007"
# Un nombre écrit en chiffres, avec ses séparateurs. L'espace ne sépare que des milliers.
_NOMBRE = re.compile(rf"\d{{1,3}}(?:[{_ESPACES}]\d{{3}})+(?!\d)(?:[.,٫]\d+)?|\d+(?:[.,٫٬'’]\d+)*")
_MOT = re.compile(r"[^\W\d_]+(?:[-\u2010\u2011'’\u200c][^\W\d_]+)*")
_DATE = re.compile(r"(?<![\d.,/])(\d{1,2})([./]) ?(\d{1,2})(?:\2 ?(\d{4}|\d{2})(?!\d)|\.(?! ?\d))")
_ROMAIN = re.compile(r"(?<![\w-])(?=[IVX]{2,6}(?!\w))(X{0,3})(IX|IV|V?I{0,3})(?!\w)")
_MOIS = re.compile(rf"[{_ESPACES}]?(?:月(?!球)|월(?![가-힣]*드컵))")
_POURCENT = re.compile(r"[%٪﹪％]|(?<!\w)(?:pour ?cent|per ?cent|por ?ciento|por ?cento|Prozent)(?!\w)|(?:في|ب)\s?(?:ال)?(?:مئة|مائة|مية)|بالم(?:ئة|ائة|ية)", re.I)
# Une grandeur collée à sa terminaison (« milliós », « miljoonan ») se reconnaît à son début.
_RACINE = 5


# CLDR ne donne pas ces formes, que la presse écrit tous les jours.
_AJOUTS = {"ar": {"تريليون": 12, "تريليونات": 12, "بليون": 9, "مليارات": 9, "مئة": 2, "مائة": 2, "مئات": 2}, "en": {"trillion": 12}}
# « 일 » est aussi le jour, « 이 » veut dire « ce » : seuls, ces mots ne comptent rien.
_OTES = {"ko": {"일", "이", "사", "오", "구", "한"}, "zh": {"零"}, "ja": {"零"}}
_ARABE = re.compile(r"^(?:[ولبفك]{1,2}(?:ال)?|ال|لل)(?=\w{3})")


def _simple(texte: str) -> str:
    """Le hindi s'écrit avec ou sans point souscrit, l'arabe avec ou sans voyelles : les deux se valent."""
    return re.sub("[\u093c\u0640\u064b-\u0652]", "", unicodedata.normalize("NFKC", texte)).replace("\u0958", "\u0915").replace("\u095b", "\u091c")


@functools.cache
def _table() -> dict[str, dict[str, dict[str, int]]]:
    t = json.loads(TABLE.read_text(encoding="utf-8"))
    for l, d in t.items():
        d["grandeurs"] |= _AJOUTS.get(l, {})
        d["mots"] = {w: n for w, n in d.get("mots", {}).items() if w not in _OTES.get(l, ())}
        for k in d:
            d[k] = {_simple(w): n for w, n in d[k].items()}
    return t


@dataclasses.dataclass(frozen=True)
class Nombre:
    """Les valeurs possibles d'un nombre lu dans un titre. « 1.200 » peut valoir 1 200 ou 1,2."""
    valeurs: frozenset[int]  # en millièmes, pour comparer sans virgule
    lettres: bool
    texte: str
    mois: bool = False  # « 12月 », « 30.12. » : la traduction peut écrire « décembre »


def _chiffres(texte: str) -> str:
    """Les chiffres de toutes les écritures deviennent 0 à 9."""
    return "".join(str(unicodedata.digit(c)) if c.isdecimal() and not c.isascii() else c for c in texte)


def _valeurs(brut: str) -> list[set[int]]:
    """Les lectures possibles d'une suite de chiffres. Plusieurs ensembles si c'était une date ou une version."""
    b = re.sub(rf"[{_ESPACES}'’٬]", "", brut) if re.search(rf"\d[{_ESPACES}'’٬]\d{{3}}", brut) else brut
    groupes = re.split(r"[.,٫'’٬]", b)
    marques = re.findall(r"[.,٫'’٬]", b)
    if not marques:
        return [{int(b) * 1000}] if len(b) <= 15 else [{0}]
    entier = int("".join(groupes)) * 1000 if len(b) <= 20 else 0
    milliers = len(groupes[0]) <= 3 and groupes[0] != "0" and all(len(g) == 3 for g in groupes[1:])
    if len(marques) == 1:
        decimal = int(groupes[0]) * 1000 + int((groupes[1] + "000")[:3])
        return [{entier, decimal}] if milliers else [{decimal}]
    if milliers and len(set(marques)) == 1:
        return [{entier}]
    if len(set(marques)) == 2 and marques[-1] not in marques[:-1] and all(len(g) == 3 for g in groupes[1:-1]):  # 1.234,56
        return [{int("".join(groupes[:-1])) * 1000 + int((groupes[-1] + "000")[:3])}]
    return [{int(g) * 1000} for g in groupes if g and len(g) <= 15]


def _grandeur(suite: str, langue: str) -> tuple[int, bool, int]:
    """(puissance de dix, certaine ou seulement possible, longueur lue) de ce qui suit un nombre."""
    t = _table().get(langue) or {}
    total = lu = 0
    sur = True
    for _ in range(2):  # « mille milliards », « हज़ार करोड़ »
        reste = suite[lu:]
        m = re.match(rf"[{_ESPACES}\-\u2010\u2011]?", reste)
        assert m
        r = reste[m.end():].casefold()
        trouve = 0
        for table, certain in ((t.get("grandeurs", {}), True), (t.get("abreges", {}), False)):
            for w in sorted(table, key=len, reverse=True):
                if not r.startswith(w):
                    continue
                fin = r[len(w):len(w) + 1]
                colle = unicodedata.name(w[0], "").startswith(("CJK", "HANGUL", "THAI", "LAO", "KHMER", "MYANMAR"))
                if colle or not fin.isalpha():
                    trouve, e = len(w), table[w]
                elif certain and len(w) >= _RACINE and (s := _MOT.match(r)) and len(s[0]) - len(w) <= 4:
                    trouve, e = len(s[0]), table[w]
                else:
                    continue
                total += e
                sur = sur and certain
                break
            if trouve:
                break
        if not trouve:
            break
        lu += m.end() + trouve
    return total, sur, lu


def lire(texte: str, langue: str) -> list[Nombre]:
    """Tous les nombres d'un titre : en chiffres, en lettres, en chiffres romains."""
    return _lire(_chiffres(_simple(texte)), langue)[0]


def _lire(t: str, langue: str) -> tuple[list[Nombre], list[tuple[int, int]]]:
    """Les nombres, et la place de chacun."""
    table = _table().get(langue) or {}
    # « cent » et « mille » seuls sont des nombres ; « millions » seul n'en est pas un.
    mots = {w: 10**e for w, e in table.get("grandeurs", {}).items() if e in (2, 3)} | table.get("mots", {})
    r: list[Nombre] = []
    pris: list[tuple[int, int]] = []
    for m in _DATE.finditer(t):  # 30.12.2026, 30/12/2026, 30.12.
        jour, mois = int(m[1]), int(m[3])
        if 1 <= jour <= 31 and 1 <= mois <= 12 and (m[4] or m[2] == "."):
            r += [Nombre(frozenset({jour * 1000}), False, m[1]), Nombre(frozenset({mois * 1000}), False, m[3], True)]
            r += [Nombre(frozenset({int(m[4]) * 1000}), False, m[4])] if m[4] else []
            pris.append((m.start(), m.end()))
    for m in _NOMBRE.finditer(t):
        if any(a <= m.start() < b for a, b in pris):
            continue
        lectures = _valeurs(m[0])
        e, sur, lu = _grandeur(t[m.end():], langue)
        for k, v in enumerate(lectures):
            if e and k == len(lectures) - 1:
                grand = {x * 10**e for x in v}
                v = grand if sur else v | grand
            r.append(Nombre(frozenset(v), False, m[0] + t[m.end():m.end() + lu], len(m[0]) <= 2 and bool(_MOIS.match(t, m.end()))))
        pris.append((m.start(), m.end() + lu))
    for m in _ROMAIN.finditer(t):
        n = 10 * len(m[1]) + {"": 0, "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9}[m[2]]
        r.append(Nombre(frozenset({n * 1000}), True, m[0]))
    dizaine: tuple[int, int] | None = None  # « twenty-five », « vingt et un »
    for m in _MOT.finditer(t):
        if any(a <= m.start() < b for a, b in pris):
            continue
        w = m[0].casefold()
        n = mots.get(w)
        if not n and langue == "ar":
            w = _ARABE.sub("", w)
            n = mots.get(w)
        morceaux = [w] if n else re.split(r"[-\u2010\u2011]", w)
        somme = 0
        for p in morceaux:
            v = mots.get(p, 0)
            if not v:
                somme = 0
                break
            somme += v
        if not somme:
            continue
        if dizaine and somme < 10 and m.start() - dizaine[1] <= 4 and r:
            somme += dizaine[0]
            r.pop()
        e, _, lu = _grandeur(t[m.end():], langue)
        r.append(Nombre(frozenset({somme * 1000 * 10**e}), True, m[0] + t[m.end():m.end() + lu]))
        pris.append((m.start(), m.end() + lu))
        dizaine = (somme, m.end()) if somme % 10 == 0 and 20 <= somme <= 90 and not e else None
    return r, pris


_MILLIERS = re.compile("miles de millones|milhares de milhões", re.I)
_COLLEES = {"十": 1, "拾": 1, "백": 2, "천": 3, "ร้อย": 2}


COMPOSEES = {"de", "nl", "da", "sv", "no", "fi", "is"}  # « Millionenbusse » : une amende de plusieurs millions


def ordres(texte: str, langue: str, large: bool = True) -> set[int]:
    """Les grandeurs dites sans nombre, en puissances de dix : « des milliards » vaut 9, « 千亿 » vaut 11. « large » : avec toutes leurs terminaisons."""
    t, milliers = _MILLIERS.subn(" ", _chiffres(_simple(texte)))
    _, pris = _lire(t, langue)
    table = (_table().get(langue) or {}).get("grandeurs", {})
    r = {9} if milliers else set()
    if langue in ("zh", "ja", "ko", "th"):
        mots = {w: e for w, e in (table | _COLLEES).items() if not w.isascii()}
        for m in re.finditer("(?:" + "|".join(sorted(map(re.escape, mots), key=len, reverse=True)) + ")+", t):
            if not any(a < m.end() and m.start() < b for a, b in pris):
                r.add(sum(mots[w] for w in re.findall("|".join(sorted(map(re.escape, mots), key=len, reverse=True)), m[0])))
        return r
    for m in _MOT.finditer(t):
        if any(a <= m.start() < b for a, b in pris):
            continue
        w = m[0].casefold()
        w = _ARABE.sub("", w) if langue == "ar" and w not in table else w
        r |= {e for g, e in table.items() if w == g or w.startswith(g) and len(g) >= _RACINE and len(w) - len(g) <= (1 if not large else 30 if langue in COMPOSEES else 4)}
    return r


def ecarts(original: str, langue: str, traduction: str, vers: str) -> list[str]:
    """Ce qui a changé entre les deux titres. Vide : tous les nombres sont là, et aucun n'est inventé."""
    a, b = lire(original, langue), lire(traduction, vers)
    r = []
    vu = lambda n, liste: any(n.valeurs & x.valeurs for x in liste)  # noqa: E731
    un = frozenset({1000})
    for n in a:
        if not n.lettres and not vu(n, b) and n.valeurs != un and not n.mois:
            r.append(f"perdu : {n.texte}")
    for n in b:
        if not n.lettres and not vu(n, a):
            r.append(f"inventé : {n.texte}")
    # Un nombre en lettres peut être un autre mot (« neuf », « once ») : on ne compare que de deux à vingt, entre deux langues connues.
    if (_table().get(langue) or {}).get("mots"):
        la, lb = [n for n in a if n.lettres], [n for n in b if n.lettres]
        if [n for n in la if n.valeurs != un and not vu(n, b)] and [n for n in lb if n.valeurs != un and not vu(n, a)]:
            r.append("nombres en lettres différents")
    # « Un marché de 千亿 » (cent milliards) n'est pas « un marché de billions ».
    if grands := {e for e in ordres(traduction, vers, large=False) if e >= 6}:
        lus = ordres(original, langue) | {len(str(v // 1000)) - 1 for n in a for v in n.valeurs}
        if (_table().get(langue) or {}).get("grandeurs") and any(not any(e <= x < e + 3 for x in lus) for e in grands):
            r.append("grandeur changée")
    if bool(_POURCENT.search(original)) and not _POURCENT.search(traduction) or bool(re.search("[%٪％]", traduction)) and not re.search("[%٪％﹪]", original) and langue in ("fr", "en", "es", "pt", "de", "ar") and not _POURCENT.search(original):
        r.append("pour cent")
    return r
