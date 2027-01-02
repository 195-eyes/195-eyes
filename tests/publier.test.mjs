// Ce que le programme de publication refuse d'envoyer.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, test } from 'node:test';
import { deposer, preparer, publier, revenir } from '../scripts/publier.mjs';

const racine = fs.mkdtempSync(path.join(os.tmpdir(), 'publier-'));
after(() => fs.rmSync(racine, { recursive: true, force: true }));
let n = 0;
const dossier = (fichiers) => {
  const d = path.join(racine, `d${n++}`);
  fs.mkdirSync(d);
  for (const [nom, c] of Object.entries(fichiers)) {
    fs.mkdirSync(path.dirname(path.join(d, nom)), { recursive: true });
    fs.writeFileSync(path.join(d, nom), c);
  }
  return d;
};

test('prépare les fichiers et met les réglages à part', () => {
  const { fichiers, reglages } = preparer(dossier({ '_headers': '/*', 'fr/index.html': '<p>', 'a.css': 'a' }));
  assert.deepEqual([...fichiers.keys()].sort(), ['/a.css', '/fr/index.html']);
  assert.equal(reglages._headers, '/*');
  assert.match(fichiers.get('/a.css').empreinte, /^[0-9a-f]{32}$/);
});
test('deux contenus différents ont deux empreintes', () => {
  const { fichiers } = preparer(dossier({ '_headers': '/*', 'a.css': 'a', 'b.css': 'b', 'c.css': 'a' }));
  assert.notEqual(fichiers.get('/a.css').empreinte, fichiers.get('/b.css').empreinte);
  assert.equal(fichiers.get('/a.css').empreinte, fichiers.get('/c.css').empreinte);
});
test('refuse un site sans ses en-têtes de protection', () => {
  assert.throws(() => preparer(dossier({ 'a.html': '' })), /_headers absent/);
});
test('refuse un type de fichier inconnu', () => {
  assert.throws(() => preparer(dossier({ '_headers': '/*', 'a.exe': '' })), /inconnu/);
});
test('refuse un dossier vide', () => {
  assert.throws(() => preparer(dossier({ '_headers': '/*' })), /vide/);
});
test('refuse un Worker qui n’est pas à 195 Eyes', async () => {
  await assert.rejects(publier(dossier({ '_headers': '/*', 'a.css': 'a' }), 'autre-projet', { cle: 'x', compte: 'y' }), /n’appartient pas/);
});
test('la page du robot est prête à partir', () => {
  const { fichiers } = preparer(new URL('../avant-ouverture', import.meta.url).pathname.replace(/^\/([A-Z]:)/, '$1'));
  assert.ok(fichiers.has('/robot.html') && fichiers.has('/404.html'));
});

