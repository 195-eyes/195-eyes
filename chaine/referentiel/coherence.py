"""Trouve les mots qui trompent le premier juge : vus souvent dans la presse, jamais à côté d'un autre indice du même pays.

    python chaine/referentiel/coherence.py <sortie.tsv> <articles.jsonl.gz> [...]
    python chaine/referentiel/coherence.py formes <mesure.tsv>

La seconde commande écrit `formes-vues.json` : les formes déclinées (« Ukrainas ») vues à côté d'un autre indice du même
pays. Une forme absente de cette liste ne suffit jamais seule à désigner un pays.

« Finlande » côtoie Helsinki ou « finlandais ». Le norvégien « finne » (trouver) ne côtoie jamais rien : c'est un mot
courant. La liste se relit à la main, langue par langue ; elle ne contient que des mots seuls, jamais un titre.
"""
import collections
import gzip
import json
import multiprocessing
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tri"))
import juge1  # noqa: E402

JUGE = None


def _ouvrir() -> None:
    global JUGE
    JUGE = juge1.Juge()


def _compter(lignes: list[str]) -> collections.Counter:
    n: collections.Counter = collections.Counter()
    for ligne in lignes:
        a = json.loads(ligne)
        titre, resume = JUGE.indices(a["titre"], a["l"]), JUGE.indices(a["resume"], a["l"], True)
        formes = collections.defaultdict(set)
        for x in titre + resume:
            formes[x.pays].add(x.forme)
        for l, e, f, p, s in {(a["l"], x.ecrit, x.forme, x.pays, x.sorte) for x in titre}:
            n[(l, e, f, p, s, "vu")] += 1
            n[(l, e, f, p, s, "avec")] += len(formes[p]) > 1
        if not a["titre"].isupper():
            for x in titre:
                n[(a["l"], x.ecrit, x.forme, x.pays, x.sorte, "petit")] += a["titre"][x.debut:x.debut + 1].islower()
    return n


def _paquets(fichiers: list[str], taille: int = 2000):
    for f in fichiers:
        with gzip.open(f, "rt", encoding="utf-8") as lignes:
            lot = []
            for ligne in lignes:
                lot.append(ligne)
                if len(lot) == taille:
                    yield lot
                    lot = []
            yield lot


def _formes(mesure: str) -> int:
    vues: dict[str, set[str]] = collections.defaultdict(set)
    for ligne in pathlib.Path(mesure).read_text(encoding="utf-8").splitlines():
        langue, ecrit, forme, _, _, vu, avec, _ = ligne.split("\t")
        # Un seul voisinage sur cent mots vus est un hasard ; un sur trente est une habitude.
        if ecrit != forme and langue in juge1.FINALES_PAR_LANGUE and int(avec) * 30 >= int(vu) and int(avec):
            vues[langue].add(ecrit)
    texte = ",\n".join(f"{json.dumps(l)}: {json.dumps('|'.join(sorted(m)), ensure_ascii=False)}" for l, m in sorted(vues.items()))
    (juge1.REFERENTIEL / "formes-vues.json").write_text("{\n" + texte + "\n}\n", encoding="utf-8", newline="\n")
    print(sum(map(len, vues.values())), "formes gardées dans", len(vues), "langues")
    return 0


def principal() -> int:
    if sys.argv[1] == "formes":
        return _formes(sys.argv[2])
    total: collections.Counter = collections.Counter()
    with multiprocessing.Pool(max(2, (os.cpu_count() or 4) // 2), _ouvrir) as groupe:
        for n in groupe.imap_unordered(_compter, _paquets(sys.argv[2:])):
            total.update(n)
    lignes = [(*c, n, total[(*c, "avec")], total[(*c, "petit")]) for (*c, quoi), n in total.items() if quoi == "vu"]
    lignes.sort(key=lambda x: (x[0], -x[5]))
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as sortie:
        sortie.writelines("\t".join(map(str, x)) + "\n" for x in lignes)
    print(len(lignes), "formes vues")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
