// Les pages qui ne dépendent d'aucun pays : l'accueil d'une langue, les sujets, « Comparer », la liste des pays, les données.
import { createHash } from 'node:crypto';
import { LANGUES, SITE } from '../adresses.mjs';
import { reponse } from '../commun/sujet.js';
import { plier } from '../commun/titre.js';
import { EDITEUR, cadre, compter, formes, montrer, nomPays, titre, unParPays } from './cadre.mjs';
import { phraser, riche, valeurs } from './ecrites.mjs';
import { changement, evenement, mur, regardes } from './pays.mjs';

// Un pays dont la lecture a échoué a des journaux : il ne compte pas ici, sa place sur le mur le dit.
const muets = (site, l) => site.pays.filter((p) => !site.lus[p.code] && !site.echecs.has(p.code)).map((p) => ({ code: p.code, nom: nomPays(site, l, p.code) })).sort((a, b) => site.paroles[l].collation.compare(a.nom, b.nom));
const duJour = (site, l) => site.duJour.map((q) => ({ code: q, nom: site.nomsSujets[q][l], n: site.sujets[q].pays.length, u: site.adresse('sujet', l, q) }));
const parNom = (site, l, genre = 'aujourdhui') => site.pays.map((p) => ({ code: p.code, nom: nomPays(site, l, p.code), territoire: p.statut === 'territoire', medias: site.lus[p.code]?.medias ?? 0, u: site.adresse(genre, l, p.code) }))
  .sort((a, b) => site.paroles[l].collation.compare(a.nom, b.nom));

// La racine ne dépend d'aucune langue : un robot y trouve les six portes.
export const racine = (site) => ({
  l: 'en', sens: 'ltr', genre: 'racine', u: '/', titre: '195 Eyes', description: site.paroles.en('commun.slogan'), indexer: true, heure: site.heure, nLus: Object.keys(site.lus).length, canonique: `${SITE}/`, parDefaut: `${SITE}/`, onglets: [], moi: null,
  langues: LANGUES.map((l) => ({ l, u: site.adresse('aujourdhui', l) })), donnees: [{ '@context': 'https://schema.org', '@type': 'WebSite', '@id': `${SITE}/#site`, name: '195 Eyes', url: `${SITE}/`, inLanguage: LANGUES, publisher: EDITEUR }],
  portes: LANGUES.map((l) => ({ l, sens: l === 'ar' ? 'rtl' : 'ltr', nom: site.paroles[l]('commun.langue'), slogan: site.paroles[l]('commun.slogan'), u: site.adresse('aujourdhui', l) })), corps: {},
});

export function accueil(site, l) {
  const t = site.paroles[l];
  return cadre(site, l, 'aujourdhui', {
    seo: 'aujourdhui', vars: { lus: Object.keys(site.lus).length },
    donnees: [{ '@context': 'https://schema.org', '@type': 'WebSite', '@id': `${SITE}/#site`, name: '195 Eyes', url: `${SITE}/`, inLanguage: l, description: t('commun.slogan'), publisher: EDITEUR }],
    corps: {
      accueil: true, enCours: site.enCours, regardes: regardes(site, l, 12), sujets: duJour(site, l), pays: parNom(site, l),
      // Ici, un œil ouvert veut dire : ailleurs, on parle de ce pays. Un pays encore en vérification n'a pas un œil fermé, il attend.
      mur: mur(site, l, Object.fromEntries(Object.entries(site.vues).filter(([, v]) => v.n).map(([c, v]) => [c, v.n]))).map((y) => (site.vues[y.code]?.attente ? { ...y, etat: 'vide', dit: t('commun.oeil.attente', formes(site, l, y.code, '2')) } : y)),
    },
  });
}

// Un sujet, plié pour les petits fichiers ou pour sa page : un titre par pays d'abord.
export function brutSujet(site, l, q, combien) {
  const s = site.sujets[q];
  return { c: q, n: site.nomsSujets[q][l], p: s.pays, t: montrer(site, s.t, l, combien, unParPays()).map((x) => plier(x, l)) };
}
const ouvertsSujet = (site, q) => Object.fromEntries(site.sujets[q].pays.map(([c, a]) => [c, a / (site.lus[c]?.articles || 1)]));

export function sujets(site, l) {
  const t = site.paroles[l];
  return cadre(site, l, 'sujets', { seo: 'sujets', fil: [{ nom: t('commun.onglets.sujets'), u: site.adresse('sujets', l) }], corps: { sujets: duJour(site, l), muets: muets(site, l), mur: mur(site, l, {}), premier: (() => { const [x] = duJour(site, l); const q = x && Object.keys(site.sujets).find((k) => site.adresse('sujet', l, k) === x.u); return q && { ...x, mur: mur(site, l, ouvertsSujet(site, q)) }; })() } });
}

