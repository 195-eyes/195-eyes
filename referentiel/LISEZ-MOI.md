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

## Les mots relus à la main : `mots-trompeurs.json`

`python chaine/referentiel/coherence.py <sortie.tsv> <articles.jsonl.gz>` compte, pour chaque mot qui désigne un pays, combien de fois la presse l'emploie, et combien de fois à côté d'un autre indice du même pays. Un vrai nom de pays est souvent accompagné. Un mot courant (« finne », trouver, en norvégien), jamais. Une personne ou une IA relit la liste, puis range :

- `jamais` : ce mot ne désigne pas ce pays dans cette langue. `mot@XX` ne vise que le pays `XX` ; `"*"`, toutes les langues.
- `fragiles` : il peut le désigner, mais pas à lui seul. Le second juge doit être plus certain.
- `avaleurs` : des mots plus longs qui contiennent un nom de pays sans en parler. « 发展中国家 » (pays en développement) contient « 中国 » (Chine).
- `formes_sures` : des formes déclinées justes, que la mesure n'a pas su confirmer.
- `vagues` : des mots trop courants pour écarter ou garder un pays quand ils figurent dans un dossier de pièges.
- `institutions_d_un_mot` : les seules institutions d'un seul mot, ou sans le nom de leur pays, que le tri accepte (« Bundestag »). « Bundesversammlung » n'y est pas : la Suisse et l'Allemagne ont la leur.

## Les formes déclinées : `formes-vues.json`

Fabriqué par `python chaine/referentiel/coherence.py formes <mesure.tsv>`, jamais modifié à la main. Beaucoup de langues déclinent les noms propres (« Ukrainy », « Ukrainas »). Le tri les retrouve en retirant leur terminaison, et se trompe parfois. Ce fichier garde les formes que la presse a vraiment employées à côté d'un autre indice du même pays. Les autres sont fragiles.

## Les noms courts : `noms-cldr.json`

Fabriqué par `python chaine/referentiel/cldr.py`, jamais modifié à la main. Wikidata donne souvent le nom officiel (« République populaire de Chine ») ; la presse écrit le nom court, celui d'Unicode CLDR.
