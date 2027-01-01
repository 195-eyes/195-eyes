"""Lire la liste mondiale des articles de GDELT (GAL).

    python chaine/collecte/gal.py <sortie.jsonl.gz> <début> <fin>      # heures UTC, AAAAMMJJHHMM

GDELT publie un fichier par minute, mais seules quelques minutes de chaque quart d'heure existent.
Une ligne par article : adresse, site, média, langue, titre, résumé (pour le tri seulement), heure.
Le journal ne montre que des nombres : jamais un titre.
"""
import datetime
import functools
import gzip
import io
import json
import pathlib
import sys
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import reseau  # noqa: E402
import titres  # noqa: E402

BASE = "https://storage.googleapis.com/data.gdeltproject.org/gdeltv3/gal/"
MINUTES = (1, 2, 16, 17, 31, 32, 46, 47)
OUVERT = 200 * 1024 * 1024


def ouvrir(paquet: bytes, maximum: int = OUVERT) -> bytes:
    """Décompresse sans dépasser une taille : un petit fichier piégé peut en cacher un énorme."""
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(paquet)) as f:
            contenu = f.read(maximum + 1)
    except (OSError, EOFError, zlib.error) as e:
        raise reseau.Refus("fichier abîmé") from e
    if len(contenu) > maximum:
        raise reseau.Refus("trop lourd une fois ouvert")
    return contenu


@functools.cache
def chiffres() -> frozenset[str]:
    """Les sites que GDELT donne en « http » et qui répondent en « https » (collecte/https.py)."""
    f = pathlib.Path(__file__).resolve().parents[2] / "referentiel/https.json"
    return frozenset(json.loads(f.read_text(encoding="utf-8"))["sites"]) if f.exists() else frozenset()


def chiffrer(url: str) -> str:
    """La même adresse en « https », si ce site y répond : c'est ce que fait un navigateur."""
    if not url.startswith("http://"):
        return url
    hote, *_ = url[7:].split("/", 1)
    return f"https{url[4:]}" if hote.lower() in chiffres() else url


def article(ligne: bytes) -> dict | None:
    """Une ligne de GDELT, nettoyée. Rien si elle n'a pas la forme attendue."""
    try:
        d = json.loads(ligne)
    except (ValueError, RecursionError):
        return None
    if not isinstance(d, dict):
        return None
    site = titres.domaine(str(d.get("domain") or ""))
    titre = titres.propre(d.get("title"), 300)
    try:
        quand = datetime.datetime.fromisoformat(str(d.get("date"))).astimezone(datetime.UTC)
    except (ValueError, OverflowError):
        return None
    if not site or len(titre) < 8 or not isinstance(d.get("url"), str):
        return None
    return {
        "u": titres.adresse(chiffrer(d["url"]), site), "cle": d["url"][:1500], "site": site,
        "media": titres.propre(d.get("outletName"), 80), "l": titres.langue(d.get("lang")),
        "titre": titre, "resume": titres.propre(d.get("desc"), 400), "t": quand.strftime("%Y-%m-%dT%H:%MZ"),
    }


def minutes(debut: datetime.datetime, fin: datetime.datetime) -> list[datetime.datetime]:
    d = debut.replace(second=0, microsecond=0)
    return [d + datetime.timedelta(minutes=n) for n in range(int((fin - d).total_seconds() // 60)) if (d + datetime.timedelta(minutes=n)).minute in MINUTES]


def lieux() -> frozenset[str]:
    """Les noms des pays dans toutes les langues, pour ne jamais les prendre pour le nom d'un journal."""
    referentiel = pathlib.Path(__file__).resolve().parents[2] / "referentiel"
    courts = json.loads((referentiel / "noms-cldr.json").read_text(encoding="utf-8"))
    noms = {titres._cle(x) for langues in courts.values() for formes in langues.values() for x in formes}
    for f in (referentiel / "noms").glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        for sorte in ("nom", "habitant", "capitale"):
            noms |= {titres._cle(x) for formes in d[sorte].values() for x in formes}
    return frozenset(n for n in noms if len(n) >= 2)


def collecter(debut: datetime.datetime, fin: datetime.datetime) -> tuple[list[dict], dict]:
    vus: dict[str, dict] = {}
    bilan = {"fichiers": 0, "absents": 0, "refuses": 0, "lignes": 0, "ecartees": 0}
    marge = datetime.timedelta(days=2)
    fenetre = (debut - marge).strftime("%Y-%m-%dT%H:%MZ"), (fin + marge).strftime("%Y-%m-%dT%H:%MZ")
    for m in minutes(debut, fin):
        try:
            paquet, _ = reseau.lire(f"{BASE}{m:%Y%m%d%H%M}00.gal.json.gz")
            contenu = ouvrir(paquet)
        except reseau.Refus as e:
            bilan["absents" if e.code == 404 else "refuses"] += 1
            continue
        bilan["fichiers"] += 1
        for ligne in contenu.splitlines():
            if not ligne.strip():
                continue
            bilan["lignes"] += 1
            a = article(ligne)
            if a is None or not fenetre[0] <= a["t"] <= fenetre[1]:
                bilan["ecartees"] += 1
            else:
                vus.setdefault(a["cle"], a)
    articles = list(vus.values())
    tous = lieux()
    connus = titres.enseignes(articles, tous)
    for a in articles:
        a["titre"] = titres.sans_enseigne(a["titre"], a["media"], a["site"], connus.get(a["site"], set()), tous)
        del a["cle"]
    # Un fichier dont la moitié des lignes ne se lit plus a changé de forme : on ne publie pas n'importe quoi.
    if bilan["lignes"] and bilan["ecartees"] > bilan["lignes"] * 0.5:
        raise SystemExit("GDELT a changé de forme : rien n'est gardé")
    # Une panne ne doit pas passer pour une journée sans nouvelles. Entre un dixième et la moitié, on garde et on le dit.
    part = bilan["fichiers"] / max(1, bilan["fichiers"] + bilan["absents"] + bilan["refuses"])
    if part < 0.1:
        raise SystemExit(f"GDELT ne répond pas : {bilan['absents']} fichiers absents, {bilan['refuses']} refusés")
    bilan["partiel"] = part < 0.5
    return articles, bilan


def principal() -> int:
    sortie, debut, fin = sys.argv[1:4]
    bornes = [datetime.datetime.strptime(x, "%Y%m%d%H%M").replace(tzinfo=datetime.UTC) for x in (debut, fin)]
    articles, bilan = collecter(*bornes)
    cible = pathlib.Path(sortie)
    cible.parent.mkdir(parents=True, exist_ok=True)
    essai = cible.with_name(cible.name + ".partiel")
    with gzip.open(essai, "wt", encoding="utf-8", newline="\n") as f:
        for a in articles:
            f.write(json.dumps(a, ensure_ascii=False, separators=(",", ":")) + "\n")
    essai.replace(cible)
    print(f"GDELT : {bilan['fichiers']} fichiers lus, {bilan['absents']} absents, {bilan['refuses']} refusés, {len(articles)} articles, {bilan['ecartees']} lignes écartées{' ; PARTIEL' if bilan['partiel'] else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
