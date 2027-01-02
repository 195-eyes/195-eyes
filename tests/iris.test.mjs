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

test('la zone de chaque œil : 24 pixels au moins, jamais l’une sur l’autre', async () => {
  const { zones } = await import('../site/peau-gouache/zones.js');
  const al = ((a) => () => (a = (a * 1103515245 + 12345) % 2147483648) / 2147483648)(195);
  for (let tour = 0; tour < 40; tour++) {
    // Un mur serré : des yeux à 17 pixels au moins l'un de l'autre, liens et non-liens mêlés.
    const yeux = []; while (yeux.length < 60) { const y = { code: `c${yeux.length}`, x: 20 + al() * 360, y: 20 + al() * 420, r: 12 + al() * 26 }; if (yeux.every((q) => Math.hypot(q.x - y.x, q.y - y.y) > 34)) yeux.push(y); else if (al() < .002) break; }
    const liste = yeux.map((y, i) => ({ code: y.code, etat: i === 0 ? 'moi' : i % 3 ? 'ouvert' : 'ferme', lien: i > 0 && i % 3 > 0 })); const z = zones(liste, new Map(yeux.map((y) => [y.code, y])));
    assert.equal(z.has('c0'), false); const liens = [...z.values()].filter((q) => q.lien);
    for (const [i, a] of liens.entries()) {
      assert.ok(a.l >= 12 && a.h >= 12, `${a.l} ${a.h}`); const o = yeux.find((y) => y.code === a.code); assert.ok(Math.hypot(a.x - o.x, a.y - o.y) < 14);
      for (const b of liens.slice(i + 1)) assert.ok(Math.abs(a.x - b.x) >= a.l + b.l - 1e-6 || Math.abs(a.y - b.y) >= a.h + b.h - 1e-6);
    }
  }
});
