// Les vraies pages dans un vrai navigateur, sans fenêtre. Il faut un Python avec Playwright : celui de l'atelier, ou celui que la CI
// donne dans PYTHON_NAVIGATEUR. NAVIGATEUR choisit lequel (msedge ici ; la CI passe aussi Firefox et le moteur de Safari).
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test, { after, before } from 'node:test';
import { construire } from '../site/construire.mjs';
import { HEURE, TITRE_PLUS_TARD, TITRE_TETE_TARD, fabriquer } from '../site/essais/edition-inventee.mjs';
import { servir } from '../site/essais/servir.mjs';
import { RACINE } from '../site/lire.mjs';

const python = process.env.PYTHON_NAVIGATEUR ?? path.join(process.env.LOCALAPPDATA ?? '', '195-eyes/outils/venv/Scripts/python.exe');
const skip = !fs.existsSync(python) && 'pas de navigateur ici'; const D = fs.mkdtempSync(path.join(os.tmpdir(), 'yeux-')); const site = path.join(D, 'site'); let serveur; let cas;

before(async () => {
  if (skip) return;
  fabriquer(path.join(D, 'edition'), { leger: true }); fs.writeFileSync(path.join(D, 'edition/mesures.json'), '{"medias_minimum":5}'); await construire({ edition: path.join(D, 'edition'), sortie: site, essai: true, dire: () => {} }); serveur = await servir(site);
  const absent = fs.readdirSync(path.join(site, 'fr/passe-inapercu')).find((f) => fs.readFileSync(path.join(site, 'fr/passe-inapercu', f), 'utf8').includes(TITRE_TETE_TARD));
  cas = JSON.stringify({ heure: new Date(Date.parse(HEURE) + 18e5).toISOString(), site, edition: path.join(D, 'edition/edition.json'), tard: TITRE_PLUS_TARD, tete: TITRE_TETE_TARD, absent: `/fr/passe-inapercu/${absent.slice(0, -5)}` });
});
after(() => { serveur?.close(); serveur?.closeAllConnections(); fs.rmSync(D, { recursive: true, force: true, maxRetries: 5 }); });

// Les parties ne dépendent pas l'une de l'autre : elles passent ensemble, chacune dans son navigateur.
test('un visiteur, dans un vrai navigateur', { skip, concurrency: 4 }, async (t) => {
  await Promise.all(Object.entries({ telephone: 126, ordinateur: 126, visiteur: 19, parcours: 168, recherche: 22, silence: 33, 'hors-ligne': 5, protections: 4 }).map(([partie, moins]) => t.test(partie, async () => {
    const p = spawn(python, [path.join(RACINE, 'site/essais/navigateur.py'), partie, serveur.adresse, cas, ...(process.env.PHOTOS ? [process.env.PHOTOS] : [])], { env: { ...process.env, PYTHONUTF8: '1' } });
    let s = ''; p.stdout.on('data', (x) => { s += x; }); p.stderr.on('data', (x) => { s += x; }); const code = await new Promise((ok) => { p.on('close', ok); }); const lignes = s.split('\n');
    assert.equal(code, 0, lignes.filter((x) => !x.startsWith('oui')).join('\n').slice(0, 6000)); const n = lignes.filter((x) => x.startsWith('oui')).length; assert.ok(n >= moins, `${n} contrôles, ${moins} attendus`);
  })));
});
