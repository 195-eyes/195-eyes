"""La veille : à la fin de chaque mise à jour, réussie ou non, GitHub regarde si tout vit encore. L'horloge de Cloudflare surveille GitHub ; ici, GitHub surveille l'horloge.

    python chaine/veille.py <alertes.json>

Ce qui est cassé s'écrit au journal, et part une seule fois par e-mail. Quand c'est réparé, on l'oublie : une nouvelle panne pourra se dire.
Le fichier des alertes vit dans la branche des comptages : une clé et une date, rien d'autre.
"""
import datetime
import json
import os
import pathlib
import sys
import urllib.request

SITE = os.environ.get("SITE", "https://195-eyes.com")  # jusqu'à l'ouverture, l'adresse d'essai
DEPOT = "https://api.github.com/repos/195-eyes/195-eyes/actions/workflows/edition.yml/runs"
DOMAINE = "https://rdap.verisign.com/com/v1/domain/195-eyes.com"
HORLOGE = "195-eyes-clock[bot]"
JOUR = datetime.timedelta(days=1)
AGENT = {"User-Agent": "195EyesBot/1.0 (+https://195-eyes.com/robot)"}

# Pour chaque panne : ce qui se passe, ce que voient les visiteurs, ce qui arrivera, et ce qu'on peut demander à Claude Code.
MOTS = {
    "horloge": ("l'horloge du site ne répond plus", "L'horloge, chez Cloudflare, n'a lancé aucune mise à jour depuis un jour. GitHub les lance à sa place, parfois en retard.",
                "Rien : le site se met encore à jour.", "Le site continue. Mais si GitHub s'arrête aussi, plus personne ne le relancera.", "L'horloge de 195 Eyes ne vit plus : lis docs/pannes.md et répare-la."),
    "site": ("le site ne répond plus", "La page d'accueil ne répond pas, essayée trois fois.", "Une erreur, ou rien du tout.", "La machine continue de publier. Si la panne vient de l'hébergeur, elle finit seule. Sinon, le site reste fermé.",
             "Le site 195 Eyes ne répond plus : lis docs/urgence.md, trouve pourquoi et répare."),
    "retard": ("le site ne se met plus à jour", "L'édition en ligne a plus d'un jour.", "Le site marche, avec les titres et l'heure de ce jour-là.", "La machine continue d'essayer. Au bout de huit jours, les titres s'effacent et il reste les chiffres.",
               "Le site 195 Eyes ne se met plus à jour : lis docs/pannes.md, trouve pourquoi et répare."),
    "domaine": ("l'adresse du site va expirer", "Le nom 195-eyes.com finit dans moins de vingt jours, et Cloudflare ne l'a pas encore renouvelé. C'est souvent la carte de paiement.", "Rien pour l'instant.",
                "À la date de fin, le site disparaît, et quelqu'un d'autre peut prendre l'adresse. Regarde la carte de paiement dans ton compte Cloudflare, puis « Domain Registration ».",
                "Le domaine de 195 Eyes n'est pas renouvelé : dis-moi où cliquer."),
}


def _json(url: str, tetes: dict | None = None, essais: int = 3) -> dict:
    for n in range(essais):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT | (tetes or {})), timeout=30) as f:  # noqa: S310 — adresses figées
                return json.load(f)
        except (OSError, ValueError):
            if n == essais - 1:
                raise
    return {}


def _date(t: str) -> datetime.datetime:
    d = datetime.datetime.fromisoformat(t)
    return d if d.tzinfo else d.replace(tzinfo=datetime.UTC)


def horloge_morte(courses: list[dict], maintenant: datetime.datetime) -> bool:
    return not any((c.get("triggering_actor") or {}).get("login") == HORLOGE and maintenant - _date(c["created_at"]) < 1.1 * JOUR for c in courses)


def fin_du_domaine(rdap: dict) -> datetime.datetime:
    return next(_date(e["eventDate"]) for e in rdap["events"] if e["eventAction"] == "expiration")


