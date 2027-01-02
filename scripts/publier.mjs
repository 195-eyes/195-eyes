// Envoie un dossier de fichiers tout prêts à un Worker de Cloudflare, sans aucun code à exécuter.
//
//   node scripts/publier.mjs <dossier> <nom du Worker>
//   node scripts/publier.mjs --revenir <nom du Worker>    remet en ligne la version d'avant
//   node scripts/publier.mjs --deposer <dossier> <nom du Worker>    l'envoie sans la montrer : c'est la version de sommeil, que l'horloge saura mettre en ligne
//
// CLOUDFLARE_CLE     clé limitée à ce Worker (droit « Individual Workers Editor »)
// CLOUDFLARE_COMPTE  identifiant du compte
//
// Le Worker doit déjà exister : cette clé ne sait ni en créer, ni en supprimer, ni toucher aux autres.
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const API = 'https://api.cloudflare.com/client/v4';
const MAX_FICHIERS = 20_000;
const MAX_OCTETS = 25 * 1024 * 1024;
// Ces deux fichiers règlent le service : ils sont lus par Cloudflare, jamais servis.
const REGLAGES = new Set(['_headers', '_redirects']);
const TYPES = {
  html: 'text/html; charset=utf-8', css: 'text/css; charset=utf-8', js: 'text/javascript; charset=utf-8', json: 'application/json; charset=utf-8',
  txt: 'text/plain; charset=utf-8', xml: 'application/xml; charset=utf-8', rss: 'application/rss+xml; charset=utf-8', csv: 'text/csv; charset=utf-8',
  webmanifest: 'application/manifest+json; charset=utf-8', svg: 'image/svg+xml', png: 'image/png', jpg: 'image/jpeg', webp: 'image/webp', avif: 'image/avif',
  ico: 'image/vnd.microsoft.icon', woff2: 'font/woff2', gz: 'application/gzip',
};

export function preparer(dossier) {
  const fichiers = new Map();
  const reglages = {};
  for (const e of fs.readdirSync(dossier, { recursive: true, withFileTypes: true })) {
    if (e.isDirectory()) continue;
    const p = path.join(e.parentPath, e.name);
    const nom = path.relative(dossier, p).replaceAll('\\', '/');
    if (!e.isFile()) throw new Error(`${nom} : ni un fichier ni un dossier ordinaire`);
    const contenu = fs.readFileSync(p);
    if (REGLAGES.has(nom)) { reglages[nom] = contenu.toString('utf8'); continue; }
    if (contenu.length > MAX_OCTETS) throw new Error(`${nom} : plus de 25 Mio`);
    const type = TYPES[nom.split('.').pop()];
    if (!type) throw new Error(`${nom} : type de fichier inconnu`);
    const empreinte = createHash('sha256').update(contenu).update(type).digest('hex').slice(0, 32);
    fichiers.set(`/${nom}`, { contenu, type, empreinte });
  }
  if (!fichiers.size) throw new Error('dossier vide');
  if (fichiers.size > MAX_FICHIERS) throw new Error(`${fichiers.size} fichiers : la limite est ${MAX_FICHIERS}`);
  if (!reglages._headers) throw new Error('_headers absent : le site partirait sans ses protections');
  return { fichiers, reglages };
}

async function appeler(methode, url, jeton, corps, essais = 4) {
  const json = corps && !(corps instanceof FormData);
  for (let essai = 1; ; essai++) {
    let raison;
    let reprise = true;
    try {
      const r = await fetch(url, {
        method: methode,
        headers: { authorization: `Bearer ${jeton}`, ...(json && { 'content-type': 'application/json' }) },
        body: json ? JSON.stringify(corps) : corps,
        signal: AbortSignal.timeout(120_000),
      });
      const d = await r.json().catch(() => ({}));
      if (r.ok && d.success !== false) return d.result;
      raison = `${r.status} ${(d.errors ?? []).map((x) => `${x.code} ${x.message}`).join(' ; ')}`;
      reprise = r.status === 429 || r.status >= 500;
    } catch (e) {
      raison = e.name;
    }
    // L'adresse contient l'identifiant du compte : elle ne va jamais dans un journal public.
    if (!reprise || essai === essais) throw Object.assign(new Error(`Cloudflare refuse (${methode}) : ${raison.replace(/[0-9a-f]{32}/g, '…')}`), { reprise });
    await new Promise((s) => setTimeout(s, 2000 * 2 ** essai));
  }
}

