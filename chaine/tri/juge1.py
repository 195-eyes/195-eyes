"""Le premier juge : il applique les dossiers des pays et leurs règles.

Il cherche dans le titre et le résumé les noms de chaque pays (referentiel/noms), ses noms sûrs, ses
métonymes et ses pièges (referentiel/pieges), et rend pour chaque pays un poids et ses indices.
Il ne décide jamais seul : un titre n'est montré que si le second juge est d'accord.
"""
import collections
import dataclasses
import functools
import json
import pathlib
import re
import unicodedata

REFERENTIEL = pathlib.Path(__file__).resolve().parents[2] / "referentiel"

# Écritures sans espace entre les mots : on y cherche des suites de caractères.
COLLEES = re.compile("[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
MOT = re.compile(r"[^\W_]+", re.UNICODE)

# Ce que pèse un indice trouvé dans le titre.
POIDS = {"nom": 1.0, "sur": 0.9, "variante": 0.7, "habitant": 0.8, "adjectif": 0.8, "capitale": 0.8, "metonyme": 0.8,
         "region": 0.6, "ville": 0.7, "institution": 0.9, "dirigeant": 0.7}
# Quand le même mot sert à deux pays, il va à celui dont il est le nom : « Porto Rico » est aussi une région
# des États-Unis, « Luxembourg » une province belge.
RANG = {"nom": 0, "sur": 0, "capitale": 1, "metonyme": 1, "habitant": 1, "adjectif": 1, "institution": 2, "region": 3, "ville": 3, "dirigeant": 3, "variante": 4}
DANS_LE_RESUME = 0.4
SEUIL = 0.7

# Terminaisons que ces langues ajoutent à un nom propre. Les autres langues n'en ont pas.
FINALES = {
    "slave": "a u e i y o ě ů em om ě ę ą ie ii ij iej ou ów om ami ach ech mi ích ým ém ého ému а у е и ы о ой ом ем ю я ии ию ией ів ові ою ею ах ами ям".split(),
    "balte": "a o e i u ą ę į ų ai oje e je iui ui ā ē ī ū as is us am ai ās ēs os es om iem ām".split(),
    "finnoise": "n a ä n ssa ssä sta stä an än en in on un lla llä lta ltä lle ksi na nä s st le lt l ga ks ni ta".split(),
    "hongroise": "t ban ben ba be ból ből ra re ról ről nak nek val vel ért ig on en ön ot et öt i hoz hez höz tól től nál nél".split(),
    "turque": "ı i u ü a e da de ta te dan den tan ten ın in un ün nın nin nun nün ya ye yı yi yu yü lı li lu lü daki deki taki teki la le yla yle dır dir".split(),
    "coreenne": "은 는 이 가 을 를 의 에 에서 와 과 로 으로 도 만 부터 까지 측 산 인 군 계 발 행 서 간 과의 와의 에도 에게 정부 당국 대통령 총리 법원 국회".split(), "germanique": "s es n en er e isk iska iskt ske".split(), "grecque": "ς ν σ υ α ας ου ο η ης".split(),
    "albanaise": "a i ja në s së t të n ën in is it".split(), "roumaine": "ul ului ei i a e le lor".split(),
    "geor": "ს ში ზე დან თან ის ით მა ად".split(), "arm": "ի ում ից ը ն ին ով".split(), "basque": "k n a ko tik ra ren an".split(),
}
FAMILLES = {
    "slave": "pl cs sk sl hr sr bs mk bg uk ru be", "balte": "lt lv", "finnoise": "fi et", "hongroise": "hu", "turque": "tr az tk uz kk ky tt ug",
    "germanique": "de nl da sv no is lb fy af", "grecque": "el", "coreenne": "ko", "albanaise": "sq", "roumaine": "ro", "geor": "ka", "arm": "hy", "basque": "eu",
}
FINALES_PAR_LANGUE = {l: tuple(sorted(set(FINALES[f]), key=len, reverse=True)) for f, ls in FAMILLES.items() for l in ls.split()}
# Petits mots collés devant le nom.
DEVANT = {"ar": ("وبال", "ولل", "وال", "بال", "كال", "فال", "لل", "ال", "و", "ب", "ل", "ك", "ف"), "he": ("וה", "וב", "ול", "ומ", "שב", "שה", "ה", "ו", "ב", "ל", "מ", "ש", "כ"),
          "fa": (), "ur": ()}
# Langues où un nom propre prend toujours une majuscule : « mali » en minuscules n'y est pas le Mali.
MAJUSCULES = set("en es pt de it fr tr nl vi sq da ro pl et id hr bg sv fi cs hu sk sl lt lv no el ru uk sr be mk bs ca gl eu cy ga mt is lb sw ha yo ig so af ms tl az uz hy eo fo kl sm to fj mi qu gn".split())


ARABE = str.maketrans({"ٱ": "ا", "ى": "ي", "ة": "ه", "ی": "ي", "ک": "ك"})
HANGUL = re.compile("[\uac00-\ud7a3]")
# Les sigles qui désignent un pays dans la presse. Ils ne comptent qu'écrits en capitales.
SIGLES = {
    "US": {"en": "US U.S USA", "fr": "USA", "de": "USA US", "es": "EEUU EE.UU EUA USA", "pt": "EUA USA", "it": "USA", "nl": "VS USA", "ru": "США", "uk": "США", "bg": "САЩ", "tr": "ABD",
           "el": "ΗΠΑ", "pl": "USA", "cs": "USA", "sk": "USA", "sl": "ZDA", "hr": "SAD", "sr": "SAD САД", "bs": "SAD", "mk": "САД", "ro": "SUA", "hu": "USA", "sv": "USA", "no": "USA", "da": "USA",
           "fi": "USA", "et": "USA", "lv": "ASV", "lt": "JAV", "sq": "SHBA", "id": "AS", "ms": "AS", "vi": "Mỹ", "az": "ABŞ", "be": "ЗША", "ca": "EUA", "is": "USA", "kk": "АҚШ", "ky": "АКШ", "mn": "АНУ"},
    "GB": {"en": "UK U.K", "it": "UK", "nl": "VK"}, "AE": {"en": "UAE U.A.E", "fr": "EAU", "de": "VAE", "es": "EAU", "pt": "EAU", "it": "EAU", "ru": "ОАЭ", "uk": "ОАЕ", "tr": "BAE", "nl": "VAE", "pl": "ZEA", "ro": "EAU", "id": "UEA", "vi": "UAE"},
    "CD": {"en": "DRC DR.Congo", "fr": "RDC", "es": "RDC", "pt": "RDC", "it": "RDC"}, "CN": {"ru": "КНР", "uk": "КНР", "en": "PRC"}, "KP": {"ru": "КНДР", "uk": "КНДР", "en": "DPRK", "fr": "RPDC"},
    "RU": {"ru": "РФ", "uk": "РФ"}, "NZ": {"en": "NZ"}, "BA": {"bs": "BiH", "hr": "BiH", "sr": "BiH БиХ", "sl": "BiH", "de": "BiH"}, "CZ": {"cs": "ČR"}, "ZA": {"de": "RSA"}, "CF": {"fr": "RCA"},
    "DE": {"de": "BRD"}, "VN": {"vi": "VN"}, "IT": {"vi": "Ý"}, "RO": {}, "SA": {"en": "KSA"},
}


def plier(t: str) -> str:
    """Minuscules, sans accent latin ou grec, apostrophes et lettres arabes ramenées à une seule forme."""
    t = t.replace("’", "'").replace("ʼ", "'").replace("ı", "i").replace("İ", "i")
    t = unicodedata.normalize("NFD", t.casefold())
    t = "".join(c for c in t if not ("\u0300" <= c <= "\u036f" or "\u064b" <= c <= "\u0655" or c == "\u0640" or "\u0591" <= c <= "\u05c7"))
    return unicodedata.normalize("NFC", t.translate(ARABE))


@dataclasses.dataclass(slots=True)
class Indice:
    pays: str
    sorte: str
    forme: str
    debut: int
    fin: int
    resume: bool


@dataclasses.dataclass(slots=True)
class Avis:
    pays: str
    poids: float
    indices: list[Indice]
    doutes: list[str]

    @property
    def oui(self) -> bool:
        """Le pays peut être montré, si le second juge est d'accord."""
        return self.poids >= SEUIL

    @property
    def sur(self) -> bool:
        """Aucun piège connu ne ressemble à ce titre. Sinon, le second juge doit être plus certain."""
        return self.oui and not self.doutes


class Juge:
    def __init__(self, racine: pathlib.Path = REFERENTIEL):
        self.pays = [p["code"] for p in json.loads((racine / "pays.json").read_text(encoding="utf-8"))["pays"]]
        # mots[langue][forme pliée] = {(pays, sorte)} ; colles : la même chose pour les écritures sans espace.
        self.mots: dict[str, dict[str, set]] = collections.defaultdict(lambda: collections.defaultdict(set))
        self.colles: dict[str, set] = collections.defaultdict(set)
        self.minuscules: set[tuple[str, str]] = set()
        self.sigles: dict[str, dict[str, set]] = collections.defaultdict(lambda: collections.defaultdict(set))
        self.pieges: dict[str, list[dict]] = {}
        f = racine / "adjectifs.json"
        adjectifs = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        for c in self.pays:
            noms = racine / "noms" / f"{c}.json"
            if noms.exists():
                d = json.loads(noms.read_text(encoding="utf-8"))
                for sorte in ("nom", "variante", "habitant", "capitale", "region", "ville", "institution", "dirigeant"):
                    for l, formes in d.get(sorte, {}).items():
                        for f in formes:
                            self._ajouter(c, sorte, l, f)
            d = json.loads((racine / "pieges" / f"{c}.json").read_text(encoding="utf-8"))
            for l, formes in adjectifs.get(c, {}).items():
                for f in formes:
                    self._ajouter(c, "adjectif", l, f)
            for x in d["surs"]:
                for l in x["langues"]:
                    self._ajouter(c, "sur", l, x["mot"])
            for x in d["metonymes"]:
                for l in x["langues"]:
                    self._ajouter(c, "metonyme", l, x["mot"])
            self.pieges[c] = [self._piege(x) for x in d["pieges"]]
            for l, formes in SIGLES.get(c, {}).items():
                for f in formes.split():
                    self.sigles[l][" ".join(MOT.findall(f))].add((c, "nom"))
        self.long_max = 6
        for table in (*self.mots.values(), self.colles, *self.sigles.values()):
            for f, qui in table.items():
                mieux = min(RANG[s] for _, s in qui)
                table[f] = {(p, s) for p, s in qui if RANG[s] == mieux or any(q == p and RANG[t] == mieux for q, t in qui)}

    def _ajouter(self, pays: str, sorte: str, langue: str, forme: str) -> None:
        f = " ".join(MOT.findall(plier(forme)))
        if COLLEES.search(f):
            f = plier(forme).replace(" ", "")
            if len(f) >= 2:
                self.colles[f].add((pays, sorte))
            return
        if len(f) < (2 if HANGUL.search(f) else 3) or f.isdigit():
            return
        # Un sigle court ne compte que s'il est dans la liste relue à la main (« IT », « NO » sont aussi des mots).
        if len(f) <= 4 and forme.isupper() and forme.upper() != forme.lower():
            return
        if sorte == "variante" and len(f) < 5 and not forme.isupper():
            return
        self.mots[langue][f].add((pays, sorte))
        if forme[:1].islower() or (sorte in ("habitant", "adjectif") and langue not in ("en", "nl")):
            self.minuscules.add((langue, f))

    @staticmethod
    def _piege(x: dict) -> dict:
        liste = lambda k: [plier(m) for m in x.get(k, []) if m]  # noqa: E731
        return {"mot": plier(x["mot"]), "langues": set(x["langues"]), "sens": x["sens"], "ecarte": liste("ecarte_si"), "garde": liste("garde_si")}

    def _trouver(self, langue: str, forme: str) -> tuple[str, set] | None:
        """La forme telle quelle, sinon sans son petit mot de devant, sinon sans sa terminaison."""
        for l in (langue, "*"):
            if forme in self.mots.get(l, ()):
                return forme, self.mots[l][forme]
        for d in DEVANT.get(langue, ()):
            reste = forme[len(d):]
            if forme.startswith(d) and len(reste) >= 3:
                for essai in (reste, "ال" + reste if langue == "ar" else reste):
                    if essai in self.mots[langue]:
                        return essai, self.mots[langue][essai]
        return self._sans_finale(langue, forme)

    @functools.lru_cache(maxsize=200_000)  # noqa: B019
    def _sans_finale(self, langue: str, forme: str) -> tuple[str, set] | None:
        meilleur = None
        for fin in FINALES_PAR_LANGUE.get(langue, ()):
            radical = forme[: -len(fin)] if forme.endswith(plier(fin)) else ""
            if len(radical) < (2 if langue == "ko" else 4):
                continue
            # « Nigerii » vient de Nigeria, pas de Niger : le radical le plus long gagne.
            for voyelle in ("", "a", "e", "o", "i", "y", "а", "я", "о", "е", "ия", "ια", "α", "ja", "ia"):
                essai = radical + voyelle
                if essai in self.mots.get(langue, ()) and (meilleur is None or len(radical) > meilleur[2]):
                    meilleur = (essai, self.mots[langue][essai], len(radical))
        return meilleur and meilleur[:2]

    def indices(self, texte: str, langue: str, resume: bool = False) -> list[Indice]:
        r: list[Indice] = []
        plie = plier(texte)
        if COLLEES.search(plie):
            i = 0
            while i < len(plie):
                for n in range(min(14, len(plie) - i), 1, -1):
                    pays = self.colles.get(plie[i:i + n])
                    if pays:
                        r += [Indice(p, s, plie[i:i + n], i, i + n, resume) for p, s in pays]
                        i += n - 1
                        break
                i += 1
        jetons = [(m.group(), m.start(), m.end()) for m in MOT.finditer(texte)]
        plies = [plier(j[0]) for j in jetons]
        crier = texte.isupper()
        i = 0
        while i < len(jetons):
            pas = 1
            for n in range(min(self.long_max, len(jetons) - i), 0, -1):
                trouve = self._trouver(langue, " ".join(plies[i:i + n]))
                if not trouve and n <= 3 and not crier:
                    brut = " ".join(j[0] for j in jetons[i:i + n])
                    trouve = (plier(brut), self.sigles[langue][brut]) if brut in self.sigles.get(langue, ()) else None
                if not trouve:
                    continue
                forme, pays = trouve
                if langue in MAJUSCULES and not crier and jetons[i][0][:1].islower() and (langue, forme) not in self.minuscules:
                    continue
                r += [Indice(p, s, forme, jetons[i][1], jetons[i + n - 1][2], resume) for p, s in pays]
                pas = n
                break
            i += pas
        return r

    def juger(self, titre: str, resume: str, langue: str) -> list[Avis]:
        ind = self.indices(titre, langue) + self.indices(resume, langue, True)
        if not ind:
            return []
        texte = plier(f"{titre} \n {resume}")
        # Un même mot donné à plusieurs pays (« Congo ») ne désigne personne tout seul.
        partage = collections.defaultdict(set)
        for x in ind:
            partage[(x.resume, x.debut, x.fin)].add(x.pays)
        par: dict[str, list[Indice]] = collections.defaultdict(list)
        for x in ind:
            par[x.pays].append(x)
        avis = []
        for pays, xs in par.items():
            doutes, ecartes = self._pieges_vus(pays, texte, langue, xs)
            formes: dict[str, float] = {}
            for x in xs:
                if x.forme in ecartes:
                    continue
                seul = len(partage[(x.resume, x.debut, x.fin)]) == 1
                p = POIDS[x.sorte] * (DANS_LE_RESUME if x.resume else 1.0) * (1.0 if seul else 0.35)
                formes[x.forme] = max(formes.get(x.forme, 0.0), p)
            for f in self._confirmes(pays, titre, texte, langue):
                formes[f] = max(formes.get(f, 0.0), POIDS["metonyme"])
            poids = sorted(formes.values(), reverse=True)
            total = sum(p * 0.6**n for n, p in enumerate(poids))
            if total > 0:
                # Un doute tombe si un autre indice, sans rapport avec le mot piégé, désigne le même pays.
                autres = [f for f in formes if f not in {d for d, _ in doutes}]
                reste = [] if any(formes[f] >= 0.3 for f in autres) else sorted({s for _, s in doutes})
                avis.append(Avis(pays, round(total, 3), xs, reste))
        return sorted(avis, key=lambda a: -a.poids)

    def _confirmes(self, pays: str, titre: str, texte: str, langue: str) -> set[str]:
        """Les mots à plusieurs sens du titre (« Congo ») que le reste du texte rattache à ce pays (« Kinshasa »)."""
        t = plier(titre)
        return {g["mot"] for g in self.pieges.get(pays, ()) if ("*" in g["langues"] or langue in g["langues"]) and _contient(t, g["mot"])
                and any(m != g["mot"] and _contient(texte, m) for m in g["garde"]) and not any(_contient(texte, m) for m in g["ecarte"])}

    def _pieges_vus(self, pays: str, texte: str, langue: str, xs: list[Indice]) -> tuple[list, set[str]]:
        doutes, ecartes = [], set()
        for g in self.pieges.get(pays, ()):
            if "*" not in g["langues"] and langue not in g["langues"]:
                continue
            if not _contient(texte, g["mot"]):
                continue
            touches = {x.forme for x in xs if x.forme in g["mot"] or g["mot"] in x.forme}
            if not touches:
                continue
            if any(_contient(texte, m) for m in g["garde"]):
                continue
            # Un piège de plusieurs mots (« Paris Agreement ») se reconnaît tout seul ; un mot nu demande un signe.
            if any(_contient(texte, m) for m in g["ecarte"]) or (" " in g["mot"] and all(g["mot"] != t for t in touches)):
                ecartes |= touches
            else:
                doutes += [(t, g["sens"]) for t in touches]
        return doutes, ecartes


@functools.lru_cache(maxsize=50_000)
def _motif(mot: str) -> re.Pattern | None:
    return None if COLLEES.search(mot) else re.compile(rf"(?<!\w){re.escape(mot)}(?!\w)")


def _contient(texte: str, mot: str) -> bool:
    m = _motif(mot)
    return mot in texte if m is None else bool(m.search(texte))
