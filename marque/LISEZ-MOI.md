# La marque

Le code de ce dépôt est libre. Le nom « 195 Eyes », le logo et tout ce dossier restent ceux du site : voir [NOTICE](../NOTICE).

| Fichier | Usage |
| --- | --- |
| `logo-sur-sombre.svg`, `.png` | Le logo, sur un fond sombre |
| `logo-sur-clair.svg`, `.png` | Le logo, sur un fond clair |
| `logo-carre.svg`, `.png` | L'œil seul, carré, pour les moteurs de recherche et les comptes |
| `planches/` | Le design choisi, sur ordinateur et sur téléphone, avec des titres inventés |
| `fabriquer.py` | Refait les images de partage |
| `partage.sha256` | L'empreinte de l'archive qui les contient |

Les icônes servies par le site sont dans `site/peau-gouache/icones/` : `icone.svg`, `favicon.ico`, l'écran d'accueil (180, 192 et 512 pixels), le logo carré et l'image de partage générale.

## Les images de partage

Une par onglet et par langue, une par pays et par langue : 1 356 images, 75 Mo. Elles ne sont pas dans l'histoire du dépôt, qui resterait lourd pour toujours, mais dans une version (« Releases », `images-1`). `scripts/partage.sh` les prend à chaque construction et vérifie leur empreinte. Si elles manquent, chaque page montre l'image générale.

À refaire seulement quand le design ou un nom change :

1. Construire un site, même avec une édition inventée.
2. `python marque/fabriquer.py <site construit> <dossier>`, et `--generale` pour l'image générale.
3. Ranger le tout dans `partage-2.tar`, les dossiers de langue à la racine, et le poser dans une version `images-2`.
4. Écrire la nouvelle empreinte et le nouveau nom dans `partage.sha256`.