export function sujet(site, l, q) {
  const t = site.paroles[l]; const r = reponse(brutSujet(site, l, q, 20), l, (c) => nomPays(site, l, c), Object.keys(site.lus).length, site.auMoins);
  r.formes2 = formes(site, l, r.premier, '2');
  return cadre(site, l, 'sujet', {
    code: q, seo: 'sujet', vars: { sujet: r.nom }, indexer: r.n >= 10, flux: site.adresse('flux-sujet', l, q),
    fil: [{ nom: t('commun.onglets.sujets'), u: site.adresse('sujets', l) }, { nom: r.nom, u: site.adresse('sujet', l, q) }],
    corps: { reponse: r, sujets: duJour(site, l), muets: muets(site, l), mur: mur(site, l, ouvertsSujet(site, q)) },
  });
}

export function comparer(site, l) {
  const t = site.paroles[l];
  const evenements = site.comparer.map((x) => {
    const e = evenement(site, l, x.evenement); const garde = unParPays();
    const gardees = x.lignes.filter((y) => montrer(site, [y.t], l, 1).length && garde(site.titres[y.t]));
    const faire = (avec) => gardees.map((y) => titre(site, site.titres[y.t], l, avec ? y.mots : {}));
    // Un mot surligné seul n'a rien en face : il en faut deux, dans les titres qu'on lit, ou aucun.
    const marque = (y) => (y.mots.t ?? y.mots.o).some(([, m]) => m);
    let lignes = faire(true); if (lignes.slice(0, 7).filter(marque).length < 2) lignes = faire(false);
    if (!e || lignes.length < 2) return null;
    const sept = lignes.slice(0, 7); const surligne = sept.some(marque);
    return { ...e, intro: t(surligne ? 'comparer.intro' : 'comparer.intro_sans_mots', { n: sept.length }), compte: compter(t, 'pays', e.n), lignes: sept, autres: lignes.slice(7) };
  }).filter(Boolean);
  return cadre(site, l, 'comparer', { seo: 'comparer', fil: [{ nom: t('commun.onglets.comparer'), u: site.adresse('comparer', l) }], corps: { evenements } });
}

// Sans pays choisi : les événements dont on parle dans au moins trente pays, et quelles presses les ont presque manqués.
// Sept pays parmi cent : un tirage que le jour et le rang de l'événement décident, le même dans les six langues. Rangés par nom, les mêmes
// reviendraient toujours ; et le rang seul (« e1 ») donnerait chaque jour la même liste.
const SEPT = 7; const sort = (k, c) => createHash('sha256').update(`${k} ${c}`).digest('hex');
export const tirer = (k, xs) => { const gardes = new Set(xs.map((x) => x.code).sort((a, b) => (sort(k, a) < sort(k, b) ? -1 : 1)).slice(0, SEPT)); return xs.filter((x) => gardes.has(x.code)); };
export function inapercuMonde(site, l) {
  const t = site.paroles[l]; const manque = {};
  for (const [c, v] of Object.entries(site.vues)) if (Array.isArray(v.inapercu)) for (const x of v.inapercu) (manque[x.evenement] ??= []).push(c);
  const liste = Object.entries(manque).map(([k, cs]) => { const e = evenement(site, l, k); return e && { ...e, compte: compter(t, 'pays', e.n), manque: cs.map((c) => ({ code: c, nom: nomPays(site, l, c), u: site.adresse('inapercu', l, c) })).sort((a, b) => t.collation.compare(a.nom, b.nom)) }; })
    .filter(Boolean).map((e) => ({ ...e, sept: tirer(`${site.heure.slice(0, 10)} ${e.code}`, e.manque) })).sort((a, b) => b.n - a.n || (a.code < b.code ? -1 : 1)).slice(0, 10);
  return cadre(site, l, 'inapercu', { seo: 'inapercu', fil: [{ nom: t('commun.onglets.inapercu'), u: site.adresse('inapercu', l) }], corps: { monde: true, pasCherche: !Object.values(site.vues).some((v) => Array.isArray(v.inapercu)), liste, pays: parNom(site, l, 'inapercu') } });
}

export function pays(site, l) {
  const t = site.paroles[l];
  return cadre(site, l, 'pays', { seo: 'liste_pays', fil: [{ nom: t('commun.onglets.pays'), u: site.adresse('pays', l) }], corps: { liste: parNom(site, l, 'pays') } });
}

