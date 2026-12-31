"""Une dépêche reprise par quarante journaux compte quarante fois, mais ne prend qu'une place à l'écran.

Deux articles d'une même langue sont la même dépêche si l'un des titres contient l'autre, mot pour mot et dans le même ordre, avec
seulement quelques mots en plus : ni une négation, ni un nombre, ni un autre pays. Ou bien si leurs résumés sont les mêmes et que leurs
titres se ressemblent. Un mot changé suffit à les séparer (« en hausse », « en baisse ») : dans le doute, ils restent séparés.
"""
import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from juge1 import COLLEES, MOT, plier  # noqa: E402

EN_PLUS = 0.3  # part des mots qu'un titre peut avoir en plus
RARES = 4  # deux titres ne sont comparés que s'ils partagent l'un de leurs mots les plus rares
FOULE = 150  # au-delà, un mot n'est pas rare : on compare seulement les titres qui en partagent deux
VOISINS = 60  # comparaisons par titre et par mot rare
DEBUT = 80  # caractères du résumé
RESSEMBLE = 0.2  # part des mots communs à deux titres, quand le résumé est le même
CHIFFRES = re.compile(r"\d+")
# Ce qui renverse une phrase. Pour une langue absente d'ici, deux titres doivent être identiques.
NEGATIONS = {l: frozenset(ms.split()) for l, ms in {
    "fr": "ne n pas non sans ni jamais aucun aucune plus", "en": "not no never without nor none t don doesn didn won isn aren wasn weren can cannot couldn wouldn shouldn", "es": "no nunca sin ni ningún ninguna jamás tampoco",
    "pt": "não nunca sem nem nenhum nenhuma jamais", "it": "non mai senza né nessun nessuna", "de": "nicht kein keine keinen keiner keinem nie niemals ohne", "nl": "niet geen nooit zonder", "ca": "no mai sense cap", "gl": "non nunca sen",
    "ro": "nu fără niciodată nici", "sv": "inte ej aldrig utan ingen inga", "da": "ikke aldrig uden ingen intet", "no": "ikke aldri uten ingen", "pl": "nie bez nigdy ani", "cs": "ne bez nikdy ani", "sk": "nie bez nikdy ani",
    "ru": "не нет без ни никогда нельзя", "uk": "не ні без немає ніколи", "bg": "не няма без никога", "sr": "не није без нема ne nije bez nema", "hr": "ne nije bez nema neće", "bs": "ne nije bez nema neće", "sl": "ne ni brez", "mk": "не нема без",
    "ar": "لا لم لن ليس ليست غير بدون دون ما", "fa": "نه نیست بدون بی", "tr": "değil yok hayır asla olmadan", "id": "tidak bukan tanpa belum tak", "ms": "tidak bukan tanpa belum tak", "vi": "không chưa chẳng đừng", "el": "δεν μην όχι χωρίς ποτέ ούτε",
    "hu": "nem ne nincs sem soha nélkül", "hi": "नहीं न ना बिना मत", "sq": "nuk s mos pa jo"}.items()}
NEGATIONS_COLLEES = {"zh": re.compile("[不没沒無无未非否拒]"), "ja": re.compile("[不無未非否拒]|ない|なく|ず|ぬ|ません"), "ko": re.compile("안|못|않|없|아니|불|비|무|거부"), "th": re.compile("ไม่|ไร้|ห้าม|ไม่มี")}


def mots(titre: str) -> tuple[str, ...]:
    p = plier(titre)
    if COLLEES.search(p):  # le chinois ou le thaï n'ont pas d'espaces : signe par signe
        return tuple("".join(MOT.findall(p)))
    return tuple(MOT.findall(p))


def cles(m: tuple[str, ...]) -> frozenset[str]:
    """Ce qui sert à rapprocher deux titres : leurs mots, ou leurs paires de signes."""
    return frozenset(a + b for a, b in zip(m, m[1:])) if m and max(map(len, m)) == 1 else frozenset(m)


def _en_plus(court: tuple[str, ...], long: tuple[str, ...]) -> list[str] | None:
    """Les mots de plus du titre long, ou rien si le court n'y est pas en entier et dans l'ordre."""
    plus, suite = [], iter(long)
    for m in court:
        for x in suite:
            if x == m:
                break
            plus.append(x)
        else:
            return None
    return plus + list(suite)


def _nombres(m: tuple[str, ...]) -> list[str]:
    return CHIFFRES.findall(" ".join(m) if max(map(len, m), default=0) > 1 else "".join(m))


