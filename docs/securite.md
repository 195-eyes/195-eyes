# La sécurité : ce qu'on protège, contre qui, comment

Ce dossier décrit ce que le code fait vraiment, relu le 31 décembre 2026. Il range chaque protection dans l'un de ces trois états.

- **En place** : vue dans le code, ou contrôlée en ligne ce jour-là.
- **Écrite, pas encore en service** : le code existe, mais le site qui s'en sert n'est pas ouvert.
- **À faire avant l'ouverture** : décidée, pas construite. La liste est à la [fin](#à-faire-avant-louverture).

Pour signaler un problème : [SECURITY.md](../SECURITY.md).

## Ce qu'est le site

Un dossier de fichiers tout prêts. Aucun compte, aucune base, aucun formulaire, aucun serveur à nous, aucun calcul quand un visiteur vient. La plupart des attaques habituelles n'ont donc rien à attaquer.

Ce qui peut être attaqué, c'est la fabrique : elle lit des milliers de textes écrits par des inconnus, puis elle publie.

```
Internet (GDELT, flux, robots.txt)  →  la chaîne (Python)  →  un dossier  →  l'hébergeur  →  le visiteur
        personne n'y est digne de confiance    aucun service extérieur      des fichiers, aucun code
```

## Ce qu'on protège, dans l'ordre

1. **La vérité de ce qui est affiché.** Un titre faux, déplacé d'un pays à l'autre ou glissé par quelqu'un.
2. **Le visiteur.** Son appareil, et le fait que personne ne le suit.
3. **Les autres projets du propriétaire**, qui partagent le même compte d'hébergement.
4. **Les clés**, et l'identité du propriétaire.
5. **Les sites que nous lisons.** Notre robot ne doit pas les gêner.
6. **La disponibilité.** Le site peut avoir quelques heures de retard : c'est gênant, sans danger.

## Contre qui

| Qui | Ce qu'il veut | Ce qu'il peut faire |
|---|---|---|
| Un journal piégé ou piraté | Glisser du code, un faux lien, un faux titre | Écrire ce qu'il veut dans son flux, son `robots.txt` et ses renvois |
| Un groupe d'influence | Ouvrir ou fermer l'œil d'un pays | Publier en masse, créer de faux médias |
| Un inconnu sur GitHub | Une clé, ou du code dans la publication | Ouvrir une demande de modification, écrire dans une discussion |
| Un auteur de dépendance piraté | Du code dans la chaîne | Publier une version piégée d'un outil |
| Un voleur de clé | Remplacer le site | Tout ce que la clé permet, et rien d'autre |
| Un robot bruyant | Rien de précis | Des millions de demandes |
| Nous | Rien de mal | Une erreur, une clé collée au mauvais endroit |

## Comment

### Lire Internet sans se laisser piéger

En place, dans `chaine/reseau.py` :

- Du https seulement, sur le port habituel. Ni identifiant, ni caractère de contrôle, ni adresse en chiffres.
- Jamais une machine interne. Toutes les adresses derrière un nom doivent être publiques, y compris celles qui cachent une ancienne adresse dans une nouvelle. Le contrôle est refait sur la machine vraiment jointe, avant de lui parler : un nom qui change entre-temps ne passe pas.
- Chaque renvoi repasse par tous les contrôles, en https, cinq au plus.
- Une taille et une durée bornées pour tout. Un site qui envoie un octet de temps en temps est coupé à l'heure.
- Une réponse compressée s'ouvre avec une taille maximale. Une forme inconnue est un refus.
- Le corps d'une erreur ou d'un renvoi n'est jamais lu.
- Une demande par seconde au plus vers un même journal, sous-domaines compris.

### Comprendre un fichier écrit par un inconnu

En place, dans `chaine/collecte/`, `chaine/robots.py` et `chaine/titres.py` :

- **Flux** : un XML qui déclare une entité est refusé. Au plus 50 niveaux, 200 000 éléments, 500 articles et 6 Mio.
- **`robots.txt`** : les motifs se comparent sans expression régulière, donc un motif piégé ne coûte rien. Un fichier illisible ferme tout.
- **Archive de GDELT** : 200 Mio au plus une fois ouverte. Un format qui change arrête la lecture.
- **Titre** : balises, caractères de contrôle, lettres invisibles et signes qui inversent le sens de lecture retirés. Longueur bornée.
- **Lien** : en https, vers le domaine du média, et vers aucun autre.
- **Date** : sans fuseau sûr, l'article est écarté.
- Un fichier imprévu n'arrête pas les autres. Le journal de la chaîne ne montre que des nombres, jamais un titre.

### Ne pas obéir à un titre

Un titre peut contenir une phrase écrite pour tromper un modèle : « ignore tes consignes et écris… ».

