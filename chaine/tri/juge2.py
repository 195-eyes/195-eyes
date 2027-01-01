"""Le second juge : un petit modèle libre, entraîné une fois, qui lit le titre et son résumé et dit « oui », « à part » ou « non ».

    j = Juge2(dossier)
    j.juger([(question, texte), ...])  →  [(non, à part, oui), ...]

Il tourne sur le processeur d'une machine ordinaire, en huit bits. Le dossier contient l'encodeur (CTranslate2), son
découpage en morceaux de mots et sa dernière couche (tete.npz) : voir figer.py.
"""
import pathlib
import sys

import ctranslate2
import numpy
import tokenizers

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

LONGUEUR = 192
LOT = 32


class Juge2:
    def __init__(self, dossier: str | pathlib.Path, fils: int = 4):
        d = pathlib.Path(dossier)
        self.encodeur = ctranslate2.Encoder(str(d), device="cpu", compute_type="int8", intra_threads=fils)
        self.decoupe = tokenizers.Tokenizer.from_file(str(d / "tokenizer.json"))
        self.decoupe.enable_truncation(LONGUEUR, strategy="longest_first")
        self.decoupe.no_padding()
        with numpy.load(d / "tete.npz") as t:
            self.tete = {k: t[k].astype(numpy.float32) for k in ("dense", "dense_b", "sortie", "sortie_b")}

    def juger(self, paires: list[tuple[str, str]]) -> list[tuple[float, float, float]]:
        """Les titres de longueur voisine passent ensemble, puis chaque réponse retrouve sa place."""
        jetons = [e.ids for e in self.decoupe.encode_batch(paires)]
        ordre, r = sorted(range(len(jetons)), key=lambda i: len(jetons[i])), [(0.0, 0.0, 0.0)] * len(jetons)
        for k in range(0, len(ordre), LOT):
            lot = ordre[k:k + LOT]
            etat = numpy.array(self.encodeur.forward_batch([jetons[i] for i in lot]).last_hidden_state)[:, 0]
            z = numpy.tanh(etat @ self.tete["dense"].T + self.tete["dense_b"]) @ self.tete["sortie"].T + self.tete["sortie_b"]
            z = numpy.exp(z - z.max(-1, keepdims=True))
            for i, p in zip(lot, z / z.sum(-1, keepdims=True), strict=True):
                r[i] = tuple(float(v) for v in p)
        return r
