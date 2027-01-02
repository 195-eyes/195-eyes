// Les petites règles du site, une par une : échappement, liens, silence, mots, adresses, assemblage.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { LANGUES, abreger, carte, fichier, reperes } from '../site/adresses.mjs';
import { assembler, styles, textesUtiles } from '../site/assembler.mjs';
import { casier, cles, convient, motsDe } from '../site/commun/chercher.js';
import { duDepot, estSur, html, json, lien, nettoyer } from '../site/commun/echapper.js';
import { parler, sens, simple } from '../site/commun/mots.js';
import { ecrire, enSilence, lirePaires } from '../site/commun/silence.js';
import { deplier, lienTraduit, morceaux, plier } from '../site/commun/titre.js';
import { lireEntetes } from '../site/essais/servir.mjs';
import { RACINE, comparerCles, lireTextes } from '../site/lire.mjs';
import { coder } from '../site/navigateur/qr.js';
import { depasse } from '../site/poids.mjs';
import { empreinteCsp, entetes } from '../site/sorties.mjs';

const fichiers = (d) => fs.readdirSync(d, { recursive: true, withFileTypes: true }).filter((e) => e.isFile() && /\.(mjs|js)$/.test(e.name)).map((e) => path.join(e.parentPath, e.name));

test('un texte venu d’un inconnu reste du texte', () => {
  const s = '<script>alert(1)</script>"\'&';
  assert.equal(`${html`<p title="${s}">${s}</p>`}`, '<p title="&lt;script&gt;alert(1)&lt;/script&gt;&quot;&#39;&amp;">&lt;script&gt;alert(1)&lt;/script&gt;&quot;&#39;&amp;</p>');
  assert.equal(`${html`<b>${html`<i>${'<'}</i>`}</b>`}`, '<b><i>&lt;</i></b>');
  assert.equal(`${html`${false}${null}${undefined}${0}${['<', 1]}`}`, '0&lt;1');
  assert.equal(estSur({ toString: () => '<b>' }), false);
  assert.equal(`${html`${{ toString: () => '<b>' }}`}`, '&lt;b&gt;');
  const j = `${json({ a: '</script><!--\u2028' })}`; assert.ok(!/[<>\u2028]/.test(j)); assert.deepEqual(JSON.parse(j), { a: '</script><!--\u2028' });
});

