"""L'inventaire des composants (SBOM, au format CycloneDX 1.6) : tout ce que contient l'image, et les modèles dont la chaîne se sert.

Se lance dans l'image : python3 composants.py > inventaire.cdx.json. Rien n'y est écrit à la main : chaque outil dit lui-même sa version.
"""
import json
import pathlib
import re
import subprocess
import sys
from importlib import metadata
from urllib.parse import quote


def dire(*commande: str) -> str:
    """Ce qu'un outil répond, sur ses deux sorties : llama-server dit sa version sur celle des erreurs."""
    r = subprocess.run(commande, capture_output=True, text=True, check=True)
    return r.stdout + r.stderr


def paquet(nom: str, version: str, adresse: str) -> dict:
    return {"type": "library", "name": nom, "version": version, "purl": adresse, "bom-ref": adresse}


def systeme(texte: str) -> list[dict]:
    """Les paquets d'Ubuntu, un par ligne : nom, version, sorte de machine."""
    return [paquet(n, v, f"pkg:deb/ubuntu/{quote(n, safe='')}@{quote(v, safe='')}?arch={a}") for n, v, a in (x.split("\t") for x in texte.splitlines())]


def python(couples: list[tuple[str, str]]) -> list[dict]:
    """Les bibliothèques Python. Leur nom s'écrit en minuscules, avec des traits d'union."""
    return [paquet(n, v, f"pkg:pypi/{re.sub(r'[-_.]+', '-', n).lower()}@{v}") for n, v in couples]


def modeles(liste: dict) -> list[dict]:
    """Un composant par fichier de modèle, avec son empreinte."""
    return [{"type": "machine-learning-model", "name": f["nom"], "version": f["sha256"][:12], "bom-ref": f"modele:{f['sha256']}",
             "description": f"{m['role']} ({m['de']})", "licenses": [{"license": {"name": m["licence"]}}],
             "hashes": [{"alg": "SHA-256", "content": f["sha256"]}]}
            | ({"externalReferences": [{"type": "distribution", "url": f["source"]}]} if "source" in f else {})
            for m in liste["modeles"].values() for f in m["fichiers"]]


def outils(node: str, llama: str) -> list[dict]:
    """Node et llama.cpp, pris chez eux. Une version illisible arrête tout : un inventaire à trous ne sert à rien."""
    n, b = re.search(r"v(\d+\.\d+\.\d+)", node), re.search(r"\(build (\d+)", llama)
    if not n or not b:
        raise SystemExit("version de Node ou de llama.cpp illisible")
    return [paquet("node", n[1], f"pkg:github/nodejs/node@v{n[1]}"), paquet("llama.cpp", f"b{b[1]}", f"pkg:github/ggml-org/llama.cpp@b{b[1]}")]


def inventaire(composants: list[dict]) -> dict:
    uniques = {c["bom-ref"]: c for c in composants}
    return {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
            "metadata": {"component": {"type": "container", "name": "ghcr.io/195-eyes/machine", "bom-ref": "machine"}},
            "components": [uniques[k] for k in sorted(uniques)]}


if __name__ == "__main__":
    liste = json.loads(pathlib.Path(__file__).with_name("modeles.json").read_text(encoding="utf-8"))
    tout = systeme(dire("dpkg-query", "-W", "-f", "${Package}\t${Version}\t${Architecture}\n"))
    tout += python([(d.metadata["Name"], d.version) for d in metadata.distributions()])
    tout += outils(dire("node", "--version"), dire("llama-server", "--version")) + modeles(liste)
    json.dump(inventaire(tout), sys.stdout, ensure_ascii=False, indent=1)
