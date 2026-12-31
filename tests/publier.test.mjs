// Ce que le programme de publication refuse d'envoyer.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, test } from 'node:test';
import { preparer, publier } from '../scripts/publier.mjs';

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