def regarder(maintenant: datetime.datetime, lire=_json, jeton: str = "", passer: str = "") -> dict[str, bool | None]:
    """Vrai : cassé. Faux : tout va bien. Rien : on n'a pas pu savoir, et on ne dit rien."""
    r: dict[str, bool | None] = {}
    try:
        r["horloge"] = horloge_morte(lire(f"{DEPOT}?branch=main&per_page=50", {"Authorization": f"Bearer {jeton}"})["workflow_runs"], maintenant)
    except (OSError, ValueError, KeyError):
        r["horloge"] = None
    try:
        r["retard"], r["site"] = maintenant - _date(lire(f"{SITE}/etat.json", {"X-Laissez-Passer": passer} if passer else {})["heure"]) > JOUR, False
    except (OSError, ValueError, KeyError):
        r["retard"], r["site"] = None, True
    try:
        r["domaine"] = fin_du_domaine(lire(DOMAINE)) - maintenant < 20 * JOUR
    except (OSError, ValueError, KeyError, StopIteration):
        r["domaine"] = None
    return r


def message(panne: str) -> tuple[str, str]:
    sujet, passe, voient, sinon, phrase = MOTS[panne]
    essai = ("Ceci est un essai : la panne est inventée, le site va bien, et il n'y a rien à faire. Voici ce que dirait le vrai message.",) if os.environ.get("ESSAI") else ()
    return f"{'Essai. ' if essai else ''}195 Eyes : {sujet}", "\n\n".join((*essai, f"Ce qui se passe : {passe}", f"Ce que voient les visiteurs : {voient}", f"Si tu ne fais rien : {sinon}",
                                               f"Si tu as encore Claude Code, colle cette phrase dans le dossier du site : « {phrase} »", "Tu ne recevras pas d'autre message pour cette panne."))


def ecrire(sujet: str, texte: str) -> None:
    corps = {"to": os.environ["ADRESSE_ALERTE"], "from": {"address": "contact@195-eyes.com", "name": "195 Eyes"}, "subject": sujet, "text": texte}
    r = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CLOUDFLARE_COMPTE']}/email/sending/send", json.dumps(corps).encode(),
                               {"Authorization": f"Bearer {os.environ['CLOUDFLARE_CLE_ALERTES']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=30) as f:  # noqa: S310 — adresse figée
        if not json.load(f).get("success"):
            raise OSError("refusé")


def suivre(etat: dict[str, bool | None], alertes: dict[str, str], maintenant: datetime.datetime, envoyer=ecrire) -> dict[str, str]:
    """Les alertes à garder. Une panne déjà dite se tait ; un e-mail qui ne part pas sera réessayé la fois suivante."""
    r = {p: d for p, d in alertes.items() if etat.get(p) is not False}
    for p, casse in etat.items():
        if not casse or p in r:
            continue
        try:
            envoyer(*message(p))
            r[p] = maintenant.strftime("%Y-%m-%d")
            print(f"e-mail parti : {p}")
        except (OSError, KeyError) as e:
            print(f"::warning::{p} : l'e-mail n'est pas parti ({f"{type(e).__name__} {getattr(e, 'code', '')}".strip()})")
    return r


def principal() -> int:
    maintenant, f = datetime.datetime.now(datetime.UTC), pathlib.Path(sys.argv[1])
    etat = regarder(maintenant, jeton=os.environ.get("JETON", ""), passer=os.environ.get("LAISSEZ_PASSER", ""))
    if os.environ.get("ESSAI"):
        etat = {"site": etat["site"]}  # la seule panne inventée : une vraie ne doit pas partir sous le nom d'essai
    print(" ; ".join(f"{p} : {'on ne sait pas' if x is None else 'cassé' if x else 'bien'}" for p, x in etat.items()))
    f.write_text(json.dumps(suivre(etat, json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}, maintenant), indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
