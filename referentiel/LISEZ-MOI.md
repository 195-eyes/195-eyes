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
- `communs` : des mots courants qui prennent une majuscule en tête de titre. « Газа хватит » veut dire « il y aura assez de gaz », pas « Gaza ». Au milieu d'une phrase, la majuscule prouve le nom propre.
- `abreges` : des pays réduits à un signe (« 中方 », « 米紙 »). Ils ne comptent que s'ils sont seuls : après une ponctuation, un petit mot ou un nom de pays. `abreges_souples` : ceux qui ne se confondent qu'avec un nom de personne ou de lieu.
- `paires` : un mot pour deux pays (« 中美 », « 한미 »). Les deux comptent.
- `formes_sures` : des formes déclinées justes, que la mesure n'a pas su confirmer.
- `vagues` : des mots trop courants pour écarter ou garder un pays quand ils figurent dans un dossier de pièges.
- `institutions_d_un_mot` : les seules institutions d'un seul mot, ou sans le nom de leur pays, que le tri accepte (« Bundestag »). « Bundesversammlung » n'y est pas : la Suisse et l'Allemagne ont la leur.

## Les formes déclinées : `formes-vues.json`

Fabriqué par `python chaine/referentiel/coherence.py formes <mesure.tsv>`, jamais modifié à la main. Beaucoup de langues déclinent les noms propres (« Ukrainy », « Ukrainas »). Le tri les retrouve en retirant leur terminaison, et se trompe parfois. Ce fichier garde les formes que la presse a vraiment employées à côté d'un autre indice du même pays. Les autres sont fragiles.

## Les dossiers rafraîchis : `noms-neufs.json`

La machine le fabrique seule et le garde dans la branche des données, pas ici. Il remplace, pour un pays, les noms ou les dirigeants de `noms/XX.json`. La règle est dans `chaine/dossiers.py`. S'il manque ou s'il est abîmé, les dossiers du dépôt servent seuls. Pour annuler un nom faux : corriger la fiche chez Wikidata. Un nom de pays s'en va à la lecture suivante, une semaine plus tard au plus ; un nom de dirigeant, après deux lectures, huit à dix jours.

## Les noms courts : `noms-cldr.json`

Fabriqué par `python chaine/referentiel/cldr.py`, jamais modifié à la main. Wikidata donne souvent le nom officiel (« République populaire de Chine ») ; la presse écrit le nom court, celui d'Unicode CLDR.

## Les noms de la presse : `noms-presse.json`

Relu à la main. Le mot que les journaux écrivent et que ni Wikidata ni CLDR ne donnent : « Britain », « Bosnie », « Polsce », « 米軍 ». Rangé par pays, puis par langue. Un mot qui a plusieurs sens va aussi dans `fragiles` (« Holland », « America »), et le continent dans `avaleurs` (« Latin America »).

## Les mots chinois : `mots-chinois.txt.gz`

Le chinois n'écrit pas d'espaces. Dans « 其中国有企业 » (« dont les entreprises publiques »), on voit « 中国 », la Chine, à cheval sur deux mots. Cette liste de 219 000 mots et de leur fréquence permet de couper la phrase. Elle vient du dictionnaire `dict.txt.big` de [jieba](https://github.com/fxsjy/jieba), copyright 2013 Sun Junyi, sous licence MIT (texte entier dans `LICENSES/MIT-jieba.txt`).

Fabriquée par `python chaine/referentiel/mots_chinois.py <dict.txt.big>`, jamais modifiée à la main. Quelques mots de presse ajoutés sont en tête de ce script.

## Les mots courants : `mots-minuscules.json`

« Кубы » : Cuba, ou des cubes. Au milieu d'une phrase, la majuscule tranche ; en tête de titre, elle ne dit rien. Cette liste donne les formes déclinées d'un lieu que la presse écrit aussi sans majuscule : en tête de titre, elles ne suffisent pas. Fabriquée par `python chaine/referentiel/minuscules.py <jours>` à partir de cinq jours de titres ; seuls des mots en sortent, jamais un titre.

## Les pays plus surveillés : `seuils-examens.json`

Écrit à la main après chaque tour d'examens. Un pays dont un piège est passé monte d'un cran : les juges lui demandent plus de sûreté (`SEUILS`, dans `chaine/edition/editer.py`), et le grand modèle relit tous ses titres. Le contrôle de chaque semaine tient sa propre liste, sur la branche de données ; le plus haut des deux crans compte.

## Les médias : `medias.json`, `inscrits.json`, `exclus.json`

Fabriqués par `python chaine/referentiel/medias.py`, jamais modifiés à la main.

- `medias.json` : les médias **reconnus**. Chacun figure dans au moins deux listes indépendantes, a une rédaction identifiée, et n'est sur aucune liste d'exclusion. `pourquoi` dit comment nous le savons. `etat` dit si un État le contrôle, selon State Media Monitor. Ce sont les seuls dont le site montre les titres.
- `inscrits.json` : les autres médias dont nous connaissons le pays. Leurs articles sont comptés, jamais montrés.
- `exclus.json` : les sites qu'on ne lit ni ne compte. Médias interdits de diffusion par l'Union européenne, avec leurs miroirs, et réseaux de faux sites décrits par des rapports officiels. Chaque ligne porte sa source.

`medias-ajoutes.json` est écrit à la main : quelques médias de pays que les listes ne connaissent presque pas (Burundi, Fidji, Maurice, Monténégro, Sierra Leone, Timor oriental, Togo, Zambie). Chacun a deux sources indépendantes et un siège prouvé. Un site exclu n'y entre pas. `medias-pays.json` porte les pays tranchés à la main.

Un journal qui ne veut pas figurer sur le site l'écrit dans son `robots.txt` : voir <https://195-eyes.com/robot>.

## Les flux : `flux.json`

Les flux RSS que les journaux nous laissent lire. Avant d'y entrer, un site passe cinq portes : son `robots.txt`, son signal d'usage, sa réserve de fouille (TDMRep, `noai`), ses conditions, et un flux vivant. Un « peut-être » vaut non.

- **Les conditions** : le programme garde leur texte entier et le pied de la page d'accueil ; quelqu'un les lit, et c'est lui qui décide. Une page de conditions vue mais illisible ferme la porte.
- **Les liens douteux** : des « conditions » qui ne mènent nulle part, ou le mot seul au pied de la page. Le programme ne les ouvre pas ; le journal attend que quelqu'un regarde.
- **Les renvois** : une adresse permise peut mener ailleurs. Chaque renvoi repasse par les trois premières portes et doit mener à la page demandée ; jamais à un article. Un `robots.txt` qui renvoie vers une autre page vaut un refus. Une réserve TDMRep rangée ailleurs se lit là où elle est ; si le site renvoie vers son accueil, c'est qu'il n'en a pas.
- **Chaque lecture** repasse par les trois premières portes.

`conditions` dit quelle page a été lue, `a_tenir` ce qu'elle demande, `titre_seul` qu'on n'y prend que les titres, sans les résumés.

## Les langues : `langues.json`

Fabriqué par `python chaine/referentiel/langues.py`, jamais modifié à la main. Il reconnaît la langue d'un titre par ses groupes de trois lettres et son écriture, parce qu'un flux dit parfois une langue et en publie une autre.
