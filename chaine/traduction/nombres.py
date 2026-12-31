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
# Les signes des écritures de l'Inde ne sont pas des lettres pour Python : sans eux, « दो » ne serait plus un mot.
_LETTRE = r"(?:[^\W\d_]|[\u0900-\u0963\u0971-\u0dff])"
_MOT = re.compile(rf"{_LETTRE}+(?:[-\u2010\u2011'’\u200c]{_LETTRE}+)*")
_DATE = re.compile(r"(?<![\d.,/])(\d{1,2})([./]) ?(\d{1,2})(?:\2 ?(\d{4}|\d{2})(?!\d)|\.(?! ?\d))")
_ROMAIN = re.compile(r"(?<![\w-])(?=[IVX]{2,6}(?:e|ème)?(?!\w))(X{0,3})(IX|IV|V?I{0,3})(?:e|ème)?(?!\w)")
_MOIS = re.compile(rf"[{_ESPACES}]?(?:月(?!球)|월(?![가-힣]*드컵))")
_POURCENT = re.compile(r"[%٪﹪％]|(?<!\w)(?:pour ?cent|per ?cent|por ?ciento|por ?cento|Prozent)(?!\w)|百分之|(?:في|ب)\s?(?:ال)?(?:مئة|مائة|مية)|بالم(?:ئة|ائة|ية)", re.I)
# Une grandeur collée à sa terminaison (« milliós », « miljoonan ») se reconnaît à son début.
_RACINE = 5


# CLDR ne donne pas ces formes, que la presse écrit tous les jours.
_AJOUTS = {"ar": {"تريليون": 12, "تريليونات": 12, "بليون": 9, "مليارات": 9, "مئة": 2, "مائة": 2, "مئات": 2}, "en": {"trillion": 12}, "fr": {"cents": 2}}
_ABREGES = {"en": {"k": 3, "m": 6, "mn": 6, "mln": 6, "b": 9, "bn": 9, "bln": 9, "tn": 12, "trn": 12}}
_MONNAIE = re.compile(r"(?:[$€£¥₹₩₽₺₪₦]|\b(?:US|A|C|HK|NZ|S)\$|\b(?:USD|EUR|GBP|Rs\.?|RM))\s?$")
_AR_UN = {"واحد": 1, "احد": 1, "احدى": 1, "اثنان": 2, "اثنين": 2, "اثنتين": 2, "اثنا": 2, "اثني": 2, "اثنتا": 2, "ثلاث": 3, "اربع": 4, "خمس": 5, "ست": 6, "سبع": 7, "ثمان": 8, "ثماني": 8, "تسع": 9, "عشر": 10,
          "ثلاثة": 3, "اربعة": 4, "خمسة": 5, "ستة": 6, "سبعة": 7, "ثمانية": 8, "تسعة": 9, "عشرة": 10}
_AR_DIX = {"عشر": 20, "ثلاث": 30, "اربع": 40, "خمس": 50, "ست": 60, "سبع": 70, "ثمان": 80, "تسع": 90}
_AR_DEUX = {"مليونين": 6, "مليونا": 6, "مليوني": 6, "مليارين": 9, "مليارا": 9, "ملياري": 9, "الفين": 3, "الفا": 3, "الفي": 3, "مئتين": 2, "مئتي": 2, "مئتا": 2, "مئتان": 2, "مائتين": 2, "مائتي": 2, "الفان": 3, "مليونان": 6, "ملياران": 9}


