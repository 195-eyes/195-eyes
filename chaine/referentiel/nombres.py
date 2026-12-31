"""Fabrique referentiel/nombres.json : les nombres en lettres et les ordres de grandeur, dans toutes les langues lues.

    python chaine/referentiel/nombres.py

Source : Unicode CLDR (formats compacts, et règles qui écrivent un nombre en lettres). Sert à vérifier qu'une
traduction garde les nombres du titre d'origine : « 5億 », « five hundred million » et « 500 millions » sont égaux.
"""
import json
import pathlib
import re
import sys
import unicodedata

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "chaine"), str(pathlib.Path(__file__).resolve().parent)]
import reseau  # noqa: E402
from cldr import AUTRES, LANGUES  # noqa: E402
from pays import CLDR  # noqa: E402

BASE = f"https://raw.githubusercontent.com/unicode-org/cldr-json/{CLDR}/cldr-json/"
_REGLE = re.compile(r"^\s*(\d+)(?:/\d+)?: (.*);\s*$")
_PLURIEL = re.compile(r"\$\((?:cardinal|ordinal),(.*?)\)\$")
_FORME = re.compile(r"\w+\{([^{}]*)\}")
# Les marques des règles : appels à une autre règle, morceaux facultatifs.
_MARQUE = re.compile(r"[<>=\[\]%#]")


def lire(chemin: str) -> bytes | None:
    try:
        return reseau.lire(BASE + chemin, maximum=4_000_000)[0]
    except reseau.Refus as e:
        if e.code != 404:  # une panne n'est pas une absence : on garde le fichier d'avant
            raise
        return None


def mot(texte: str) -> str:
    """Le mot tel qu'on le cherchera : minuscules, sans trait d'union au bord. Vide si ce n'est pas un mot simple."""
    t = unicodedata.normalize("NFC", texte).replace("\u00ad", "").replace("\u200b", "").strip(" -\u2011'’").casefold()
    return t if t and " " not in t and all(unicodedata.category(c)[0] in "LM" or c in "-'’\u200c" for c in t) else ""


def en_lettres(regles: str) -> tuple[dict[str, int], dict[str, int]]:
    """(mots des petits nombres, mots des grandeurs) lus dans les règles de CLDR."""
    petits: dict[str, int] = {}
    grands: dict[str, int] = {}
    for ligne in regles.splitlines():
        if not (m := _REGLE.match(ligne)):
            continue
        n, corps = int(m[1]), m[2]
        if n >= 100:
            if (e := len(str(n)) - 1) > 15 or n != 10**e:
                continue
            formes = [f for p in _PLURIEL.findall(corps) for f in _FORME.findall(p)] or [_MARQUE.split(re.sub(r"<[^<]*<", "", corps))[0]]
            for f in formes:
                if w := mot(f):
                    grands.setdefault(w, e)
        elif 1 <= n <= 20 or n % 10 == 0 and n:
            tete = _MARQUE.split(corps.replace("->", ">"))[0]
            # « dix->>; » vaut dix-sept, pas dix : une règle de 11 à 19 qui en appelle une autre n'est pas un mot.
            if _MARQUE.search(corps) and (n < 20 or not tete):
                continue
            if w := mot(tete):
                petits.setdefault(w, n)
    return petits, grands


def grandeurs(nombres: dict) -> tuple[dict[str, int], dict[str, int]]:
    """(mots, abréviations) des formats compacts : « 0 millions » vaut 10^6, « 0億 » vaut 10^8."""
    longs: dict[str, int] = {}
    courts: dict[str, int] = {}
    for cle, bloc in nombres.items():
        if not cle.startswith("decimalFormats-"):
            continue
        for genre, sortie in (("long", longs), ("short", courts)):
            for motif, forme in bloc.get(genre, {}).get("decimalFormat", {}).items():
                m = re.match(r"^(10+)-count-", motif)
                zeros = re.search(r"0+", forme)
                if not m or not zeros:
                    continue
                e = len(m[1]) - 1 - (len(zeros[0]) - 1)
                w = " ".join(unicodedata.normalize("NFC", re.sub(r"['\u200e\u200f\u061c\u00ad]", "", forme.replace(zeros[0], " "))).replace("\u00a0", " ").split()).casefold().rstrip(".")
                if e > 0 and w:
                    sortie.setdefault(w, e)
    return longs, courts


def principal() -> int:
    r: dict[str, dict] = {}
    sans = []
    for l in LANGUES:
        petits: dict[str, int] = {}
        grands: dict[str, int] = {}
        courts: dict[str, int] = {}
        for local in [l, *AUTRES.get(l, [])]:
            if b := lire(f"cldr-numbers-full/main/{local}/numbers.json"):
                longs, abreges = grandeurs(json.loads(b)["main"][local]["numbers"])
                for w, e in longs.items():
                    grands.setdefault(w, e)
                for w, e in abreges.items():
                    courts.setdefault(w, e)
            if b := lire(f"cldr-rbnf/rbnf/{local}-SpelloutRules.txt"):
                p, g = en_lettres(b.decode("utf-8"))
                for w, n in p.items():
                    petits.setdefault(w, n)
                for w, e in g.items():
                    grands.setdefault(w, e)
        if not petits:
            sans.append(l)
        # Une abréviation d'une lettre peut être une unité (« 5 m ») : elle reste à part, comme une possibilité.
        r[l] = {"mots": petits, "grandeurs": grands, "abreges": {w: e for w, e in courts.items() if w not in grands}}
    for l in ("fr", "en", "es", "pt", "ar", "de"):
        if len(r[l]["mots"]) < 25 or not {6, 9} <= set(r[l]["grandeurs"].values()):
            raise SystemExit(f"table incomplète pour {l} : rien n'est remplacé")
    neuf = RACINE / "referentiel/nombres.json.neuf"
    neuf.write_text("{\n" + ",\n".join(f"{json.dumps(l)}: {json.dumps(d, ensure_ascii=False, separators=(',', ':'))}" for l, d in r.items()) + "\n}\n", encoding="utf-8", newline="\n")
    neuf.replace(RACINE / "referentiel/nombres.json")
    print(len(r), "langues ;", sum(len(d["mots"]) for d in r.values()), "mots ; sans nombres en lettres :", " ".join(sans) or "aucune")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
