// Ce que toutes les pages ont en commun : la tête, les onglets, le pied, le fil, les langues. Ces fonctions rendent des données ; la
// peau en fait du HTML. Les règles des phrases (qui est « 2 », quand se taire) sont dans site/textes/LISEZ-MOI.md.
import { ECRITES, LANGUES, ONGLETS, SITE } from '../adresses.mjs';
import { locale } from '../commun/dates.js';
import { etendre } from '../commun/mots.js';
import { controle, dansLangue, lienTraduit, memeLangue, morceaux } from '../commun/titre.js';

// Les formes d'un pays dans une phrase, toutes celles que sa langue écrit : {pays}, {du_pays}, {presse}, {Presse}… Avec `2`, l'autre pays.
// Sans pays, les mêmes formes disent « votre pays ».
export function formes(site, l, c, suffixe = '') {
  const x = c ? site.paysDe[l][c] : site.textes[l].commun.vous;
  if (!x) throw new Error(`${l} : les formes de ${c} manquent`);
  return etendre(x, suffixe);
}
export const nomPays = (site, l, c) => site.paysDe[l][c]?.nom ?? site.noms[c][l];
export const lister = (l, xs) => new Intl.ListFormat(locale(l)).format(xs);
// Les morceaux de phrase qui portent leur propre nombre : « 12 articles », « 9 autres médias ».
export const compter = (t, quoi, n) => t(`commun.nombres.${quoi}`, { n });

// Les premiers titres qui se montrent dans cette langue. Quand la traduction est en panne, ceux d'une autre langue viennent après, tels quels. `filtre` en écarte d'autres (un seul par pays, par exemple).
export function montrer(site, places, l, combien, filtre = () => true) {
  const r = []; const panne = site.sources.traduction === 'absent';
  if (panne) places = [...places].sort((a, b) => dit(site.titres[b], l) - dit(site.titres[a], l));
  for (const n of places) { const x = site.titres[n]; if (r.length < combien && x && (panne || dansLangue(x, l)) && filtre(x)) r.push(x); }
  return r;
}
const dit = (x, l) => +(!!x && dansLangue(x, l));
export const unParPays = () => { const vus = new Set(); return (x) => !vus.has(x.de) && !!vus.add(x.de); };

export function titre(site, x, l, mots = {}) {
  const ici = memeLangue(x.l, l);
  return {
    id: x.id, u: x.u, ut: ici ? null : lienTraduit(x.u, l), m: x.m, de: x.de, pays: nomPays(site, l, x.de), h: x.h, l: x.l, o: x.o, t: ici ? null : x.t[l], reprises: x.reprises,
    etat: controle(x.etat, (c) => nomPays(site, l, c)), proprio: x.proprio, reponse: x.reponse, silence: x.silence,
    mots: { o: morceaux(x.brut.o, x.o, mots.o), t: ici ? null : morceaux(x.brut[l], x.t[l], mots[l]) },
  };
}

// Une page de pays entre dans les moteurs seulement si elle a de quoi : dix pays qui en parlent, au moins un jour sur trente.
export const assez = (site, c) => !!site.vues[c] && !site.vues[c].attente && Math.max(site.vues[c].n, ...(site.fiches[c]?.courbe ?? []).map((n) => n ?? 0)) >= 10;

// Un titre fait 60 signes au plus dans une page de résultats. Un pays au nom très long prend la tournure courte.
const TITRE = 60;
export const titrer = (t, seo, v) => { const s = t(`seo.${seo}.titre`, v); return [...s].length > TITRE && t.a(`seo.${seo}.titre_court`) ? t(`seo.${seo}.titre_court`, v) : s; };

const PIED = ['choix', ...ECRITES];

// Le nom et le logo carré, pour les moteurs de recherche.
export const EDITEUR = { '@type': 'Organization', '@id': `${SITE}/#editeur`, name: '195 Eyes', url: `${SITE}/`, logo: { '@type': 'ImageObject', url: `${SITE}/logo.png`, width: 512, height: 512 } };

export function cadre(site, l, genre, { code = null, seo, titre: nom, description, indexer = true, moi = null, fil = [], donnees = [], adresse = null, vars = {}, ...reste }) {
  const t = site.paroles[l]; const va = site.adresse;
  const u = adresse ?? va(genre, l, code);
  const f = formes(site, l, moi);
  const chemin = [{ nom: t('commun.nom'), u: va('aujourdhui', l) }, ...fil];
  const titrePage = nom ?? titrer(t, seo, { ...f, ...vars }); const detail = description ?? (seo ? t(`seo.${seo}.detail`, { ...f, ...vars }) : null);
  return {
    l, sens: l === 'ar' ? 'rtl' : 'ltr', genre, code, moi, f, u, titre: titrePage, description: detail, indexer,
    heure: site.heure, prochaine: site.prochaine, sommeil: site.sommeil, sources: site.sources, silence: site.silence, silencePrevu: site.silencePrevu, silenceEntier: site.silenceEntier, auMoins: site.auMoins, nLus: Object.keys(site.lus).length,
    canonique: SITE + (genre === '404' ? u : va(genre, l, code)),
    langues: LANGUES.map((k) => ({ l: k, nom: site.paroles[k]('commun.langue'), sens: k === 'ar' ? 'rtl' : 'ltr', u: genre === '404' ? va('aujourdhui', k) : va(genre, k, code) })),
    parDefaut: genre === 'aujourdhui' && !code ? SITE + va('racine') : SITE + va(genre === '404' ? 'racine' : genre, 'en', code),
    onglets: ONGLETS.map((o) => ({
      cle: o, nom: t(`commun.onglets.${o}`), phrase: t(`commun.phrases.${o}`, f), u: va(o, l, o === 'aujourdhui' || o === 'inapercu' ? moi : null), ici: o === genre || (o === 'sujets' && genre === 'sujet'),
    })),
    pied: PIED.map((k) => ({ cle: k, nom: t(`commun.pied.${k}`), u: va(k, l) })),
    fil: chemin,
    donnees: [
      { '@context': 'https://schema.org', '@type': 'WebPage', '@id': `${SITE}${u}`, url: SITE + u, name: titrePage, ...(detail && { description: detail }), inLanguage: l, dateModified: site.heure, isPartOf: { '@type': 'WebSite', '@id': `${SITE}/#site`, name: '195 Eyes', url: `${SITE}/` }, publisher: EDITEUR },
      ...(chemin.length > 1 ? [{ '@context': 'https://schema.org', '@type': 'BreadcrumbList', itemListElement: chemin.map((x, i) => ({ '@type': 'ListItem', position: i + 1, name: x.nom, item: SITE + x.u })) }] : []),
      ...donnees,
    ],
    ...reste,
  };
}
