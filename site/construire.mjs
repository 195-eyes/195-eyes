// Fabrique le site : lit une édition, écrit un dossier de fichiers tout prêts.
//
//   node site/construire.mjs <edition> <sortie> [--fils 4] [--comptages <dossier>] [--partage <dossier>] [--essai] [--sommeil]
//
// La même édition donne les mêmes octets. Une page trop lourde, un lien mort, un texte qui manque : tout s'arrête, et l'ancienne sortie
// n'est pas touchée. `--essai` accepte une langue pas encore traduite ou un chiffre obligatoire absent ; sans lui, ils sont refusés.
// `--sommeil` : sans aucun titre, pour le jour où plus rien ne se met à jour.
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';
import { gzipSync } from 'node:zlib';
import { LANGUES } from './adresses.mjs';
import { assembler, enferme, module, styles, textesUtiles } from './assembler.mjs';
import { RACINE, lireSite, lireTextes } from './lire.mjs';
import { ENLIGNE, modules } from './page.mjs';
import { BUDGETS, depasse, sorte } from './poids.mjs';
import { entetes, llms, manifeste, plans, robots, securite } from './sorties.mjs';
import { casiers, faire, paquets } from './taches.mjs';

const ICI = path.join(RACINE, 'site');
export const PEAU = 'peau-gouache'; // le dossier du design ; un autre dossier qui rend le même objet `peau` le remplace
export const chargerPeau = async (nom) => (await import(new URL(`./${nom}/peau.mjs`, import.meta.url))).peau;
// La loi demande le téléphone de l'hébergeur sur la page légale : sans lui, sa phrase disparaîtrait et la page serait incomplète.
const OBLIGES = ['telephone_hebergeur'];
const empreinte = (s) => createHash('sha256').update(s).digest('hex').slice(0, 12);