const mien = (worker) => { if (!/^195-eyes[a-z0-9-]*$/.test(worker)) throw new Error('ce Worker n’appartient pas à 195 Eyes'); };

const version = (d) => (d?.versions?.length === 1 ? d.versions[0].version_id : '');
const enLigne = async (url, cle) => ((await appeler('GET', url, cle)).deployments ?? []).map(version); // de la plus récente à la plus ancienne

/** Remet en ligne la version que celle d'aujourd'hui a remplacée, et remonte d'un cran de plus à chaque appel : deux retours de suite ne
    ramènent jamais la version cassée. Cloudflare garde les cent dernières mises en ligne. */
export async function revenir(worker, { cle, compte }) {
  mien(worker);
  const url = `${API}/accounts/${compte}/workers/scripts/${worker}/deployments`;
  const suite = await enLigne(url, cle); // un retour y fait revenir une version déjà vue
  const avant = suite.slice(suite.lastIndexOf(suite[0]) + 1).find((v) => v && v !== suite[0]);
  if (!avant) throw new Error('aucune version d’avant');
  await appeler('POST', url, cle, { strategy: 'percentage', versions: [{ version_id: avant, percentage: 100 }] });
  return avant;
}

const racineDe = (compte) => `${API}/accounts/${compte}/workers`;

/** Envoie les fichiers que Cloudflare n'a pas encore, et rend ce qui décrit la version. */
async function envoyer({ fichiers, reglages }, worker, { cle, compte }) {
  const base = racineDe(compte);
  const manifest = Object.fromEntries([...fichiers].map(([nom, f]) => [nom, { hash: f.empreinte, size: f.contenu.length }]));
  const session = await appeler('POST', `${base}/scripts/${worker}/assets-upload-session`, cle, { manifest });
  const parEmpreinte = new Map([...fichiers.values()].map((f) => [f.empreinte, f]));
  let jeton = session.jwt;
  let envoyes = 0;
  for (const lot of session.buckets ?? []) {
    const corps = new FormData();
    for (const h of lot) {
      const f = parEmpreinte.get(h);
      corps.append(h, new File([f.contenu.toString('base64')], h, { type: f.type }), h);
      envoyes++;
    }
    const r = await appeler('POST', `${base}/assets/upload?base64=true`, session.jwt, corps);
    if (r?.jwt) jeton = r.jwt;
  }
  return { envoyes, metadata: { compatibility_date: '2026-12-01', assets: { jwt: jeton, config: { html_handling: 'auto-trailing-slash', not_found_handling: '404-page', ...reglages } } } };
}
const formulaire = (metadata) => { const corps = new FormData(); corps.append('metadata', new Blob([JSON.stringify(metadata)], { type: 'application/json' })); return corps; };

/** La version de sommeil : envoyée, jamais montrée. Son étiquette permet à l'horloge de la retrouver (horloge/horloge.mjs). Un doublon ne gêne pas. */
export const SOMMEIL = 'sommeil';
export async function deposer(dossier, worker, cles) {
  mien(worker);
  // Ce dossier-là peut rester en ligne des mois : il doit dire lui-même qu'il dort, sinon l'horloge le remettrait sans fin.
  if (JSON.parse(fs.readFileSync(path.join(dossier, 'etat.json'), 'utf8')).sommeil !== true) throw new Error('ce dossier n’est pas une version de sommeil');
  const tout = preparer(dossier); const { envoyes, metadata } = await envoyer(tout, worker, cles);
  const { id } = await appeler('POST', `${racineDe(cles.compte)}/scripts/${worker}/versions`, cles.cle, formulaire({ ...metadata, annotations: { 'workers/tag': SOMMEIL } }));
  return { id, envoyes, fichiers: tout.fichiers.size };
}

