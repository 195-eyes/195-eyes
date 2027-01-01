"""Fige le second juge pour une machine sans carte graphique : huit bits, un dossier, une empreinte par fichier.

    python chaine/tri/figer.py <modèle entraîné> <dossier de sortie>
"""
import hashlib
import json
import pathlib
import shutil
import sys

import ctranslate2
import numpy
from safetensors.numpy import load_file


def principal() -> int:
    source, cible = map(pathlib.Path, sys.argv[1:3])
    ctranslate2.converters.TransformersConverter(str(source)).convert(str(cible), quantization="int8", force=True)
    poids = load_file(str(source / "model.safetensors"))
    numpy.savez(cible / "tete.npz", dense=poids["classifier.dense.weight"].astype(numpy.float32), dense_b=poids["classifier.dense.bias"].astype(numpy.float32),
                sortie=poids["classifier.out_proj.weight"].astype(numpy.float32), sortie_b=poids["classifier.out_proj.bias"].astype(numpy.float32))
    shutil.copy(source / "tokenizer.json", cible / "tokenizer.json")
    empreintes = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(cible.iterdir()) if f.name != "empreintes.json"}
    (cible / "empreintes.json").write_text(json.dumps(empreintes, indent=1) + "\n", encoding="utf-8")
    print(sum(f.stat().st_size for f in cible.iterdir()) // 10**6, "Mo,", len(empreintes), "fichiers")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