// Les fichiers communs à toutes les pages. Leur nom porte leur empreinte : ils se gardent un an, et changent de nom s'ils changent.
export function faireCommuns(site, peau, dossierPartage = null) {
  const dossier = fileURLToPath(peau.dossier); const lire = (f) => fs.readFileSync(path.join(dossier, f)); const nav = (f) => path.join(ICI, 'navigateur', `${f}.js`);
  const fichiers = {}; const poids = {};
  const poser = (nom, contenu) => {
    const { name, ext } = path.parse(nom); const u = `/x/${name}.${empreinte(contenu)}${ext}`;
    fichiers[u.slice(1)] = contenu; poids[u] = /^\.(woff2|png|webp)$/.test(ext) ? contenu.length : gzipSync(contenu).length; return u;
  };
  const polices = Object.fromEntries(peau.polices.map((p) => [p, poser(`${p}.woff2`, lire(`polices/${p}.woff2`))]));
  const images = Object.fromEntries((peau.images ?? []).filter((f) => !peau.dedans?.includes(f)).map((f) => [f, poser(`${f}.webp`, lire(`images/${f}.webp`))]));
  const css = poser(peau.css, styles(lire(peau.css).toString('utf8').replaceAll('\r', '')).replace(/url\("polices\/([\w-]+)\.woff2"\)/g, (_, p) => `url("${polices[p]}")`).replace(/url\("images\/([\w-]+)\.webp"\)/g, (_, f) => `url("${peau.dedans?.includes(f) ? `data:image/webp;base64,${lire(`images/${f}.webp`).toString('base64')}` : images[f]}")`));
  const icones = Object.fromEntries(peau.icones.map((f) => [f, poser(f, lire(`icones/${f}`))]));
  const icone = `data:image/svg+xml,${lire('icones/icone.svg').toString('utf8').trim().replace(/["#%<>]/g, encodeURIComponent)}`;
  const scripts = { image: poser('image.js', module(path.join(dossier, peau.image), { peau: dossier })), qr: poser('qr.js', module(nav('qr'), { peau: dossier })) };
  const IMAGES = Object.fromEntries((peau.peintes ?? []).map((f) => [f, images[f]]));
  const donner = new Map(); const code = assembler(nav('base'), { peau: dossier, donner }); const suites = Object.fromEntries(modules.map((m) => [m, assembler(nav(m), { peau: dossier, pris: donner })]));
  for (const m of modules) scripts[m] = poser(`${m}.js`, suites[m]);
  const tout = [code, ...Object.values(suites)].join('\n');
  const langues = Object.fromEntries(LANGUES.map((l) => {
    const utiles = textesUtiles(tout, site.textes[l]); const TEXTES = { ...utiles, commun: { ...utiles.commun, vous: site.textes[l].commun.vous } };
    const PAYS = site.pays.map((p) => [p.code, site.adresse('aujourdhui', l, p.code).split('/').at(-1), p.noms.en, site.paysDe[l][p.code]]).sort((a, b) => site.paroles[l].collation.compare(a[3].nom, b[3].nom));
    const FICHIERS = { image: scripts.image, qr: scripts.qr, inapercu: site.adresse('inapercu', l), sujets_: site.adresse('sujets', l), langues: LANGUES, casiers: casiers(site) };
    return [l, { base: poser(`base-${l}.js`, `const TEXTES=${JSON.stringify(TEXTES)};\nconst PAYS=${JSON.stringify(PAYS)};\nconst FICHIERS=${JSON.stringify(FICHIERS)};\nconst IMAGES=${JSON.stringify(IMAGES)};\n${code}`), manifeste: poser(`manifeste-${l}.webmanifest`, manifeste(site, l, peau, icones)) }];
  }));
  const enligne = Object.fromEntries(ENLIGNE.map((n) => [n, enferme(nav(n))]));
  const fuseaux = JSON.parse(fs.readFileSync(path.join(ICI, 'fuseaux.json'), 'utf8'));
  const bouts = Object.fromEntries(LANGUES.map((l) => [l, Object.fromEntries(site.pays.map((p) => [p.code, site.adresse('aujourdhui', l, p.code).split('/').at(-1)]))]));
  // À la racine, sans lien dans la page : l'iPhone la trouve là, et aucun autre navigateur ne la charge pour rien.
  fichiers['apple-touch-icon.png'] = lire('icones/icone-180.png');
  // Beaucoup d'outils demandent l'icône à cette adresse, sans lire la page ; les moteurs, eux, lisent le logo carré dans les données de la page.
  fichiers['favicon.ico'] = lire('icones/favicon.ico'); fichiers['logo.png'] = lire('icones/logo-carre.png');
  fichiers['partage.png'] = lire(`icones/${peau.partage}`);
  // Les images de partage vivent hors du dépôt, qui resterait lourd pour toujours. Sans elles, chaque page montre l'image générale.
  const partages = dossierPartage ? LANGUES.flatMap((l) => fs.readdirSync(path.join(dossierPartage, l)).filter((x) => /^(?:[A-Z]{2}|[a-z]+)\.jpg$/.test(x)).sort().map((x) => `p/${l}/${x}`)) : [];
  fichiers['hors-ligne.js'] = `const RIEN=${JSON.stringify(Object.fromEntries(LANGUES.map((l) => [l, site.textes[l].commun.etats.hors_ligne_rien])))};\n${assembler(nav('hors-ligne'))}`;
  for (const f of peau.licences) fichiers[`licences/${f}`] = lire(`polices/${f}`);
  return { fichiers, communs: { css, polices, icones, icone, images, langues, partages, poids, ...scripts }, enligne, depart: { racine: { a: bouts, z: fuseaux }, langues: bouts } };
}

const ecrire = (sortie, f, contenu) => { const p = path.join(sortie, f); fs.mkdirSync(path.dirname(p), { recursive: true }); fs.writeFileSync(p, contenu); };

