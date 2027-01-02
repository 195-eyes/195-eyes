import assert from 'node:assert/strict';
import { generateKeyPairSync, verify } from 'node:crypto';
import { test } from 'node:test';
import horloge, { PERIODE, decider, message } from '../horloge/horloge.mjs';

const T = Date.parse('2027-01-10T12:00:00Z');
const H = 3_600_000;
const iso = (t) => new Date(t).toISOString();
const course = (ilya, plus = {}) => ({ id: 7, created_at: iso(T - ilya * H), updated_at: iso(T - ilya * H + H / 3), status: 'completed', conclusion: 'success', run_attempt: 1, ...plus });
const gestes = (x) => decider({ maintenant: T, allumee: true, courses: [course(1)], edition: T - H, ...x }).map((g) => g.geste);

test('tout va bien : aucun geste', () => assert.deepEqual(gestes({}), []));

test('une mise à jour en retard est lancée, une ratée est relancée trois fois au plus', () => {
  assert.deepEqual(gestes({ courses: [course(3)] }), ['lancer']);
  assert.deepEqual(gestes({ courses: [] }), ['lancer']);
  for (const conclusion of ['failure', 'timed_out', 'cancelled']) assert.deepEqual(gestes({ courses: [course(1, { conclusion })] }), ['relancer']);
  assert.deepEqual(gestes({ courses: [course(1, { conclusion: 'failure', run_attempt: 3 })] }), []);
});

test('une mise à jour en route est laissée tranquille, sauf si elle ne finit pas', () => {
  assert.deepEqual(gestes({ courses: [course(2, { status: 'in_progress', conclusion: null })] }), []);
  assert.deepEqual(gestes({ courses: [course(3, { status: 'queued', conclusion: null })] }), ['arreter']);
});

test('GitHub coupe les départs après soixante jours calmes : on rallume', () => assert.deepEqual(gestes({ allumee: false, courses: [course(4)] }), ['rallumer', 'lancer']));

test('une panne, un seul message', () => {
  const panne = T - 9 * H;
  let messages = 0;
  for (let n = -30; n < 24 * 60; n++) {
    const maintenant = T + n * PERIODE;
    messages += decider({ maintenant, allumee: true, courses: [{ ...course(1), created_at: iso(maintenant - H), conclusion: 'failure', run_attempt: 3 }], edition: panne }).filter((g) => g.geste === 'ecrire').length;
  }
  assert.equal(messages, 1);
  // Le site est muet : la dernière mise à jour réussie fait foi.
  assert.deepEqual(gestes({ edition: undefined, courses: [course(1, { conclusion: 'failure', run_attempt: 3 }), course(9.5)] }), ['ecrire']);
  assert.deepEqual(gestes({ edition: undefined, courses: [] }), ['lancer']);
});

test('sept jours sans édition : les titres s’effacent, une seule fois, et seulement si le site dit son âge', () => {
  assert.ok(!gestes({ edition: T - 167 * H }).includes('endormir')); assert.ok(gestes({ edition: T - 168 * H }).includes('endormir'));
  assert.ok(!gestes({ edition: T - 300 * H, dort: true }).includes('endormir')); assert.ok(!gestes({ edition: undefined, courses: [course(300)] }).includes('endormir'));
});

test('le message est simple et ne montre rien de privé', () => {
  const m = message(T);
  assert.match(m.text, /10 janvier 2027/);
  assert.doesNotMatch(JSON.stringify(m), /@|https?:|token|secret|C:\\/i);
});

test('le réveil entier, avec un faux GitHub', async () => {
  const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const demandes = [];
  const envois = [];
  const vrai = globalThis.fetch;
  const env = { APPLICATION: '12', INSTALLATION: '34', SITE: 'https://essai.test', CLE_APPLICATION: privateKey.export({ type: 'pkcs8', format: 'pem' }), DESTINATAIRE: 'quelqu-un@exemple.test', CLE_SITE: 'cle-d-essai', COMPTE: 'c', WORKER: '195-eyes-essai', COURRIER: { send: async (m) => envois.push(m) } };
  const lancer = async (reponse) => {
    globalThis.fetch = async (url, o = {}) => {
      demandes.push([o.method ?? 'GET', url, o.headers, o.body]);
      return reponse(url);
    };
    await horloge.scheduled({ scheduledTime: T }, env);
  };
  try {
    await lancer((url) => {
      if (url.endsWith('etat.json')) return Response.json({ heure: iso(T - 9.2 * H) });
      if (url.endsWith('access_tokens')) return Response.json({ token: 'jeton-d-essai' });
      if (url.includes('/runs?')) return Response.json({ workflow_runs: [course(4)] });
      if (url.endsWith('dispatches')) return new Response(null, { status: 204 });
      return Response.json({ state: 'active' });
    });
    const [, , entetes] = demandes.find(([, u]) => u.endsWith('access_tokens'));
    const [a, b, signature] = entetes.authorization.slice(7).split('.');
    assert.ok(verify('sha256', Buffer.from(`${a}.${b}`), publicKey, Buffer.from(signature, 'base64url')));
    assert.ok(demandes.some(([m, u]) => m === 'POST' && u.endsWith('edition.yml/dispatches')));
    assert.equal(envois.length, 1);
    // GitHub est mort depuis sept jours : la dernière version de sommeil passe en ligne quand même, avec l'autre clé.
    demandes.length = 0;
    const v = (id, number, tag) => ({ id, number, annotations: tag && { 'workers/tag': tag } });
    await lancer((url) => {
      if (url.endsWith('etat.json')) return Response.json({ heure: iso(T - 170 * H) });
      if (url.includes('/versions?')) return Response.json({ result: { items: [v('neuve', 9), v('vieille', 3, 'sommeil'), v('bonne', 8, 'sommeil')] } });
      return new Response(url.endsWith('deployments') ? '{}' : 'non', { status: url.endsWith('deployments') ? 200 : 503 });
    });
    const mises = demandes.filter(([m, u]) => m === 'POST' && u.endsWith('/195-eyes-essai/deployments'));
    assert.equal(mises.length, 1); assert.equal(JSON.parse(mises[0][3]).versions[0].version_id, 'bonne'); assert.equal(mises[0][2].authorization, 'Bearer cle-d-essai');
    // Tout est muet : elle ne plante pas, et n'écrit pas sans savoir.
    await lancer(() => new Response('non', { status: 503 }));
    assert.equal(envois.length, 1);
  } finally {
    globalThis.fetch = vrai;
  }
});
