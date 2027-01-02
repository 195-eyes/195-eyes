// Ce que chaque fil fabrique. Un paquet de travail rend une liste de fichiers ; il ne dépend que de l'édition, jamais du fil ni de l'ordre.
import fs from 'node:fs';
import path from 'node:path';
import { gzipSync } from 'node:zlib';
import { ECRITES, LANGUES, fichier } from './adresses.mjs';
import { casier, cles, motsDe } from './commun/chercher.js';
import { nettoyer } from './commun/echapper.js';
import { enSilence } from './commun/silence.js';
import { controleur, periodes } from './lire.mjs';
import { page } from './page.mjs';
import { ecrite, perdue } from './pages/ecrites.mjs';
import * as monde from './pages/monde.mjs';
import { aujourdhui, fiche, inapercu } from './pages/pays.mjs';
import { ajuster, peser } from './poids.mjs';
import { csv, flux, fluxSujet, jours, lireJour } from './sorties.mjs';

const PREUVE = 160_000; // octets par petit fichier de preuve, avant compression : trente mille environ après
const texte = (o) => `${JSON.stringify(o)}\n`;

export function paquets(site) {
  return [['commun'], ...LANGUES.map((l) => ['langue', l]), ...site.pays.map((p) => ['pays', p.code]), ...LANGUES.flatMap((l) => [0, 1, 2, 3].map((n) => ['sujets', l, n])), ['cherche'], ['noms'], ...jours(site).map((j) => ['jour', j])];
}
// Des casiers en puissances de deux : leur nombre ne bouge presque jamais d'une édition à l'autre.
export const casiers = (site) => {
  const deux = (n, min, max) => Math.min(max, Math.max(min, 2 ** Math.ceil(Math.log2(Math.max(1, n)))));
  return { noms: deux(site.nommes.length / 60, 16, 128), sujets: deux(Object.keys(site.sujets).length / 12, 16, 128), cherche: deux(site.nommes.length / 8, 64, 512) };
};

