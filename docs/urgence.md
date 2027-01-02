# En cas d'urgence

Pour quelqu'un qui n'a jamais ouvert ce dépôt. Chaque geste dit quand s'en servir, quoi faire et comment vérifier.

**En cas d'hésitation : [tout arrêter](#6-tout-arrêter).** Rien n'est perdu, et tout se relance.

**État au 2 janvier 2027.** Le site n'est pas encore ouvert. Chaque geste s'essaie une fois avant l'ouverture ; la date de l'essai s'écrit dans [le tableau de la fin](#après-chaque-urgence).

| Que se passe-t-il ? | Geste | Délai |
|---|---|---|
| Un journal ne veut plus figurer | [1. Retirer un média](#1-retirer-un-média) | 24 heures |
| Une personne demande le retrait, ou un titre est faux | [2. Retirer un titre](#2-retirer-un-titre) | Tout de suite |
| Un éditeur de presse pose des questions | [1 bis. Répondre à un éditeur](#1-bis-répondre-à-un-éditeur) | Trente jours au plus |
| Une personne nommée veut répondre à un titre | [2 bis. Publier une réponse](#2-bis-publier-une-réponse) | Trois jours au plus |
| La dernière mise à jour est fausse ou cassée | [3. Revenir à l'édition précédente](#3-revenir-à-lédition-précédente) | Tout de suite |
| Une clé a été vue par quelqu'un | [4. Changer une clé](#4-changer-une-clé) | Tout de suite |
| L'hébergeur ferme ou refuse le site | [5. Déménager](#5-déménager-chez-un-autre-hébergeur) | Quelques jours |
| On ne comprend pas ce qui se passe, ou une lettre d'avocat arrive | [6. Tout arrêter](#6-tout-arrêter) | Tout de suite |

## Ce qu'il faut avoir

- Un accès au compte GitHub qui gère `195-eyes/195-eyes`.
- Un accès au compte Cloudflare qui porte le site et le domaine `195-eyes.com`.
- Un accès à la boîte qui reçoit `contact@195-eyes.com`.

Les gestes 3, 4 et 6 se font dans un navigateur, sans rien installer. Les menus sont en anglais, comme sur les sites concernés.

---

## 1. Retirer un média

**Quand.** Un journal le demande, une nouvelle liste officielle l'interdit, ou un site se révèle faux.

**Si c'est le journal qui demande**, il peut le faire seul. Il écrit deux lignes dans son `robots.txt`, comme l'explique [la page /robot](https://195-eyes.com/robot). La machine relit ce fichier chaque jour et retire le journal seule (`chaine/collecte/refus.py`). Il n'y a rien à faire, sauf s'il est pressé.

**À la main**

1. Noter le nom de domaine du média, sans `www` : par exemple `journal-exemple.test`.
2. Dans le dépôt, sur une nouvelle branche, ouvrir `referentiel/exclus.json`. Dans la liste `sites`, copier une ligne voisine et y mettre le domaine, le motif et la source. Les adresses qui en dépendent, comme `fr.journal-exemple.test`, partent avec lui.
3. Ouvrir `referentiel/flux.json` et retirer la ligne de ce domaine, s'il y en a une.
4. Ouvrir `chaine/referentiel/medias.py`, chercher `REFUS`, et y ajouter le même domaine. Sans cette étape, le média reviendrait le jour où la liste sera refabriquée.
5. Ouvrir une demande de modification, attendre les contrôles verts, fusionner.
6. Lancer une mise à jour : onglet **Actions**, travail **Édition**, bouton **Run workflow**.

**Vérifier.** Chercher le nom du média sur le site : aucun titre. Répondre au journal en une phrase.

---

## 1 bis. Répondre à un éditeur

**Quand.** Un éditeur de presse demande comment le site se sert de ses publications. La loi donne trente jours ([le droit, point 1](juridique.md#1-les-titres-les-liens-et-le-droit-des-éditeurs-de-presse)). Mieux vaut répondre dans la semaine.

1. Noter le jour où le message est arrivé, et le jour limite : trente jours après.
2. Lui dire ce que fait le site : il lit l'adresse, le titre et, quand il existe, un court résumé, qui sert au tri et à la traduction ; ce résumé n'est ni montré ni gardé ; il montre le titre, sa traduction automatique, le nom du journal et un lien, huit jours au plus ; il n'ouvre pas l'article ; il ne gagne pas d'argent.
3. Lui dire ce que le site publie comme nombres : des comptes par pays, sur la page du pays et la page « Données ». Aucun compte par journal n'est publié. S'il en demande un, le dire simplement, et compter à la main les titres de son journal encore sur le site.
4. Lui dire comment partir : les deux lignes de [la page /robot](https://195-eyes.com/robot), ou un simple oui par retour de courrier, puis le [geste 1](#1-retirer-un-média).
5. S'il parle d'argent, d'un contrat ou d'un avocat : ne rien promettre, retirer le journal, et demander conseil avant de répondre sur ce point.

Le courrier reçu s'efface un an après la fin de l'échange. Une fois par an, chercher dans la boîte les messages plus vieux et les supprimer.

---

## 2. Retirer un titre

**Quand.** Une personne nommée le demande, une traduction dit le contraire de l'original, ou un titre n'aurait pas dû passer.

**La règle.** Dans le doute, on retire d'abord, on discute ensuite. Un titre part seul au bout de huit jours, mais la loi ne permet pas toujours d'attendre : un mois pour des données personnelles, trois jours pour un droit de réponse ([le droit, points 4 et 5](juridique.md)).

1. Demander le titre visé, si la personne ne l'a pas donné, et le retrouver sur le site.
2. Retrouver l'identifiant du titre : clic droit sur le titre, puis **Inspecter**. Un peu au-dessus, la ligne `<article class="titre" data-titre="…">` donne dix-huit signes.
3. Sur GitHub, ouvrir `referentiel/retraits.json`, et ajouter dans `titres` la ligne `"les dix-huit signes": "la date du jour"`, comme `"2027-01-31"`. Ne jamais y écrire le titre ni le nom de la personne : le dépôt est public, et il garde tout.
4. Ouvrir une demande de modification, attendre les contrôles verts, fusionner.
5. Onglet **Actions**, travail **Édition**, bouton **Run workflow**. Attendre qu'il soit vert.

Avec ce dépôt et Python sur un poste, les étapes 2 et 3 se font d'un coup : `python scripts/retirer.py <adresse de l'article>`.

**Si c'est trop long** : revenir à une édition où le titre n'est pas ([geste 3](#3-revenir-à-lédition-précédente)), ou tout arrêter ([geste 6](#6-tout-arrêter)).

**Vérifier.** Ouvrir la page dans les six langues, la page du pays, la recherche et le flux RSS. Regarder encore après la mise à jour suivante : le titre ne doit pas revenir.

**Répondre à la personne**, même en deux lignes : « Le titre est retiré depuis telle heure. » Ne rien écrire de cette demande dans le dépôt.

---

## 2 bis. Publier une réponse

**Quand.** Une personne nommée dans un titre demande qu'on publie sa réponse. La loi donne trois jours, et cinquante lignes au plus. La réponse se publie même si le titre a déjà quitté le site : elle est alors sur la page « Mentions légales ».

1. Prendre l'adresse de l'article visé, et le texte de la personne, sans y toucher.
2. Sur GitHub : **Settings**, puis **Environments**, puis **publication**. Sous **Environment secrets**, créer ou remplacer `REPONSES`. Sa valeur, avec une ligne par réponse en cours :

   ```json
   {"reponses": [{"u": "https://journal-exemple.test/article", "du": "2027-01-31", "au": "2027-02-08", "l": "fr", "texte": "Premier paragraphe.\nSecond paragraphe."}]}
   ```

   `l` est la langue de la réponse. Le texte passe par un secret, et non par le dépôt, pour pouvoir être effacé un jour.
3. Lancer une mise à jour : onglet **Actions**, travail **Édition**, bouton **Run workflow**. Si la réponse est mal écrite ou trop longue, le travail devient rouge et le dit.

**Vérifier.** La page « Mentions légales », puis le titre lui-même s'il est encore là.

---

## 3. Revenir à l'édition précédente

**Quand.** La dernière mise à jour montre des choses fausses, ou une page est cassée.

**D'abord, couper la suite.** Sinon, la prochaine mise à jour remplacera l'édition remise en place, trois heures plus tard au plus.

1. Couper le travail qui publie : étapes 1 à 4 du [geste 6](#6-tout-arrêter).
2. Aller sur <https://dash.cloudflare.com>, puis **Workers & Pages**.
3. Choisir le Worker `195-eyes`. Ne toucher à aucun autre.
4. Ouvrir **Deployments**.
5. À côté de la version voulue, cliquer sur les trois points, puis sur **Rollback**. Confirmer.

Cloudflare garde les cent dernières versions, et peut effacer celles de plus de trente jours ([sa documentation](https://developers.cloudflare.com/workers/versions-and-deployments/rollbacks/)).

**Vérifier.** Ouvrir le site dans une fenêtre privée et lire l'heure de l'édition. Elle doit être celle d'avant. Pendant une minute environ, les deux éditions peuvent encore s'afficher tour à tour.

**Attention.** Une ancienne édition peut remontrer un titre retiré depuis. Un week-end d'élection, elle peut aussi montrer ce que le silence électoral interdit. Dans ces deux cas, préférer le [geste 6](#6-tout-arrêter).

**Ensuite.** Corriger la cause, puis rallumer le travail au même endroit, avec **Enable workflow**.

---

## 4. Changer une clé

**Quand.** Une clé a été affichée, envoyée ou collée quelque part. Dans le doute, la changer. Effacer le message ne suffit pas.

**Ne jamais** écrire une clé dans le dépôt, un e-mail, une discussion ou une capture d'écran.

### La clé qui publie (Cloudflare)

Une clé d'utilisateur se change en deux clics, et l'ancienne meurt aussitôt ([documentation](https://developers.cloudflare.com/fundamentals/api/how-to/roll-token/)) :

1. Sur <https://dash.cloudflare.com>, ouvrir **My Profile**, puis **API Tokens**.
2. À côté de la clé, cliquer sur les trois points, puis **Roll**, puis **Confirm**.
3. Copier la nouvelle valeur. Elle ne s'affiche qu'une fois.

Une clé de compte se trouve ailleurs : **Manage account**, puis **Account API tokens** ([documentation](https://developers.cloudflare.com/fundamentals/api/get-started/account-owned-tokens/)). Celle du site s'appelle « 195 Eyes robot ». La documentation ne dit pas si **Roll** existe là. S'il n'y est pas : en créer une nouvelle avec les mêmes droits, la donner à GitHub et à l'horloge, vérifier une mise à jour, puis supprimer l'ancienne. Si la clé a été vue, supprimer l'ancienne d'abord : le site reste en ligne, seules les mises à jour attendent.

Elle sert à publier `195-eyes` et `195-eyes-essai`. L'essai fait le jour où elle a été rangée l'a montré : elle ne lit ni les réglages d'un autre projet, ni les adresses du domaine, ni les autres clés.

Puis la donner à GitHub :

4. Sur <https://github.com/195-eyes/195-eyes>, ouvrir **Settings**, puis **Environments**, puis **publication**.
5. Sous **Environment secrets**, remplacer `CLOUDFLARE_CLE`. L'horloge a la même clé, sous le nom `CLE_SITE` : chez Cloudflare, Worker `195-eyes-horloge`, **Settings**, **Variables and Secrets**.
6. Lancer une mise à jour et vérifier qu'elle est verte.

### La clé qui écrit les alertes (Cloudflare)

Elle s'appelle « 195 Eyes alertes ». Elle a deux droits, et deux seulement : **Email Sending, Write** et **Account Analytics, Read**. Elle sert à envoyer un e-mail à une adresse vérifiée du compte, et à lire des compteurs. Ce n'est pas une clé de compte : elle se trouve sous **My Profile**, puis **API Tokens**. Là, **Roll** la change. Elle se range dans GitHub au même endroit que la précédente, sous le nom `CLOUDFLARE_CLE_ALERTES`. Pour vérifier : onglet **Actions**, **Essai de l'alerte**, **Run workflow**. Un message marqué « Essai » doit arriver, un seul.

### La clé du robot GitHub

1. Sur GitHub, cliquer sur la photo du compte, puis **Your organizations**, puis **Settings** à côté de `195-eyes`.
2. À gauche, **Developer settings**, puis **GitHub Apps**. À côté du robot, **Edit**.
3. Ouvrir **Credentials**, puis **Key pairs**. Cliquer sur **New key** : un fichier se télécharge.
4. Ranger ce fichier à la place de l'ancien. Il y a deux robots. « 195 Eyes Clock » relance les mises à jour : sa clé va dans le secret `CLE_APPLICATION` du Worker `195-eyes-horloge`, au format PKCS#8. GitHub donne un autre format, à changer d'abord, sur un poste sûr : `openssl pkcs8 -topk8 -nocrypt -in ancien.pem -out nouveau.pem`. L'autre écrit dans le dépôt depuis le poste du propriétaire : sa clé reste sur ce poste, dans le dossier protégé des clés, et nulle part ailleurs.
5. Vérifier que le robot répond, puis revenir sur **Key pairs** et cliquer sur **Delete** à côté de l'ancienne clé.

GitHub exige de créer la nouvelle avant de supprimer la dernière ([documentation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps)).

### Après, toujours

- Regarder ce que l'ancienne clé a pu faire : chez Cloudflare, la liste **Deployments** du Worker ; sur GitHub, l'onglet **Actions** et les derniers commits.
- Si des données de personnes ont fui, par exemple des e-mails reçus, une déclaration à la CNIL peut être due sous 72 heures ([le droit, point 5](juridique.md#5-les-données-personnelles)).

---

## 5. Déménager chez un autre hébergeur

Le site est un dossier de fichiers. Il marche chez tout hébergeur de fichiers, à quelques réglages près.

**Avant de bouger**

1. Récupérer le dossier du site. Il se construit à chaque mise à jour, dans le travail « Construire et publier » de `.github/workflows/edition.yml` : `node site/construire.mjs travail/edition sortie --comptages donnees/comptages` l'écrit dans `sortie`. Il contient des titres : il ne se dépose jamais dans un endroit public. Le plus simple est donc d'envoyer `sortie` au nouvel hébergeur depuis ce même travail, à la place de `scripts/publier.mjs`.
2. Choisir un hébergeur qui accepte des fichiers simples, le https sur un nom de domaine à soi et des en-têtes de réponse réglables.
3. Lire ses règles sur les données personnelles et relever son nom, son adresse et son téléphone.

**Installer**

4. Envoyer le dossier.
5. Recopier les réglages du fichier `_headers`. Ce fichier est propre à Cloudflare : ailleurs, les mêmes en-têtes se règlent autrement. Sans eux, le site perd ses protections.
6. Régler trois choses de plus : une adresse sans `.html` ouvre bien la page ; une page absente montre `404.html` avec le code 404 ; le site répond en https, et `http://` y renvoie.
7. Essayer à l'adresse provisoire du nouvel hébergeur, dans les six langues.

**Changer l'adresse**

8. Chez Cloudflare, ouvrir la zone `195-eyes.com`, puis **DNS**. Remplacer l'enregistrement du site par celui que donne le nouvel hébergeur. Ne pas toucher à ceux du courrier (MX, SPF, DKIM, DMARC).
9. Attendre quelques heures, puis vérifier depuis un téléphone sans Wi-Fi.

**Le domaine peut rester chez Cloudflare**, mais il doit alors [garder ses serveurs de noms](https://developers.cloudflare.com/registrar/get-started/register-domain/). Pour le faire partir aussi, il faut [le transférer](https://developers.cloudflare.com/registrar/account-options/transfer-out-from-cloudflare/) : le déverrouiller, puis donner un code au nouveau bureau d'enregistrement. C'est impossible dans les soixante jours qui suivent l'achat, un autre transfert ou un changement de titulaire. Avant un transfert, couper [DNSSEC](https://developers.cloudflare.com/dns/dnssec/) et attendre au moins un jour : une ancienne signature rendrait le site et le courrier injoignables. Le remettre ensuite chez le nouveau bureau.

**Mettre à jour**

10. Les mentions légales et la page « Confidentialité » dans les six langues : nouvel hébergeur, son adresse, son pays.
11. Le [registre des traitements](juridique.md#5-les-données-personnelles).
12. L'étape de publication : `scripts/publier.mjs` ne parle qu'à Cloudflare.

---

## 6. Tout arrêter

**Quand.** On ne comprend pas ce qui se passe, une autorité ou un avocat écrit, ou une longue absence commence.

### Arrêter les mises à jour

1. Ouvrir <https://github.com/195-eyes/195-eyes/actions>.
2. À gauche, cliquer sur le travail **Édition**.
3. En haut à droite, cliquer sur les trois points.
4. Cliquer sur **Disable workflow** ([documentation](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows)).
5. Si une mise à jour est en train de tourner, l'ouvrir et cliquer sur **Cancel workflow**.

L'horloge (le Worker `195-eyes-horloge`) voit que le travail est coupé à la main, et ne le rallume pas. Elle reste utile : au bout de six jours sans mise à jour, elle efface les titres du site.

Le site reste en ligne, avec la date de sa dernière édition.

### Retirer le site d'Internet

À faire en plus, si le contenu lui-même pose un problème.

7. Sur <https://dash.cloudflare.com>, ouvrir **Workers & Pages**, puis le Worker du site.
8. Ouvrir **Settings**, puis **Domains & Routes**. Retirer `195-eyes.com`. Le domaine ne mène alors plus au site. Le certificat reste, [sans gêner](https://developers.cloudflare.com/workers/configuration/routing/custom-domains/). Ne toucher à aucun enregistrement du courrier.

Ne supprimer ni le Worker, ni la zone, ni le dépôt : ils servent à relancer.

**Vérifier.** Ouvrir `https://195-eyes.com` dans une fenêtre privée : le site ne répond plus. Le courrier de `contact@195-eyes.com` doit continuer à arriver : s'envoyer un message pour le savoir.

### Relancer

Remettre le domaine au même endroit (**Add**, puis **Custom Domain**), puis rallumer le travail GitHub avec **Enable workflow**.

---

## Après chaque urgence

Écrire en cinq lignes, hors du dépôt si une personne est concernée : ce qui s'est passé, ce que les visiteurs ont vu, l'heure du geste, ce qui l'a causé, ce qui l'empêchera de revenir.

| Geste | Dernier essai |
|---|---|
| 1. Retirer un média | 2 janvier 2027, en local, sur une vraie journée : 204 articles du média avant, aucun après, aucun autre média touché. Pas essayé en ligne, pour ne pas inscrire sans raison un vrai journal dans une liste publique d'exclus |
| 1 bis. Répondre à un éditeur | Jamais |
| 2. Retirer un titre | Jamais |
| 2 bis. Publier une réponse | Jamais |
| 3. Revenir à l'édition précédente | 2 janvier 2027, à l'adresse d'essai, aller et retour. Fait par l'interface de programmation de Cloudflare, pas par ses menus |
| 4. Changer une clé | 2 janvier 2027, pour la clé des alertes : valeur changée, rangée dans GitHub, active. Fait par l'interface de programmation, pas par les menus. Les deux autres clés n'ont pas été changées |
| 5. Déménager | Jamais en entier. À chaque contrôle, le dossier du site est servi et parcouru par un autre serveur que celui de Cloudflare |
| 6. Tout arrêter | 2 janvier 2027, à l'adresse d'essai : mises à jour coupées puis rallumées, adresse retirée puis remise. Retirée en moins de trente secondes, revenue en vingt ; le courrier n'a pas bougé. Fait par les interfaces de programmation, pas par les menus |