// Un hébergeur imaginaire : il note l'ordre des demandes, et se conduit mal quand on le lui dit.
function hebergeur(t, { ouverte = () => false, panne = () => false, ferme = () => true, envoi = () => 'bien', avant = ['avant', 'vieille'] } = {}) {
  const ordre = []; let lectures = 0; let fermetures = 0; let envoye = false; let envois = 0; const enLigne = [...avant]; t.mock.method(globalThis, 'setTimeout', (f) => { queueMicrotask(f); }); // sans attendre entre deux essais
  t.mock.method(globalThis, 'fetch', async (u, o = {}) => {
    const { pathname } = new URL(u); const methode = o.method ?? 'GET'; const quoi = `${methode} ${pathname.split('/scripts/')[1] ?? pathname.split('/workers/')[1] ?? pathname}`; ordre.push(quoi);
    const bien = (result) => Response.json({ success: true, result });
    if (quoi.endsWith('/subdomain')) { if (methode === 'POST') return ferme(++fermetures) ? bien({}) : new Response('', { status: 503 }); lectures++; if (panne(lectures)) throw new TypeError('réseau'); return bien({ enabled: ouverte(lectures), previews_enabled: false }); }
    if (quoi.endsWith('/assets-upload-session')) return bien({ jwt: 'jeton', buckets: [] });
    if (quoi.endsWith('/versions')) return bien({ id: 'x' });
    if (quoi.endsWith('/deployments')) return bien(methode === 'GET' ? { deployments: enLigne.map((version_id) => ({ versions: [{ version_id, percentage: 100 }] })) } : enLigne.unshift(JSON.parse(o.body).versions[0].version_id));
    if (methode === 'PUT') { const dit = envoi(++envois); if (dit !== 'perdu') { envoye = true; enLigne.unshift(`neuve-${envois}`); } if (dit !== 'bien') return new Response('', { status: 504 }); } return bien({ id: 'x', deployment_id: 'x', jwt: 'fin' });
  });
  return { ordre, enLigne, parti: () => envoye };
}
const petit = () => dossier({ '_headers': '/*\n  X: y\n', 'a.css': 'a' }); const cles = { cle: 'x', compte: 'y' };
test('la version de sommeil s’envoie sans se montrer, et seulement si elle se dit endormie', async (t) => {
  const h = hebergeur(t); await assert.rejects(deposer(dossier({ _headers: '/*\n  X: y\n', 'etat.json': '{"heure":"x"}' }), '195-eyes-essai', cles), /sommeil/); assert.deepEqual(h.ordre, []);
  const d = await deposer(dossier({ _headers: '/*\n  X: y\n', 'etat.json': '{"sommeil":true}' }), '195-eyes-essai', cles); assert.equal(d.id, 'x');
  assert.deepEqual(h.ordre, ['POST 195-eyes-essai/assets-upload-session', 'POST 195-eyes-essai/versions']); assert.deepEqual([h.parti(), h.enLigne[0]], [false, 'avant']);
});
test('les adresses techniques se ferment avant l’envoi : restées ouvertes, rien ne part', async (t) => {
  const h = hebergeur(t, { ouverte: () => true }); await assert.rejects(publier(petit(), '195-eyes-essai', cles), /restée ouverte/); assert.equal(h.parti(), false);
});
test('une relecture en panne après l’envoi n’efface pas la publication ; une adresse rouverte ramène la version d’avant', async (t) => {
  let h = hebergeur(t, { panne: (n) => n > 1 }); const r = await publier(petit(), '195-eyes-essai', cles); assert.equal(r.relu, null); assert.equal(h.parti(), true); assert.ok(!h.ordre.some((x) => x === 'POST 195-eyes-essai/deployments')); t.mock.restoreAll();
  h = hebergeur(t, { ouverte: (n) => n === 2 }); await assert.rejects(publier(petit(), '195-eyes-essai', cles), /rouverte.*refermée/); assert.equal(h.enLigne[0], 'avant'); assert.equal(h.ordre.filter((x) => x === 'POST 195-eyes-essai/subdomain').length, 2); assert.ok(h.ordre.lastIndexOf('POST 195-eyes-essai/subdomain') < h.ordre.indexOf('POST 195-eyes-essai/deployments'), 'l’adresse est refermée avant le retour'); t.mock.restoreAll();
  h = hebergeur(t, { ouverte: (n) => n === 2, avant: [] }); await assert.rejects(publier(petit(), '195-eyes-essai', cles), /rouverte.*aucune version d’avant.*refermée/); assert.equal(h.ordre.filter((x) => x === 'POST 195-eyes-essai/subdomain').length, 2, 'pas de version d’avant : l’adresse est refermée quand même'); t.mock.restoreAll();
  h = hebergeur(t, { ouverte: (n) => n === 2, ferme: (n) => n === 1 }); await assert.rejects(publier(petit(), '195-eyes-essai', cles), /avant est de retour.*ENCORE OUVERTE/); assert.equal(h.enLigne[0], 'avant', 'elle ne se referme pas : la version d’avant revient quand même'); t.mock.restoreAll();
  hebergeur(t, { ouverte: (n) => n > 1 }); await assert.rejects(publier(petit(), '195-eyes-essai', cles), /ENCORE OUVERTE/);
});
test('une réponse perdue ne publie pas deux fois : revenir ramène toujours une autre version', async (t) => {
  for (const [envoi, attendu] of [[() => 'reçu, réponse perdue', ['neuve-1', 'avant', 'vieille']], [(n) => (n < 3 ? 'perdu' : 'bien'), ['neuve-3', 'avant', 'vieille']]]) {
    const h = hebergeur(t, { envoi }); await publier(petit(), '195-eyes-essai', cles); assert.deepEqual(h.enLigne, attendu); assert.equal(await revenir('195-eyes-essai', cles), 'avant'); t.mock.restoreAll();
  }
  hebergeur(t, { envoi: () => 'perdu' }); await assert.rejects(publier(petit(), '195-eyes-essai', cles), /504/);
});
test('une publication refusée : la version en ligne reste, un refus net ne se répète pas, et le compte ne se montre pas', async (t) => {
  for (const [code, essais] of [[403, 1], [429, 4], [500, 4]]) {
    const h = hebergeur(t, { envoi: () => 'bien' }); const vrai = globalThis.fetch; let n = 0; const compte = 'ab'.repeat(16);
    t.mock.method(globalThis, 'fetch', async (u, o = {}) => { if (o.method === 'PUT') { n += 1; return Response.json({ success: false, errors: [{ code: 10000, message: `interdit pour ${compte}` }] }, { status: code }); } return vrai(u, o); });
    await assert.rejects(publier(petit(), '195-eyes-essai', { cle: 'x', compte }), (e) => e.message.includes(`${code} 10000 interdit pour …`) && !e.message.includes(compte));
    assert.deepEqual([n, h.enLigne], [essais, ['avant', 'vieille']]); t.mock.restoreAll();
  }
});
