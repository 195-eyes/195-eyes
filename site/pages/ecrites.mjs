// Les pages écrites : comment ça marche, méthode, à propos, mentions légales, confidentialité, robot, mes choix, erreur.
// Leurs textes sont dans site/textes/ : une clé `titre` ouvre une partie, `l1`, `l2`… font une liste, le reste des paragraphes.
import { ECRITES } from '../adresses.mjs';
import { html } from '../commun/echapper.js';
import { entourer, isoler } from '../commun/mots.js';
import { cadre, compter } from './cadre.mjs';

const HORS_MOTEURS = new Set(['mentions', 'robot', 'choix']);
const PAGES = new Set(['aujourdhui', 'donnees', 'choix', ...ECRITES]);
// Ce qui n'est pas un texte : les deux lignes à ajouter à robots.txt, et le nom complet du robot.
const CODES = { 'robot.refuser.p1': 'User-agent: 195EyesBot\nDisallow: /', 'robot.reconnaitre.p1': '195EyesBot/1.0 (https://195-eyes.com/robot; contact@195-eyes.com)' };

// Un lien s'écrit [les mots](nom), un mot de code entre accents graves. Tout le reste est échappé.
export function riche(site, l, s) {
  const adresse = (nom) => { const u = PAGES.has(nom) ? site.adresse(nom, l) : site.liens[nom]?.replace('{langue}', l === 'pt' ? 'pt_BR' : l); if (!u) throw new Error(`${l} : lien inconnu dans les textes : ${nom}`); return u; };
  return html`${s.split(/(\[[^\]]+\]\([a-z0-9_]+\)|`[^`]+`)/).map((x, i) => {
    if (i % 2 === 0) return isoler(entourer(x, l));
    if (x[0] === '`') return html`<code dir="ltr">${x.slice(1, -1)}</code>`;
    const [, texte, nom] = x.match(/^\[([^\]]+)\]\((.+)\)$/); const u = adresse(nom); const mots = isoler(entourer(texte, l));
    return u.startsWith('http') ? html`<a href="${u}" rel="noopener">${mots}</a>` : html`<a href="${u}">${mots}</a>`;
  })}`;
}

// Un chiffre mesuré n'est jamais tapé à la main. S'il en manque un, sa phrase ne se montre pas, et la construction le dit.
export function valeurs(site, l) {
  const t = site.paroles[l]; const m = site.mesures;
  const somme = (k) => Object.values(site.lus).reduce((n, x) => n + x[k], 0);
  return {
    lus: t.n(Object.keys(site.lus).length), articles: compter(t, 'articles', somme('articles')), date: t.date(site.heure, 'UTC'), heure: t.heure(site.heure, 'UTC'),
    ...Object.fromEntries(Object.entries(m).map(([k, v]) => [k, typeof v === 'number' ? t.n(v) : /^\d{4}-\d\d-\d\d$/.test(v) ? t.jour(v) : v])),
  };
}
export function phraser(site, l, s, v, tus) {
  const manque = [...s.matchAll(/\{(\w+)\}/g)].map((x) => x[1]).filter((k) => !(k in v));
  if (manque.length) { manque.forEach((k) => tus?.add(k)); return null; }
  return s.replace(/\{(\w+)\}/g, (_, k) => v[k]);
}

export function blocs(site, l, chemin, o, { editeur = null } = {}) {
  const v = { ...valeurs(site, l), ...(editeur && { editeur }) }; const r = [];
  const sortie = (k, s) => { const p = phraser(site, l, s, v, site.silencieux); return p && riche(site, l, p); };
  for (const [k, x] of Object.entries(o)) {
    const ici = `${chemin}.${k}`;
    if (ici === 'mentions.reponse.publiees') { if (site.reponses?.size) r.push({ texte: riche(site, l, x) }, { reponses: [...site.reponses.values()].flat() }); continue; }
    if (typeof x === 'object') { const dedans = blocs(site, l, ici, x, { editeur }); if (dedans.some((b) => !b.titre)) r.push(...dedans); continue; }
    if (ici === 'mentions.editeur.nomme' && !editeur) continue;
    if (ici === 'mentions.editeur.anonyme' && editeur) continue;
    const s = sortie(k, x); if (!s) continue;
    if (k === 'titre') r.push({ titre: s }); else if (/^l\d+$/.test(k)) { if (r.at(-1)?.liste) r.at(-1).liste.push(s); else r.push({ liste: [s] }); } else r.push({ texte: s, chapo: k === 'chapo' });
    if (CODES[ici]) r.push({ code: CODES[ici] });
  }
  return r;
}

// `editeur` : le nom de l'éditeur, posé au tout dernier moment par site/mentions.mjs. La construction, elle, ne le connaît jamais.
export function ecrite(site, l, genre, { editeur = null, adresse = null } = {}) {
  const t = site.paroles[l]; const { titre: _, ...reste } = site.textes[l][genre === 'choix' ? 'suivre' : genre]; const titre = t(`${genre === 'choix' ? 'suivre' : genre}.titre`); const seo = site.textes[l].seo[genre] ? genre : null;
  return cadre(site, l, genre, {
    seo, ...(!seo && { titre }), indexer: !HORS_MOTEURS.has(genre), adresse, fil: [{ nom: t(`commun.pied.${genre}`), u: site.adresse(genre, l) }],
    corps: genre === 'choix' ? { nom: titre, choix: true, intro: riche(site, l, reste.intro), prive: reste.prive, accueil: reste.accueil, flux: reste.flux } : { nom: titre, blocs: blocs(site, l, genre, reste, { editeur }) },
  });
}

export function perdue(site, l) {
  const t = site.paroles[l];
  return cadre(site, l, '404', { titre: t('erreurs.introuvable'), indexer: false, adresse: `/${l}/404`, corps: { accueil: site.adresse('aujourdhui', l), sujets: site.adresse('sujets', l), pays: site.adresse('pays', l) } });
}
