// Chaque règle du garde-fou prouve ici qu'elle sait refuser.
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';

const GARDE = fileURLToPath(new URL('../scripts/garde.mjs', import.meta.url));
const LISTE = JSON.stringify(['camille exemple', 'projet-secret', 'zoé exemple']);
const ROBOT = { nom: '195-eyes-robot[bot]', mail: '1+195-eyes-robot[bot]@users.noreply.github.com' };
let racine;

before(() => { racine = fs.mkdtempSync(path.join(os.tmpdir(), 'garde-')); });
after(() => fs.rmSync(racine, { recursive: true, force: true }));

const lancer = (args, { cwd = racine, liste = LISTE } = {}) => {
  const env = { ...process.env, MOTS_INTERDITS: liste };
  delete env.MOTS_INTERDITS_FICHIER;
  if (liste === null) delete env.MOTS_INTERDITS;
  const r = spawnSync(process.execPath, [GARDE, ...args], { cwd, env, encoding: 'utf8' });
  return { code: r.status, sortie: r.stdout + r.stderr };
};

let n = 0;
const dossier = (fichiers) => {
  const d = path.join(racine, `d${n++}`);
  for (const [nom, contenu] of Object.entries(fichiers)) {
    const p = path.join(d, nom);
    fs.mkdirSync(path.dirname(p), { recursive: true });
    fs.writeFileSync(p, contenu);
  }
  return d;
};

test('un dossier propre passe', () => {
  assert.equal(lancer(['dossier', dossier({ 'a.html': '<p>Lisez le monde avec les yeux des autres.</p>' })]).code, 0);
});

const refus = {
  'un mot interdit, même en capitales': [{ 'a.txt': 'Fait par CAMILLE EXEMPLE.' }, 'mot interdit'],
  'un mot interdit dans un fichier binaire': [{ 'a.bin': Buffer.concat([Buffer.from([0, 1, 2]), Buffer.from(' projet-secret ')]) }, 'mot interdit'],
  'une clé privée': [{ 'a.txt': `${'-----BEGIN RSA '}PRIVATE KEY-----` }, 'clé privée'],
  'un jeton GitHub': [{ 'a.txt': `ghs_${'a'.repeat(36)}` }, 'jeton GitHub'],
  'un secret écrit en dur': [{ 'a.js': `const token = "${'b'.repeat(40)}"` }, 'secret écrit en dur'],
  'un fichier .env': [{ '.env.local': 'X=1' }, 'fichier qui ne doit pas être publié'],
  'un fichier .env en capitales': [{ '.ENV.Local': 'X=1' }, 'fichier qui ne doit pas être publié'],
  'un mot accentué en ANSI': [{ 'a.txt': Buffer.from('vu par zo\xe9 exemple', 'latin1') }, 'mot interdit'],
  'un mot interdit en UTF-16': [{ 'a.txt': Buffer.from('\ufeffvu par camille exemple', 'utf16le') }, 'mot interdit'],
  'un mot interdit en UTF-16 inversé': [{ 'a.txt': Buffer.from('\ufeffvu par camille exemple', 'utf16le').swap16() }, 'mot interdit'],
  'un mot interdit en UTF-16 décalé d’un octet': [{ 'a.bin': Buffer.concat([Buffer.from([7]), Buffer.from(' projet-secret ', 'utf16le')]) }, 'mot interdit'],
  'des consignes de travail': [{ 'CLAUDE.md': 'notes' }, 'fichier qui ne doit pas être publié'],
  'un chemin complet de Windows': [{ 'a.md': ['C:', 'Users', 'quelquun', 'x'].join('\\') }, 'chemin complet de Windows'],
  "l'adresse sans tiret": [{ 'a.md': `https://195${'eyes'}.com/fr/` }, 'adresse sans tiret'],
  'un dossier vide': [{}, 'dossier vide'],
};
for (const [nom, [fichiers, raison]] of Object.entries(refus)) {
  test(`refuse ${nom}`, () => {
    const d = dossier(fichiers);
    fs.mkdirSync(d, { recursive: true });
    const r = lancer(['dossier', d]);
    assert.equal(r.code, 1);
    assert.match(r.sortie, new RegExp(raison));
  });
}

test('ne répète jamais le mot trouvé', () => {
  const r = lancer(['dossier', dossier({ 'a.txt': 'camille exemple' })]);
  assert.equal(r.code, 1);
  assert.doesNotMatch(r.sortie, /camille|exemple/i);
});

test('refuse un mot interdit dans un nom de fichier, sans l’écrire', () => {
  const r = lancer(['dossier', dossier({ 'notes/projet-secret.txt': 'rien' })]);
  assert.equal(r.code, 1);
  assert.match(r.sortie, /mot interdit dans le nom/);
  assert.doesNotMatch(r.sortie, /projet-secret/);
});

