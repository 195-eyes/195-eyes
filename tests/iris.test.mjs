// Chaque pays du mur a son drapeau dans l'iris, entier et lisible.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import { DRAPEAUX } from '../site/peau-gouache/drapeaux.js';
import { PAYS_PEINTS } from '../site/peau-gouache/pays.js';

const codes = JSON.parse(fs.readFileSync(new URL('../referentiel/pays.json', import.meta.url), 'utf8')).pays.map((p) => p.code).sort();

test('un drapeau et une place pour chaque pays', () => {
  assert.deepEqual(DRAPEAUX.split(';').map((s) => s.slice(0, 2)).sort(), codes);
  assert.equal(PAYS_PEINTS.length % 15, 0);
  assert.deepEqual(Array.from({ length: PAYS_PEINTS.length / 15 }, (_, i) => PAYS_PEINTS.slice(i * 15, i * 15 + 2)).sort(), codes);
});

test('chaque dessin fait 36 cases sur 27, avec des couleurs connues', () => {
  for (const s of DRAPEAUX.split(';')) {
    const [c, g] = s.slice(2).split(':'); assert.match(c, /^([0-9a-f]{6}){1,6}$/, s.slice(0, 2)); assert.match(g, /^([0-5][1-9a-z])+$/, s.slice(0, 2));
    let n = 0; for (let i = 0; i < g.length; i += 2) { assert.ok(Number(g[i]) < c.length / 6, s.slice(0, 2)); n += parseInt(g[i + 1], 36); }
    assert.equal(n, 36 * 27, s.slice(0, 2));
  }
});
