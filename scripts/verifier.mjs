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

// Ce que les pages demandent ensuite : chaque script, style et police, et quelques petits fichiers de données. Une page parfaite sans eux est une page morte.
export function choisirSuite(dossier, combien = 12) {
  const tous = fs.readdirSync(dossier, { recursive: true, withFileTypes: true }).filter((e) => e.isFile()).map((e) => path.relative(dossier, path.join(e.parentPath, e.name)).replaceAll('\\', '/')).sort();
  const petits = tous.filter((f) => f.startsWith('d/')); const pas = Math.max(1, Math.floor(petits.length / combien));
  return [...tous.filter((f) => f.startsWith('x/') || ['hors-ligne.js', 'robots.txt', '.well-known/security.txt'].includes(f)), ...petits.filter((_, n) => n % pas === 0).slice(0, combien)];
}

// La politique de contenu du dossier, avec l'empreinte de chaque petit script : servie autrement, le navigateur refuserait tout le code.
const politique = (dossier) => fs.readFileSync(path.join(dossier, '_headers'), 'utf8').match(/^\/\*\n(?:  .*\n)*?  Content-Security-Policy: (.+)$/m)?.[1].trim();

export async function verifier(dossier, site, { passer = '', lire = fetch, attendre = 5000, essais = 12 } = {}) {
  const headers = { 'user-agent': AGENT, ...(passer && { 'x-laissez-passer': passer }) };
  const demander = (u) => lire(site + u, { headers, redirect: 'manual', signal: AbortSignal.timeout(30_000) });
  const local = (f) => fs.readFileSync(path.join(dossier, f));
  const { heure } = JSON.parse(local('etat.json')); const csp = politique(dossier); let vue = '';
  if (!csp) return ['_headers : pas de politique de contenu'];
  // Une version neuve met quelques secondes à arriver partout.
  for (let n = 0; n < essais && vue !== heure; n++) {
    if (n) await dormir(attendre);
    try { vue = (await (await demander('/etat.json')).json()).heure; } catch { vue = 'rien'; }
  }
  if (vue !== heure) return [`le site montre l'édition « ${String(vue).slice(0, 20)} », pas « ${heure} »`];

  const regarder = async (f) => {
    const u = f.endsWith('.html') ? adresse(f) : `/${f}`; const r0 = [];
    try {
      const r = await demander(u); const corps = Buffer.from(await r.arrayBuffer());
      if (r.status !== 200) return [`${u} : réponse ${r.status}`];
      if (!corps.equals(local(f))) r0.push(`${u} : ${f.endsWith('.html') ? 'la page servie' : 'le fichier servi'} n'est pas celui du dossier`);
      if (r.headers.has('set-cookie')) r0.push(`${u} : un cookie`);
      for (const [nom, motif] of Object.entries(ATTENDUS)) if (!motif.test(r.headers.get(nom) ?? '')) r0.push(`${u} : en-tête ${nom}`);
      if (r.headers.get('content-security-policy') !== csp) r0.push(`${u} : la politique de contenu n'est pas celle du dossier`);
    } catch (e) { r0.push(`${u} : ${e.name}`); }
    return r0;
  };
  // Une même heure peut avoir été publiée deux fois : l'heure ne prouve pas que la nouvelle version est arrivée. Ce qui ne va pas se
  // regarde donc encore, et ne devient une faute que si rien ne change.
  const fautes = new Map([...choisir(dossier), ...choisirSuite(dossier)].map((f) => [f, null]));
  for (let n = 0; n < essais && fautes.size; n++) {
    if (n) await dormir(attendre);
    for (const f of [...fautes.keys()]) { const x = await regarder(f); if (x.length) fautes.set(f, x); else fautes.delete(f); }
  }
  const r = [...fautes.values()].flat();
  const perdue = await demander('/une-page-qui-n-existe-pas').then((x) => x.status, (e) => e.name);
  if (perdue !== 404) r.push(`une page perdue répond ${perdue}`);
  return r;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dossier, site] = process.argv.slice(2);
  if (!dossier || !/^https:\/\/(?:[a-z]+\.)?195-eyes\.com$/.test(site ?? '')) throw new Error('usage : verifier.mjs <dossier> <https://…195-eyes.com>');
  const fautes = await verifier(dossier, site, { passer: process.env.LAISSEZ_PASSER });
  if (fautes.length) { console.error(`${fautes.length} faute(s) :\n${fautes.slice(0, 20).join('\n')}`); process.exit(1); }
  console.log(`${site} : l'édition est en ligne, identique au dossier`);
}
