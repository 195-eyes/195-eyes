"""Ce qui passe d'une machine à l'autre, et d'une mise à jour à la suivante : toujours chiffré, car les artefacts d'un dépôt public se téléchargent.

    python chaine/edition/passage.py fermer <paquet.clos> <fichier ou dossier> [...]    # clé dans CLE_PASSAGE
    python chaine/edition/passage.py ouvrir <dossier> <paquet.clos> [...]
    python chaine/edition/passage.py reprendre <dossier> <nom>    # le dernier artefact de ce nom, fait sur main (JETON, GITHUB_REPOSITORY)

« reprendre » ne trouve rien au tout premier jour, ou après trois jours d'arrêt : la chaîne repart alors de zéro, sans se plaindre. Si GitHub
ne répond pas, elle s'arrête : un état vide prendrait la place du bon, avec ses traductions et ses refus. L'horloge relancera.
"""
import hashlib
import hmac
import io
import json
import os
import pathlib
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

API = "https://api.github.com"
GROS = 400 * 1024 * 1024


def _cle() -> bytes:
    cle = os.environ.get("CLE_PASSAGE", "")
    if len(cle) < 32:
        raise SystemExit("la clé du passage manque")
    return cle.encode()


def _openssl(entree: bytes, *sens: str) -> bytes:
    """AES-256, une clé neuve à chaque paquet. La clé passe par l'environnement, jamais par la ligne de commande."""
    r = subprocess.run(["openssl", "enc", "-aes-256-ctr", "-pbkdf2", "-iter", "200000", "-salt", "-pass", "env:CLE_PASSAGE", *sens], input=entree, capture_output=True, check=False)  # noqa: S603, S607
    if r.returncode:
        raise ValueError("chiffrement impossible")
    return r.stdout


def _sceau(corps: bytes) -> bytes:
    return hmac.digest(hashlib.blake2b(_cle(), digest_size=32, person=b"195-eyes-sceau").digest(), corps, "sha256")


def chiffrer(clair: bytes) -> bytes:
    _cle()
    corps = _openssl(clair, "-e")
    return _sceau(corps) + corps


def dechiffrer(paquet: bytes) -> bytes:
    """Le sceau d'abord : un paquet touché par quelqu'un d'autre n'est même pas déchiffré."""
    if not hmac.compare_digest(_sceau(paquet[32:]), paquet[:32]):
        raise ValueError("paquet refusé : mauvaise clé, ou contenu abîmé")
    return _openssl(paquet[32:], "-d")


def fermer(chemins: list[pathlib.Path]) -> bytes:
    """Un seul paquet, chiffré. Chaque fichier ou dossier y garde seulement son dernier nom."""
    tampon = io.BytesIO()
    with tarfile.open(fileobj=tampon, mode="w:gz", compresslevel=6) as t:
        for c in chemins:
            t.add(c, arcname=c.name)
    return chiffrer(tampon.getvalue())


def ouvrir(paquet: bytes, dossier: pathlib.Path) -> list[str]:
    """Range le contenu dans le dossier. Rien ne sort du dossier, même si le paquet le demande."""
    dossier.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(dechiffrer(paquet)), mode="r:gz") as t:
        t.extractall(dossier, filter="data")
        return t.getnames()


def _demander(adresse: str, essais: int = 5) -> bytes:
    for n in range(essais):
        try:
            return _une_fois(adresse)
        except OSError:  # une panne du réseau, ou une réponse 403, 429 ou 500
            if n == essais - 1:
                raise
            time.sleep(5 * 2 ** n)
    raise AssertionError


def _une_fois(adresse: str) -> bytes:
    r = urllib.request.Request(adresse, headers={"Authorization": f"Bearer {os.environ['JETON']}", "Accept": "application/vnd.github+json", "User-Agent": "195EyesBot"})
    with urllib.request.build_opener(_SansJeton).open(r, timeout=120) as f:
        corps = f.read(GROS + 1)
    if len(corps) > GROS:
        raise ValueError("artefact trop lourd")
    return corps


class _SansJeton(urllib.request.HTTPRedirectHandler):
    """GitHub renvoie vers un autre serveur pour le fichier : notre jeton ne le suit pas."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        r = super().redirect_request(req, fp, code, msg, headers, newurl)
        if r and urllib.parse.urlsplit(newurl).hostname != "api.github.com":
            r.remove_header("Authorization")
        return r


def dernier(artefacts: list[dict]) -> dict | None:
    """Le plus récent qui vit encore, et qui vient de main : une autre branche n'écrit jamais la mémoire du site."""
    bons = [a for a in artefacts if not a["expired"] and (a.get("workflow_run") or {}).get("head_branch") == "main"]
    return max(bons, key=lambda a: (a["created_at"], a["id"]), default=None)


def reprendre(nom: str, demander=_demander) -> bytes | None:
    a = dernier(json.loads(demander(f"{API}/repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts?name={nom}&per_page=50"))["artifacts"])
    if not a:
        return None
    with zipfile.ZipFile(io.BytesIO(demander(f"{API}/repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{int(a['id'])}/zip"))) as z:
        noms = [i for i in z.infolist() if i.filename.endswith(".clos") and i.file_size <= GROS]
        return z.read(noms[0]) if len(noms) == 1 else None


def principal() -> int:
    ordre, cible, *reste = sys.argv[1:]
    if ordre == "fermer":
        paquet = fermer([pathlib.Path(x) for x in reste])
        pathlib.Path(cible).write_bytes(paquet)
        print(f"paquet fermé : {len(paquet) // 1024} Ko")
    elif ordre == "ouvrir":
        print(f"{sum(len(ouvrir(pathlib.Path(x).read_bytes(), pathlib.Path(cible))) for x in reste)} fichiers ouverts")
    elif ordre == "reprendre":
        try:
            paquet = reprendre(reste[0])
            print(f"repris : {len(ouvrir(paquet, pathlib.Path(cible)))} fichiers" if paquet else "rien à reprendre : on repart de zéro")
        except OSError as e:
            raise SystemExit(f"::error::GitHub ne rend pas l'état précédent ({type(e).__name__}) : on s'arrête, sans rien écraser") from e
        except (ValueError, KeyError, zipfile.BadZipFile, tarfile.TarError) as e:
            print(f"::warning::l'état précédent n'a pas pu être lu ({type(e).__name__}) : on repart de zéro")
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
