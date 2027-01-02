"""Les journaux qui nous refusent, ou qui réservent la fouille de leurs textes : leurs titres quittent le site, même ceux que GDELT nous donne.

    python chaine/collecte/refus.py <état.jsonl.gz> <refus.json> [--minutes 6]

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
import pathlib
import re
import sys
import time

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[1])]
import flux  # noqa: E402
import reseau  # noqa: E402
import robots  # noqa: E402
from edition.editer import Fenetre  # noqa: E402

ENSEMBLE = 48
SEMAINE = datetime.timedelta(days=7)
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


def revoir(domaines: list[str], avant: dict, jour: str, minutes: float = 6, robot=chaque_jour, semaine=chaque_semaine) -> dict:
    """« sites » : chaque journal qui refuse, et le jour où nous l'avons vu. « raisons » : pourquoi. « vus » : le jour de sa dernière lecture entière.
    « avant » : la même chose, hier. Ceux que nous n'avons jamais lus en entier, puis les plus anciens, passent d'abord ; le temps manque : ils attendent demain."""
    refuses, raisons, vus, depart = avant.get("sites", {}), avant.get("raisons", {}), avant.get("vus", {}), time.monotonic()
    tous = sorted({*domaines, *refuses})
    with concurrent.futures.ThreadPoolExecutor(ENSEMBLE) as ex:
        dits = dict(zip(tous, ex.map(robot, tous), strict=True))
        r = {d: raison for d, (raison, _) in dits.items() if raison}
        r |= {d: raisons.get(d, "") for d, (raison, _) in dits.items() if raison is None and d in refuses}
        limite = (datetime.date.fromisoformat(jour) - SEMAINE).isoformat()
        a_lire = sorted((d for d in tous if dits[d][0] == "" and vus.get(d, "") <= limite), key=lambda d: (vus.get(d, ""), d))

        def lire(d: str) -> str | None | bool:
            return semaine(d, dits[d][1]) if time.monotonic() - depart < 60 * minutes else False

        lus = dict(zip(a_lire, ex.map(lire, a_lire), strict=True))
    robot_seul = {"notre nom", "tous les robots", "signal d'usage", "en-tête"}
    for d in tous:
        if dits[d][0] != "":
            continue
        if lus.get(d):
            r[d] = lus[d]
        elif lus.get(d, False) in (None, False) and d in refuses and raisons.get(d) not in robot_seul:
            r[d] = raisons.get(d, "")  # il réservait la fouille à la dernière lecture : on le croit jusqu'à la suivante
    return {"sites": {d: refuses.get(d, jour) for d in sorted(r)}, "raisons": dict(sorted(r.items())),
            "vus": dict(sorted({d: jour if lus.get(d, False) not in (None, False) else vus[d] for d in tous if d in vus or lus.get(d, False) not in (None, False)}.items()))}


def principal() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("etat", type=pathlib.Path)
    p.add_argument("sortie", type=pathlib.Path)
    p.add_argument("--minutes", type=float, default=6)
    o = p.parse_args()
    avant, jour = json.loads(o.sortie.read_text(encoding="utf-8")) if o.sortie.exists() else {}, datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d")
    if avant.get("jour") == jour:
        print("déjà revus aujourd'hui")
        return 0
    domaines = sorted({k.split()[1] for k in Fenetre.relire(o.etat).lus if k.split()[2] == "1"})
    r = revoir(domaines, avant, jour, o.minutes)
    o.sortie.write_text(json.dumps({"jour": jour} | r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    combien = ", ".join(f"{n} {k}" for k, n in collections.Counter(r["raisons"].values()).most_common())
    print(f"{len(domaines)} médias revus, {sum(v == jour for v in r['vus'].values())} en entier ; {len(r['sites'])} refusent ({combien}), dont {len(r['sites'].keys() - avant.get('sites', {}).keys())} depuis aujourd'hui")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
