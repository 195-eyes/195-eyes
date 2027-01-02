# Les quotas de 195 Eyes

Ce que le site consomme chez les services gratuits dont il se sert, et ce qui l'empêche d'en consommer trop. Chiffres du 31 décembre 2026. Les autres projets du propriétaire partagent certains de ces comptes : la règle est de prendre au plus 15 % d'un quota partagé, jamais plus de la moitié.

## Cloudflare : le site servi

| Quota | Limite | Ce que prend 195 Eyes | Le compteur |
|---|---|---|---|
| Fichiers statiques servis | sans limite | tout le trafic du site | aucun besoin |
| Fichiers par version | 20 000 | moins de 12 000 | `scripts/publier.mjs` refuse au-delà |
| Taille d'un fichier | 25 Mio | moins de 1 Mio | `scripts/publier.mjs` |
| Appels calculés, partagés | 100 000 par jour | moins de 100 : l'horloge seule. Une page n'en fait jamais | `chaine/compteurs.py` |
| Réveils planifiés, partagés | 5 | 1 | relu à chaque publication |

Chez les offres de cet hébergeur, dépasser les appels calculés arrête les programmes jusqu'au lendemain, pas les fichiers statiques : le site resterait ouvert.

## GitHub : la fabrique

Le dépôt est public : ses machines ordinaires sont gratuites, sans compter dans les minutes des dépôts privés. Rien n'est donc partagé avec les autres projets, sauf une chose : la bonne réputation du compte. D'où un plafond que nous nous donnons nous-mêmes.

| Étape d'une mise à jour | Machines | Minutes chacune | Total par jour (8 mises à jour) |
|---|---|---|---|
| Lire GDELT, les flux et les refus | 1 | 8 à 15 | 2 h au plus |
| Le second juge | 4 | 3 à 4 | 2 h |
| Éditer | 1 | 2 | 15 min |
| Le troisième juge et la traduction, sur ARM | 6 | 15, préparation comprise | 12 h |
| Assembler, construire, publier, relire | 1 | 5 | 40 min |
| Le contrôle d'un septième des pays, sur ARM, une fois par jour | 1 | 15, à mesurer | 15 min |

Soit **environ 17 heures de machine par jour**. Durées lues le 2 janvier 2027 sur une vraie mise à jour (53247414216), sauf la publication, estimée.

- **Le plafond de la traduction** : douze heures de machine par jour, six machines, quinze minutes par mise à jour. Une machine qui traîne est arrêtée au bout de dix-huit minutes, ce qui ferait quatorze heures et demie au pire. Mesuré sur une machine ARM : un vote du grand modèle prend de 5 à 9 secondes, celui du petit 1,2 seconde, et un titre traduit, contrôlé et relu dans cinq langues, environ 30 secondes. Le petit vote donc d'abord. Le grand tranche ce qui hésite, et relit chaque titre juste avant qu'il se montre. Les titres pas encore traduits se montrent dans leur langue, et le site le dit. Quand il y a plus de titres que de temps, chaque couple de pays reçoit d'abord un titre, puis un deuxième, puis un troisième.
- **Machines en même temps** : six au plus. GitHub en permet vingt à une organisation gratuite.
- **Artefacts** : chiffrés, gardés un jour ; l'état des titres, trois jours au plus.
- **Le dépôt** reste loin de 1 Go : la branche des comptages n'a qu'un seul commit, réécrit à chaque fois.
- **Départs planifiés** : GitHub les coupe après soixante jours sans activité. L'horloge de Cloudflare les rallume.

## Hugging Face : les modèles

Les machines de GitHub commencent vides. Le grand modèle pèse 7 Go et le petit 5,2 Go. Le grand est gardé dans le cache du dépôt (10 Go au plus), avec les consignes déjà lues par les deux modèles (environ un demi-gigaoctet, sans aucun titre) ; le petit et le second juge viennent de leur adresse d'origine, à une version figée et vérifiée par son empreinte. Si elle ne répond pas, notre copie prend le relais.

## Les journaux et GDELT

Une demande par seconde au plus à chaque site, un flux lu huit fois par jour, `robots.txt` relu avant chaque lecture.

## Quand un quota s'approche

`chaine/compteurs.py` lit les deux compteurs après chaque mise à jour : les heures de machine des dernières vingt-quatre heures (notre part : 48) et les appels calculés de nos programmes (notre part : 15 000 par jour). À 60 % d'une part, la version sobre : quatre mises à jour par jour au lieu de huit, donc moitié moins de traductions. Retour au rythme normal sous 50 %. Jamais 100 %. Un retard se voit sur le site ; il ne casse rien.
