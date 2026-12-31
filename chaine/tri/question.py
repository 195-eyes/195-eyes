"""La question posée au second juge : ce titre parle-t-il vraiment de ce pays ?

Il reçoit le nom du pays, ce que le premier juge a reconnu, et le sens du piège soupçonné. La même forme sert à
l'entraînement et chaque jour.
"""
REPONSES = ("non", "a_part", "oui")
MOTS = {"nom": "nom", "sur": "nom", "variante": "variante", "habitant": "habitants", "adjectif": "adjectif", "capitale": "capitale", "metonyme": "pouvoir",
        "region": "région", "ville": "ville", "institution": "institution", "dirigeant": "dirigeant"}


def question(nom: str, avis) -> str:
    """Le pays et les indices, les plus forts d'abord. « avis » vient du premier juge ; il peut manquer."""
    if avis is None:
        return f"{nom} ?"
    vus: dict[str, set[str]] = {}
    for x in sorted(avis.indices, key=lambda x: (x.resume, x.debut)):
        vus.setdefault(x.forme, set()).add(MOTS[x.sorte] + (" (résumé)" if x.resume else ""))
    indices = ", ".join(f"{f} = {'/'.join(sorted(s))}" for f, s in list(vus.items())[:5])
    piege = f" ; piège possible : {avis.doutes[0][:90]}" if avis.doutes else ""
    return f"{nom} ? {indices}{piege}"


def texte(titre: str, resume: str) -> str:
    return f"{titre} — {resume[:260]}" if resume else titre
