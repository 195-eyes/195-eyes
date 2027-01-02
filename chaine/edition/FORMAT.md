# Une édition

Toutes les trois heures, la chaîne écrit un dossier `edition/`. Le site se construit avec lui et le référentiel, sans rien demander d'autre. Heures en temps universel, pays en code ISO à deux lettres (`XK` pour le Kosovo), langues du site : `fr en es pt ar de`. Un champ absent veut dire « rien ».

## `edition.json`

| Champ | Ce qu'il dit |
|---|---|
| `format` | `1`. Un autre nombre : on ne publie pas. |
| `heure`, `prochaine` | La fin des vingt-quatre heures lues ; l'heure de la suite. |
| `silence` | Présent pendant un silence électoral : `[début, fin]`. Les titres sur ce vote n'y sont pas, et rien ne les compte. |
| `sources` | `{"gdelt": "ok", "flux": "ok"}`. Sinon `partiel` ou `absent`, et le site le dit. `"traduction": "absent"` quand aucune machine de traduction n'a répondu : les titres se montrent alors aussi dans leur langue. |
| `lus` | Par pays : `medias` et `reconnus` (combien de médias lus en 24 h), `articles`. Un pays absent d'ici : « nous ne lisons aucun journal de ce pays ». |
| `echecs` | Les pays que nous lisons d'habitude et dont rien n'est venu : « la lecture a échoué aujourd'hui ». |
| `au_moins` | Vrai si nos examens montrent que nous en ratons trop : le site écrit « au moins 61 pays ». |
| `titres` | La liste des titres montrables. Partout ailleurs, un titre est sa place dans cette liste. |
| `vues` | Par pays regardé : ce que les autres disent de lui. |
| `evenements`, `comparer` | Les événements du jour, et les trois au plus qu'on compare. |
| `sujets`, `du_jour` | Les sujets lus aujourd'hui ; les dix premiers. |
| `pays` | La fiche de chaque pays. |

**Un titre** : `id` (neuf octets en hexadécimal), `u` l'adresse, `s` le domaine du média, `m` son nom, `de` son pays, `h` son heure, `l` sa langue, `o` le titre d'origine, `t` ses traductions par langue du site, `reprises` (« dépêche reprise par 40 médias »), `etat` (le pays qui contrôle ce média), `proprio` (le nom de son propriétaire, si c'est une administration, une armée, un parti ou un mouvement), `silence` (des paires d'heures pendant lesquelles il ne se montre pas).
Un titre se montre dans une langue si `l` est cette langue ou si `t` la contient. Sinon, la page prend le suivant : les listes sont plus longues que ce qu'on montre, les meilleurs d'abord.

**Une vue** (`vues.FR`) :
- `attente` : vrai si le pays n'a pas réussi son examen, ou si des titres sur lui attendent encore leur relecture alors qu'aucun n'est confirmé. Quand tout est relu, le pays n'attend plus, même si rien n'est confirmé. La page dit alors : « Nous vérifions encore nos sources sur ce pays. » Dans le second cas, `reste`, `trouves` et `inapercu` sont donnés aussi.
- `heure` : seulement si cette vue vient d'une édition d'avant (4.7) : son heure à elle.
- `n` : combien de pays parlent de lui. C'est le nombre d'yeux ouverts.
- `reste` : les autres presses qui parlent sans doute de lui, mais attendent leur relecture, avec leur part probable (`{"DE": 0.012}`). Le site écrit alors « au moins », ne dit jamais « moins que d'habitude », et ne dit pas qui en parle le plus si l'une d'elles pouvait passer devant.
- `trouves` : combien d'articles parlent sans doute de lui, avant la relecture. Ne sert qu'au garde-fou des hausses soudaines.
- `parlent.DE` : `t` (ses titres, trois se montrent), `articles`, `medias`, `reconnus`, `part` (des articles lus de ce pays). Si aucun titre ne peut se montrer dans une langue, l'œil reste ouvert et dit pourquoi. Un œil s'ouvre sur un titre d'un média reconnu que le grand modèle a relu et confirmé, ou sur deux titres de deux médias reconnus qui se comptent seulement.
- `cinq` : pour chaque langue du site, les titres du jour, dans l'ordre : cinq se montrent, les suivants sont en réserve. Jamais deux fois le même pays ni la même dépêche, et trois continents quand c'est possible.
- `change` : `de`, `fois` (5.1), `sens` (`plus` ou `moins`), `sujet`, `articles`, `medias`.
- `apart` : `n` (des articles), et `t` : sport, culture, voyages, faits divers. Ou `{"attente": true}` : il y en a sans doute, mais aucun n'est encore relu.
- `inapercu` : `[{"evenement": "e12", "n": 43, "t": [..]}]`, ou `{"raison": "medias"}` si nous lisons trop peu de médias de ce pays pour le dire, ou `{"raison": "cherche"}` si nous n'avons pas pu chercher : il manque des heures à nos deux jours de mémoire, des titres que la machine n'a pas eu le temps de lire, ou un événement vrai dont trop peu de titres peuvent se montrer.

