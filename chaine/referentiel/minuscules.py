"""Fabrique referentiel/mots-minuscules.json : les formes déclinées d'un pays qui sont aussi un mot de tous les jours.

« Кубы » (Cuba, ou des cubes), « Činy » (la Chine, ou des actes), « Газа » (Gaza, ou du gaz) : au milieu d'une phrase, la majuscule
tranche ; en tête de titre, elle ne dit rien. Au lieu de les deviner, on regarde ce que la presse écrit sans majuscule au milieu
d'une phrase. « России » n'y est jamais : ce mot reste sûr partout.

    python chaine/referentiel/minuscules.py <jour.jsonl.gz> [...]

Seuls des mots et des nombres sortent d'ici, jamais un titre.
"""
import collections
import gzip
import json
import pathlib
import re
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "chaine/tri"))
from juge1 import FINALES_PAR_LANGUE, MAJUSCULES, MOT, Juge, plier  # noqa: E402
from titres import LANGUES  # noqa: E402

PART = 0.05  # vu sans majuscule une fois sur vingt, au moins trois fois : c'est un mot
# Depuis la guerre, une partie de la presse ukrainienne écrit exprès « росія » sans majuscule : c'est bien le pays.
SAUF = {"uk": ("росі", "москв"), "hu": ("iránt",)}  # « iránt » (envers) ne commence jamais un titre
# « berlini », « engleski », « amerikalı » : un adjectif s'écrit toujours sans majuscule dans ces langues, et parle bien du pays.
ADJECTIF = {"hu": "i$", "az": "l[ıiuü]$"} | dict.fromkeys(("bs", "hr", "sr", "sl", "mk", "cs", "sk", "pl", "bg", "ru", "uk", "be"), r"\w{3}(?:sk|ск|цк|ck|ćk|čk|ськ|цьк)\w{0,4}$") | {"is": r"\w{3}sk\w{0,3}$"}
FIN = re.compile(r"[.!?:;«»„“”\"'()\[\]–—|•]\s*$")


def _compte(juge: Juge, langue: str, mot: str, forme: str, qui: set) -> bool:
    """Un nom de lieu décliné. Pas un adjectif, ni « бундестаг », ni « sněmovna », qui s'écrivent toujours sans majuscule."""
    return (langue, forme) not in juge.minuscules and any(s not in ("habitant", "adjectif", "institution", "sur") for _, s in qui) and not re.search(ADJECTIF.get(langue, "^$"), mot)


def compter(fichiers: list[str]) -> dict[str, dict[str, list[int]]]:
    juge, vus = Juge(), collections.defaultdict(lambda: [0, 0])
    connu: dict[tuple[str, str], bool] = {}
    for f in fichiers:
        for ligne in gzip.open(f, "rt", encoding="utf-8"):
            a = json.loads(ligne)
            langue = LANGUES.get(a["l"], a["l"])
            if langue not in MAJUSCULES or langue not in FINALES_PAR_LANGUE:
                continue
            for texte in (a["titre"], a.get("resume") or ""):
                lettres = [c for c in texte if c.isalpha()]
                if sum(c.isupper() for c in lettres) * 3 > len(lettres):
                    continue  # un titre crié ne dit rien
                fin = 0
                for m in MOT.finditer(texte):
                    debut, avant, fin = not fin or bool(FIN.search(texte[fin:m.start()])), fin, m.end()
                    if debut or not 3 <= len(m[0]) <= 10 or m[0].isdigit():
                        continue
                    if (cle := (langue, m[0].casefold())) not in connu:  # avec ses accents : « činu » (un acte) n'est pas « Čínu » (la Chine)
                        t = juge._trouver(langue, plier(m[0]))
                        connu[cle] = bool(t) and t[0] != plier(m[0]) and _compte(juge, langue, m[0].casefold(), *t)
                    if connu[cle]:
                        vus[cle][m[0][0].isupper()] += 1
    r = collections.defaultdict(dict)
    for (langue, forme), n in sorted(vus.items()):
        r[langue][forme] = n
    return r


def principal(fichiers: list[str]) -> int:
    r = compter(fichiers)
    gardes = {l: sorted(f for f, (bas, haut) in fs.items() if bas >= 3 and bas >= PART * (bas + haut) and not f.startswith(SAUF.get(l, ("\0",)))) for l, fs in r.items()}
    corps = ",\n".join(f"{json.dumps(l)}: {json.dumps(' '.join(fs), ensure_ascii=False)}" for l, fs in sorted(gardes.items()) if fs)
    (RACINE / "referentiel/mots-minuscules.json").write_text("{\n" + corps + "\n}\n", encoding="utf-8", newline="\n")
    print({l: len(fs) for l, fs in gardes.items() if fs}, "sur", {l: len(fs) for l, fs in r.items()})
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