export async function publier(dossier, worker, { cle, compte }) {
  mien(worker);
  const tout = preparer(dossier); const { fichiers } = tout; const base = racineDe(compte);
  // Aucune adresse technique : ni workers.dev, ni préversion. On le règle et on le relit avant d'envoyer : si ça échoue, rien n'est parti.
  const fermer = () => appeler('POST', `${base}/scripts/${worker}/subdomain`, cle, { enabled: false, previews_enabled: false });
  await fermer();
  const ouverte = async () => { const s = await appeler('GET', `${base}/scripts/${worker}/subdomain`, cle); return s.enabled || s.previews_enabled; };
  if (await ouverte()) throw new Error('une adresse technique est restée ouverte');
  const { envoyes, metadata } = await envoyer(tout, worker, { cle, compte });

  // Un envoi peut réussir et sa réponse se perdre. Le refaire sans regarder mettrait deux fois la même version en ligne, et « la version
  // d'avant » serait alors la même : on relit d'abord ce qui est en ligne.
  const mises = `${base}/scripts/${worker}/deployments`; const [avant] = await enLigne(mises, cle);
  for (let essai = 1; ; essai++) {
    try { await appeler('PUT', `${base}/scripts/${worker}`, cle, formulaire(metadata), 1); break; } catch (e) {
      if (!e.reprise || essai === 4) throw e;
      await new Promise((s) => setTimeout(s, 2000 * 2 ** essai));
      if ((await enLigne(mises, cle))[0] !== avant) break;
    }
  }

  // Le site est parti. Une relecture qui échoue ne doit pas empêcher de le vérifier de l'extérieur ; une adresse rouverte, si.
  let relu = true;
  try { if (await ouverte()) relu = false; } catch { relu = null; }
  if (relu === false) {
    // L'adresse d'abord, puis la version d'avant : l'un peut échouer sans empêcher l'autre, et le message dit les deux.
    const ferme = await fermer().then(ouverte).then((o) => !o, () => false);
    const retour = await revenir(worker, { cle, compte }).then(() => 'la version d’avant est de retour', (e) => `la version neuve est restée en ligne (${e.message})`);
    throw new Error(`une adresse technique s’est rouverte : ${retour}, et l’adresse est ${ferme ? 'refermée' : 'ENCORE OUVERTE'}`);
  }
  return { relu, fichiers: fichiers.size, envoyes, octets: [...fichiers.values()].reduce((n, f) => n + f.contenu.length, 0) };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const a = process.argv.slice(2); const geste = a[0]?.startsWith('--') ? a.shift() : ''; const worker = a.pop(); const dossier = a.pop();
  const { CLOUDFLARE_CLE: cle, CLOUDFLARE_COMPTE: compte } = process.env;
  if (!['', '--revenir', '--deposer'].includes(geste) || !worker || (!dossier && geste !== '--revenir') || !cle || !compte) throw new Error('usage : CLOUDFLARE_CLE, CLOUDFLARE_COMPTE, puis publier.mjs <dossier> <worker>');
  if (geste === '--revenir') { await revenir(worker, { cle, compte }); console.log(`${worker} : la version d'avant est de retour`); process.exit(0); }
  if (geste === '--deposer') { const d = await deposer(dossier, worker, { cle, compte }); console.log(`${worker} : la version de sommeil est prête, ${d.fichiers} fichiers dont ${d.envoyes} envoyés`); process.exit(0); }
  const r = await publier(dossier, worker, { cle, compte });
  if (r.relu === null) console.log('::warning::les adresses techniques, fermées avant l’envoi, n’ont pas pu être relues après');
  console.log(`${worker} : ${r.fichiers} fichiers en ligne, ${r.envoyes} envoyés, ${(r.octets / 1024).toFixed(0)} Ko`);
}