def _meme_titre(a: tuple[str, ...], b: tuple[str, ...], langue: str) -> bool:
    if a == b:
        return True
    a, b = sorted((a, b), key=len)
    colle = len(b) > 0 and max(map(len, b)) == 1
    if len(a) < (8 if colle else 4) or len(b) - len(a) > EN_PLUS * len(b) or langue not in (NEGATIONS_COLLEES if colle else NEGATIONS):
        return False
    plus = _en_plus(a, b)
    if plus is None or _nombres(a) != _nombres(b):
        return False
    return not (NEGATIONS_COLLEES[langue].search("".join(plus)) if colle else NEGATIONS[langue].intersection(plus))


def _negation(m: tuple[str, ...], langue: str) -> bool:
    if langue in NEGATIONS_COLLEES:
        return bool(NEGATIONS_COLLEES[langue].search("".join(m)))
    return bool(NEGATIONS.get(langue, frozenset()).intersection(m))


def _meme_resume(x: str, y: str) -> bool:
    """L'un est le début de l'autre : les sites ne coupent pas tous au même endroit."""
    x, y = sorted((x.rstrip(" .…[]"), y.rstrip(" .…[]")), key=len)
    return len(x) >= DEBUT and y.startswith(x)


def grouper(articles: list[dict]) -> list[list[int]]:
    """Rend les groupes, chacun une liste de places dans « articles », du plus grand au plus petit.

    Un article peut porter « pays », les pays que le premier juge y a vus : s'ils diffèrent, ce n'est pas la même nouvelle."""
    suites = [mots(a["titre"]) for a in articles]
    ensembles = [cles(m) for m in suites]
    resumes = [" ".join(plier(a.get("resume") or "").split()) for a in articles]
    chef = list(range(len(articles)))

    def tete(i: int) -> int:
        while chef[i] != i:
            chef[i] = chef[chef[i]]
            i = chef[i]
        return i

    def pays(i: int) -> frozenset[str]:
        return frozenset(articles[i].get("pays") or ())

    def unir(i: int, j: int) -> None:
        a, b = tete(i), tete(j)
        chef[max(a, b)] = min(a, b)

    pareils: dict[tuple, int] = {}
    debuts = collections.defaultdict(list)
    for i, a in enumerate(articles):
        if suites[i]:
            unir(i, pareils.setdefault((a["l"], suites[i]), i))
        if len(resumes[i]) >= DEBUT:
            debuts[a["l"], resumes[i][:DEBUT]].append(i)
    uniques = [i for i in range(len(articles)) if tete(i) == i and len(ensembles[i]) >= 4]
    frequence = collections.Counter((articles[i]["l"], m) for i in uniques for m in ensembles[i])
    seaux = collections.defaultdict(list)
    for i in uniques:
        l = articles[i]["l"]
        rares = sorted(ensembles[i], key=lambda m: (frequence[l, m], m))[:RARES]
        for m in rares:
            if frequence[l, m] <= FOULE:
                seaux[l, m].append(i)
        for n, m in enumerate(rares):
            for k in rares[n + 1:]:
                if frequence[l, m] > FOULE and frequence[l, k] > FOULE:
                    seaux[l, m, k].append(i)
    for s in seaux.values():
        s.sort(key=lambda i: suites[i])  # deux titres presque pareils se suivent : inutile de tout comparer à tout
        for n, i in enumerate(s):
            for j in s[n + 1:n + 1 + VOISINS]:
                if tete(i) != tete(j) and pays(i) == pays(j) and _meme_titre(suites[i], suites[j], articles[i]["l"]):
                    unir(i, j)
    # Le même résumé chez des journaux différents, sous un titre refait. Un texte passe-partout, qu'un même site met sous deux titres, ne relie rien.
    for s in debuts.values():
        titres = collections.defaultdict(set)
        for i in s:
            titres[articles[i]["site"]].add(suites[i])
        if len(titres) < 2 or any(len(t) > 1 for t in titres.values()):
            continue
        for n, i in enumerate(s):
            for j in s[n + 1:n + 1 + VOISINS]:
                a, b = ensembles[i], ensembles[j]
                if (tete(i) != tete(j) and len(a & b) >= RESSEMBLE * len(a | b) and pays(i) == pays(j) and _nombres(suites[i]) == _nombres(suites[j])
                        and _negation(suites[i], articles[i]["l"]) == _negation(suites[j], articles[j]["l"]) and _meme_resume(resumes[i], resumes[j])):
                    unir(i, j)
    groupes = collections.defaultdict(list)
    for i in range(len(articles)):
        groupes[tete(i)].append(i)
    return sorted(groupes.values(), key=lambda g: (-len(g), g[0]))
