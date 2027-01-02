# Les mots du site

- `fr.json`, `en.json`, puis `es`, `pt`, `ar`, `de` : tous les textes, avec les mêmes clés. Le français et l'anglais sont écrits chacun comme un original. Une phrase anglaise dit la même chose que la française, avec ses propres tournures.
- `pays-fr.json`, `pays-en.json`, puis les autres : les formes de chaque pays et territoire.
- `liens.json` : les adresses des liens placés dans les textes.
- `autres-noms.json` : les noms qu'on tape pour chercher un pays et que CLDR ne donne pas (« Angleterre », « USA »). Un pays par ligne, par ordre de code. `partout` sert dans les six langues ; chaque langue accepte aussi les noms anglais. Ces noms servent à chercher, jamais à écrire : ni ville, ni nom qui prend parti.

`node --test tests/textes.test.mjs` vérifie les clés, les variables, les pluriels, les pays, les liens et la charte. Une clé ou une langue manquante arrête la construction.

## La forme

**Les clés** sont rangées par page. Ce qui sert à plusieurs pages est dans `commun` : onglets, boutons, états vides, pannes.

**Une variable** s'écrit entre accolades : `{date}`. Sa valeur arrive déjà mise en forme dans la langue de la page. Avec une majuscule, `{Presse}` est la même valeur avec une majuscule au début.

**Un pluriel** est un objet : `{"one": …, "other": …}`. La forme se choisit avec `Intl.PluralRules(langue).select(n)`, et `n` est le nombre que la phrase affiche. L'arabe a six formes : `zero one two few many other`. Si la forme choisie manque, on prend `other`.
- Zéro ne passe jamais par un pluriel. Il a sa propre phrase : `aujourdhui.vide`, `inapercu.presse_zero`, `commun.etats.rien_sur`.
- Une langue peut mettre un pluriel là où le français a une phrase simple, si cette phrase contient `{n}`.
- Deux nombres dans une phrase : `n` choisit la forme, et l'autre nombre arrive en morceau tout fait, tiré de `commun.nombres`. « Et 12 articles » + « de 9 autres médias » : le morceau contient sa préposition.

**Un lien** s'écrit `[les mots](nom)`. Le nom est une page (`methode`, `donnees`, `aujourdhui`, `choix`, `mentions`, `robot`) ou une clé de `liens.json` : `contact`, `gdelt`, `wikidata`, `cldr`, `smm`, `mona`, `ccby`, `apache`, `code`, `notice`, `cnil`. Un mot entre accents graves devient du code. Dans `liens.json`, `{langue}` est le code de la langue de la page (`fr`), et non son nom. Rien d'autre n'est mis en forme. Tout le reste est échappé.

**Les signes.** En français : apostrophe courbe, guillemets « », espace insécable devant `: ; ? % »` et après `«`. En anglais : orthographe britannique, guillemets “ ”. En espagnol et en portugais : guillemets “ ”. En allemand : „ “. En arabe : guillemets « » sans espace, virgule « ، », point-virgule « ؛ », interrogation « ؟ », chiffres 0 à 9, jamais de lettre étirée.

**Le nom en arabe.** « 195 Eyes » et l'adresse commencent par un chiffre : sans protection, la phrase les retourne. Le code les isole seul, avec un `<bdi>` dans la page et deux signes invisibles ailleurs. Rien à écrire dans les textes, où un signe invisible est refusé.

**Ce qui n'est pas un texte** reste dans la page : les deux lignes de `robots.txt` et le nom complet du robot sur la page Robot. Cette page garde l'adresse `/robot` dans toutes les langues. Les autres adresses sont dans `seo.adresses` ; l'arabe prend celles de l'anglais.

## Les variables

