"""Les journaux qui nous refusent, ou qui réservent la fouille de leurs textes : leurs titres quittent le site, même ceux que GDELT nous donne.

    python chaine/collecte/refus.py <état.jsonl.gz> <refus.json> [--lus <gal.jsonl.gz> <flux.jsonl.gz>] [--minutes 5]

Une fois par jour, une demande à chaque média reconnu que nous venons de lire : son robots.txt. Une fois par semaine, le reste : tdmrep.json,
l'accueil et les pages de conditions qu'il montre, si le site permet de les lire. Jamais un article.
Un journal nous refuse s'il ferme sa porte à 195EyesBot ou à tous les robots, s'il dit non à la recherche ou à la lecture par une machine
dans ses signaux d'usage, ou s'il réserve la fouille de textes : dans un fichier, un en-tête, une page ou ses conditions. Le registre
l'oublie alors dès la mise à jour suivante. Un site muet garde sa réponse d'avant ; un site qui rouvre sa porte revient.
Le programme ne montre que des nombres.
"""
import argparse
import collections
import concurrent.futures
import datetime
import json
import os
import pathlib
import re
import sys
import time

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[1])]
import flux  # noqa: E402
import reseau  # noqa: E402
import robots  # noqa: E402
from edition.editer import Fenetre  # noqa: E402
from edition.tranche import ouvrir  # noqa: E402
from registre import Registre  # noqa: E402

ENSEMBLE = 48
SEMAINE = datetime.timedelta(days=7)
ROBOT = {"notre nom", "tous les robots", "signal d'usage", "en-tête"}  # ce que robots.txt suffit à dire
CONDITIONS = 3  # pages de conditions lues par site
# La fouille, nommée dans des conditions : par son nom dans la langue du journal, ou par l'article de loi qui permet de la réserver.
FOUILLE = re.compile(
    r"\btext[- ]?(and|&|und|en|och|og|e)?[- ]?(data|daten)[- ]?(mining|analys)|\b(text|data|daten|web|content)[- ]?mining\b|\bTDM\b|\bfouilles? (de|des|du|d['’])|\bexploration de (textes|données)|moissonnage"
    r"|minería de (textos?|datos)|mineração de (textos?|dados)|prospeção de (textos?|dados)|(estrazione|mining) di (testo|testi|dati)|mineria de (text|dades)"
    r"|tekst[- ]en[- ]data|datawinning|eksploracj\w+ (tekst|dany)|vytěžování (text|dat)|vyťažovani\w+ (text|dát)|szöveg- és adatbány|adatbányász|extragere\w* (de )?text|rudarjenj\w+ (besedil|podatk)|rudarenj\w+ (tekst|podat)"
    r"|εξόρυξη (κειμέν|δεδομέν)|извличане на (текст|данни)|интеллектуальн\w+ анализ\w* (текст|данных)|видобу\w+ (текст|дан)|veri madencili|تنقيب عن (النصوص|البيانات)|التنقيب في (النصوص|البيانات)|文本(和|与)?数据挖掘|数据挖掘|データマイニング|データ・マイニング|데이터 ?마이닝"
    r"|2019/790|122-5-3|§ ?44b|\b44b UrhG|\b15[on] Auteurswet", re.I)


def chaque_jour(domaine: str) -> tuple[str | None, robots.Regles | None]:
    """La raison du refus, ou « » s'il ne dit rien contre nous, ou rien s'il ne répond pas ; et ses règles."""
    try:
        r = robots.regles(domaine)
    except Exception:  # noqa: BLE001 — un site imprévu n'arrête pas les autres
        return None, None
    if r.reserve:
        return "en-tête", r
    if not r.lu:
        return None, None
    return "notre nom" if r.nous_refuse else "tous les robots" if not r.permet("/") else "signal d'usage" if not r.usage else "", r


def chaque_semaine(domaine: str, regles: robots.Regles) -> str | None:
    """La réserve de fouille, là où robots.txt ne la montre pas. Rien si le site n'a pas répondu jusqu'au bout."""
    try:
        if (tdm := robots.reserve_du_site(domaine, "/", None)) or tdm is None:
            return "tdmrep.json" if tdm else None
        vus, accueil = {domaine: regles}, f"https://{domaine}/"
        try:
            contenu, tetes = flux._lire(accueil, flux.PAGE, vus, "accueil", domaine, 1)
        except reseau.Refus as e:
            return "" if e.code in (401, 403, 404, 410) else None  # il n'ouvre pas son accueil aux machines : il n'y a rien à y lire
        page, accueil = flux.comprendre_page(contenu, tetes), tetes.get(":adresse", accueil)
        if page.reserve:
            return "page"
        for a in [a for a, requise in flux._pages_de_conditions(page, accueil, domaine).items() if requise][:CONDITIONS]:
            try:
                if flux.permis(a, vus):
                    continue
                p = flux.comprendre_page(*flux._lire(a, flux.PAGE, vus, "conditions", domaine, 1))
            except reseau.Refus:
                continue
            if p.reserve or FOUILLE.search(" ".join(" ".join(p.textes).split())):
                return "conditions"
    except Exception:  # noqa: BLE001
        return None
    return ""