export function donnees(site, l, jours) {
  const t = site.paroles[l]; const nom = (c) => nomPays(site, l, c); const parts = [];
  // Assez lu pour comparer : cinq médias et cent articles de chaque côté, et huit articles au moins dans le sens qui parle beaucoup.
  const assezLu = (c) => site.lus[c]?.medias >= 5 && site.lus[c].articles >= 100;
  for (const [c, v] of Object.entries(site.vues)) for (const [de, x] of Object.entries(v.parlent ?? {})) if (x.articles >= 8 && assezLu(de) && assezLu(c)) parts.push([de, c, x.part]);
  const vus = {}; const pasTrop = ([a, b]) => { if ((vus[a] ?? 0) >= 2 || (vus[b] ?? 0) >= 2) return false; vus[a] = (vus[a] ?? 0) + 1; vus[b] = (vus[b] ?? 0) + 1; return true; };
  const part = (a, b) => site.vues[b]?.parlent?.[a]?.part ?? 0;
  // Un regard n'est « non rendu » que si le compte du premier pays est prêt : sinon, on ne sait pas.
  const nonRendus = parts.filter(([a, b, p]) => p >= 0.002 && site.vues[a] && !site.vues[a].attente && site.vues[a].reste[b] === undefined && part(b, a) < p / 10)
    .sort((x, y) => y[2] - x[2] || (x[0] + x[1] < y[0] + y[1] ? -1 : 1)).filter(pasTrop).slice(0, 20)
    .map(([a, b, p]) => ({ code: a, vers: b, u: `${site.adresse('aujourdhui', l, b)}#${a}`, phrase: t('donnees.non_rendus.ligne', { ...formes(site, l, b), ...formes(site, l, a, '2'), part: t.part(part(b, a)), part2: t.part(p) }) }));
  const monte = Object.entries(site.vues).flatMap(([c, v]) => (v.change ?? []).map((x) => ({ code: c, nom: nom(c), fois: x.fois, u: site.adresse('aujourdhui', l, c), ...changement(site, l, x, c) }))).sort((a, b) => b.fois - a.fois || (a.code < b.code ? -1 : 1)).slice(0, 20);
  const fichiers = jours.map((j) => ({ jour: j, date: j.length > 7 ? t.jour(j) : j, json: `/donnees/195-eyes.com-${j}.json`, csv: `/donnees/195-eyes.com-${j}.csv` }));
  const { titre: titreMode, ...regles } = site.textes[l].donnees.mode; const v = valeurs(site, l);
  return cadre(site, l, 'donnees', {
    seo: 'donnees', fil: [{ nom: t('commun.onglets.donnees'), u: site.adresse('donnees', l) }],
    donnees: [{
      '@context': 'https://schema.org', '@type': 'Dataset', name: t('seo.jeu.nom'), description: t('seo.jeu.detail'), url: SITE + site.adresse('donnees', l), inLanguage: l, isAccessibleForFree: true,
      license: 'https://creativecommons.org/licenses/by/4.0/', dateModified: site.heure, ...(jours.length && { temporalCoverage: `${jours.at(-1)}/${jours[0]}` }),
      distribution: fichiers.slice(0, 1).flatMap((x) => [{ '@type': 'DataDownload', encodingFormat: 'text/csv', contentUrl: SITE + x.csv }, { '@type': 'DataDownload', encodingFormat: 'application/json', contentUrl: SITE + x.json }]),
    }],
    corps: {
      regardes: regardes(site, l, 220).map((x) => ({ ...x, medias: site.lus[x.code]?.medias ?? 0 })), nonRendus, monte, recul: site.recul, enCours: site.enCours, fichiers, matrice: '/d/matrice.json', licence: riche(site, l, t('donnees.telecharger.licence')),
      citation: fichiers[0] && t('donnees.telecharger.citation', { date: fichiers[0].date, adresse: SITE + site.adresse('donnees', l) }),
      mode: { titre: titreMode, regles: Object.values(regles).map((s) => phraser(site, l, s, v)).filter(Boolean).map((s) => riche(site, l, s)) },
    },
  });
}
// Le tableau complet, demandé seulement par qui veut le trier : pour chaque pays regardé, [rang du pays qui regarde, part en millionièmes, articles].
export const matrice = (site) => {
  const codes = site.pays.map((p) => p.code);
  return { heure: site.heure, codes, medias: codes.map((c) => site.lus[c]?.medias ?? 0), parts: Object.fromEntries(codes.filter((c) => site.vues[c]?.n).map((c) => [c, Object.entries(site.vues[c].parlent).map(([de, x]) => [codes.indexOf(de), Math.round(x.part * 1e6), x.articles])])) };
};