| Variable | Ce qu'elle contient |
|---|---|
| `{n}` | Le nombre qui choisit le pluriel. Une décimale au plus. |
| `{lus}` | Le nombre de pays et territoires dont nous lisons la presse. |
| `{part}`, `{part2}` | Une part, avec son signe : « 4 % ». `{part2}` est celle de l'autre pays. |
| `{articles}`, `{medias}`, `{autres_medias}` | Des morceaux de `commun.nombres` : « 12 articles », « 1 média », « de 9 autres médias ». |
| `{date}`, `{heure}` | « 31 décembre 2026 », « 15:00 ». L'heure porte déjà son mot : « 15:00 Uhr », « 15:00 h » en espagnol. La page est écrite en temps universel ; le navigateur la remet à l'heure du visiteur. |
| `{media}`, `{titre}`, `{traduction}` | Le nom du média, le titre d'origine, sa traduction. |
| `{sujet}`, `{sujets}` | Un sujet, ou plusieurs joints par `Intl.ListFormat`. Toujours après deux-points ou en tête : un sujet n'a pas d'article. |
| `{langue}` | Le nom d'une langue, après deux-points. |
| `{adresse}`, `{page}` | L'adresse de la page ; son titre court, pour l'objet de l'e-mail. |
| `{service}` | Le service de traduction public. |
| `{colonne}`, `{format}`, `{taille}` | Le tableau et les fichiers à télécharger. |
| `{liste_pays}`, `{liste_du_pays}`, `{liste_en_pays}` | Deux ou trois pays, déjà à la bonne forme : « de l'Allemagne, de l'Italie et des États-Unis ». |
| `{editeur}` | Le nom de l'éditeur, sur la seule page des mentions légales. |

### Les chiffres à mesurer

Aucun n'est écrit dans les textes. S'il en manque un, sa phrase ne se montre pas.

| Variable | D'où vient le chiffre |
|---|---|
| `{justesse}`, `{marge}`, `{justesse_apart}`, `{titres_apart}`, `{titres_mesure}`, `{langues_mesure}`, `{date_mesure}` | L'examen des titres montrés, tirés au hasard. La marge est en points. |
| `{rappel}`, `{marge_rappel}`, `{titres_rappel}`, `{langues_rappel}` | L'examen général : ce que nous gardons des vrais titres où le premier juge a reconnu un nom du pays. |
| `{examens_reussis}` | Les examens des pays. |
| `{erreur_troisieme}` | Le modèle du contrôle de chaque semaine, mesuré avant de servir : combien de titres justes il refuse, sur 100. |
| `{controles_faits}`, `{controles_refus}`, `{date_controle}` | Ce que ce contrôle a lu et retiré depuis un mois, et le jour du dernier. Compté par la chaîne. |
| `{paires_mesure}`, `{justesse_paires}`, `{surlignages_mesure}`, `{justesse_surlignages}` | La preuve des sujets et des mots surlignés. |
| `{titres_traduction}`, `{langues_traduction}`, `{justesse_traduction}`, `{date_traduction}` | L'essai de traduction. |
| `{articles_jour}`, `{flux_lus}`, `{medias_reconnus}`, `{couverts}` | La collecte et le registre des médias. `{couverts}` : pays et territoires qui ont un média reconnu. |
| `{medias_minimum}`, `{seuil_inapercu}`, `{seuil_change}` | Les réglages du calcul, lus dans le code. |
| `{modele_juge}`, `{modele_traduction}`, `{modele_temoin}`, `{modele_controle}` | Le nom et la version des modèles en service. |
| `{date_methode}` | Le dernier changement de la page « Méthode ». |
| `{jours_statistiques}`, `{telephone_hebergeur}` | L'hébergeur, à la source officielle. |

## Les pays dans une phrase

« De la France », « du Japon », « des Émirats », « de Cuba » : aucune règle ne tombe toujours juste. Chaque forme est donc écrite en entier, pays par pays, et relue.

| Forme | Exemple | Sert à |
|---|---|---|
| `{nom}` | États-Unis | une liste, une étiquette, une citation. C'est le nom d'Unicode CLDR. |
| `{pays}` | les États-Unis | après « sur ». |
| `{du_pays}` | des États-Unis | après « parler » ou « dire ». |
| `{en_pays}` | aux États-Unis | un lieu. |
| `{presse}` | la presse américaine | le sujet de la phrase. |

**Deux pays dans une phrase.** Sans chiffre : le pays de la page. Avec un 2 (`{presse2}`, `{du_pays2}`) : l'autre. Sur « Aujourd'hui », la page est celle du pays choisi, et l'autre est l'œil touché. Sur « Pays », la page est celle de la fiche, et l'autre est le pays du visiteur ou un pays qui parle d'elle.