export function faire(site, [genre, a, b], { peau, communs }) {
  const r = [];
  const poser = (f, contenu) => { const petit = f.startsWith('d/'); r.push({ f, contenu, ...(petit && { gz: gzipSync(contenu).length, petit }) }); };
  const publier = (v, l, u = v.u) => {
    const s = page(v, site.paroles[l], peau, communs);
    r.push({ f: u === '/' ? 'index.html' : fichier(u), contenu: s, u, genre: v.genre, l, indexer: v.indexer, canonique: v.canonique, vit: !ECRITES.includes(v.genre), ...peser(v, s, peau, communs), liens: [...new Set([...s.matchAll(/ (?:href|src|data-preuve|data-matrice)="(\/[^"#?]*)/g)].map((m) => m[1]))] });
  };
  if (genre === 'commun') {
    publier(monde.racine(site), 'en');
    publier(ecrite(site, 'en', 'robot', { adresse: '/robot' }), 'en', '/robot');
    publier({ ...perdue(site, 'en'), u: '/404' }, 'en');
    poser('d/matrice.json', texte(monde.matrice(site)));
  } else if (genre === 'langue') {
    publier(monde.accueil(site, a), a); publier(monde.sujets(site, a), a); publier(monde.comparer(site, a), a);
    publier(monde.inapercuMonde(site, a), a); publier(monde.pays(site, a), a); publier(monde.donnees(site, a, jours(site)), a);
    for (const g of [...ECRITES, 'choix']) publier(ecrite(site, a, g), a);
    publier(perdue(site, a), a);
    for (const q of site.pages) { publier(monde.sujet(site, a, q), a); poser(fichier(site.adresse('flux-sujet', a, q)), fluxSujet(site, a, q)); }
  } else if (genre === 'pays') {
    const preuves = lirePreuves(site, a); site.preuves = { [a]: preuves.carte };
    preuves.parties.forEach((x, i) => poser(`d/preuves/${a}-${i}.json`, texte(x)));
    for (const l of LANGUES) {
      ajuster((parPays) => { const n = r.length; publier(aujourdhui(site, l, a, { parPays }), l); return r.splice(n)[0]; }, (x) => r.push(x));
      publier(inapercu(site, l, a), l); publier(fiche(site, l, a), l);
      poser(fichier(site.adresse('flux', l, a)), flux(site, l, a));
    }
  } else if (genre === 'sujets') {
    const n = casiers(site).sujets; const tas = {};
    for (const q of Object.keys(site.sujets)) { const k = Number(q.slice(1)) % n; if (k % 4 === b) { const { c, ...x } = monde.brutSujet(site, a, q, 12); (tas[k] ??= {})[c] = { c, ...x }; } }
    for (let k = b; k < n; k += 4) poser(`d/sujets/${a}/${k}.json`, texte(tas[k] ?? {}));
  } else if (genre === 'noms') {
    const n = casiers(site).noms; const tas = Array.from({ length: n }, () => ({}));
    for (const x of site.nommes) tas[Number(x.code.slice(1)) % n][x.code] = LANGUES.map((l) => x.noms[l]);
    tas.forEach((x, k) => poser(`d/noms/${k}.json`, texte(x)));
  } else if (genre === 'cherche') {
    const n = casiers(site).cherche; const tas = Array.from({ length: n }, () => []);
    for (const x of site.nommes) {
      const noms = LANGUES.map((l) => x.noms[l]); const deja = new Set(noms.map((s) => motsDe(s).join(' ')));
      const autres = Object.values(x.mots).flat().filter((s) => typeof s === 'string').map((s) => nettoyer(s, 60)).filter((s) => { const k = motsDe(s).join(' '); return k && !deja.has(k) && deja.add(k); });
      // Chaque casier ne garde d'un sujet que les autres mots qui l'y ont rangé : le fichier reste petit.
      const ou = new Map(noms.flatMap(cles).map((c) => [casier(c, n), []]));
      for (const s of autres) for (const c of new Set(cles(s).map((k) => casier(k, n)))) ou.set(c, [...(ou.get(c) ?? []), s]);
      for (const [c, mots] of ou) tas[c].push([x.code, site.sujets[x.code]?.pays.length ?? 0, noms, ...(mots.length ? [mots] : [])]);
    }
    tas.forEach((x, k) => poser(`d/cherche/${k}.json`, texte(x.sort((y, z) => z[1] - y[1] || (y[0] < z[0] ? -1 : 1)))));
  } else if (genre === 'jour') {
    const x = lireJour(site, a);
    poser(`donnees/195-eyes.com-${a}.json`, texte({ source: '195 Eyes, https://195-eyes.com', licence: 'CC BY 4.0, https://creativecommons.org/licenses/by/4.0/', jour: a, ...x }));
    poser(`donnees/195-eyes.com-${a}.csv`, csv(a, x));
  } else throw new Error(`paquet inconnu : ${genre}`);
  return r;
}

// La preuve d'un pays, coupée en petits fichiers : un appui n'en demande qu'un. `carte` : dans lequel est chaque pays qui parle.
function lirePreuves(site, c) {
  const f = path.join(site.edition, 'preuves', `${c}.json`); const parlent = site.vues[c]?.parlent; const parties = []; const carte = {};
  if (!parlent || site.sommeil || !fs.existsSync(f)) return { parties, carte };
  const brut = JSON.parse(fs.readFileSync(f, 'utf8')); let taille = Infinity;
  for (const de of Object.keys(parlent).sort()) {
    if (!brut[de]) continue;
    const liste = brut[de].liste.map((x) => ligne(site, de, x)).filter(Boolean);
    if (!liste.length && !(Number(brut[de].autres?.articles) > 0)) continue; // une preuve vide ne prouve rien : pas de bouton
    const x = { liste, autres: { articles: Number(brut[de].autres?.articles) || 0, medias: Number(brut[de].autres?.medias) || 0 } }; const n = JSON.stringify(x).length;
    if (taille + n > PREUVE) { parties.push({}); taille = 0; }
    parties.at(-1)[de] = x; taille += n; carte[de] = `/d/preuves/${c}-${parties.length - 1}.json`;
  }
  return { parties, carte };
}
function ligne(site, de, [o, m, u, h, l, s, etat, proprio]) {
  let a; try { a = new URL(u); } catch { return null; }
  const titre = nettoyer(o); if (a.protocol !== 'https:' || a.username || (o && !titre)) return null;
  const age = Date.parse(site.heure) - Date.parse(h); if (!(age >= -36e5 && age <= 2 * 864e5)) return null; // illisible, daté de demain, ou de plus de deux jours
  const silence = s ? periodes(s, `preuves.${de}`) : site.silences.get(u) ?? null;
  if (silence && enSilence(silence, Date.parse(site.heure), Date.parse(site.prochaine) + 3 * 36e5)) return null;
  const v = [0, a.href, nettoyer(m, 80), de, h, /^[a-z-]{2,12}$/i.test(l) ? l : 'und', titre, 0, 0, controleur(etat, site.codes) ?? 0, silence ?? 0, proprio ? nettoyer(proprio, 90) : 0, site.reponses.get(a.href) ?? 0]; while (!v.at(-1)) v.pop();
  return v;
}
