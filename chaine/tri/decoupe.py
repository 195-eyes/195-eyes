"""Découpe une phrase chinoise en mots : le chinois n'écrit pas d'espaces.

« 其中国有企业 » se lit « 其中 | 国有 | 企业 » (dont les entreprises publiques) : la Chine, « 中国 », n'y est pas, elle est à cheval sur deux mots.
On garde la suite de mots la plus probable, d'après la fréquence de chacun (liste de jieba, licence MIT : voir referentiel/LISEZ-MOI.md).
"""
import functools
import gzip
import math
import pathlib
import re

LISTE = pathlib.Path(__file__).resolve().parents[2] / "referentiel/mots-chinois.txt.gz"
SUITE = re.compile("[\u3400-\u4dbf\u4e00-\u9fff]+")
LONG = 8
PENDANT = re.compile("(?:资产|資產|企业|企業|会谈|會談|谈判|談判|会议|會議|记者会|記者會|发布会|發布會|听证会|聽證會|采访|採訪|演习|演習|选举|選舉|冲突|衝突|战争|戰爭|决赛|決賽|比赛|比賽|交易|竞争|競爭|改革|演说|演說)$")
VILLE, CHEF = "市省县縣州区區", "长長委府政"


class Decoupe:
    def __init__(self, noms: set[str] = frozenset(), liste: pathlib.Path = LISTE):
        with gzip.open(liste, "rt", encoding="utf-8") as f:
            self.total = int(next(f))
            self.poids = {m: float(n) for m, n in (l.split(" ") for l in f)}
        self.jamais_vu = -math.log(self.total)
        for m in noms:  # un nom de pays est un mot, même quand la liste l'ignore : juste assez fréquent pour tenir contre ses morceaux
            if SUITE.fullmatch(m):
                self.poids[m] = max(self.poids.get(m, self.jamais_vu), sum(self.poids.get(x, self.jamais_vu) for x in self.mots(m)) + 0.01)
        self.bornes = functools.lru_cache(4096)(self._bornes)

    def mots(self, suite: str) -> list[str]:
        n = len(suite)
        mieux: list[tuple[float, int]] = [(0.0, 0)] * (n + 1)
        for i in range(n - 1, -1, -1):
            mieux[i] = max((self.poids.get(suite[i:j], self.jamais_vu if j == i + 1 else -math.inf) + mieux[j][0], j) for j in range(i + 1, min(n, i + LONG) + 1))
        r, i = [], 0
        while i < n:
            r.append(suite[i:mieux[i][1]])
            i = mieux[i][1]
        return r

    def _bornes(self, texte: str) -> tuple[tuple[int, int], ...]:
        r = []
        for m in SUITE.finditer(texte):
            i = m.start()
            for mot in self.mots(m.group()):
                r.append((i, i + len(mot)))
                i += len(mot)
        return tuple(r)

    def a_cheval(self, texte: str, debut: int, fin: int, paire: bool = False) -> bool:
        """Un mot commence avant ce nom et finit dedans, ou commence dedans et finit après.
        Deux pays en deux signes (« 韩美 ») ne sont pas non plus le début d'un mot plus long ; « 中德 | 总理 » se lit bien, lui."""
        if paire and any(a <= debut and b > fin for a, b in self.bornes(texte)):
            return True
        # « 会谈中国务卿强调 » : pendant les pourparlers, le secrétaire d'État… Après un tel mot, « 中 » veut dire « pendant ».
        pendant = texte[debut] == "中" and bool(PENDANT.search(texte[:debut]))
        return any(a < debut < b < fin or (debut < a < fin < b and (pendant and a == fin - 1 or not self._suite(texte, a, b, fin)) and not (paire and b - fin > 1 and texte[fin:b] in self.poids)) for a, b in self.bornes(texte))

    def _suite(self, texte: str, a: int, b: int, fin: int) -> bool:
        """« 桃園 | 市長 » : le maire de la ville de Taoyuan. « 全国 | 人大常委会 » : le comité de l'assemblée. Le nom y est bien."""
        # « 美国务卿 » se coupe « 美 | 国务卿 » : le pays en un signe, puis son ministre. C'est le même pays que « 美国 ».
        return (a == fin - 1 and (texte[a] in VILLE and texte[fin] in CHEF or texte[a] in "国國")) or (fin - a > 1 and texte[a:fin] in self.poids and texte[fin:b] in self.poids)