**Écrire une phrase qui tient pour 220 pays :**
- Le sujet est « la presse … », toujours féminin singulier en français, singulier en anglais. Jamais le pays : « les États-Unis parlent » et « la France parle » ne s'accordent pas pareil, et un journal n'est pas un pays.
- Pas de « il », « elle », « lui » ou « leur » pour un pays. On écrit « en », « sa presse », ou on répète le nom.
- Jamais « à » ni « de » collé devant une variable : la forme contient déjà sa préposition.
- Un adjectif seulement s'il fait reconnaître le pays sans hésiter. Sinon « la presse de la Dominique », « du Niger », « du Congo-Kinshasa ». Deux pays n'ont jamais la même « presse ».
- La page peut être celle d'un territoire : Porto Rico, le Groenland, Hong Kong. On écrit « ce pays ou territoire », ou une phrase qui s'en passe (« nous n'y lisons aucun journal »). « Ce pays » seul est refusé par le test.
- Essayer la phrase avec les États-Unis, Cuba, Haïti, les Émirats arabes unis, l'Île de Man et le Myanmar (Birmanie).

**D'où viennent les formes.** Les noms viennent toujours de `referentiel/pays.json` (CLDR). Seul écart : dans une phrase française, « le Vatican » remplace « l'État de la Cité du Vatican ». L'apostrophe devient courbe et « Congo - Kinshasa » perd ses espaces.

| Langue | Articles et adjectifs | Ce qui change |
|---|---|---|
| Français | [Toponymes français, 2026](https://www.culture.gouv.fr/Thematiques/Langue-francaise-et-langues-de-France/Agir-pour-les-langues/Moderniser-et-enrichir-la-langue-francaise/Nommer-les-lieux-et-leurs-habitants), de la Commission d'enrichissement de la langue française. Les territoires n'y sont pas : l'usage. | « en », « au », « aux », « à » suivent l'article ; les îles sans article prennent « à ». |
| Anglais | L'usage. | « the » devant une vingtaine de noms. `{du_pays}` vaut « of … » ; après « about », on prend `{pays}`. |
| Espagnol | Le Code de rédaction de l'Union européenne, annexe A5, puis la liste de la RAE. | « del » et « de los ». « La prensa francesa » suit « en » et « de » sans changer. |
| Portugais | Le même code, en portugais ; le nom du Brésil quand il diffère. | Tout se contracte : « da França », « no Japão », « em Cuba ». Il faut deux formes de plus : `{de_presse}` (« da imprensa ») et `{dans_presse}` (« na imprensa »), et `{dans_presse2}` pour l'autre pays. |
| Allemand | Le même code, en allemand, et la liste des États du ministère des Affaires étrangères. | `{du_pays}` porte « über » et l'accusatif : « über die Schweiz », « über den Iran ». `{en_pays}` : « im Iran », « in den USA ». `{dans_presse}` et `{dans_presse2}` portent le datif : « in der französischen Presse ». |
| Arabe | UNTERM, la base de termes de l'ONU. | `{du_pays}` porte « عن ». L'adjectif suit « الصحافة » avec l'article et le féminin : « الصحافة الفرنسية ». |

« Votre pays » a les mêmes formes, dans `commun.vous` : la page s'en sert tant que personne n'a choisi.

Une langue peut prendre une autre forme du même pays que le français, ou en ajouter une dans son fichier. Le test vérifie seulement que la phrase parle du même pays.

## Le style

- Des phrases courtes et des mots courants. Le français dit « vous ». « Nous », c'est le site.
- « La presse espagnole raconte », jamais « l'Espagne raconte ». « 61 pays parlent de la France » est permis : c'est un compte, défini dans la méthode.
- Un œil fermé dit « nous n'avons rien trouvé de sûr aujourd'hui ». Il ne dit rien d'autre.
- « Nous n'avons rien trouvé de sûr » et « nous ne lisons aucun journal » sont deux choses différentes. Chaque absence a sa raison.
- Le site constate. Il ne note personne, n'explique pas un silence et ne dit pas qui a raison.
- Un bouton dit ce qu'il fait, avec un verbe. Une chose garde le même nom partout.
- Ni superlatif, ni réclame, ni jargon, ni emoji, ni point d'exclamation, ni tiret décoratif, ni points de suspension, ni jeu de mots.
- On ne parle pas de ce que le site n'a pas, sauf si la loi le demande ou si cela protège le lecteur (cookies, publicité).
- Aucun titre de presse, même en exemple. Aucun nom de personne.
- Le nom s'écrit « 195 Eyes », l'adresse `195-eyes.com`. Le slogan ne s'écrit jamais en capitales.

## Quand montrer quoi

**« Au moins ».** Les clés en `_moins` (`aujourdhui.compte_moins`) remplacent la phrase simple si la mesure montre que nous en manquons trop.

**Un pays sur le mur**, dans cet ordre : `verification` (l'examen n'est pas réussi), `aucun_journal`, `lecture_echouee`, `rien_sur`, puis `sans_traduction` si l'œil est ouvert mais qu'aucun titre ne peut se montrer. Tout est dans `commun.etats`.

**L'introduction d'une page de pays** (`pays.intro`) se compose avec ses chiffres, quatre phrases au plus. Une phrase sans donnée ne se montre pas.
1. Une seule des trois : `souvent` si chaque jour de la courbe dépasse la moitié des pays lus ; `rare` si la médiane est de trois ou moins, avec pour `n` le chiffre que neuf jours sur dix ne dépassent pas ; sinon `ordinaire`, avec la médiane.
2. Le jour même, comparé à cette médiane : `jour_plus`, `jour_pareil`, `jour_moins` ou `jour_zero`. Après `souvent`, on passe directement à la suite.
3. `premier`, puis `suivants` si deux autres pays au moins ont une part proche. Jamais après `jour_zero`, ni si la presse citée compte moins de cinq articles.
4. `sa_presse`, ou `ses_sujets`, ou `lecture` quand le reste manque.

**Les pages hors des moteurs** (choix, mentions légales, robot, erreurs, recherche) prennent leur propre `titre`, sans description.

## Le glossaire

Les noms des onglets et le slogan ne changent pas en français ni en anglais. Les quatre autres langues suivent les fichiers.

| Français | Anglais | Espagnol | Portugais | Allemand | Arabe |
|---|---|---|---|---|---|
| Aujourd'hui | Today | Hoy | Hoje | Heute | اليوم |
| Sujets | Topics | Temas | Temas | Themen | المواضيع |
| Comparer | Compare | Comparar | Comparar | Vergleich | مقارنة |
| Passé inaperçu | Overlooked | Pasó inadvertido | Passou despercebido | Kaum beachtet | مواضيع غائبة |
| Pays | Countries | Países | Países | Länder | البلدان |
| Données | Data | Datos | Dados | Daten | الأرقام |

| Français | Anglais | Ce que c'est |
|---|---|---|
| œil ouvert, œil fermé, place vide | open eye, closed eye, empty place | Les trois états d'un pays. |
| la presse | the press | L'ensemble des médias lus d'un pays. |
| un média | an outlet | Journal, agence, radio, télévision, site. « Journal » (newspaper) pour « aucun journal lu », qui se comprend mieux. |
| reconnu | recognised | Présent dans deux listes indépendantes, avec une rédaction identifiée. |
| contrôlé par un État | state-controlled | L'étiquette de State Media Monitor. |
| un titre | a headline | Jamais « article » pour un titre. |
| titre d'origine | original headline | Dans sa langue. |
| traduction automatique | automatic translation | La mention obligatoire. |
| à part | separate | Sport, culture, voyages, faits divers. |
| une part | a share | Articles sur un pays, sur 100 lus. |
| d'habitude | usual, usually | La moyenne des trente jours d'avant. |
| mise à jour | update | Toutes les trois heures. Jamais « édition » à l'écran. |
| dépêche | agency story | Reprise par plusieurs médias. |
| flux RSS | RSS feed | |
| les regards non rendus | one-way attention | Une presse parle beaucoup d'un pays, dont la presse ne parle presque pas du premier. |
| suivre | follow | Un pays ou un sujet, dans ce navigateur. |

Les mêmes mots dans les quatre autres langues :

| Français | Espagnol | Portugais | Allemand | Arabe |
|---|---|---|---|---|
| œil ouvert, œil fermé | ojo abierto, ojo cerrado | olho aberto, olho fechado | offenes, geschlossenes Auge | عين مفتوحة، عين مغمضة |
| place vide | espacio vacío | lugar vazio | leerer Platz | مكان فارغ |
| un média | un medio | um meio de comunicação | ein Medium | وسيلة إعلام |
| reconnu | reconocido | reconhecido | anerkannt | معترف بها |
| contrôlé par un État | controlado por un Estado | controlado por um Estado | staatlich kontrolliert | خاضعة لسيطرة دولة |
| un titre | un titular | um título | eine Schlagzeile | عنوان |
| titre d'origine | titular original | título original | Schlagzeile im Original | العنوان الأصلي |
| traduction automatique | traducción automática | tradução automática | automatische Übersetzung | ترجمة آلية |
| à part | aparte | à parte | gesondert | على حدة |
| une part | un porcentaje | uma proporção | ein Anteil | النسبة |
| d'habitude | de costumbre | de costume | sonst | المعتاد |
| mise à jour | actualización | atualização | Aktualisierung | تحديث |
| dépêche | noticia de agencia | notícia de agência | Agenturmeldung | خبر من وكالة أنباء |
| flux RSS | canal RSS | feed RSS | RSS-Feed | خلاصة RSS |
| les regards non rendus | atención en un solo sentido | atenção não correspondida | einseitiges Interesse | اهتمام من طرف واحد |
| suivre | seguir | seguir | folgen | متابعة |

**Les boutons d'Android** (`suivre.accueil.android_2`) : le premier libellé est celui de l'aide de Chrome, relue langue par langue le 31 décembre 2026 (support.google.com/chrome, réponse 15085120) ; l'autre est celui des versions plus anciennes.

## Les questions des gens

Relevé du 31 décembre 2026 dans un moteur de recherche : les tournures qui reviennent dans les résultats, sans leur volume, que nous ne connaissons pas. Elles guident `seo`. « France » se remplace par chaque pays.

« Vue par la presse étrangère » s'accorde avec le pays (« les États-Unis vus », « le Japon vu ») : les titres prennent donc « ce que la presse étrangère dit de », qui ne s'accorde pas.

| Langue | Les tournures vues | Où elles servent |
|---|---|---|
| Français | « la France vue par la presse étrangère », « la France vue de l'étranger », « comment les médias étrangers voient la France », « ce que la presse étrangère dit de la France » | `seo.pays`, `seo.aujourdhui` |
| Français | « les sujets dont les médias français ne parlent pas », « crises oubliées des médias » | `seo.inapercu` |
| Français | « lire la presse étrangère en français », « journaux japonais », « médias japonais » | `seo.liste_pays` |
| Français | « traitement médiatique d'un même événement selon les pays » | `seo.comparer` |
| Anglais | « what does the world think of America », « how the world sees », « foreign media coverage of », « what do non-US media say », « how is Japan portrayed in foreign media » | `seo.pays`, `seo.aujourdhui` |
| Anglais | « how different countries cover the same news story », « how media around the world frames » | `seo.comparer` |
| Anglais | « under-reported news », « stories that deserve more attention » | `seo.inapercu` |
| Anglais | « newspapers by country », « foreign newspapers in English » | `seo.liste_pays` |
| Anglais | « country mentions in world news », « dataset » | `seo.donnees`, `seo.jeu` |
| Espagnol | « qué dice la prensa extranjera de España », « así ven en el mundo », « la imagen de España en la prensa internacional » | `seo.pays`, `seo.aujourdhui` |
| Portugais | « imprensa internacional repercute », « o que a imprensa internacional diz sobre o Brasil » | `seo.pays`, `seo.aujourdhui` |
| Allemand | « internationale Pressestimmen », « so sieht das Ausland Deutschland », « wie sehen uns die Menschen in anderen Ländern » | `seo.pays`, `seo.aujourdhui` |
| Arabe | « مصر في الصحافة العالمية », « ما نشرته الصحف الأجنبية عن مصر » | `seo.pays`, `seo.aujourdhui` |

Dans ces résultats, le français, l'espagnol, le portugais et l'arabe disent plutôt « la presse étrangère » ou « internationale », et l'anglais plutôt « the world » ou « other countries ». C'est une impression de lecture, pas une mesure. Un titre fait 60 signes au plus, une description 165, pour les 220 pays et territoires. Si le nom d'un pays est trop long pour `titre`, la page prend `titre_court`.
