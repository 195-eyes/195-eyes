// Après une publication : le site servi est-il bien celui du dossier ? Et sinon, sait-on revenir ?
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, test } from 'node:test';
import { revenir } from '../scripts/publier.mjs';
import { adresse, choisir, verifier } from '../scripts/verifier.mjs';

const racine = fs.mkdtempSync(path.join(os.tmpdir(), 'verifier-'));
after(() => fs.rmSync(racine, { recursive: true, force: true }));
const CSP = "default-src 'none'; script-src 'self' 'sha256-abc='";
const FICHIERS = { _headers: `/*\n  Content-Security-Policy: ${CSP}\n  X-Frame-Options: DENY\n`, 'x/base-fr.js': 'base', 'd/cherche/1.json': '[]', 'etat.json': '{"heure":"2026-12-30T00:00Z"}', 'index.html': 'racine', 'fr/index.html': 'accueil', 'fr/sujets.html': 'sujets', 'ar/index.html': 'عربي' };
for (const [f, c] of Object.entries(FICHIERS)) { fs.mkdirSync(path.dirname(path.join(racine, f)), { recursive: true }); fs.writeFileSync(path.join(racine, f), c); }
const TETES = {
  'content-security-policy': CSP, 'strict-transport-security': 'max-age=63072000', 'x-content-type-options': 'nosniff',
  'referrer-policy': 'strict-origin-when-cross-origin', 'permissions-policy': 'camera=()', 'cross-origin-opener-policy': 'same-origin',
};
const site = (changer = (r) => r) => async (u) => {
  const { pathname } = new URL(u); const f = Object.keys(FICHIERS).find((x) => (x.endsWith('.html') ? adresse(x) : `/${x}`) === pathname);
  const { corps, statut, tetes } = changer({ corps: FICHIERS[f] ?? 'perdu', statut: f ? 200 : 404, tetes: { ...TETES } }, pathname);
  return new Response(corps, { status: statut, headers: tetes });
};
const essayer = (changer) => verifier(racine, 'https://essai.195-eyes.com', { lire: site(changer), attendre: 0, essais: 2 });

test('les adresses des pages, sans « index » ni « .html »', () => {
  assert.deepEqual(['index.html', 'fr/index.html', 'fr/pays/liban.html'].map(adresse), ['/', '/fr/', '/fr/pays/liban']);
  assert.deepEqual(choisir(racine), ['ar/index.html', 'fr/index.html', 'index.html', 'fr/sujets.html']);
});
test('un site identique passe', async () => { assert.deepEqual(await essayer(), []); });
test('une édition d’avant, une page changée, un cookie, une protection absente, une page perdue mal servie', async () => {
  for (const [changer, motif] of [
    [(r, u) => (u === '/etat.json' ? { ...r, corps: '{"heure":"2026-12-29T21:00Z"}' } : r), /montre l'édition « 2026-12-29T21:00Z »/],
    [(r, u) => (u === '/fr/' ? { ...r, corps: 'accueil<script src="/cdn-cgi/x.js"></script>' } : r), /^\/fr\/ : la page servie/],
    [(r) => ({ ...r, tetes: { ...r.tetes, 'set-cookie': 'a=b' } }), /un cookie/],
    [(r) => ({ ...r, tetes: { ...r.tetes, 'content-security-policy': "default-src 'none'; script-src 'unsafe-inline'" } }), /en-tête content-security-policy/],
    ...['strict-transport-security', 'x-content-type-options', 'referrer-policy', 'permissions-policy', 'cross-origin-opener-policy'].map((nom) => [(r) => { const { [nom]: _, ...tetes } = r.tetes; return { ...r, tetes }; }, new RegExp(`en-tête ${nom}`)]),
    [(r) => ({ ...r, tetes: { ...r.tetes, 'strict-transport-security': 'max-age=0' } }), /en-tête strict-transport-security/],
    [(r) => ({ ...r, statut: 200 }), /une page perdue répond 200/],
    [(r, u) => (u === '/fr/sujets' ? { ...r, statut: 403 } : r), /\/fr\/sujets : réponse 403/],
    [(r, u) => (u === '/x/base-fr.js' ? { ...r, statut: 404 } : r), /\/x\/base-fr\.js : réponse 404/],
    [(r, u) => (u === '/d/cherche/1.json' ? { ...r, corps: '[1]' } : r), /\/d\/cherche\/1\.json : le fichier servi/],
    [(r) => ({ ...r, tetes: { ...r.tetes, 'content-security-policy': "default-src 'none'; script-src 'self'" } }), /politique de contenu n'est pas celle/],
  ]) assert.match((await essayer(changer)).join('\n'), motif);
});
test('la même heure publiée deux fois : il attend que la nouvelle version arrive', async () => {
  let vues = 0; assert.deepEqual(await essayer((r, u) => (u === '/fr/' && vues++ === 0 ? { ...r, corps: 'accueil d’avant' } : r)), []);
  assert.equal(vues, 2);
});

test('revenir remet la version d’avant, jamais celle d’un autre', async (t) => {
  const demandes = []; const v = (...ids) => ({ versions: ids.map((version_id) => ({ version_id, percentage: 100 / ids.length })) });
  let deployments = [v('trois'), v('trois'), v('deux'), v('un')];
  t.mock.method(globalThis, 'fetch', async (u, o) => { demandes.push([o.method, new URL(u).pathname, o.body && JSON.parse(o.body)]); return Response.json({ success: true, result: { deployments } }); });
  assert.equal(await revenir('195-eyes-essai', { cle: 'x', compte: 'y' }), 'deux');
  assert.deepEqual(demandes[1], ['POST', '/client/v4/accounts/y/workers/scripts/195-eyes-essai/deployments', { strategy: 'percentage', versions: [{ version_id: 'deux', percentage: 100 }] }]);
  // Revenir deux fois : la version cassée (« trois ») ne revient jamais.
  deployments = [v('deux'), v('trois'), v('trois'), v('deux'), v('un')]; assert.equal(await revenir('195-eyes-essai', { cle: 'x', compte: 'y' }), 'un');
  deployments = [v('un')];
  await assert.rejects(revenir('195-eyes-essai', { cle: 'x', compte: 'y' }), /aucune version d’avant/);
  await assert.rejects(revenir('autre-projet', { cle: 'x', compte: 'y' }), /n’appartient pas/);
});