test('refuse un lien vers ailleurs', (t) => {
  const d = dossier({ 'a.txt': 'rien' });
  try { fs.symlinkSync(dossier({ 'b.txt': 'rien' }), path.join(d, 'lien'), 'junction'); } catch { return t.skip('liens impossibles ici'); }
  const r = lancer(['dossier', d]);
  assert.equal(r.code, 1);
  assert.match(r.sortie, /ordinaire/);
});

test('une liste illisible échoue sans être citée', () => {
  const r = lancer(['dossier', dossier({ 'a.txt': 'rien' })], { liste: 'camille exemple' });
  assert.notEqual(r.code, 0);
  assert.doesNotMatch(r.sortie, /camille/);
});

test('un mot interdit au milieu d’un autre mot ne bloque pas', () => {
  assert.equal(lancer(['dossier', dossier({ 'a.txt': 'superprojet-secretariat' })]).code, 0);
});

test("l'adresse avec tiret est permise", () => {
  assert.equal(lancer(['dossier', dossier({ 'a.txt': 'https://195-eyes.com et contact@195-eyes.com' })]).code, 0);
});

test('échoue quand la liste manque ou est vide', () => {
  const d = dossier({ 'a.txt': 'rien' });
  assert.notEqual(lancer(['dossier', d], { liste: null }).code, 0);
  assert.notEqual(lancer(['dossier', d], { liste: '[]' }).code, 0);
});

const depot = ({ nom = ROBOT.nom, mail = ROBOT.mail, date = '2026-01-01T00:00:00+0000', message = 'Un essai' } = {}) => {
  const d = dossier({ 'a.txt': 'rien' });
  const reglagesVides = path.join(racine, 'gitconfig-vide');
  fs.writeFileSync(reglagesVides, '');
  const env = { ...process.env, GIT_CONFIG_GLOBAL: reglagesVides, GIT_CONFIG_NOSYSTEM: '1', GIT_AUTHOR_DATE: date, GIT_COMMITTER_DATE: date };
  const g = (...a) => execFileSync('git', a, { cwd: d, env, stdio: 'pipe' });
  g('init', '-q');
  g('config', 'user.name', nom);
  g('config', 'user.email', mail);
  g('add', 'a.txt');
  g('commit', '-q', '--cleanup=verbatim', '-m', message);
  return { d, g };
};

test('un commit du robot en UTC passe', () => {
  assert.equal(lancer(['commits', 'HEAD'], { cwd: depot().d }).code, 0);
});
test('refuse un commit signé par quelqu’un d’autre', () => {
  const r = lancer(['commits', 'HEAD'], { cwd: depot({ nom: 'Quelqu’un', mail: 'x@exemple.org' }).d });
  assert.equal(r.code, 1);
  assert.match(r.sortie, /n'est pas le robot/);
});
test('refuse une date qui n’est pas en UTC', () => {
  const r = lancer(['commits', 'HEAD'], { cwd: depot({ date: '2026-01-01T00:00:00+0200' }).d });
  assert.equal(r.code, 1);
  assert.match(r.sortie, /UTC/);
});
test('refuse un mot interdit dans un message de commit', () => {
  assert.equal(lancer(['commits', 'HEAD'], { cwd: depot({ message: 'Pour projet-secret' }).d }).code, 1);
});
test('refuse un mot interdit caché derrière un séparateur', () => {
  assert.equal(lancer(['commits', 'HEAD'], { cwd: depot({ message: 'Un essai\x1f\x1eprojet-secret' }).d }).code, 1);
});
test('refuse un mot interdit apporté par une fusion', () => {
  const { d, g } = depot();
  const base = g('branch', '--show-current').toString().trim();
  g('switch', '-q', '-c', 'autre');
  fs.writeFileSync(path.join(d, 'b.txt'), 'b');
  g('add', 'b.txt');
  g('commit', '-q', '-m', 'autre');
  g('switch', '-q', base);
  fs.writeFileSync(path.join(d, 'c.txt'), 'c');
  g('add', 'c.txt');
  g('commit', '-q', '-m', 'base');
  g('merge', '-q', '--no-commit', '--no-ff', 'autre');
  fs.writeFileSync(path.join(d, 'a.txt'), 'vu par camille exemple');
  g('add', 'a.txt');
  g('commit', '-q', '-m', 'fusion');
  const r = lancer(['commits', '-1', 'HEAD'], { cwd: d });
  assert.equal(r.code, 1);
  assert.match(r.sortie, /a\.txt : mot interdit/);
});