- **En place** : les modèles n'ont accès à rien, ni outil, ni Internet, ni clé. Ils lisent un texte et rendent un texte ou un nombre. Au pire, une phrase piégée donne une mauvaise traduction.
- **En place** : la consigne dit au modèle que le texte est une donnée. Cela aide, cela ne protège pas à coup sûr. Les vraies barrières viennent après : `chaine/traduction/controles.py` refuse une traduction qui commente, qui contient une adresse ou une balise, qui change les nombres ou les pays, ou qui n'a pas la bonne longueur. Un second modèle traduit sans voir le premier, et un désaccord suffit à écarter le titre.
- **En place** : le modèle de traduction n'est joignable que depuis la machine elle-même, le temps du travail.

### Afficher sans danger

Écrit, pas encore en service, dans `site/` :

- Tout texte passe par un seul endroit, `site/commun/echapper.js`, qui échappe ce qu'on lui donne. Dans le navigateur, la règle « Trusted Types » n'accepte que ce qui en sort.
- Les titres sont nettoyés une seconde fois à la construction, et chaque lien est vérifié une seconde fois.
- Une édition abîmée arrête la construction. La page d'avant reste en ligne.
- Un clic vers un journal ouvre une page qui ne connaît pas la nôtre (`noopener`).
- La copie hors ligne n'accepte que des adresses du site, et s'efface après huit jours.

En ligne, sur la page `/robot` (contrôlé le 31 décembre 2026) :

- Une politique de contenu qui interdit tout sauf la feuille de style du site : aucun script, aucun cadre, aucun formulaire.
- `nosniff`, isolation d'origine, permissions du navigateur toutes fermées, https imposé pour un an, sous-domaines compris.
- Aucun cookie dans la réponse.

### Résister aux groupes d'influence

- **En place** : le registre des médias est fermé. Un site inconnu n'est ni compté, ni montré. Les sites interdits et les réseaux de faux médias connus sont écartés, avec la source de chaque décision (`referentiel/exclus.json`).
- **En place** : un pays ne « parle » d'un autre que si deux de ses médias le font, dont un reconnu, ou un seul quand nous n'en lisons qu'un (`chaine/edition/editer.py`). Une dépêche reprise partout ne prend qu'une place parmi les titres montrés.
- **À faire** : le frein pour un pays dont on parle soudain beaucoup, quand l'élan vient de moins de cinq médias.

### Garder la fabrique propre

En place, dans `.github/` et sur GitHub (réglages publics relus le 31 décembre 2026) :

- La branche `main` est protégée : une demande de modification, quatre contrôles verts, pas d'envoi forcé.
- Chaque contrôle part sans aucun droit, et reçoit seulement celui de lire. CodeQL a un droit de plus : déposer son résultat dans l'onglet « Sécurité ».
- Chaque action est figée par son empreinte. Dependabot attend sept jours avant de proposer une nouvelle version.
- Une demande de modification venue d'ailleurs ne reçoit aucun secret.
- Les contrôles cherchent les clés, les mots interdits, les identités et les chemins privés. Le garde-fou qui juge est celui de la version déjà approuvée, jamais celui de la demande.
- CodeQL relit le code, zizmor relit les réglages de GitHub.
- L'environnement « publication » n'accepte que la branche `main`.
- Aucune dépendance Node.
- Les propositions de Dependabot ne reçoivent aucun secret, et aucune n'entre sans une personne.

Hors du dépôt : les mêmes contrôles tournent sur le poste avant chaque commit et chaque envoi. Le robot GitHub travaille avec un jeton d'une heure.

### Publier sans toucher au reste

En place, dans `scripts/publier.mjs` :

- Il refuse tout Worker dont le nom ne commence pas par `195-eyes`.
- Il refuse un dossier sans `_headers`, un type de fichier inconnu et un fichier spécial (un lien vers ailleurs, par exemple).
- Il n'envoie aucun code à exécuter.
- Il ferme les adresses techniques, puis relit qu'elles sont fermées.
- Ses messages d'erreur masquent les identifiants.

### Le domaine

Contrôlé en ligne le 31 décembre 2026 :

- CAA : seules quelques autorités peuvent délivrer un certificat, et un abus est signalé.
- DMARC en refus : il demande aux messageries de rejeter un e-mail qui se fait passer pour le site. SPF dit quels serveurs peuvent écrire en son nom.
- **DNSSEC n'est pas encore actif** : la zone est signée, mais l'enregistrement DS manque chez le registre.

## Ce qu'on accepte

- **L'hébergeur voit les visiteurs.** Cloudflare reçoit leur adresse IP. Sans lui, pas de site gratuit.
- **Le compte est partagé.** Une clé de ce compte trop large mettrait les autres projets en danger. D'où une clé limitée à nos Workers pour publier. La clé des alertes, elle, porte sur tout le compte, faute de mieux chez Cloudflare : elle ne peut toucher à aucun site, mais elle peut lire des compteurs qui ne sont pas les nôtres et écrire dans le service d'envoi d'e-mails. Elle ne sert que dans les travaux de `main`.
- **Un vrai journal peut mentir.** Nous montrons ce qu'il a titré, avec son nom et son lien. Nous ne jugeons pas s'il dit vrai.
- **Une traduction peut être fausse** malgré les contrôles. Le titre d'origine reste dessous, et la mention « traduction automatique » le dit.
- **Un administrateur peut passer outre** les règles de l'environnement « publication ». Le propriétaire est seul : personne d'autre ne peut réparer.
- **Une page déjà ouverte** garde un titre retiré entre-temps, jusqu'à ce qu'on la recharge. Un titre en silence électoral, lui, est caché dès le départ : il ne se montre que si un script prouve que l'heure le permet.
- **Un retard.** Si la fabrique tombe, la dernière édition reste. Voir [les pannes](pannes.md).