def _ecrits() -> dict[str, dict[str, int]]:
    """Les nombres en un seul mot que CLDR ne donne pas : « dreizehn », « quatre-vingt-dix », « veintitrés », « trezentos »."""
    r: dict[str, dict[str, int]] = {}
    de = dict(enumerate("null ein zwei drei vier fünf sechs sieben acht neun".split()))
    dix = {20: "zwanzig", 30: "dreißig", 40: "vierzig", 50: "fünfzig", 60: "sechzig", 70: "siebzig", 80: "achtzig", 90: "neunzig"}
    r["de"] = {"dreizehn": 13, "vierzehn": 14, "fünfzehn": 15, "sechzehn": 16, "siebzehn": 17, "achtzehn": 18, "neunzehn": 19} | {m: n for n, m in dix.items()} | {f"{de[u]}und{m}": n + u for n, m in dix.items() for u in range(1, 10)}
    r["de"] |= {f"{de[u]}hundert": 100 * u for u in range(1, 10)} | {f"{de[u]}tausend": 1000 * u for u in range(1, 10)} | {"zehntausend": 10_000, "hunderttausend": 100_000, "dreissig": 30}
    r["de"] |= {f"{x}te{f}": n for n, x in {2: "zwei", 3: "drit", 4: "vier", 5: "fünf", 6: "sechs", 7: "sieb", 8: "ach", 9: "neun", 10: "zehn", 11: "elf", 12: "zwölf"}.items() for f in ("", "n", "r", "s", "m")}
    r["de"] |= {f"{de[h]}hundert{e}{m}": 100 * h + n for h in range(1, 10) for m, n in [*r["de"].items(), *((x, k) for k, x in enumerate("- ein zwei drei vier fünf sechs sieben acht neun zehn elf zwölf".split()) if k)] if n < 100 and m[-2:] not in ("te", "en", "er", "es", "em") for e in ("", "und")}
    r["nl"] = {"dertien": 13, "veertien": 14, "vijftien": 15, "zestien": 16, "zeventien": 17, "achttien": 18, "negentien": 19, "twintig": 20, "dertig": 30, "veertig": 40, "vijftig": 50, "zestig": 60, "zeventig": 70, "tachtig": 80, "negentig": 90}
    fr = "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit dix-neuf".split()
    r["fr"] = {"dix-sept": 17, "dix-huit": 18, "dix-neuf": 19, "quatre-vingts": 80, "septante": 70, "nonante": 90, "soixante-et-onze": 71} | {f"soixante-{fr[n]}": 60 + n for n in range(2, 20)} | {f"quatre-vingt-{fr[n]}": 80 + n for n in range(1, 20)}
    r["fr"] |= {f"{m}-{x}": n + u for n, m in ((20, "vingt"), (30, "trente"), (40, "quarante"), (50, "cinquante")) for u, x in ((1, "et-un"), *((k, fr[k]) for k in range(2, 10)))}
    es = "cero uno dós trés cuatro cinco séis siete ocho nueve".split()
    r["es"] = {f"veinti{x}": 20 + u for u, x in enumerate(es) if u} | {"veintiún": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veintiseis": 26, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19}
    r["es"] |= {x + o: n for x, n in (("doscient", 200), ("trescient", 300), ("cuatrocient", 400), ("quinient", 500), ("seiscient", 600), ("setecient", 700), ("ochocient", 800), ("novecient", 900)) for o in ("os", "as")}
    r["pt"] = {x + o: n for x, n in (("duzent", 200), ("trezent", 300), ("quatrocent", 400), ("quinhent", 500), ("seiscent", 600), ("setecent", 700), ("oitocent", 800), ("novecent", 900)) for o in ("os", "as")} | {"dezasseis": 16, "dezassete": 17, "dezanove": 19, "quatorze": 14}
    r["it"] = {"tredici": 13, "quattordici": 14, "quindici": 15, "sedici": 16, "diciassette": 17, "diciotto": 18, "diciannove": 19, "venti": 20, "trenta": 30, "quaranta": 40, "cinquanta": 50, "sessanta": 60, "settanta": 70, "ottanta": 80, "novanta": 90}
    r["hi"] = {"पांच": 5, "छः": 6, "छह": 6, "पंद्रह": 15, "पच्चीस": 25}
    return r
# « 일 » est aussi le jour, « 이 » veut dire « ce » : seuls, ces mots ne comptent rien.
_OTES = {"ko": {"일", "이", "사", "오", "구", "한"}, "zh": {"零"}, "ja": {"零"}}
_ARABE = re.compile(r"^(?:[ولبفك]{1,2}(?:ال)?|ال|لل)(?=\w{3})")


def _simple(texte: str) -> str:
    """Le hindi s'écrit avec ou sans point souscrit, l'arabe avec ou sans voyelles : les deux se valent."""
    return re.sub("[\u093c\u0640\u064b-\u0652]", "", unicodedata.normalize("NFKC", texte)).replace("\u0958", "\u0915").replace("\u095b", "\u091c")


@functools.cache
def _table() -> dict[str, dict[str, dict[str, int]]]:
    t = json.loads(TABLE.read_text(encoding="utf-8"))
    ecrits = _ecrits()
    for l, d in t.items():
        d["grandeurs"] |= _AJOUTS.get(l, {})
        d["abreges"] = d.get("abreges", {}) | _ABREGES.get(l, {})
        d["mots"] = d.get("mots", {}) | ecrits.get(l, {})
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


_CHIFFRES_HAN = {c: n for n, cs in enumerate(("零〇", "一壹", "二贰貳两兩", "三叁參", "四肆", "五伍", "六陆陸", "七柒", "八捌", "九玖")) for c in cs}
_RANGS_HAN = {"十": 10, "拾": 10, "百": 100, "佰": 100, "千": 1000, "仟": 1000, "万": 10_000, "萬": 10_000, "亿": 10**8, "億": 10**8, "兆": 10**12}
# Un seul signe est souvent un nom (« 三星 ») : il compte s'il mesure quelque chose (« 五人 »).
_HAN = re.compile("([一二三四五六七八九十百千两兩〇零壹贰叁肆伍陆柒捌玖拾佰仟万萬亿億]{2,}|[一二两兩三四五六七八九十](?=[人名个個家件年月日次级級天周週岁歳座架艘辆所国國成倍歲位條条起场場]))")


def _han(texte: str) -> int:
    """« 二十三 » vaut 23, « 三百 » 300, « 五万 » 50 000. Zéro si ce n'est pas un nombre bien écrit."""
    if not any(c in _RANGS_HAN for c in texte):
        return int("".join(str(_CHIFFRES_HAN[c]) for c in texte)) if len(texte) in (1, 4) else 0
    total = bloc = chiffre = 0
    for c in texte:
        if c in _CHIFFRES_HAN:
            chiffre = _CHIFFRES_HAN[c]
            continue
        n = _RANGS_HAN[c]
        if n >= 10_000:
            total, bloc, chiffre = total + (bloc + chiffre or 1) * n, 0, 0
        else:
            bloc, chiffre = bloc + (chiffre or 1) * n, 0
    return total + bloc + chiffre


def _arabes(t: str, pris: list[tuple[int, int]]) -> list[Nombre]:
    """« ثلاثة عشر » vaut 13, « خمسة وعشرين » 25, « مليارين » deux milliards."""
    r: list[Nombre] = []
    table = _table()["ar"]
    rangs = {w: n for w, n in table["mots"].items() if w.startswith("ال")}  # les ordinaux : « الثالثة »
    mots = [(m, re.sub("[أإآ]", "ا", m[0])) for m in _MOT.finditer(t) if not any(a <= m.start() < b for a, b in pris)]

    def lu(w: str) -> tuple[int, bool]:
        """(valeur, est une dizaine) d'un mot, avec ou sans son préfixe."""
        for x in (w, _ARABE.sub("", w)):
            if x in _AR_UN:
                return _AR_UN[x], False
            if x[-2:] in ("ون", "ين") and x[:-2] in _AR_DIX:
                return _AR_DIX[x[:-2]], True
        return 0, False
    k = 0
    while k < len(mots):
        m, w = mots[k]
        nu, fin, n = _ARABE.sub("", w), m.end(), 0
        if e := _AR_DEUX.get(w) or _AR_DEUX.get(nu):
            n = 2 * 10**e
        elif rang := rangs.get(m[0]):
            n = rang
            if k + 1 < len(mots) and mots[k + 1][1] in ("عشر", "عشرة") and n < 10:
                n, k, fin = n + 10, k + 1, mots[k + 1][0].end()
        elif (v := lu(w))[0]:
            n = v[0]
            if k + 1 < len(mots) and n < 10:
                suivant = mots[k + 1][1]
                if suivant in ("عشر", "عشرة"):
                    n, k, fin = n + 10, k + 1, mots[k + 1][0].end()
                elif suivant.startswith("و") and lu(suivant)[1]:
                    n, k, fin = n + lu(suivant)[0], k + 1, mots[k + 1][0].end()
            e, _, long = _grandeur(t[fin:], "ar")
            n, fin = n * 10**e, fin + long
        elif (e := {**table["grandeurs"], **{re.sub("[أإآ]", "ا", x): y for x, y in table["grandeurs"].items()}}.get(nu)) in (2, 3):
            grand, _, long = _grandeur(t[fin:], "ar")  # « مئة ألف » : cent mille
            n, fin = 10 ** (e + grand), fin + long
        if n:
            r.append(Nombre(frozenset({n * 1000}), True, t[m.start():fin]))
            pris.append((m.start(), fin))
        k += 1
        while k < len(mots) and mots[k][0].start() < fin:
            k += 1
    return r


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
        sur = sur or bool(_MONNAIE.search(t[:m.start()]))  # « $5m » : des millions, sans aucun doute
        for k, v in enumerate(lectures):
            if e and k == len(lectures) - 1:
                grand = {x * 10**e for x in v}
                v = grand if sur else v | grand
            r.append(Nombre(frozenset(v), False, m[0] + t[m.end():m.end() + lu], len(m[0]) <= 2 and bool(_MOIS.match(t, m.end()))))
        pris.append((m.start(), m.end() + lu))
    for m in _ROMAIN.finditer(t):
        n = 10 * len(m[1]) + {"": 0, "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9}[m[2]]
        r.append(Nombre(frozenset({n * 1000}), True, m[0]))
    if langue in ("zh", "ja"):
        for m in re.finditer(r"百分之([一二三四五六七八九十百]+)", t):
            r.append(Nombre(frozenset({_han(m[1]) * 1000}), True, m[0]))
            pris.append((m.start(), m.end()))
        for m in _HAN.finditer(t):
            if not any(a <= m.start() < b for a, b in pris) and (n := _han(m[1])):
                r.append(Nombre(frozenset({n * 1000}), True, m[1]))
                pris.append((m.start(1), m.end(1)))
        return r, pris
    if langue == "ar":
        return r + _arabes(t, pris), pris
    dizaine: tuple[int, int] | None = None  # « twenty-five », « vingt et un »
    for m in _MOT.finditer(t):
        if any(a <= m.start() < b for a, b in pris):
            continue
        w = m[0].casefold()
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
        if dizaine and somme < (17 if langue == "fr" and dizaine[0] in (60, 80) else 10) and m.start() - dizaine[1] <= 4 and r:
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


def desaccord(a: str, b: str, langue: str) -> bool:
    """Deux traductions du même titre, dans la même langue : disent-elles les mêmes nombres, en chiffres ou en lettres ?"""
    x, y = lire(a, langue), lire(b, langue)
    un = frozenset({1000})
    seul = lambda n, liste: n.valeurs != un and not n.mois and not any(n.valeurs & z.valeurs for z in liste)  # noqa: E731
    a_part, b_part = [n for n in x if seul(n, y)], [n for n in y if seul(n, x)]
    # En lettres, un mot peut être autre chose (« neuf », « segunda ») : il faut que chacun dise un nombre que l'autre n'a pas.
    return bool(a_part and b_part) or any(not n.lettres for n in a_part + b_part)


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