// Un fil lit l'édition une fois, puis demande du travail tant qu'il en reste. Les textes des pages ne traversent jamais d'un fil à l'autre.
async function travailler({ options, neuf }) {
  const site = lireSite({ ...options, textes: lireTextes(options.textes) }); const peau = await chargerPeau(options.peau);
  const { communs, enligne, depart } = faireCommuns(site, peau, options.partage);
  parentPort.on('message', (tache) => {
    if (!tache) { parentPort.close(); return; }
    try {
      const faits = faire(site, tache, { peau, communs: { communs, enligne, depart, ...communs } });
      parentPort.postMessage({ faits: faits.map(({ contenu, ...x }) => { ecrire(neuf, x.f, contenu); return { ...x, octets: Buffer.byteLength(contenu) }; }), tus: [...site.silencieux] });
    } catch (e) { parentPort.postMessage({ erreur: `${tache.join(' ')} : ${e.stack}` }); }
  });
  parentPort.postMessage({ pret: true });
}

export async function construire({ edition, sortie, fils = Math.min(4, os.availableParallelism()), textes, referentiel, comptages, partage, peau = PEAU, essai = false, sommeil = false, dire = console.log }) {
  const debut = Date.now(); const neuf = `${sortie}.neuf`; const options = { edition, textes, referentiel, comptages, partage, peau, sommeil };
  const lus = lireTextes(textes);
  if (lus.provisoire.length && !essai) throw new Error(`pas de textes en ${lus.provisoire.join(', ')} : le site ne se publie pas à moitié traduit (« --essai » pour regarder quand même)`);
  if (fs.existsSync(sortie) && fs.readdirSync(sortie).length && !(fs.existsSync(path.join(sortie, '_headers')) && fs.existsSync(path.join(sortie, 'x')))) throw new Error('ce dossier de sortie contient autre chose qu’un site construit ici : je n’y touche pas');
  fs.rmSync(neuf, { recursive: true, force: true });
  const site = lireSite({ ...options, textes: lus }); const dessin = await chargerPeau(peau);
  const absents = OBLIGES.filter((k) => !(k in site.mesures)); if (absents.length && !essai) throw new Error(`mesures.json : ${absents.join(', ')} manque, la page légale serait incomplète`);
  const { fichiers, communs, enligne } = faireCommuns(site, dessin, partage); for (const f of communs.partages) fichiers[f] = fs.readFileSync(path.join(partage, f.slice(2)));

  const reste = paquets(site); const faits = []; const tus = new Set();
  await Promise.all(Array.from({ length: Math.max(1, fils) }, () => new Promise((ok, non) => {
    const w = new Worker(new URL(import.meta.url), { workerData: { yeux: true, options, neuf } });
    w.on('message', (m) => {
      if (m.erreur) { reste.length = 0; w.terminate(); non(new Error(m.erreur)); return; }
      if (m.faits) { faits.push(...m.faits); m.tus.forEach((x) => tus.add(x)); }
      w.postMessage(reste.shift() ?? null);
    });
    w.on('error', non); w.on('exit', ok);
  })));

  const pages = faits.filter((x) => x.u).sort((a, b) => (a.u < b.u ? -1 : 1));
  const suite = { ...fichiers, ...plans(site, pages), 'robots.txt': robots(site), 'llms.txt': llms(site), 'etat.json': `${JSON.stringify({ heure: site.heure, prochaine: site.prochaine, ...(sommeil && { sommeil }) })}\n`, '.well-known/security.txt': securite(site), _headers: entetes(enligne) };
  for (const [f, c] of Object.entries(suite)) { ecrire(neuf, f, c); faits.push({ f, octets: Buffer.byteLength(c) }); }

  const bilan = verifier(site, faits, pages, communs, tus);
  if (bilan.fautes.length) throw new Error(`${bilan.fautes.length} faute(s) :\n${bilan.fautes.slice(0, 30).join('\n')}`);
  const vieux = `${sortie}.vieux`; fs.rmSync(vieux, { recursive: true, force: true });
  if (fs.existsSync(sortie)) fs.renameSync(sortie, vieux);
  fs.renameSync(neuf, sortie); fs.rmSync(vieux, { recursive: true, force: true });
  bilan.secondes = (Date.now() - debut) / 1000;
  raconter(site, bilan, dire);
  return bilan;
}

