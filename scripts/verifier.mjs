// Regarde le site de l'extérieur, juste après une publication : c'est bien cette édition, octet pour octet, avec ses protections, et rien d'ajouté.
//
//   node scripts/verifier.mjs <dossier publié> <https://adresse>
//
// LAISSEZ_PASSER  ouvre l'adresse d'essai, fermée au public
//
// Une seule faute, et le programme échoue : la machine remet alors la version d'avant (publier.mjs --revenir).
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const AGENT = '195EyesBot/1.0 (+https://195-eyes.com/robot)';
const ATTENDUS = {
  'content-security-policy': /default-src 'none'(?!.*unsafe-inline)/, 'strict-transport-security': /max-age=\d{8}/, 'x-content-type-options': /^nosniff$/,
  'referrer-policy': /./, 'permissions-policy': /./, 'cross-origin-opener-policy': /^same-origin$/,
};
const dormir = (ms) => new Promise((ok) => { setTimeout(ok, ms); });

// Les pages à relire : la racine, l'accueil de chaque langue, puis une poignée d'autres, toujours les mêmes pour un même dossier.
export function choisir(dossier, combien = 24) {
  const pages = fs.readdirSync(dossier, { recursive: true }).map((f) => f.replaceAll('\\', '/')).filter((f) => f.endsWith('.html') && f !== '404.html').sort();
  const tetes = pages.filter((f) => /^(?:[a-z]{2}\/)?index\.html$/.test(f)); const reste = pages.filter((f) => !tetes.includes(f));
  const pas = Math.max(1, Math.floor(reste.length / Math.max(1, combien - tetes.length)));
  return [...tetes, ...reste.filter((_, n) => n % pas === 0)].slice(0, combien);
}

export const adresse = (f) => `/${f.replace(/(?:^|(?<=\/))index\.html$/, '').replace(/\.html$/, '')}`;

export async function verifier(dossier, site, { passer = '', lire = fetch, attendre = 5000, essais = 12 } = {}) {
  const headers = { 'user-agent': AGENT, ...(passer && { 'x-laissez-passer': passer }) };
  const demander = (u) => lire(site + u, { headers, redirect: 'manual', signal: AbortSignal.timeout(30_000) });
  const local = (f) => fs.readFileSync(path.join(dossier, f));
  const { heure } = JSON.parse(local('etat.json')); let vue = '';
  // Une version neuve met quelques secondes à arriver partout.
  for (let n = 0; n < essais && vue !== heure; n++) {
    if (n) await dormir(attendre);
    try { vue = (await (await demander('/etat.json')).json()).heure; } catch { vue = 'rien'; }
  }
  if (vue !== heure) return [`le site montre l'édition « ${String(vue).slice(0, 20)} », pas « ${heure} »`];

  const fautes = [];
  for (const f of choisir(dossier)) {
    const u = adresse(f);
    try {
      const r = await demander(u); const corps = Buffer.from(await r.arrayBuffer());
      if (r.status !== 200) { fautes.push(`${u} : réponse ${r.status}`); continue; }
      if (!corps.equals(local(f))) fautes.push(`${u} : la page servie n'est pas celle du dossier`);
      if (r.headers.has('set-cookie')) fautes.push(`${u} : un cookie`);
      for (const [nom, motif] of Object.entries(ATTENDUS)) if (!motif.test(r.headers.get(nom) ?? '')) fautes.push(`${u} : en-tête ${nom}`);
    } catch (e) { fautes.push(`${u} : ${e.name}`); }
  }
  const perdue = await demander('/une-page-qui-n-existe-pas').then((r) => r.status, (e) => e.name);
  if (perdue !== 404) fautes.push(`une page perdue répond ${perdue}`);
  return fautes;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dossier, site] = process.argv.slice(2);
  if (!dossier || !/^https:\/\/(?:[a-z]+\.)?195-eyes\.com$/.test(site ?? '')) throw new Error('usage : verifier.mjs <dossier> <https://…195-eyes.com>');
  const fautes = await verifier(dossier, site, { passer: process.env.LAISSEZ_PASSER });
  if (fautes.length) { console.error(`${fautes.length} faute(s) :\n${fautes.slice(0, 20).join('\n')}`); process.exit(1); }
  console.log(`${site} : l'édition est en ligne, identique au dossier`);
}
