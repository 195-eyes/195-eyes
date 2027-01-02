"""L'inventaire des composants (SBOM, au format CycloneDX 1.6) : les paquets, les bibliothèques et les outils que contient l'image.

Se lance dans l'image : python3 composants.py > inventaire.cdx.json. Rien n'y est écrit à la main : chaque outil dit lui-même sa version.
Les modèles n'y sont pas, parce que l'image ne les contient pas : machine/modeles.json donne leur source et leur empreinte.
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys
import uuid
from importlib import metadata
from urllib.parse import quote

# Sans l'un d'eux, l'inventaire a un trou : mieux vaut aucun inventaire qu'un inventaire faux.
ATTENDUS = ("pkg:deb/ubuntu/openssl@", "pkg:pypi/ctranslate2@", "pkg:pypi/numpy@", "pkg:pypi/tokenizers@", "pkg:npm/npm@", "pkg:github/nodejs/node@", "pkg:github/ggml-org/llama.cpp@")


def dire(*commande: str) -> str:
    """Ce qu'un outil répond, sur ses deux sorties : llama-server dit sa version sur celle des erreurs."""
    r = subprocess.run(commande, capture_output=True, text=True, check=True)
    return r.stdout + r.stderr


def paquet(nom: str, version: str, adresse: str) -> dict:
    return {"type": "library", "name": nom, "version": version, "purl": adresse, "bom-ref": adresse}


def systeme(texte: str, distribution: str) -> list[dict]:
    """Les paquets d'Ubuntu, un par ligne : nom, version, sorte de machine."""
    return [paquet(n, v, f"pkg:deb/ubuntu/{quote(n, safe='')}@{quote(v, safe=':')}?arch={a}&distro={distribution}") for n, v, a in (x.split("\t") for x in texte.splitlines())]


def python(couples: list[tuple[str, str]]) -> list[dict]:
    """Les bibliothèques Python. Leur nom s'écrit en minuscules, avec des traits d'union."""
    return [paquet(n, v, f"pkg:pypi/{re.sub(r'[-_.]+', '-', n).lower()}@{v}") for n, v in couples]


def npm(dossier: pathlib.Path) -> list[dict]:
    """Ce que Node apporte avec lui : npm et les bibliothèques de npm."""
    lus = (json.loads(f.read_text(encoding="utf-8")) for f in dossier.rglob("package.json") if f.parent.parent.name == "node_modules" or f.parent.parent.name.startswith("@"))
    return [paquet(x["name"], x["version"], f"pkg:npm/{quote(x['name'], safe='/')}@{x['version']}") for x in lus if "name" in x and "version" in x]


def outils(node: str, llama: str) -> list[dict]:
    """Node et llama.cpp, pris chez eux. Une version illisible arrête tout."""
    n, b = re.search(r"v(\d+\.\d+\.\d+)", node), re.search(r"\(build (\d+)", llama)
    if not n or not b:
        raise SystemExit("version de Node ou de llama.cpp illisible")
    return [paquet("node", n[1], f"pkg:github/nodejs/node@v{n[1]}"), paquet("llama.cpp", f"b{b[1]}", f"pkg:github/ggml-org/llama.cpp@b{b[1]}")]


def inventaire(composants: list[dict]) -> dict:
    uniques = {c["bom-ref"]: c for c in composants}
    if trous := [x for x in ATTENDUS if not any(r.startswith(x) for r in uniques)]:
        raise SystemExit(f"il manque à l'inventaire : {', '.join(trous)}")
    tout = [uniques[k] for k in sorted(uniques)]
    return {"bomFormat": "CycloneDX", "specVersion": "1.6", "serialNumber": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(tout))}", "version": 1,
            "metadata": {"component": {"type": "container", "name": "ghcr.io/195-eyes/machine", "bom-ref": "machine"}}, "components": tout}


if __name__ == "__main__":
    lue = dict(x.split("=", 1) for x in pathlib.Path("/etc/os-release").read_text(encoding="utf-8").splitlines() if "=" in x)
    tout = systeme(dire("dpkg-query", "-W", "-f", "${Package}\t${Version}\t${Architecture}\n"), f"{lue['ID']}-{lue['VERSION_ID']}".replace('"', ""))
    tout += python([(d.metadata["Name"], d.version) for d in metadata.distributions()])
    tout += npm(pathlib.Path(shutil.which("node")).resolve().parents[1] / "lib/node_modules")
    json.dump(inventaire(tout + outils(dire("node", "--version"), dire("llama-server", "--version"))), sys.stdout, ensure_ascii=False, indent=1)
