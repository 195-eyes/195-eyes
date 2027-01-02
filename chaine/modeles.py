"""Aller chercher un modèle, morceau par morceau, et prouver que c'est le bon.

    python chaine/modeles.py <dossier> grand petit juge2     # chaque modèle dans <dossier>/<nom>/
    python chaine/modeles.py couper <dossier> <sortie> [noms]  # prépare notre copie : des morceaux de moins de deux gigaoctets

D'abord l'adresse d'origine, à une version figée ; si elle ne répond pas, traîne ou rend autre chose, notre copie. Un fichier dont l'empreinte
n'est pas la bonne est effacé : la chaîne s'arrête plutôt que de se servir d'un modèle inconnu.
"""
import concurrent.futures
import errno
import hashlib
import http.client
import json
import pathlib
import sys
import threading
import time
import urllib.error
import urllib.request

LISTE = json.loads((pathlib.Path(__file__).resolve().parents[1] / "machine/modeles.json").read_text(encoding="utf-8"))
BLOC = 64 * 1024 * 1024
ENSEMBLE = 8
PATIENCE, DEBIT = 120, 15_000_000  # une source a deux minutes, plus le temps d'un débit modeste : dix minutes pour sept gigaoctets
PANNES = (OSError, http.client.HTTPException, ValueError)  # une réponse coupée ou illisible n'est pas une OSError
AGENT = {"User-Agent": "195EyesBot/1.0 (+https://195-eyes.com/robot)"}


def empreinte(f: pathlib.Path) -> str:
    with f.open("rb") as x:
        return hashlib.file_digest(x, "sha256").hexdigest()


class Trop(Exception):
    """La source a pris trop de temps, ou un autre morceau a déjà échoué."""


def _bloc(adresse: str, cible: pathlib.Path, ici: int, debut: int, fin: int, limite: float, arret: threading.Event, essais: int = 4) -> None:
    """Les octets « debut » à « fin » de cette adresse, écrits à leur place dans la cible."""
    for n in range(essais):
        if arret.is_set() or time.monotonic() > limite:
            raise Trop
        try:
            r = urllib.request.Request(adresse, headers=AGENT | {"Range": f"bytes={debut}-{fin}"})
            with urllib.request.urlopen(r, timeout=30) as f, cible.open("r+b") as c:  # noqa: S310 — adresses figées
                if f.status != 206:
                    raise OSError("le serveur ne sait pas couper")
                c.seek(ici)
                lus = 0
                while b := f.read1(1 << 16):  # ce qui est arrivé, sans attendre le reste : la limite se vérifie même au goutte-à-goutte
                    if arret.is_set() or time.monotonic() > limite:
                        raise Trop
                    lus += len(b)
                    if lus > fin - debut + 1:
                        raise OSError("trop d'octets")
                    c.write(b)
                if lus != fin - debut + 1:
                    raise OSError("coupé en route")
                return
        except PANNES as e:
            if isinstance(e, urllib.error.HTTPError):
                e.close()
            if n == essais - 1 or getattr(e, "errno", None) == errno.ENOSPC:
                raise
            time.sleep(2 ** n)


def _tout(morceaux: list[tuple[str, int, int]], cible: pathlib.Path) -> None:
    """Chaque morceau : son adresse, sa place dans le fichier, sa taille."""
    limite, arret = time.monotonic() + PATIENCE + sum(m[2] for m in morceaux) / DEBIT, threading.Event()
    with concurrent.futures.ThreadPoolExecutor(ENSEMBLE) as ex:
        t = [ex.submit(_bloc, u, cible, place + d, d, min(d + BLOC, taille) - 1, limite, arret) for u, place, taille in morceaux for d in range(0, taille, BLOC)]
        try:
            for f in concurrent.futures.as_completed(t):
                f.result()
        except (Trop, *PANNES):
            arret.set()
            ex.shutdown(cancel_futures=True)
            raise


def chemins(f: dict, liste: dict = LISTE) -> list[tuple[str, list[tuple[str, int, int]]]]:
    """Où prendre ce fichier, dans l'ordre : l'origine, puis notre copie en morceaux. « copie » : son nom à elle, quand deux modèles ont un fichier du même nom."""
    m, n = liste["morceau"], f["octets"]
    copie = [(f"{liste['copie']}{f.get('copie', f['nom'])}.{k:02}", k * m, min(m, n - k * m)) for k in range((n + m - 1) // m)]
    return [*([("origine", [(f["source"], 0, n)])] if "source" in f else []), ("copie", copie)]


def prendre(f: dict, dossier: pathlib.Path, liste: dict = LISTE) -> str:
    """D'où le fichier est venu. Une erreur si ni l'origine ni notre copie n'a rendu le bon."""
    cible = dossier / f["nom"]
    if cible.exists() and cible.stat().st_size == f["octets"] and empreinte(cible) == f["sha256"]:
        return "déjà là"
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, morceaux in chemins(f, liste):
        essai = cible.with_name(cible.name + ".partiel")
        with essai.open("wb") as x:
            x.truncate(f["octets"])
        try:
            _tout(morceaux, essai)
            if empreinte(essai) == f["sha256"]:
                essai.replace(cible)
                return nom
            print(f"::warning::{f['nom']} ({nom}) : ce n'est pas le bon fichier")
        except (Trop, *PANNES) as e:
            if getattr(e, "errno", None) == errno.ENOSPC:
                essai.unlink(missing_ok=True)
                raise SystemExit(f"{f['nom']} : plus de place sur le disque") from e
            print(f"::warning::{f['nom']} ({nom}) : {'trop lent' if isinstance(e, Trop) else type(e).__name__}")
        essai.unlink(missing_ok=True)
    raise SystemExit(f"{f['nom']} : introuvable")


def couper(dossier: pathlib.Path, sortie: pathlib.Path, noms: list[str] = ()) -> None:
    """Les morceaux de chaque modèle, ou un seul : « grand:2 » ne donne que le troisième, et rien s'il n'existe pas."""
    sortie.mkdir(parents=True, exist_ok=True)
    for nom, _, seul in (n.partition(":") for n in noms or LISTE["modeles"]):
        for f in LISTE["modeles"][nom]["fichiers"]:
            source = next((p for p in dossier.rglob("*") if p.is_file() and p.stat().st_size == f["octets"] and empreinte(p) == f["sha256"]), None)
            if not source:
                raise SystemExit(f"{f['nom']} : le bon fichier n'est pas là")
            combien = (f["octets"] + LISTE["morceau"] - 1) // LISTE["morceau"]
            with source.open("rb") as x:
                for k in range(combien) if not seul else {int(seul)} & set(range(combien)):
                    x.seek(k * LISTE["morceau"])
                    with (sortie / f"{f.get('copie', f['nom'])}.{k:02}").open("wb") as y:
                        reste = LISTE["morceau"]
                        while reste and (b := x.read(min(1 << 24, reste))):
                            y.write(b)
                            reste -= len(b)
            print(f["nom"], "coupé")


def principal() -> int:
    if sys.argv[1] == "couper":
        couper(*map(pathlib.Path, sys.argv[2:4]), sys.argv[4:])
        return 0
    for nom in sys.argv[2:]:
        d = time.time()
        venus = {prendre(f, pathlib.Path(sys.argv[1]) / nom) for f in LISTE["modeles"][nom]["fichiers"]}
        print(f"{nom} : {' et '.join(sorted(venus))}, {time.time() - d:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
