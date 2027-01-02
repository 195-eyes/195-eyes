// Le document entier autour de ce que la peau dessine : la tête, les adresses des six langues, les données pour les moteurs, les scripts.
import { SITE } from './adresses.mjs';
import { duDepot, html, json } from './commun/echapper.js';

// Les petits scripts écrits dans la page : ils passent avant le premier affichage. Leur empreinte est dans la politique de contenu.
export const ENLIGNE = ['debut', 'tot', 'suite', 'silence', 'racine', 'accueil'];
const MODULES = { sujets: 'sujets', choix: 'choix', donnees: 'donnees' };
const PAYS_D_ABORD = { fr: 'fr_FR', en: 'en_GB', es: 'es_ES', pt: 'pt_BR', ar: 'ar_AR', de: 'de_DE' };

// L'image qu'un réseau montre avec un lien : celle du pays, sinon celle de l'onglet, sinon celle du site. `marque/LISEZ-MOI.md` dit d'où elles viennent.
const ONGLET = { sujets: 'sujets', sujet: 'sujets', comparer: 'comparer', inapercu: 'inapercu', pays: 'pays', donnees: 'donnees' };
function partage(v, communs) {
  const f = `p/${v.l}/${v.code && !['inapercu', 'sujet'].includes(v.genre) ? v.code : ONGLET[v.genre] ?? 'aujourdhui'}.jpg`;
  return `${SITE}/${communs.partages.includes(f) ? f : 'partage.png'}`;
}

// `communs` : les fichiers communs et leurs empreintes ; `enligne` : les scripts courts ; `depart` : ce que la racine et l'accueil savent des pays.
export function page(v, t, peau, { communs, enligne, depart }) {
  const { base, manifeste } = communs.langues[v.l]; const racine = v.genre === 'racine'; const accueil = v.genre === 'aujourdhui' && !v.code;
  const script = (nom) => html`<script>${duDepot(enligne[nom])}</script>`;
  // Les moteurs veulent un vrai fichier d'icône, et le lisent à l'accueil ; ailleurs, l'icône tient dans la page, et c'est un fichier de moins à attendre.
  // La page se montre sans attendre la base ; sauf « Mes choix », que la base écrit presque en entier.
  const js = racine ? [] : [base, ...(MODULES[v.genre] ? [communs[MODULES[v.genre]]] : [])];
  // Un pays n'a sa page dans les moteurs que dans les six langues à la fois : les liens entre langues ne mènent jamais à une page cachée.
  const liens = v.indexer && html`<link rel="canonical" href="${v.canonique}">
${v.langues.map((x) => html`<link rel="alternate" hreflang="${x.l}" href="${SITE}${x.u}">`)}
<link rel="alternate" hreflang="x-default" href="${v.parDefaut}">`;
  // `v.tot` : la peau le pose juste après le haut de la page, là où la date et le pays viennent d'être écrits ; `v.suite`, après chaque
  // groupe de titres visible.
  const corps = peau.corps({ ...v, tot: script('tot'), suite: script('suite') }, t);
  return `${html`<!DOCTYPE html>
<html lang="${v.l}" dir="${v.sens}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
${racine && html`${bloc('depart', depart.racine)}${script('racine')}`}<title>${v.titre}</title>
${v.description && html`<meta name="description" content="${v.description}">`}
<meta name="robots" content="${v.indexer ? 'max-image-preview:large' : 'noindex'}">
${liens}
${v.flux && html`<link rel="alternate" type="application/rss+xml" title="${v.titre}" href="${v.flux}">`}
${!racine && peau.precharger(v.l).map((p) => html`<link rel="preload" as="font" type="font/woff2" crossorigin href="${communs.polices[p]}">`)}
<link rel="stylesheet" href="${communs.css}">
${script('debut')}
${js.map((u) => html`<script type="module"${v.genre === 'choix' && html` blocking="render"`} src="${u}"></script>`)}
<link rel="icon" type="image/svg+xml" href="${racine || accueil ? communs.icones['icone.svg'] : communs.icone}">
${v.genre === 'aujourdhui' && html`<link rel="manifest" href="${manifeste}">`}
<meta name="theme-color" content="${peau.couleur}">
<meta property="og:site_name" content="195 Eyes"><meta property="og:type" content="website"><meta property="og:title" content="${v.titre}">${v.description && html`<meta property="og:description" content="${v.description}">`}
<meta property="og:url" content="${v.canonique}"><meta property="og:locale" content="${PAYS_D_ABORD[v.l]}"><meta property="og:image" content="${partage(v, communs)}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="${v.titre}"><meta name="twitter:card" content="summary_large_image">
${v.indexer && v.donnees.map((d) => html`<script type="application/ld+json">${json(d)}</script>`)}
</head>
<body data-genre="${v.genre}" data-edition="${v.heure}" data-lus="${v.nLus}"${v.moi && html` data-moi="${v.moi}"`}${v.auMoins && html` data-au-moins`}>
${accueil && html`${bloc('depart', { a: depart.langues[v.l], z: depart.racine.z })}${script('accueil')}`}${v.genre === 'inapercu' && !v.code && bloc('depart', { z: depart.racine.z })}
${corps}
${v.corps.nombres && bloc('nombres', v.corps.nombres)}${!racine && script('silence')}
</body>
</html>
`}`.replace(/\n{2,}/g, '\n');
}
const bloc = (id, o) => html`<script type="application/json" id="${id}">${json(o)}</script>`;
export const modules = Object.values(MODULES);
