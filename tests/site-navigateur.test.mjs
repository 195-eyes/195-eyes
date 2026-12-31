// Les vraies pages dans un vrai navigateur (Edge, sans fenêtre). Hors de la CI : il faut le Python de l'atelier, avec Playwright.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { construire } from '../site/construire.mjs';
import { HEURE, fabriquer } from '../site/essais/edition-inventee.mjs';
import { servir } from '../site/essais/servir.mjs';
import { RACINE } from '../site/lire.mjs';

const python = path.join(process.env.LOCALAPPDATA ?? '', '195-eyes/outils/venv/Scripts/python.exe'); const absent = process.env.CI || !fs.existsSync(python);

test('un visiteur : lire, choisir, suivre, chercher, prouver, partager, hors ligne, sans JavaScript', { skip: absent && 'pas de navigateur ici' }, async () => {
  const D = fs.mkdtempSync(path.join(os.tmpdir(), 'yeux-')); let serveur;
  try {
    fabriquer(path.join(D, 'edition'), { leger: true }); await construire({ edition: path.join(D, 'edition'), sortie: path.join(D, 'site'), essai: true, dire: () => {} });
    serveur = await servir(path.join(D, 'site'));
    const p = spawn(python, [path.join(RACINE, 'site/essais/navigateur.py'), serveur.adresse, JSON.stringify({ heure: new Date(Date.parse(HEURE) + 18e5).toISOString() }), ...(process.env.PHOTOS ? [process.env.PHOTOS] : [])], { env: { ...process.env, PYTHONUTF8: '1' } });
    let s = ''; p.stdout.on('data', (x) => { s += x; }); p.stderr.on('data', (x) => { s += x; }); const code = await new Promise((ok) => { p.on('close', ok); });
    assert.equal(code, 0, s.split('\n').filter((x) => !x.startsWith('oui')).join('\n').slice(0, 6000)); assert.ok(s.split('\n').filter((x) => x.startsWith('oui')).length > 250);
  } finally { serveur?.close(); serveur?.closeAllConnections(); fs.rmSync(D, { recursive: true, force: true }); }
});
