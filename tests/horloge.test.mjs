import assert from 'node:assert/strict';
import { generateKeyPairSync, verify } from 'node:crypto';
import { test } from 'node:test';
import horloge, { PERIODE, decider, message } from '../horloge/horloge.mjs';

const T = Date.parse('2027-01-10T12:00:00Z');
const H = 3_600_000;
const iso = (t) => new Date(t).toISOString();
const course = (ilya, plus = {}) => ({ id: 7, created_at: iso(T - ilya * H), updated_at: iso(T - ilya * H + H / 3), status: 'completed', conclusion: 'success', run_attempt: 1, ...plus });
const gestes = (x) => decider({ maintenant: T, etat: 'active', courses: [course(1)], edition: T - H, ...x }).map((g) => g.geste);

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

test('au bord du rythme : 2 h 50 suffisent pour lancer, et ne suffisent pas pour arrêter', () => {
  const ilya = (minutes, plus) => gestes({ courses: [course(minutes / 60, plus)] });
  assert.deepEqual([ilya(169), ilya(170)], [[], ['lancer']]);
  const enRoute = { status: 'in_progress', conclusion: null };
  assert.deepEqual([ilya(170, enRoute), ilya(171, enRoute)], [[], ['arreter']]);
});

test('GitHub coupe les départs après soixante jours calmes : on rallume', () => assert.deepEqual(gestes({ etat: 'disabled_inactivity', courses: [course(4)] }), ['rallumer', 'lancer']));

test('coupé à la main, ou GitHub qui répond à moitié : on ne lance rien', () => { for (const etat of ['disabled_manually', undefined]) assert.deepEqual(gestes({ etat, courses: [] }), []); });

test('une panne, un message et un rappel', () => {
  const panne = T - 9 * H;
  let messages = 0;
  for (let n = -30; n < 24 * 60; n++) {
    const maintenant = T + n * PERIODE;
    messages += decider({ maintenant, etat: 'active', courses: [{ ...course(1), created_at: iso(maintenant - H), conclusion: 'failure', run_attempt: 3 }], edition: panne, dort: maintenant - panne > 150 * H }).filter((g) => g.geste === 'ecrire').length;
  }
  assert.equal(messages, 2);
  // Le site est muet : la dernière mise à jour réussie fait foi.
  assert.deepEqual(gestes({ edition: undefined, courses: [course(1, { conclusion: 'failure', run_attempt: 3 }), course(9.5)] }), ['ecrire']);
  assert.deepEqual(gestes({ edition: undefined, courses: [] }), ['lancer']);
});

test('six jours sans édition : les titres s’effacent, une seule fois, et seulement si le site dit son âge', () => {
  assert.ok(!gestes({ edition: T - 143 * H }).includes('endormir')); assert.ok(gestes({ edition: T - 144 * H }).includes('endormir'));
  assert.ok(!gestes({ edition: T - 300 * H, dort: true }).includes('endormir')); assert.ok(!gestes({ edition: undefined, courses: [course(300)] }).includes('endormir'));
});

test('les titres ne s’effacent pas : un message par jour, même si le site ne dit plus son âge', () => {
  for (const site of [{ edition: T }, { edition: undefined }]) {
    const jours = new Set(); let n = 0;
    for (let t = T + 7 * 24 * H; t < T + 11 * 24 * H; t += PERIODE) for (const g of decider({ maintenant: t, etat: 'active', courses: [{ ...course(0), created_at: iso(t) }, { ...course(0), updated_at: iso(T) }].map((c, i) => (i ? c : { ...c, conclusion: 'failure', run_attempt: 3 })), ...site })) if (g.quoi === 'titres') { n++; jours.add(Math.floor((t - T) / (24 * H))); }
    assert.equal(n, 4); assert.equal(jours.size, 4);
  }
});

test('chaque panne a son message', () => {
  assert.match(message(T).subject, /ne se met plus à jour/); assert.match(message(T, 'titres').subject, /titres trop vieux/);
});

test('un e-mail qui ne part pas se tente trois fois, pas une de plus', async () => {
  const vrai = globalThis.fetch;
  globalThis.fetch = async (url) => (url.endsWith('etat.json') ? Response.json({ heure: iso(T - 9.2 * H) }) : new Response('non', { status: 503 }));
  try {
    for (const [pannes, essais] of [[0, 1], [2, 3], [9, 3]]) {
      let n = 0;
      const COURRIER = { send: async () => { n += 1; if (n <= pannes) throw new Error('boîte fermée'); } };
      await horloge.scheduled({ scheduledTime: T }, { SITE: 'https://essai.test', DESTINATAIRE: 'quelqu-un@exemple.test', COURRIER }).catch(() => {});
      assert.equal(n, essais);
    }
  } finally { globalThis.fetch = vrai; }
});

test('le message est simple et ne montre rien de privé', () => {
  const m = [message(T), message(T, 'titres')].reduce((a, b) => ({ subject: a.subject + b.subject, text: a.text + b.text }));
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
    assert.equal(mises.length, 1); assert.equal(JSON.parse(mises[0][3]).versions[0].version_id, 'bonne'); assert.equal(mises[0][2].authorization, 'Bearer cle-d-essai'); assert.equal(mises[0][2]['content-type'], 'application/json');
    // Tout est muet : elle ne plante pas, et n'écrit pas sans savoir.
    await lancer(() => new Response('non', { status: 503 }));
    assert.equal(envois.length, 1);
  } finally {
    globalThis.fetch = vrai;
  }
});
