# Le référentiel

`pays.json` est fabriqué par `chaine/referentiel/pays.py`. Personne ne le modifie à la main.

## Les dossiers de pièges : `pieges/XX.json`

Un fichier par pays et par territoire. Il aide à répondre à une seule question : ce titre parle-t-il vraiment de ce pays ?

```json
{
  "code": "GE",
  "surs": [
    {"mot": "Tbilissi", "langues": ["fr"], "quoi": "capitale"}
  ],
  "metonymes": [
    {"mot": "Tbilissi", "langues": ["fr"], "sens": "le gouvernement géorgien", "piege": ""}
  ],
  "pieges": [
    {
      "mot": "Georgia",
      "langues": ["en", "es", "it"],
      "sens": "l'État américain de Géorgie",
      "ecarte_si": ["Atlanta", "Savannah", "governor", "Senate race"],
      "garde_si": ["Tbilisi", "Abkhazia", "South Ossetia", "Caucasus"]
    }
  ],
  "voisins": ["US"],
  "a_part": ["la cuisine géorgienne", "les lutteurs géorgiens"]
}
```

- `surs` : des noms propres qui désignent ce pays et rien d'autre (grandes villes, régions, institutions, partis, armées, palais, monnaies, entreprises d'État), dans les langues où la presse du monde les écrit. Au moins huit, dans au moins trois écritures ou langues quand c'est possible.
- `metonymes` : une ville ou un palais employés pour dire « le gouvernement ». `piege` dit quand ce mot veut dire autre chose (« Bruxelles » et l'Union européenne).
- `pieges` : tout ce qui ressemble au pays et n'en est pas. Homonymes, prénoms et noms de famille courants, villes et États du même nom, plats, objets, races d'animaux, équipes, marques, mots ordinaires dans une autre langue. `ecarte_si` et `garde_si` sont des mots du titre ou du résumé qui font pencher la balance.
- `voisins` : les codes des pays qu'on confond avec lui.
- `a_part` : ce qui, pour ce pays, relève du sport, de la culture, du voyage ou du fait divers.

Les codes de langue sont ceux d'ISO 639-1. `"*"` veut dire « toutes les langues ». Aucun nom de personne : les dirigeants viennent de Wikidata, à part.