def _ensemble(faire, choses: list, fin: float) -> dict:
    """Ce qui a répondu avant cette heure. Le reste attend, et les sites muets ne retiennent personne."""
    ex, r, file = concurrent.futures.ThreadPoolExecutor(ENSEMBLE), {}, list(choses)

    def tourner() -> None:
        while time.monotonic() < fin:
            try:
                d = file.pop(0)
            except IndexError:
                return
            x = faire(d)
            if time.monotonic() < fin:
                r[d] = x
    concurrent.futures.wait([ex.submit(tourner) for _ in range(ENSEMBLE)], timeout=max(0.0, fin - time.monotonic()))
    ex.shutdown(wait=False, cancel_futures=True)
    return dict(r)


def revoir(domaines: list[str], avant: dict, jour: str, minutes: float = 5, robot=chaque_jour, semaine=chaque_semaine) -> dict:
    """« sites » : chaque journal qui refuse, et le jour où nous l'avons vu. « raisons » : pourquoi. « revus » : le jour où nous lui avons demandé
    son robots.txt. « vus » : le jour de sa dernière lecture entière. « avant » : la même chose, à la dernière mise à jour.
    Chaque mise à jour prend la suite de la précédente : ceux que nous n'avons pas revus aujourd'hui, les plus anciens d'abord."""
    refuses, raisons = dict(avant.get("sites", {})), dict(avant.get("raisons", {}))
    revus, vus, depart = dict(avant.get("revus", {})), dict(avant.get("vus", {})), time.monotonic()
    tous = {*domaines, *refuses}
    a_demander = sorted((d for d in tous if revus.get(d, "") < jour), key=lambda d: (revus.get(d, ""), d))
    dits = _ensemble(robot, a_demander, depart + 60 * minutes * 0.6)
    revus |= dict.fromkeys(dits, jour)
    for d, (raison, _) in dits.items():
        if raison:
            raisons[d] = raison
            refuses.setdefault(d, jour)
        elif raison == "" and raisons.get(d) in ROBOT:
            del raisons[d], refuses[d]  # il rouvre sa porte ; un site muet, lui, garde sa réponse d'avant
    limite = (datetime.date.fromisoformat(jour) - SEMAINE).isoformat()
    a_lire = sorted((d for d in tous if revus.get(d) == jour and raisons.get(d) not in ROBOT and vus.get(d, "") <= limite and dits.get(d, ("",))[0] == ""), key=lambda d: (vus.get(d, ""), d))

    def lire(d: str) -> str | None:
        raison, regles = dits[d] if d in dits else robot(d)
        return semaine(d, regles) if raison == "" else None
    for d, raison in _ensemble(lire, a_lire, depart + 60 * minutes).items():
        if raison is None:
            continue  # il n'a pas répondu jusqu'au bout : on le croit comme avant, et on revient
        vus[d] = jour
        if raison:
            raisons[d] = raison
            refuses.setdefault(d, jour)
        elif d in refuses:
            del raisons[d], refuses[d]
    return {"sites": dict(sorted(refuses.items())), "raisons": {d: raisons.get(d, "") for d in sorted(refuses)},
            "revus": {d: j for d, j in sorted(revus.items()) if d in tous}, "vus": {d: j for d, j in sorted(vus.items()) if d in tous}}


def medias(etat: pathlib.Path, lus: list[pathlib.Path], registre: Registre) -> list[str]:
    """Les médias reconnus que nous avons lus ces vingt-quatre heures, et ceux qui viennent d'arriver."""
    r = {k.split()[1] for k in Fenetre.relire(etat).lus if k.split()[2] == "1"}
    sites = {a.get("site", "") for f in lus if f.exists() for a in ouvrir(f)}
    return sorted(r | {m.domaine for s in sites if (m := registre.trouver(s)) and m.reconnu})


def principal() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("etat", type=pathlib.Path)
    p.add_argument("sortie", type=pathlib.Path)
    p.add_argument("--lus", nargs="*", type=pathlib.Path, default=[])
    p.add_argument("--minutes", type=float, default=5)
    o = p.parse_args()
    avant, jour = json.loads(o.sortie.read_text(encoding="utf-8")) if o.sortie.exists() else {}, datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d")
    domaines = medias(o.etat, o.lus, Registre())
    r = revoir(domaines, avant, jour, o.minutes)
    o.sortie.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    combien = ", ".join(f"{n} {k}" for k, n in collections.Counter(r["raisons"].values()).most_common())
    print(f"{len(domaines)} médias, {sum(v == jour for v in r['revus'].values())} revus aujourd'hui, {sum(v == jour for v in r['vus'].values())} en entier ; {len(r['sites'])} refusent ({combien}), dont {len(r['sites'].keys() - avant.get('sites', {}).keys())} de plus")
    return 0


if __name__ == "__main__":
    principal()
    sys.stdout.flush()
    os._exit(0)  # des sites muets tiennent encore leur case : ils ne retiennent pas la mise à jour
