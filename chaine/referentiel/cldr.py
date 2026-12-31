"""Fabrique referentiel/noms-cldr.json : le nom court de chaque pays, dans toutes les langues lues.

    python chaine/referentiel/cldr.py

Wikidata donne souvent le nom officiel (« République populaire de Chine »). La presse écrit « Chine » : c'est la
forme d'Unicode CLDR. Une langue absente de CLDR est passée, et dite.
"""
import json
import pathlib
import sys

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "chaine"), str(pathlib.Path(__file__).resolve().parent)]
import reseau  # noqa: E402
from pays import CLDR, SOURCE  # noqa: E402

LANGUES = """af am ar as az be bg bn bs ca ckb cs cy da de el en es et eu fa fi fil fo fr ga gd gl gu ha he hi hr hu hy id ig is it ja jv ka
kk km kn ko ku ky lb ln lo lt lv mg mi mk ml mn mr ms mt my ne nl no om or pa pl ps pt qu rm ro ru rw sd si sk sl sm sn so sq sr su sv sw ta te
tg th ti tk to tr tt ug uk ur uz vi wo xh yo zh zu""".split()
# Une même langue, deux écritures ou deux usages.
AUTRES = {"zh": ["zh-Hant", "zh-Hant-HK"], "sr": ["sr-Latn"], "pt": ["pt-PT"], "az": ["az-Cyrl"], "uz": ["uz-Cyrl"], "bs": ["bs-Cyrl"], "es": ["es-419"], "pa": ["pa-Arab"], "fr": ["fr-CA"]}


def principal() -> int:
    codes = [p["code"] for p in json.loads((RACINE / "referentiel/pays.json").read_text(encoding="utf-8"))["pays"]]
    noms: dict[str, dict[str, list[str]]] = {c: {} for c in codes}
    absentes = []
    for l in LANGUES:
        for local in [l, *AUTRES.get(l, [])]:
            try:
                contenu, _ = reseau.lire(SOURCE.format(v=CLDR, l=local), maximum=2_000_000)
            except reseau.Refus as e:
                if e.code != 404:  # une panne n'est pas une absence : on garde le fichier d'avant
                    raise
                absentes.append(local)
                continue
            t = json.loads(contenu)["main"][local]["localeDisplayNames"]["territories"]
            for c in codes:
                for cle in (c, f"{c}-alt-short", f"{c}-alt-variant"):
                    # « Congo (RDC) » : la presse n'écrit pas les parenthèses. « CN » : la langue n'a pas de nom.
                    if (n := t.get(cle)) and "(" not in n and n != c and n not in noms[c].setdefault(l, []):
                        noms[c][l].append(n)
    lignes = ",\n".join(f"{json.dumps(c)}: {json.dumps({l: v for l, v in d.items() if v}, ensure_ascii=False, separators=(',', ':'))}" for c, d in noms.items())
    if any(not d.get(l) for d in noms.values() for l in ("fr", "en", "es", "pt", "ar", "de")):
        raise SystemExit("un pays sans nom dans une des six langues : rien n'est remplacé")
    neuf = RACINE / "referentiel/noms-cldr.json.neuf"
    neuf.write_text("{\n" + lignes + "\n}\n", encoding="utf-8", newline="\n")
    neuf.replace(RACINE / "referentiel/noms-cldr.json")
    print(sum(len(v) for d in noms.values() for v in d.values()), "noms ; absentes de CLDR :", " ".join(absentes) or "aucune")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