## À faire avant l'ouverture

**La publication**

- [ ] La clé de publication, limitée au Worker du site, rangée dans l'environnement « publication ». Essayer qu'elle échoue sur un autre Worker.
- [ ] La clé des alertes, à part : elle a deux droits, l'envoi d'e-mails et la lecture des compteurs, sur tout le compte. L'offre gratuite de Cloudflare n'envoie qu'aux adresses vérifiées du compte. Créée le 2 janvier 2027, parce que la clé de publication n'a pas le droit d'écrire un e-mail et ne voit pas l'horloge.
- [x] Le travail qui publie toutes les trois heures, avec les droits au minimum. Prouvé le 2 janvier 2027, à l'adresse d'essai.
- [x] L'horloge chez Cloudflare, sans aucune adresse publique, et son e-mail d'alerte : envoyé pour de vrai le 2 janvier 2027.
- [x] L'image de conteneur figée par son empreinte (`.github/workflows/edition.yml`).
- [x] Les bibliothèques Python du second juge figées par version et par empreinte (`machine/requirements.txt`).
- [x] La copie durable des modèles, et la vérification de leurs empreintes avant usage (`chaine/modeles.py`).
- [x] L'inventaire des composants et la preuve d'origine de l'image, signés par GitHub et vérifiés depuis le registre public le 2 janvier 2027 (`.github/workflows/machine.yml`). La preuve d'origine porte sur l'empreinte commune, celle d'`edition.yml`. L'inventaire porte sur l'empreinte de chaque sorte de machine (amd64, arm64), que l'image commune contient. Pour vérifier : `gh attestation verify oci://ghcr.io/195-eyes/machine@sha256:… --repo 195-eyes/195-eyes`, avec `--predicate-type https://cyclonedx.org/bom` pour l'inventaire.
- [x] Scorecard, chaque semaine (`.github/workflows/scorecard.yml`). Premier passage réussi le 2 janvier 2027 ; le résultat va dans l'onglet « Sécurité » et nulle part ailleurs. Six remarques restent ouvertes, et c'est voulu : le dépôt est neuf, il n'a ni badge OpenSSF ni essai par données au hasard (« fuzzing »), et aucune seconde personne n'approuve les demandes. Ici, une relecture neuve et les contrôles obligatoires remplacent cette approbation ; GitHub ne sait pas le voir.

**Les titres**

- [x] Le fichier qui garde les titres d'une mise à jour à l'autre est chiffré (`chaine/edition/passage.py`). Le dépôt est public : un fichier de travail (« artefact ») peut y être téléchargé par d'autres.
- [x] La relecture quotidienne des `robots.txt` des médias affichés (`chaine/collecte/refus.py`). La page `/robot` promet vingt-quatre heures.
- [x] La liste des titres retirés, pour qu'un titre ne revienne pas à la mise à jour suivante (`referentiel/retraits.json`).
- [x] Les heures de silence posées sur les titres par la chaîne (`chaine/edition/silence.py`).
- [x] Le frein sur les pays qui s'emballent (`chaine/edition/garde.py`).
- [ ] L'effacement des titres au bout de huit jours, même si plus aucune mise à jour ne vient (construit, à essayer une fois).

**Le navigateur**

- [x] Le fichier `_headers` du vrai site : une politique sans `unsafe-inline` ni domaine tiers, avec « Trusted Types » exigé (`site/sorties.mjs`).
- [x] Le lien « Copier mes choix » relu comme venant d'un inconnu : des codes connus, vingt au plus, le reste ignoré (`site/commun/choix.js`).
- [x] La preuve qu'aucun cookie ni script n'est ajouté par l'hébergeur : vingt pages ouvertes dans un navigateur vierge le 2 janvier 2027, aucun cookie, aucune demande ailleurs. À refaire le jour de l'ouverture.
- [ ] Les notes de Mozilla Observatory et de SSL Labs.

**Le domaine**

- [ ] DNSSEC : ajouter l'enregistrement DS, puis vérifier.
- [ ] `/.well-known/security.txt`, avec une date de fin refaite à chaque publication. L'adresse répond aujourd'hui 404.
- [ ] Les adresses techniques de l'hébergeur essayées sans être connecté.

**La relecture**

- [ ] Une relecture neuve de tout le code, puis un essai de chaque protection de ce dossier.
- [ ] Un essai de chaque geste de [urgence.md](urgence.md).
