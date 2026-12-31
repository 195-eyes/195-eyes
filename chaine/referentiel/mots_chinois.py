"""Fabrique referentiel/mots-chinois.txt.gz : les mots chinois courants et leur fréquence, en simplifié et en traditionnel.

    python chaine/referentiel/mots_chinois.py <dict.txt.big>

La liste vient de jieba (https://github.com/fxsjy/jieba, extra_dict/dict.txt.big), licence MIT, Copyright (c) 2013 Sun Junyi.
"""
import gzip
import math
import pathlib
import sys

# Des mots de la presse que cette liste ne connaît pas, ou à peine : « 台海军演 » (manœuvres dans le détroit de Taïwan).
AJOUTS = {"军演": 3000, "軍演": 3000, "访华": 1000, "訪華": 1000, "驻华": 500, "駐華": 500} | dict.fromkeys(("元首", "外长", "外長", "防长", "防長", "军方", "軍方"), 12000)
SORTIE = pathlib.Path(__file__).resolve().parents[2] / "referentiel/mots-chinois.txt.gz"


def principal(source: str) -> int:
    mots = {}
    for l in pathlib.Path(source).read_text(encoding="utf-8").splitlines():
        m, n, *_ = l.split(" ")
        mots[m] = int(n)
    mots |= {m: max(n, mots.get(m, 0)) for m, n in AJOUTS.items()}
    total = sum(mots.values())
    gardes = {m: n for m, n in mots.items() if len(m) == 1 and n or 2 <= len(m) <= 5 and n >= 5}
    corps = f"{total}\n" + "\n".join(f"{m} {math.log(n / total):.1f}" for m, n in sorted(gardes.items()))
    with SORTIE.open("wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0, filename="") as g:
        g.write(corps.encode())
    print(len(gardes), "mots,", SORTIE.stat().st_size // 1024, "Ko")
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1]))
