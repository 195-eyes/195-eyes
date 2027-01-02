// Un petit serveur local qui se conduit comme l'hébergeur : `_headers`, adresses sans « .html », page 404 la plus proche, compression.
//
//   node site/essais/servir.mjs <sortie> [port]
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { brotliCompressSync, constants } from 'node:zlib';

const TYPES = { html: 'text/html; charset=utf-8', css: 'text/css; charset=utf-8', js: 'text/javascript; charset=utf-8', json: 'application/json; charset=utf-8', txt: 'text/plain; charset=utf-8', xml: 'application/xml; charset=utf-8', csv: 'text/csv; charset=utf-8', webmanifest: 'application/manifest+json; charset=utf-8', svg: 'image/svg+xml', png: 'image/png', woff2: 'font/woff2', webp: 'image/webp' };

export function lireEntetes(s) {
  const blocs = []; for (const l of s.split('\n')) { if (!l.trim() || l.startsWith('#')) continue; if (!/^\s/.test(l)) blocs.push([l.trim(), []]); else blocs.at(-1)[1].push(l.trim()); }
  // L'hébergeur passe les motifs dans l'ordre alphabétique ; deux valeurs d'un même en-tête se joignent par une virgule.
  blocs.sort(([a], [b]) => (a < b ? -1 : 1));
  return (u) => {
    const r = { 'cache-control': 'public, max-age=0, must-revalidate' };
    for (const [motif, lignes] of blocs) {
      if (!new RegExp(`^${motif.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replaceAll('*', '.*')}$`).test(u)) continue;
      for (const l of lignes) { if (l.startsWith('! ')) { delete r[l.slice(2).toLowerCase()]; continue; } const i = l.indexOf(':'); const k = l.slice(0, i).trim().toLowerCase(); const v = l.slice(i + 1).trim(); r[k] = r[k] ? `${r[k]}, ${v}` : v; }
    }
    return r;
  };
}

// Une page sans ses scripts, pour n'en lire que le texte et les balises. Pour les essais : rien de ceci n'est affiché.
export const sansScripts = (s) => s.split('<script').map((x, i) => (i ? x.slice(x.indexOf('</script>') + 9) : x)).join('');

export function servir(dossier, port = 0) {
  // Relu à chaque demande : une nouvelle construction peut remplacer le dossier pendant qu'on regarde.
  const entetes = (u) => lireEntetes(fs.readFileSync(path.join(dossier, '_headers'), 'utf8'))(u); const la = (f) => { const p = path.join(dossier, f); return p.startsWith(path.resolve(dossier)) && fs.existsSync(p) && fs.statSync(p).isFile() ? p : null; };
  const s = http.createServer((q, r) => {
    let u; try { u = decodeURIComponent(new URL(q.url, 'http://x').pathname); } catch { r.writeHead(400).end(); return; }
    const vers = (l) => r.writeHead(307, { location: l }).end();
    if (u.endsWith('/index.html')) return vers(u.slice(0, -10)); if (u.endsWith('.html')) return vers(u.slice(0, -5));
    let f = u.startsWith('/_') ? null : u.endsWith('/') ? la(`${u}index.html`) : la(u) ?? la(`${u}.html`); let code = 200;
    if (!f && u.endsWith('/') && la(`${u.slice(0, -1)}.html`)) return vers(u.slice(0, -1));
    if (!f && !u.endsWith('/') && la(`${u}/index.html`)) return vers(`${u}/`);
    if (!f) { code = 404; for (let d = path.posix.dirname(u); !f; d = path.posix.dirname(d)) { f = la(`${d}/404.html`); if (d === '/') break; } }
    const h = entetes(u);
    // Le moteur de Safari passe même « localhost » en https, où personne ne répond. En ligne, tout est déjà en https. Lui seul, ici seul.
    if (process.env.NAVIGATEUR === 'webkit') h['content-security-policy'] = h['content-security-policy']?.replace('; upgrade-insecure-requests', '') ?? '';
    if (!f) { r.writeHead(404, h).end(); return; }
    let c = fs.readFileSync(f); const ext = f.split('.').pop(); h['content-type'] = TYPES[ext] ?? 'application/octet-stream';
    if (/br/.test(q.headers['accept-encoding'] ?? '') && !/^(png|webp|woff2)$/.test(ext)) { c = brotliCompressSync(c, { params: { [constants.BROTLI_PARAM_QUALITY]: 4 } }); h['content-encoding'] = 'br'; }
    h['content-length'] = c.length; r.writeHead(code, h).end(q.method === 'HEAD' ? undefined : c);
  });
  return new Promise((ok) => { s.listen(port, '127.0.0.1', () => ok(Object.assign(s, { adresse: `http://localhost:${s.address().port}` }))); });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const s = await servir(path.resolve(process.argv[2]), Number(process.argv[3] ?? 4195)); console.log(s.adresse);
}