export function verifier(site, faits, pages, communs, tus) {
  const fautes = []; const noms = new Set(); const octets = faits.reduce((n, x) => n + x.octets, 0);
  for (const x of faits) { if (noms.has(x.f)) fautes.push(`deux fichiers au même endroit : ${x.f}`); noms.add(x.f); if (x.octets > BUDGETS.octets) fautes.push(`${x.f} : ${x.octets} octets`); if (x.petit && x.gz > BUDGETS.petit) fautes.push(`${x.f} : ${Math.round(x.gz / 1024)} Ko, ${BUDGETS.petit / 1024} au plus`); }
  if (faits.length > BUDGETS.fichiers) fautes.push(`${faits.length} fichiers, ${BUDGETS.fichiers} au plus`);
  for (const p of pages) for (const k of depasse(p)) fautes.push(`${p.u} : ${k} ${p[k]}, ${BUDGETS[sorte(p)][k]} au plus`);
  // Aucun lien mort : chaque adresse intérieure mène à un fichier de cette même construction.
  const la = (u) => noms.has(u.slice(1)) || noms.has(`${u.slice(1)}.html`) || noms.has(`${u.slice(1)}index.html`);
  const morts = new Map(); for (const p of pages) for (const u of p.liens) if (!la(u) && !morts.has(u)) morts.set(u, p.u);
  for (const [u, p] of morts) fautes.push(`lien mort : ${u}, dans ${p}`);
  return { fautes, fichiers: faits.length, octets, pages, petits: faits.filter((x) => x.petit), js: Object.fromEntries(Object.entries(communs.poids).filter(([u]) => u.endsWith('.js'))), css: communs.poids[communs.css], tus: [...tus].sort() };
}

function raconter(site, b, dire) {
  const ko = (n) => `${Math.round(n / 1024)} Ko`; const pire = (xs, k) => xs.reduce((a, x) => (x[k] > (a?.[k] ?? -1) ? x : a), null);
  dire(`${b.pages.length} pages, ${b.fichiers} fichiers, ${Math.round(b.octets / 1048576)} Mio, en ${b.secondes.toFixed(1)} s`);
  for (const s of ['accueil', 'autre']) { const x = pire(b.pages.filter((p) => sorte(p) === s), 'total'); const q = pire(b.pages.filter((p) => sorte(p) === s), 'requetes'); dire(`${s} : la plus lourde ${x.u}, ${ko(x.total)} (page ${ko(x.html)}, JavaScript ${ko(x.js)}) ; ${q.requetes} requêtes au plus`); }
  const p = pire(b.petits, 'gz'); if (p) dire(`petits fichiers : ${b.petits.length}, le plus lourd ${p.f}, ${ko(p.gz)}`);
  const moins = b.pages.filter((x) => x.parPays < 3); if (moins.length) dire(`${moins.length} pages montrent moins de trois titres par pays, pour rester légères`);
  dire(`${b.pages.filter((x) => x.indexer).length} pages pour les moteurs ; ${site.compte.refuses} titres refusés, ${site.compte.tus} tus par le silence électoral`);
  if (b.tus.length) dire(`chiffres pas encore mesurés, leurs phrases ne se montrent pas : ${b.tus.join(', ')}`);
  if (site.provisoire.length) dire(`ESSAI : pas de textes en ${site.provisoire.join(', ')}, l'anglais les remplace`);
}

if (!isMainThread && workerData?.yeux) await travailler(workerData);
else if (isMainThread && process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const a = process.argv.slice(2); const option = (n) => { const i = a.indexOf(`--${n}`); return i < 0 ? undefined : a.splice(i, 2)[1]; };
  const fils = option('fils'); const comptages = option('comptages'); const partage = option('partage'); const essai = a.includes('--essai'); const sommeil = a.includes('--sommeil'); const [edition, sortie] = a.filter((x) => !x.startsWith('--'));
  if (!edition || !sortie) { console.error('node site/construire.mjs <edition> <sortie> [--fils 4] [--comptages <dossier>] [--essai]'); process.exit(2); }
  try { await construire({ edition, sortie: path.resolve(sortie), essai, sommeil, comptages, partage, ...(fils && { fils: Number(fils) }) }); } catch (e) { console.error(e.message); process.exit(1); }
}