test('une seule porte pour le HTML du dépôt, une seule pour innerHTML', () => {
  const usages = (re) => fichiers(path.join(RACINE, 'site')).filter((f) => re.test(fs.readFileSync(f, 'utf8'))).map((f) => path.relative(path.join(RACINE, 'site'), f).replaceAll('\\', '/')).sort();
  assert.deepEqual(usages(/duDepot\(/), ['page.mjs']);
  assert.deepEqual(usages(/innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function/), ['commun/echapper.js']);
  assert.ok(estSur(duDepot('x')));
});

test('un vieux téléphone lit tout le JavaScript', () => {
  // Safari ne connaît « (?<= » et « (?<! » que depuis iOS 16.4. Un seul suffirait à lui faire refuser le fichier entier.
  const dossiers = ['site/commun', 'site/navigateur', 'site/peau-gouache']; const vus = dossiers.flatMap((d) => fs.readdirSync(path.join(RACINE, d)).filter((f) => f.endsWith('.js')).map((f) => `${d}/${f}`)); assert.ok(vus.length > 20);
  assert.deepEqual(vus.filter((f) => /\(\?<[=!]/.test(fs.readFileSync(path.join(RACINE, f), 'utf8').replace(/^\s*\/\/.*$/gm, ''))), []);
});

test('nettoyer enlève ce qui ne se voit pas et ce qui trompe', () => {
  assert.equal(nettoyer('a\u202Eb\u0000c\u200Bd\nе\u2066f'), 'abcd еf');
  assert.equal(nettoyer('می\u200cخواهم'), 'می\u200cخواهم');
  assert.equal([...nettoyer('é'.normalize('NFD') + '\u0301'.repeat(50))].length, 7);
  assert.equal([...nettoyer('x'.repeat(500))].length, 300);
  assert.equal(nettoyer(null), '');
});

test('un lien mène chez le média, en https, et nulle part ailleurs', () => {
  assert.equal(lien('https://www.journal.example/a?b=1', 'journal.example'), 'https://www.journal.example/a?b=1');
  for (const u of ['javascript:alert(1)', 'http://journal.example/', 'https://journal.example.mechant.example/', 'https://mechantjournal.example/', 'https://a:b@journal.example/', 'https://journal.example:8443/', 'data:text/html,x', '//journal.example', '']) assert.equal(lien(u, 'journal.example'), null, u);
  assert.match(lienTraduit('https://a.example/?q=1&tl=xx', 'ar'), /&tl=ar&u=https%3A%2F%2Fa\.example%2F%3Fq%3D1%26tl%3Dxx$/);
});

test('le silence : du début compris à la fin non comprise', () => {
  const p = [['2027-04-10T22:00Z', '2027-04-11T18:00Z']]; const a = (h) => enSilence(p, Date.parse(h));
  assert.deepEqual([a('2027-04-10T21:59Z'), a('2027-04-10T22:00Z'), a('2027-04-11T17:59Z'), a('2027-04-11T18:00Z')], [false, true, true, false]);
  const deux = [...p, ['2027-04-24T22:00Z', '2027-04-25T18:00Z']]; // un vote à deux tours : chaque période suffit
  assert.deepEqual(['2027-04-11T10:00Z', '2027-04-18T10:00Z', '2027-04-25T10:00Z'].map((h) => enSilence(deux, Date.parse(h))), [true, false, true]);
  assert.ok(enSilence(p, Date.parse('2027-04-10T18:00Z'), Date.parse('2027-04-10T23:00Z')), 'une édition qui touche le silence se tait');
  assert.deepEqual(lirePaires(ecrire(p)), p);
});

test('les mots surlignés : comptés en signes, et rien dans le doute', () => {
  assert.deepEqual(morceaux('le 🙂 pont', 'le 🙂 pont', [[5, 9]]), [['le 🙂 ', false], ['pont', true]]);
  assert.deepEqual(morceaux('abc', 'abc', [[2, 9]]), [['abc', false]]);
  assert.deepEqual(morceaux('abc', 'abc', [[0, 2], [1, 3]]), [['abc', false]]);
  assert.equal(morceaux('a\u202Ebc', 'abc', [[2, 3]]).map(([s]) => s).join(''), 'abc');
});

test('un titre plié se déplie pareil', () => {
  const x = { id: 'a1', u: 'https://a.example/', m: 'M', de: 'DE', h: '2026-12-31T09:00Z', l: 'de', o: 'O', t: { fr: 'T' }, reprises: 0, etat: null, silence: null, proprio: 'P', reponse: { id: 'a1', l: 'pt', texte: ['R'] } };
  assert.deepEqual(deplier(JSON.parse(JSON.stringify(plier(x, 'fr')))), { ...x, t: 'T' }); assert.equal(deplier(plier(x, 'de')).t, null);
});

test('les phrases : pluriels, chiffres occidentaux, texte manquant', () => {
  const t = parler('ar', { n: { zero: '0', one: 'واحد', two: 'اثنان', few: 'few {n}', many: 'many {n}', other: 'other {n}' }, s: 'أ {x}' });
  assert.deepEqual([0, 1, 2, 3, 11, 100].map((n) => t('n', { n })), ['0', 'واحد', 'اثنان', 'few 3', 'many 11', 'other 100']);
  assert.match(t.n(1234.56), /^1,234\.6$/); assert.throws(() => t('rien'), /manque/); assert.throws(() => t('s', {}), /manque/);
  assert.equal(`${t.h('s', { x: '<b>' })}`, 'أ &lt;b&gt;');
  assert.equal(parler('fr', {}).date('2027-01-01T09:00Z', 'UTC'), '1er janvier 2027');
  assert.equal(parler('fr', {}).heure('2027-01-01T09:00Z', 'UTC'), '09:00 UTC');
  assert.deepEqual(['ar', 'fa-IR', 'he', 'pa-Arab', 'ks-Deva', 'fr', 'und'].map(sens), ['rtl', 'rtl', 'rtl', 'rtl', 'ltr', 'ltr', 'ltr']);
});

test('la recherche trouve un mot dans toutes ses écritures', () => {
  assert.equal(simple('Élection À VENIR'), 'election a venir'); assert.deepEqual(motsDe('التضخم'), motsDe('تضخم'));
  assert.ok(convient(motsDe('rechauf clim'), ['Réchauffement climatique'])); assert.ok(!convient(motsDe('zzz'), ['Inflation']));
  assert.deepEqual(cles('IA'), ['ia']); assert.equal(cles('infl')[0], cles('Inflation')[0]);
  for (const n of [64, 512]) assert.ok(casier('inf', n) < n);
});

test('les adresses : courtes, sans accent, jamais deux fois la même', () => {
  assert.equal(abreger('Côte d’Ivoire', 'fr'), 'cote-d-ivoire'); assert.equal(abreger('Österreich', 'de'), 'oesterreich');
  const mots = Object.fromEntries(LANGUES.map((l) => [l, { aujourdhui: '', sujets: 'topics', inapercu: 'overlooked', pays: 'countries' }])); const nommer = (s) => Object.fromEntries(LANGUES.map((l) => [l, s]));
  const r = reperes([{ code: 'AA', noms: nommer('Topics') }, { code: 'BB', noms: nommer('Même') }, { code: 'CC', noms: nommer('Meme') }], mots);
  assert.deepEqual([...r.fr.values()], ['topics-aa', 'meme', 'meme-cc']);
  const a = carte([{ code: 'FR', noms: nommer('France') }], [], mots); assert.equal(a('inapercu', 'fr', 'FR'), '/fr/overlooked/france'); assert.equal(a('sujet', 'fr', 'Q1'), '/fr/topics#Q1'); assert.throws(() => a('inconnu', 'fr'));
  assert.deepEqual(['/', '/fr/', '/fr/a', '/fr/flux/a.xml'].map(fichier), ['index.html', 'fr/index.html', 'fr/a.html', 'fr/flux/a.xml']);
});

test('les six langues ont les mêmes clés ; une clé qui manque arrête tout', () => {
  const { textes, paysDe } = lireTextes(); comparerCles(textes);
  for (const l of LANGUES) { const formes = Object.keys(textes[l].commun.vous); assert.equal(Object.keys(paysDe[l]).length, 220); for (const [c, x] of Object.entries(paysDe[l])) for (const k of Object.keys(x)) assert.ok(formes.includes(k) || lireTextes().provisoire.includes(l), `${l} ${c} : « votre pays » n’a pas la forme ${k}`); }
  const casse = structuredClone(textes); delete casse.de.sujets.question; assert.throws(() => comparerCles(casse), /textes de : 1 clés manquent \(sujets\.question\)/);
});

test('l’assembleur : chaque module garde ses noms, et refuse ce qu’il ne comprend pas', () => {
  const d = fs.mkdtempSync(path.join(process.env.RUNNER_TEMP ?? process.env.TEMP ?? '/tmp', 'yeux-')); const poser = (n, s) => fs.writeFileSync(path.join(d, n), s);
  poser('a.js', "import { x as y } from './b.js';\n// un mot\nconst x = 1; globalThis.r195 = y + x;\n"); poser('b.js', 'const z = 40;\nexport const x = z + 1;\n');
  new Function(assembler(path.join(d, 'a.js')))(); assert.equal(globalThis.r195, 42); // l'essai seul a le droit
  poser('c.js', "import x from './b.js';\n"); assert.throws(() => assembler(path.join(d, 'c.js')), /non comprise/);
  poser('e.js', "import { f } from './f.js';\nexport const e = 1;\n"); poser('f.js', "import { e } from './e.js';\nexport const f = 1;\n"); assert.throws(() => assembler(path.join(d, 'e.js')), /en rond/);
  fs.rmSync(d, { recursive: true }); assert.equal(styles('/* x */\na { b: c }\n\n'), 'a { b: c }');
  assert.deepEqual(textesUtiles("t('a.b'); t(`c.d${x}`)", { a: { b: 1, z: 2 }, c: { d: 3, d_moins: 4, e: 5 } }), { a: { b: 1 }, c: { d: 3, d_moins: 4 } });
});

test('le code à scanner : la bonne taille et ses trois repères', () => {
  for (const [s, t] of [['a', 21], ['https://195-eyes.com/fr/mes-choix#p=BR&s=Q8683', 33]]) {
    const g = coder(s); assert.ok(g.length >= t && g.length <= t + 8 && g.every((r) => r.length === g.length)); const n = g.length;
    for (const [x, y] of [[0, 0], [n - 7, 0], [0, n - 7]]) for (let i = 0; i < 7; i++) assert.ok(g[y][x + i] && g[y + 6][x + i] && g[y + i][x] && g[y + i][x + 6]);
  }
});

test('les en-têtes : une politique stricte, et des règles que l’hébergeur accepte', () => {
  const s = entetes({ a: 'x()' }); const de = lireEntetes(s); const csp = de('/fr/france')['content-security-policy'];
  assert.ok(csp.includes(empreinteCsp('x()')) && !/unsafe|\*|https?:/.test(csp) && csp.startsWith("default-src 'none'"));
  assert.match(de('/fr/france')['strict-transport-security'], /max-age=63072000/); assert.equal(de('/fr/france')['cache-control'], 'public, max-age=0, must-revalidate');
  assert.equal(de('/x/a.css')['cache-control'], 'public, max-age=31536000, immutable'); assert.equal(de('/donnees/a.csv')['cross-origin-resource-policy'], 'cross-origin'); assert.equal(de('/d/a.json')['x-robots-tag'], 'noindex');
  assert.ok(s.split('\n').every((l) => l.length <= 2000) && s.split('\n').filter((l) => l.startsWith('/')).length <= 100);
});

test('un budget dépassé se voit', () => {
  assert.deepEqual(depasse({ genre: 'pays', total: 100, js: 100, requetes: 8 }), []); assert.deepEqual(depasse({ genre: 'pays', total: 400 * 1024, js: 61 * 1024, requetes: 9 }), ['total', 'js', 'requetes']);
  assert.deepEqual(depasse({ genre: 'aujourdhui', total: 400 * 1024, js: 61 * 1024, requetes: 9 }), []);
});
