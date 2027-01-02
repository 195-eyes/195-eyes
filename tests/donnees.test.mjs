// La branche des comptages : une panne n'est pas une première fois. Sinon, la mise à jour suivante effacerait tout l'historique.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test, { after } from 'node:test';

const D = fs.mkdtempSync(path.join(os.tmpdir(), 'donnees-')).replaceAll('\\', '/'); const ici = import.meta.dirname.replaceAll('\\', '/');
after(() => fs.rmSync(D, { recursive: true, force: true, maxRetries: 5 }));
const bash = process.platform === 'win32' ? 'C:/Program Files/Git/bin/bash.exe' : 'bash'; const skip = spawnSync(bash, ['-c', 'git --version']).status !== 0 && 'ni bash ni git';
const lancer = (dossier, depot, ...a) => {
  fs.mkdirSync(path.join(D, dossier), { recursive: true });
  return spawnSync(bash, [`${ici}/../scripts/donnees.sh`, ...a], { cwd: path.join(D, dossier), encoding: 'utf8', env: { ...process.env, GITHUB_SERVER_URL: `file://${D.startsWith('/') ? '' : '/'}${D}`, GITHUB_REPOSITORY: depot, JETON: 'x', ATTENTE: '0' } });
};

test('les comptages restent, même si GitHub ne répond pas', { skip }, () => {
  spawnSync('git', ['init', '-q', '--bare', `${D}/depot`]);
  const un = lancer('un', 'depot', 'prendre'); assert.equal(un.status, 0, un.stderr); assert.match(un.stdout, /première fois/);
  fs.writeFileSync(path.join(D, 'un/donnees/comptages/2026-12-31.json'), '{}'); fs.writeFileSync(path.join(D, 'un/donnees/veille/vide'), '');
  const range = lancer('un', 'depot', 'ranger', 'Comptages'); assert.equal(range.status, 0, range.stderr);
  const deux = lancer('deux', 'depot', 'prendre'); assert.equal(deux.status, 0, deux.stderr); assert.ok(fs.existsSync(path.join(D, 'deux/donnees/comptages/2026-12-31.json')));
  const panne = lancer('trois', 'absent', 'prendre'); assert.equal(panne.status, 1); assert.doesNotMatch(panne.stdout, /première fois/);
});