**Un événement** (`evenements.e12`) : `tete` (le titre qui le représente), `sujets`, `pays` (qui en parle), `t` (ceux de ses titres dont le fait est prouvé, trois au plus : ils prennent la place de la tête dans une langue où elle n'a pas de traduction).
**Comparer** : `[{"evenement": "e12", "lignes": [{"t": 7, "mots": {"o": [[4, 19]], "fr": [[8, 24]]}}]}]`. Les sept premières lignes se montrent ; les autres sont pour le visiteur qui change un pays. `mots` : du caractère 4 au caractère 19, à surligner.
**Un sujet** (`sujets.Q35865`) : `pays` (`{"DE": [articles, médias, première heure]}`), `t`. Un pays en parle comme il parle d'un autre pays : deux de ses médias, dont un reconnu. Son nom et les mots qui le trouvent sont dans `referentiel/sujets.json` ; `grand` y marque ceux qui ont toujours leur page.
**Une fiche** (`pays.DE`) : `sujets` (`[["Q35865", 41]]`), `grands` (`[["exemple.de", "Exemple", "DE", null]]` : puis `etat` et `proprio`, ou rien), `regarde` (`[["FR", 0.012]]` : de qui sa presse parle), `regarde_par` (qui parle de lui), `courbe` (trente nombres, un par jour : combien de pays parlent de lui, `null` si le jour manque).

## `preuves/FR.json`

Par pays qui en parle : `liste`, tous les articles des médias reconnus (`[titre d'origine, nom du média, adresse, heure, langue]`, puis les heures de silence, `etat` et `proprio` s'il y en a, zéro pour une place vide au milieu ; le titre est vide s'il n'a pas passé tous les contrôles : la page montre alors le média, l'heure et le lien), et `autres` (`{"articles": 12, "medias": 9}`) : « et 12 articles de 9 autres médias, comptés mais non affichés ».

## `comptages/2026-12-31.json`

Des nombres seulement, jamais un titre. `lus` : `{"DE": [articles, médias]}` ; `regards` : `{"FR": {"DE": [articles, médias, articles à part]}}` ; `reste` : `{"FR": ["DE", "JP"]}`, les presses dont les titres sur ce pays attendaient encore leur relecture, et qui manquent donc dans `regards`. Dans le fichier d'un mois, c'est `{"FR": {"DE": 3}}`, le nombre de jours (un vieux fichier sans ce champ ne sert pas de point de comparaison) ; `sujets` : `{"Q35865": {"DE": articles}}` ; `vote` : combien d'articles étrangers parlent à la fois de la France et d'un vote (la sécurité du silence électoral). C'est aussi ce que le site donne à télécharger. Quatre cents jours, puis un fichier par mois.
