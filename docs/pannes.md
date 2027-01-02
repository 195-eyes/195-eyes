# Les pannes, et ce que le site fait seul

Personne ne surveille 195 Eyes tous les jours. Ce dossier dit, pour chaque panne connue, la parade et ce que le site fait si personne ne répond pendant un an.

**La règle.** Le site continue avec ce qui marche encore, et il le dit. Au pire, la dernière bonne édition reste en ligne avec sa date. Il publie moins plutôt que faux.

**État au 2 janvier 2027.** Le site n'est pas encore ouvert. Pour chaque panne, « Construit » veut dire : vu dans le code du dépôt. « À construire » veut dire : décidé, mais pas encore fait. Une phrase « Seul pendant un an » n'est vraie que quand tout ce qui est « à construire » au-dessus d'elle existe.

## En un tableau

| Ce qui arrive | Ce que voit le visiteur au bout d'un an | Le site survit seul |
|---|---|---|
| [Une clé expire](#1-une-clé-expire) | Rien, si aucune clé n'a de date de fin | Oui |
| [GitHub coupe les départs](#2-github-coupe-les-départs-après-60-jours-calmes) | Rien | Oui |
| [Une machine, une action ou une version disparaît](#3-une-machine-une-action-ou-une-version-de-node-disparaît) | Rien | Oui, tant que GitHub fait tourner des conteneurs |
| [Un modèle disparaît](#4-le-modèle-de-traduction-ou-de-tri-disparaît) | Rien | Oui |
| [Des flux meurent](#5-des-flux-meurent-en-silence) | Moins de médias pour quelques pays, et c'est écrit | Oui |
| [GDELT s'arrête](#6-gdelt-sarrête-ou-change) | Beaucoup moins de pays, et c'est écrit | Oui, en plus petit |
| [Le dépôt gonfle](#7-le-dépôt-gonfle) | Rien | Oui |
| [Une faille dans une dépendance](#8-une-faille-dans-une-dépendance) | Rien | Oui |
| [Un quota s'approche](#9-un-quota-sapproche) | Des mises à jour plus rares | Oui |
| [Un pays ou une loi change](#10-un-pays-change-de-nom-une-loi-change-une-liste) | Un nom en retard, quelques jours | En partie |
| [Le domaine n'est pas renouvelé](#11-le-domaine-nest-pas-renouvelé) | Plus de site | Non |
| [Plus rien ne se met à jour](#12-plus-rien-ne-se-met-à-jour) | La dernière édition, avec sa date, sans titre | Oui, figé |
| [Une lettre reste sans réponse](#13-une-lettre-reste-sans-réponse) | Rien | Non |

## 1. Une clé expire

- **La parade** : aucune clé avec une date de fin dans ce qui tourne. S'il en reste une, elle a un remplaçant automatique, ou elle disparaît.
- **Construit**, hors du dépôt : le robot GitHub ne garde aucun jeton long. Il en fabrique un d'une heure. La clé privée qui les fabrique [n'expire pas](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps).
- **Construit** : la clé de publication, sans date de fin, rangée dans l'environnement `publication` de GitHub, que seule la branche `main` peut lire.
- **Seul pendant un an** : rien ne change. Si une clé est quand même refusée, la publication échoue, un e-mail part, et l'édition en ligne reste. Le site suit alors la panne [12](#12-plus-rien-ne-se-met-à-jour).

## 2. GitHub coupe les départs après 60 jours calmes

Dans un dépôt public, GitHub [arrête les départs planifiés](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) après 60 jours sans activité. Il peut aussi en retarder ou en sauter.

- **La parade** : la publication laisse une trace dans le dépôt chaque semaine au moins. Un réveil planifié chez Cloudflare relance ce que GitHub a oublié. Chacun surveille l'autre.
- **Construit** : le départ planifié (`.github/workflows/edition.yml`), la branche des comptages réécrite à chaque mise à jour, l'horloge (`horloge/horloge.mjs`), qui rallume les départs, relance une mise à jour manquée ou ratée, et laisse en paix ce qui est coupé à la main, et la veille (`chaine/veille.py`), qui prévient si l'horloge se tait un jour entier.
- **Prouvé aussi** : l'horloge, chez l'hébergeur, a lancé elle-même plusieurs mises à jour le 2 janvier 2027, et son e-mail d'alerte est parti le même jour.
- **Seul pendant un an** : la trace de chaque semaine suffit, rien ne s'arrête. Un départ sauté est rattrapé par le réveil. Si le réveil meurt, GitHub continue, avec des retards, et prévient.

## 3. Une machine, une action ou une version de Node disparaît

- **La parade** : la chaîne vit dans une image de conteneur à nous, figée par son empreinte. Aucune action tierce hors du strict nécessaire.
- **Construit** : chaque action est figée par son empreinte, la version de Node est écrite en entier, et la machine est nommée (`ubuntu-24.04`), pas « la dernière ».
- **Construit aussi** : l'image de conteneur (`machine/Dockerfile`) et sa fabrication (`.github/workflows/machine.yml`).
- **Construit aussi** : toute la mise à jour, publication comprise, tourne dans cette image.
- **Seul pendant un an** : l'image garde les mêmes outils, donc le même résultat. Le nom de la machine qui la lance finira par disparaître. Ce jour-là, la chaîne s'arrête et le site suit la panne [12](#12-plus-rien-ne-se-met-à-jour), sauf si un second nom de machine est prévu en secours.

## 4. Le modèle de traduction ou de tri disparaît

- **La parade** : une copie figée chez nous, avec une empreinte par fichier.
- **Construit** : les modèles tournent sur la machine elle-même, sans service ni clé, et sans rien télécharger pendant le travail. `chaine/tri/figer.py` écrit le second juge dans un dossier, avec l'empreinte de chaque fichier. Un titre dont la traduction n'est pas sûre n'est pas montré.
- **Construit aussi** : `chaine/modeles.py` prend chaque modèle à son adresse d'origine, à une version figée, puis notre copie si l'origine ne répond pas ; un fichier dont l'empreinte n'est pas la bonne est effacé.
- **En ligne** : cette copie, contrôleur compris, jointe à la version « modeles-1 » du dépôt, en morceaux de moins de deux gigaoctets.
- **Seul pendant un an** : rien ne change, même si l'auteur d'un modèle le retire. Si la copie elle-même manque, les titres déjà écrits dans la langue du lecteur restent montrables. Les autres attendent, et la page le dit.

## 5. Des flux meurent en silence

- **La parade** : un « médecin des flux », chaque semaine. Il cherche la nouvelle adresse, puise dans une liste de réserve et refait le registre.
- **Construit** : un flux fermé, piégé ou illisible n'arrête pas les autres. Le journal de la chaîne compte les flux muets. Un pays sans média lu est dit tel quel : « nous ne lisons aucun journal de ce pays ».
- **Construit aussi** : le médecin des flux (`chaine/collecte/medecin.py`). Un flux muet depuis une semaine est cherché de nouveau sur la page d'accueil du même journal. Il n'y a pas de liste de réserve : tous les flux permis servent déjà, et GDELT lit une bonne part des mêmes journaux.
- **Seul pendant un an** : le nombre de flux baisse un peu. Le médecin en remplace une partie. Il ne peut pas accepter à notre place les conditions d'un nouveau journal : dans le doute, il ne l'inscrit pas.

## 6. GDELT s'arrête ou change

GDELT donne la plupart des articles. Sans lui, beaucoup de pays se taisent.

- **La parade** : les flux prennent le relais, et un contrôle de format empêche de publier n'importe quoi.
- **Construit** : dans `chaine/collecte/gal.py`, plus de la moitié des lignes illisibles arrête la lecture, moins d'un dixième des fichiers aussi. Entre un dixième et la moitié, la lecture continue et se dit partielle. L'édition porte l'état de chaque source : `ok`, `partiel` ou `absent`.
- **Construit aussi** : la suite de la chaîne avec les seuls flux, et la phrase affichée au lecteur. **À prouver** : une mise à jour entière sans GDELT.
- **Seul pendant un an** : le site continue avec les flux des journaux. Beaucoup de pays n'ont alors plus assez de médias lus, et leur page le dit. Les comparaisons avec le passé se taisent, car les volumes ne se comparent plus.

## 7. Le dépôt gonfle

- **La parade** : huit jours de titres, puis rien. Les comptages gardés 400 jours, puis réduits à un fichier par mois. Une branche de données sans aucun titre, à un seul commit, remplacée à chaque fois.
- **Construit** : `chaine/edition/editer.py` efface tout article de plus de vingt-quatre heures. Le dossier des données de travail est exclu du dépôt.
- **Construit aussi** : l'artefact des titres, chiffré et effacé au bout de trois jours ; la version de sommeil, le même site sans ses titres, déposée deux fois par jour et mise en ligne par l'horloge après six jours sans édition ; `chaine/edition/menage.py`, qui réduit à un fichier par mois les comptages de plus de 400 jours ; la branche des comptages, à un seul commit (`scripts/donnees.sh`).
- **Seul pendant un an** : la taille reste à peu près la même, puisque chaque jour nouveau chasse un jour ancien.

## 8. Une faille dans une dépendance

- **La parade** : très peu de dépendances. Les correctifs sont proposés seuls, sept jours après leur sortie, avec le résultat de tous les essais. Une personne les fusionne.
- **Construit** : aucune dépendance Node. La lecture d'Internet n'utilise que la bibliothèque standard de Python. Dependabot propose les mises à jour chaque semaine, sept jours après leur sortie. Aucun code n'est exécuté chez l'hébergeur.
- **Figés** : les bibliothèques de Python et le programme qui fait tourner les modèles, dans l'image de la machine. Ils ne changent que si on la refait.
- **Attend une personne** : la fusion de ces propositions. Aucune ne s'applique seule.
- **Seul pendant un an** : les versions figées continuent de servir. Les propositions s'accumulent, sans rien casser, jusqu'au contrôle de chaque année. Le site publié, lui, n'est qu'un dossier de fichiers : une faille de la chaîne ne s'y exécute pas.

## 9. Un quota s'approche

- **La parade** : un compteur lu chaque jour, et une version plus sobre quand le site atteint 60 % de sa part. Moins de mises à jour, moins de fichiers, jamais 100 %.
- **Construit** : `scripts/publier.mjs` refuse un dossier de plus de 20 000 fichiers et un fichier de plus de 25 Mio. Il n'y a aucun calcul à la visite.
- **Construit aussi** : `chaine/compteurs.py`, lu après chaque mise à jour, et la version sobre, une mise à jour sur deux (`chaine/edition/horaire.py`).
- **Seul pendant un an** : le site passe de lui-même à des mises à jour plus rares, puis revient à son rythme. Les autres projets du propriétaire ne sont pas gênés.

## 10. Un pays change de nom, une loi change une liste

- **La parade** : les listes officielles relues par un robot : les médias interdits et les dates de vote chaque semaine, les noms de pays chaque mois. Après une dissolution, un vote peut avoir lieu au bout de vingt jours : une lecture par mois ne suffit pas.
- **Construit** : les listes, chacune avec sa source et sa date de lecture (`referentiel/pays.json`, `referentiel/exclus.json`, `referentiel/elections-france.json`).
- **Construit aussi** : le robot qui les relit chaque semaine (`chaine/listes.py`). Il range ce qu'il trouve dans la branche des comptages.
- **Construit aussi** : le robot des dossiers (`chaine/dossiers.py`). Il relit chaque semaine, chez Wikidata, les noms de chaque pays et ses dirigeants en fonction. Un nouveau dirigeant attend une deuxième lecture, un jour plus tard au moins ; un nouveau nom, six jours. Le dossier rafraîchi ne sert que si aucun titre d'aucun examen n'est moins bien jugé. Sinon, l'ancien reste, le fichier dit pourquoi, et la question se repose chaque semaine. Un nom ajouté que Wikidata retire s'en va de lui-même.
- **Seul pendant un an** : un nom de pays change avec un peu de retard, un dirigeant en huit à dix jours d'habitude, plus tard si sa fiche Wikidata ne le nomme pas encore dans huit langues ou si l'examen refuse. En attendant, les titres qui nomment aussi le pays sont reconnus comme d'habitude. Un média ajouté à la liste interdite est écarté si son nom correspond sans doute possible à un média du registre. S'il y a un doute, le média sort quand même, en attendant une réponse. Une élection décidée tard, après une dissolution par exemple, est couverte par une sécurité : si les mots « élection » et « France » montent d'un coup un dimanche, le silence s'applique jusqu'à 20 heures.
- **Ce qui reste fragile** : une loi nouvelle qui demande autre chose qu'une liste. Aucun robot ne la verra.

## 11. Le domaine n'est pas renouvelé

C'est la seule panne qui fait disparaître le site.

- **La parade** : le renouvellement automatique, vérifié, et une alerte 20 jours avant la fin si la date n'a pas avancé.
- **Fait** : le renouvellement automatique est actif. L'échéance est le 31 décembre 2027.
- **Construit** : l'alerte (`chaine/veille.py`), qui lit la date de fin dans le registre public des noms de domaine.
- **Ce que fait Cloudflare** : il [essaie de renouveler](https://developers.cloudflare.com/registrar/account-options/renew-domains/) environ 30 jours avant la fin, puis recommence jusqu'à la veille. Si le paiement échoue, il ne garantit rien. Un délai de rachat de 30 jours suit.
- **Seul pendant un an** : tout va bien si la carte de paiement est encore valable. Sinon, le site s'éteint. Aucun robot ne peut payer. La seule vraie parade est de vérifier la carte une fois par an, ou de payer plusieurs années d'avance.

## 12. Plus rien ne se met à jour

C'est le cas limite : la chaîne est arrêtée, pour une raison que personne n'a prévue.

- **Ce qui marche encore** : le site est un dossier de fichiers. Il reste en ligne, avec la date de sa dernière édition, tant que le compte de l'hébergeur et le domaine existent.
- **Construit** : `site/lire.mjs` refuse une édition abîmée, et la page d'avant reste en ligne. Un titre en silence électoral porte ses heures, pour que la page le cache seule.
- **Construit aussi** : une page en retard le dit, même sans nouvelle mise à jour. Les titres s'effacent en huit jours au plus, de deux façons : la page les cache seule à partir du sixième jour, et l'horloge met en ligne le même site sans ses titres, ce qui marche aussi sans JavaScript.
- **Seul pendant un an** : le visiteur voit la dernière date, les pages qui expliquent et les comptages. Il ne voit plus aucun titre.

## 13. Une lettre reste sans réponse

La machine sait appliquer le refus d'un journal. Elle ne sait pas répondre à une personne.

| Demande | Délai de la loi | Ce que fait la machine |
|---|---|---|
| Un journal qui refuse notre robot dans son `robots.txt` | Aucun ; nous promettons 24 heures | Le retire seule, d'où que viennent ses titres (`chaine/collecte/refus.py`) |
| Un droit de réponse | Trois jours | Rien |
| Le retrait d'un nom | Un mois | Le titre part seul après huit jours |
| Une question d'un éditeur de presse | Trente jours | Rien |

- **Ce que nous acceptons** : pendant une longue absence, ces trois délais ne sont pas tenus. L'effacement au bout de huit jours limite le dommage. Il n'efface pas l'obligation.
- **Une parade simple** : avant une longue absence, tout arrêter proprement ([urgence, geste 6](urgence.md#6-tout-arrêter)).

## Ce qui prévient

Un e-mail part seulement si quelque chose casse et que la machine n'arrive pas à se réparer. Jamais deux fois pour la même chose. Il dit ce qui se passe, ce que voient les visiteurs, et ce qui arrivera si personne ne fait rien.

L'horloge écrit quand le site a neuf heures de retard. La veille écrit quand l'horloge, le site ou le domaine ont un souci. Chacune a son propre envoi : si l'une meurt, l'autre parle. Les deux envois ont été essayés pour de vrai le 2 janvier 2027.
