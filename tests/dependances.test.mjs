import assert from 'node:assert/strict';
import test from 'node:test';
import { lire, passer, verts } from '../scripts/dependances.mjs';

const A = 'a'.repeat(40); const B = 'b'.repeat(40);
const ligne = (signe, empreinte, version, action = 'actions/checkout') => `${signe}      - uses: ${action}@${empreinte} # ${version}`;
const fichier = (...lignes) => ({ filename: '.github/workflows/ci.yml', status: 'modified', changes: lignes.length, patch: ['@@ -1,3 +1,3 @@', ' jobs:', ...lignes].join('\n') });
const bonne = fichier(ligne('-', A, 'v7.0.1'), ligne('+', B, 'v7.1.0'));
const CONTROLES = ['Essais', 'Secrets, mots interdits, identité', 'Sécurité des workflows', 'CodeQL', 'Autre'].map((name) => ({ name, status: 'completed', conclusion: 'success' }));

test('un correctif du même grand numéro se lit', () => {
  assert.deepEqual(lire([bonne]), { actions: [{ depot: 'actions/checkout', version: 'v7.1.0', empreinte: B }] });
});

test('tout le reste attend une personne', () => {
  const non = (f) => assert.ok(lire(f).refus, JSON.stringify(f));
  non([]);
  non([{ ...bonne, filename: 'scripts/publier.mjs' }]);
  non([{ ...bonne, status: 'added' }]);
  non([{ ...bonne, patch: undefined }]); // trop gros pour que GitHub le montre
  non([{ ...bonne, changes: 4 }]); // GitHub n'a pas tout montré
  non([bonne, { filename: 'package.json', status: 'modified', changes: 2, patch: '-a\n+b' }]);
  non([fichier(ligne('-', A, 'v7.0.1'), ligne('+', B, 'v8.0.0'))]);
  non([fichier(ligne('-', A, 'v7.1.0'), ligne('+', B, 'v7.0.9'))]);
  non([fichier(ligne('-', A, 'v7.0.1'), ligne('+', B, 'v7.0.2', 'action/checkout'))]); // un nom presque pareil
  non([fichier(ligne('-', A, 'v7.0.1'), ligne('+', B, 'v7.1.0'), '+      - run: echo bonjour')]);
  non([fichier(ligne('-', A, 'v7.0.1'), '+      - run: echo bonjour')]);
  non([fichier(ligne('-', A, 'v7.0.1'), `+      - uses: actions/checkout@v7 # v7.1.0`)]);
  non([fichier(ligne('-', A, 'v7.0.1'), `${ligne('+', B, 'v7.1.0')} ; rm`)]);
});

test('chaque contrôle exigé doit être là, et vert', () => {
  assert.ok(verts(CONTROLES)); assert.ok(!verts(CONTROLES.slice(1)));
  for (const c of [{ status: 'in_progress', conclusion: null }, { status: 'completed', conclusion: 'failure' }, { status: 'completed', conclusion: 'cancelled' }]) assert.ok(!verts([...CONTROLES, { name: 'x', ...c }]));
});

function faux({ login = 'dependabot[bot]', retard = 0, sha = B, controles = CONTROLES, fichiers = [bonne], depot = '195-eyes/195-eyes' } = {}) {
  const gestes = [];
  const pr = (number) => ({ number, user: { login }, head: { sha: 'tete', repo: { full_name: depot } }, base: { ref: 'main' } });
  return [gestes, async (m, c, corps) => {
    if (m !== 'GET') { gestes.push([m, c.split('/').slice(-2).join('/'), corps.sha ?? corps.expected_head_sha]); return {}; }
    if (c.includes('/files')) return fichiers;
    if (c.includes('check-runs')) return { check_runs: controles };
    if (c.includes('/compare/')) return { behind_by: retard };
    if (c.startsWith('/repos/actions/checkout/commits/v7.1.0')) return { sha };
    return [pr(4), pr(5)];
  }];
}

test('une seule fusion par passage, et seulement de ce qui a été lu', async () => {
  const [gestes, appel] = faux(); assert.deepEqual(await passer(appel, () => {}), [4]); assert.deepEqual(gestes, [['PUT', '4/merge', 'tete']]);
});

test('en retard sur main : la branche se remet à jour, et rien ne se fusionne', async () => {
  const [gestes, appel] = faux({ retard: 2 }); assert.deepEqual(await passer(appel, () => {}), []); assert.deepEqual(gestes.map((g) => g[1]), ['4/update-branch', '5/update-branch']);
});

test('quelqu’un d’autre, une autre copie, une fausse empreinte, un contrôle rouge : aucun geste', async () => {
  for (const o of [{ login: 'quelqu-un' }, { depot: 'autre/195-eyes' }, { sha: A }, { controles: [] }, { fichiers: [] }]) {
    const [gestes, appel] = faux(o); assert.deepEqual(await passer(appel, () => {}), []); assert.deepEqual(gestes, [], JSON.stringify(o));
  }
});
