"""Entraîne le second juge, puis lui fait répondre à d'autres titres. Il faut une carte graphique.

    python chaine/tri/entrainer.py <données.jsonl> <dossier du modèle> [--base modèle] [--tours 4] [--repondre a.jsonl ...]

Chaque ligne des données : q (la question), t (le titre et son résumé), r (non, a_part, oui), et p, le poids.
Un dixième des titres, choisi par leur empreinte, ne sert qu'à mesurer.
"""
import argparse
import hashlib
import json
import math
import os
import pathlib
import random
import sys
import time

os.environ["USE_HUB_KERNELS"] = "NO"  # jamais de code venu du Hub : seulement les poids du modèle
import torch  # noqa: E402
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from question import REPONSES  # noqa: E402

LONGUEUR = 192


def lire(f: str) -> list[dict]:
    return [json.loads(x) for x in open(f, encoding="utf-8")]


def temoin(x: dict) -> bool:
    return int(hashlib.sha256(x["t"].encode()).hexdigest(), 16) % 10 == 0


def paquets(xs: list[dict], jetons: int, hasard: random.Random | None = None):
    """Des lots de longueurs voisines, pour perdre peu de place."""
    if hasard:
        xs = sorted(hasard.sample(xs, len(xs)), key=lambda x: (len(x["t"]) + len(x["q"])) // 40)
    else:
        xs = sorted(xs, key=lambda x: len(x["t"]) + len(x["q"]))
    lots = [xs[i:i + jetons] for i in range(0, len(xs), jetons)]
    if hasard:
        hasard.shuffle(lots)
    return lots


@torch.inference_mode()
def repondre(modele, decoupe, xs: list[dict]) -> None:
    modele.eval()
    for lot in paquets(xs, 128):
        e = decoupe([x["q"] for x in lot], [x["t"] for x in lot], truncation="longest_first", max_length=LONGUEUR, padding=True, return_tensors="pt").to("cuda")
        with torch.autocast("cuda", torch.bfloat16):
            s = modele(**e).logits.float().softmax(-1).cpu().tolist()
        for x, p in zip(lot, s, strict=True):
            x["s"] = [round(v, 4) for v in p]


def bilan(xs: list[dict]) -> str:
    vrais = [x for x in xs if x["s"][2] == max(x["s"])]
    bons = sum(x["r"] == "oui" for x in vrais)
    juste = sum(REPONSES[x["s"].index(max(x["s"]))] == x["r"] for x in xs)
    ordre, haut, trouves = sorted(xs, key=lambda x: -x["s"][2]), 0, 0
    for n, x in enumerate(ordre, 1):
        trouves += x["r"] == "oui"
        if trouves >= 0.98 * n:
            haut = trouves
    total = sum(x["r"] == "oui" for x in xs)
    return f"justes {juste / len(xs):.1%} ; « oui » montrés justes {bons / max(len(vrais), 1):.1%} ; « oui » gardés à 98 % de justesse {haut / max(total, 1):.1%}"


def principal() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("donnees")
    a.add_argument("sortie")
    a.add_argument("--base", default="jhu-clsp/mmBERT-base")
    a.add_argument("--tours", type=int, default=4)
    a.add_argument("--pas", type=float, default=4e-5)
    a.add_argument("--lot", type=int, default=32)
    a.add_argument("--graine", type=int, default=1)
    a.add_argument("--geler", action="store_true", help="ne pas réapprendre la table des mots : moitié moins de mémoire pour un grand modèle")
    a.add_argument("--repondre", nargs="*", default=[])
    o = a.parse_args()
    hasard = random.Random(o.graine)  # noqa: S311
    torch.manual_seed(o.graine)
    xs = lire(o.donnees)
    mesure, xs = [x for x in xs if temoin(x) and not x.get("jamais_temoin")], [x for x in xs if not temoin(x) or x.get("jamais_temoin")]
    decoupe = AutoTokenizer.from_pretrained(o.base)
    modele, etat = AutoModelForSequenceClassification.from_pretrained(o.base, num_labels=3, dtype=torch.float32, output_loading_info=True, ignore_mismatched_sizes=True)
    if perdus := [k for k in etat["missing_keys"] if not k.startswith(("classifier", "head"))]:
        raise SystemExit(f"poids absents du modèle de départ : {perdus[:5]}")  # sinon ils partiraient du hasard, sans rien dire
    modele.to("cuda")
    if o.geler:
        modele.get_input_embeddings().weight.requires_grad_(False)
    pas_total = max(1, o.tours * math.ceil(len(xs) / o.lot))
    optim = torch.optim.AdamW([p for p in modele.parameters() if p.requires_grad], lr=o.pas, weight_decay=0.01)
    rythme = get_linear_schedule_with_warmup(optim, pas_total // 10, pas_total)
    depart = time.time()
    for tour in range(o.tours):
        modele.train()
        perte_tour = 0.0
        for lot in paquets(xs, o.lot, hasard):
            e = decoupe([x["q"] for x in lot], [x["t"] for x in lot], truncation="longest_first", max_length=LONGUEUR, padding=True, return_tensors="pt").to("cuda")
            but = torch.tensor([x.get("s_maitre") or [float(r == x["r"]) for r in REPONSES] for x in lot], device="cuda")
            poids = torch.tensor([x.get("p", 1.0) for x in lot], device="cuda")
            with torch.autocast("cuda", torch.bfloat16):
                sortie = modele(**e).logits.float()
            perte = (torch.nn.functional.cross_entropy(sortie, but, reduction="none", label_smoothing=0.05) * poids).mean()
            perte.backward()
            torch.nn.utils.clip_grad_norm_(modele.parameters(), 1.0)
            optim.step()
            rythme.step()
            optim.zero_grad(set_to_none=True)
            perte_tour += perte.item()
        repondre(modele, decoupe, mesure)
        print(f"tour {tour + 1} : perte {perte_tour * o.lot / len(xs):.3f} ; témoins ({len(mesure)}) : {bilan(mesure)} ; {time.time() - depart:.0f} s", flush=True)
    if o.tours:  # « --tours 0 » : le modèle de départ répond sans rien apprendre
        modele.save_pretrained(o.sortie)
        decoupe.save_pretrained(o.sortie)
    for f in o.repondre:
        ys = lire(f)
        repondre(modele, decoupe, ys)
        cible = pathlib.Path(o.sortie) / (pathlib.Path(f).stem + ".reponses.jsonl")
        cible.write_text("".join(json.dumps(y, ensure_ascii=False) + "\n" for y in ys), encoding="utf-8", newline="\n")
        print(f"{pathlib.Path(f).stem} ({len(ys)}) : {bilan(ys) if all('r' in y for y in ys) else 'répondu'}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
