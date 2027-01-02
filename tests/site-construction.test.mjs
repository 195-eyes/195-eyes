// Construit un site entier avec une édition inventée, puis le relit comme un moteur, un lecteur de flux, un hébergeur et un curieux.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test, { after, before } from 'node:test';
import { preparer } from '../scripts/publier.mjs';
import { LANGUES, SITE } from '../site/adresses.mjs';
import { nettoyer } from '../site/commun/echapper.js';
import { construire, verifier } from '../site/construire.mjs';
import { TITRE_PLUS_TARD, TITRE_TU, fabriquer } from '../site/essais/edition-inventee.mjs';
import { tirer } from '../site/pages/monde.mjs';
import { lireEntetes, sansScripts } from '../site/essais/servir.mjs';
import { poserMentions } from '../site/mentions.mjs';
import { BUDGETS } from '../site/poids.mjs';
import { empreinteCsp } from '../site/sorties.mjs';

const D = fs.mkdtempSync(path.join(os.tmpdir(), 'yeux-')); const edition = path.join(D, 'edition'); const sortie = path.join(D, 'site'); let bilan; let noms; const pages = new Map();
// Chaque fichier n'est lu qu'une fois : six mille lectures coûtent plus cher que tous les contrôles réunis.
const textesLus = new Map(); const lire = (f) => { if (!textesLus.has(f)) textesLus.set(f, fs.readFileSync(path.join(sortie, f), 'utf8')); return textesLus.get(f); }; const tous = (d = sortie) => fs.readdirSync(d, { recursive: true, withFileTypes: true }).filter((e) => e.isFile()).map((e) => path.relative(d, path.join(e.parentPath, e.name)).replaceAll('\\', '/')).sort();
const sha = (x) => createHash('sha256').update(x).digest('hex');
// Une copie des textes : ils peuvent changer pendant que ces essais tournent.
const textes = path.join(D, 'textes'); const faire = (plus = {}) => construire({ edition, sortie, textes, partage: path.join(D, 'partage'), fils: 2, essai: true, dire: () => {}, ...plus });
const attr = (s, re) => [...s.matchAll(re)].map((m) => m[1]);
const page = (u) => pages.get(u).s;

before(async () => {
  fs.cpSync(new URL('../site/textes', import.meta.url), textes, { recursive: true }); fabriquer(edition, { leger: true });
  fs.writeFileSync(path.join(edition, 'mesures.json'), JSON.stringify({ medias_minimum: 5, justesse: 97.7, telephone_hebergeur: '+1 000 000 0000' }));
  for (const l of LANGUES) { fs.mkdirSync(path.join(D, 'partage', l), { recursive: true }); for (const k of ['FR', 'aujourdhui', 'sujets']) fs.writeFileSync(path.join(D, 'partage', l, `${k}.jpg`), `${l} ${k}`); }
  bilan = await faire(); noms = tous(); for (const p of bilan.pages) pages.set(p.u, { ...p, s: lire(p.f) });
});
after(() => fs.rmSync(D, { recursive: true, force: true }));

test('toutes les pages sont là, dans les six langues, sous dix mille fichiers', () => {
  assert.ok(bilan.pages.length >= 220 * 3 * 6 + 6 * 14 && bilan.fichiers < 10_000, `${bilan.pages.length} pages, ${bilan.fichiers} fichiers`); assert.equal(noms.length, bilan.fichiers);
  const par = (l) => bilan.pages.filter((p) => p.u.startsWith(`/${l}/`)).length; for (const l of LANGUES) assert.equal(par(l), par('fr'), l);
  for (const f of ['index.html', '404.html', 'robot.html', 'robots.txt', 'llms.txt', '.well-known/security.txt', 'plan.xml', 'hors-ligne.js', 'apple-touch-icon.png', 'favicon.ico', 'logo.png', 'partage.png', '_headers', ...LANGUES.map((l) => `${l}/404.html`)]) assert.ok(fs.existsSync(path.join(sortie, f)), f);
  assert.ok(preparer(sortie).fichiers.size >= bilan.fichiers - 1, 'l’envoi accepte ce dossier');
});

test('chaque page : une langue, un titre, un grand titre, une adresse', () => {
  for (const [u, { s, genre, l }] of pages) {
    const ici = (re) => (s.match(re) ?? []).length;
    assert.match(s, new RegExp(`^<!DOCTYPE html>\\n<html lang="${l}" dir="${l === 'ar' ? 'rtl' : 'ltr'}">`), u); assert.equal(ici(/<h1[ >]/g), 1, u); assert.equal(ici(/<title>[^<]+<\/title>/g), 1, u); assert.equal(ici(/<main /g), 1, u);
    assert.ok(!/undefined|\[object|NaN|\{[a-z_]+2?\}(?!<\/(?:a|h2|title|p))/.test(sansScripts(s).replaceAll('{n}', '')), `${u} : une valeur manque`);
    const ids = attr(s, / id="([^"]+)"/g); assert.equal(new Set(ids).size, ids.length, `${u} : deux fois le même repère`);
    if (genre !== '404' && genre !== 'racine') for (const m of ['main', 'header', 'footer', 'nav']) assert.ok(s.includes(`<${m}`), `${u} ${m}`);
  }
});

test('hreflang : les six langues se répondent, et x-default existe', () => {
  let vues = 0;
  for (const [u, { s, indexer }] of pages) {
    const liens = Object.fromEntries([...s.matchAll(/<link rel="alternate" hreflang="([^"]+)" href="https:\/\/195-eyes\.com([^"]*)">/g)].map((m) => [m[1], m[2]]));
    if (!indexer) { assert.deepEqual(liens, {}, u); assert.match(s, /<meta name="robots" content="noindex">/, u); continue; }
    assert.deepEqual(Object.keys(liens).sort(), [...LANGUES, 'x-default'].sort(), u); assert.ok(pages.has(liens['x-default']), u); vues++;
    for (const l of LANGUES) { const autre = pages.get(liens[l]); assert.ok(autre?.indexer, `${u} → ${liens[l]}`); if (u !== '/') assert.ok(autre.s.includes(`href="${SITE}${attr(s, /<link rel="canonical" href="https:\/\/195-eyes\.com([^"]*)">/g)[0]}">`), `${liens[l]} ne répond pas à ${u}`); }
  }
  assert.ok(vues > 100);
});

test('hors des moteurs : les pays trop pauvres, les réglages, les mentions, les erreurs', () => {
  for (const u of ['/fr/coree-du-nord', '/fr/tuvalu', '/fr/pays/tuvalu', '/fr/mes-choix', '/fr/mentions-legales', '/fr/404', '/fr/passe-inapercu/france', '/robot']) assert.equal(pages.get(u).indexer, false, u);
  for (const u of ['/', '/fr/', '/fr/france', '/fr/pays/france', '/fr/methode', '/fr/sujets/inflation']) assert.equal(pages.get(u).indexer, true, u);
  const plan = LANGUES.flatMap((l) => attr(lire(`plan-${l}.xml`), /<loc>https:\/\/195-eyes\.com([^<]+)<\/loc>/g)); assert.deepEqual(plan.sort(), [...pages.values()].filter((p) => p.indexer && p.u !== '/').map((p) => p.u).sort());
});

test('l’image de partage : celle du pays, sinon de l’onglet, sinon du site ; et elle existe', () => {
  const image = (u) => attr(page(u), /<meta property="og:image" content="([^"]+)"/g)[0].slice(SITE.length + 1);
  for (const [u, f] of [['/fr/france', 'p/fr/FR.jpg'], ['/ar/countries/france', 'p/ar/FR.jpg'], ['/fr/', 'p/fr/aujourdhui.jpg'], ['/de/methode', 'p/de/aujourdhui.jpg'], ['/ar/topics', 'p/ar/sujets.jpg'], ['/fr/passe-inapercu/france', 'partage.png'], ['/fr/allemagne', 'partage.png']]) assert.equal(image(u), f, u);
  for (const u of pages.keys()) assert.ok(noms.includes(image(u)), `${u} : ${image(u)}`);
  const sujets = [...pages.keys()].filter((u) => u.startsWith('/ar/topics/')); assert.ok(sujets.length); for (const u of sujets) assert.equal(image(u), 'p/ar/sujets.jpg', u);
  assert.equal(lire('p/ar/FR.jpg'), 'ar FR');
});

// La seule adresse « data: » permise dans une page : notre icône, au signe près.
const ICONE = `data:image/svg+xml,${fs.readFileSync('site/peau-gouache/icones/icone.svg', 'utf8').trim().replace(/["#%<>]/g, encodeURIComponent)}`;
test('l’icône : un vrai fichier à l’accueil, pour les moteurs ; ailleurs, elle tient dans la page', () => {
  const icone = (f) => /<link rel="icon" type="image\/svg\+xml" href="([^"]+)">/.exec(lire(f))[1];
  for (const f of ['index.html', 'fr/index.html']) assert.match(icone(f), /^\/x\/icone\.[0-9a-f]+\.svg$/, f);
  for (const f of ['fr/donnees.html', 'ar/topics.html']) assert.equal(icone(f), ICONE, f);
});

test('la politique de contenu : chaque script court a son empreinte, rien d’autre n’est permis', () => {
  const csp = lireEntetes(lire('_headers'))('/fr/')['content-security-policy']; const vus = new Set();
  for (const [u, { s }] of pages) {
    for (const [, a, c] of s.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/g)) { if (/ src="\/x\/[\w.-]+\.js"/.test(a)) assert.equal(c, '', u); else if (/ type="application\/(ld\+)?json"/.test(a)) JSON.parse(c); else { assert.equal(a, '', u); vus.add(empreinteCsp(c)); } }
    const balises = sansScripts(s); assert.ok(!/<style|<iframe|<object|<embed|<base|<form[^>]* action=/i.test(balises), u); assert.ok(![...balises.matchAll(/<[a-z][^<>]*>/g)].some(([b]) => / (?:style|on[a-z]+)=/.test(b.replace(/"[^"]*"/g, '""'))), `${u} : style ou geste dans une balise`);
    for (const x of attr(balises, /<(?:img|script|link|source|image|use)\b[^>]*? (?:src|href)="([^"]+)"/g)) assert.ok(x.startsWith('/') || x.startsWith('#') || x.startsWith(SITE) || x === ICONE, `${u} : ${x}`);
  }
  for (const e of vus) assert.ok(csp.includes(e), e); assert.equal(vus.size, 6);
});

test('un lien mène toujours quelque part, même dans la page', () => {
  for (const [u, { s }] of pages) {
    const ids = new Set(attr(s, / id="([^"]+)"/g)); const liens = attr(sansScripts(s), / href="([^"]*)"/g);
    assert.ok(!liens.includes(''), `${u} : un lien vide`); for (const x of liens) if (x.startsWith('#')) assert.ok(ids.has(x.slice(1)), `${u} : ${x}`);
  }
});

test('« Passé inaperçu » : un œil ouvert parle du sujet, jamais du pays choisi', () => {
  const mur = attr(page('/fr/passe-inapercu/allemagne'), /data-etat="ouvert"[^>]* title="([^"]+)"/g); assert.ok(mur.length >= 30);
  for (const x of mur) assert.match(x, / en parle$/); for (const x of attr(page('/fr/allemagne'), /data-etat="ouvert"[^>]* title="([^"]+)"/g)) assert.match(x, / parle de l’Allemagne$/);
});

test('« Passé inaperçu » montre les mêmes sept pays dans les six langues', () => {
  const sept = [...pages].filter(([u, { s }]) => u.split('/').length === 3 && s.includes('data-genre="inapercu"') && s.includes('data-mur="rang"')).map(([, { s }]) => attr(s, /<li data-etat="ferme" data-pays="([A-Z]{2})"/g).sort().join());
  assert.ok(sept.length >= 2); assert.ok(sept[0].split(',').length === 7); assert.equal(new Set(sept).size, 1);
  // Le premier événement s'appelle toujours « e1 » : le tirage change quand même chaque jour, et presque tous les pays y passent en un an.
  const tous = Array.from({ length: 220 }, (_, i) => ({ code: `${String.fromCharCode(65 + Math.floor(i / 26))}${String.fromCharCode(65 + (i % 26))}` })); const fois = new Map();
  for (let j = 0; j < 365; j++) { const r = tirer(`${new Date(Date.UTC(2027, 0, 1 + j)).toISOString().slice(0, 10)} e1`, tous); assert.equal(r.length, 7); for (const { code } of r) fois.set(code, (fois.get(code) ?? 0) + 1); }
  assert.ok(fois.size >= 215, `${fois.size} pays tirés`); assert.ok(Math.max(...fois.values()) <= 30, 'un pays revient trop souvent');
});

test('un titre hostile ne sort jamais de son texte', () => {
  for (const u of ['/fr/france', '/ar/france', '/en/countries/france'].filter((x) => pages.has(x))) { const s = page(u); assert.ok(!/<img src=x|<script>alert|\u202E|\u202C|javascript:/i.test(s), u); }
  assert.ok(page('/fr/france').includes('&lt;img src=x onerror=alert(1)&gt;')); assert.ok(!noms.some((f) => /\.(html|xml|json|txt)$/.test(f) && /javascript:|mechant\.example/.test(lire(f))), 'une adresse interdite est sortie');
});

test('le silence électoral : le titre n’est nulle part ; celui de plus tard est caché, sans script il le reste', () => {
  for (const f of noms) if (/\.(html|xml|json|csv|txt|js)$/.test(f)) assert.ok(!lire(f).includes(TITRE_TU), f);
  assert.match(page('/fr/france'), /data-tu="2026-12-31T19:00:00\.000Z">Jusqu’au 31 décembre 2026 à 20:00, heure de Paris/);
  for (const u of ['/fr/bresil', '/fr/comparer']) assert.match(page(u), /data-prevu="2027-01-02T09:00Z\/2027-01-04T09:00Z" hidden>Jusqu’au 4 janvier 2027 à 10:00, heure de Paris/, `${u} : la phrase du silence à venir`);
  const b = page('/fr/bresil'); const i = b.indexOf(TITRE_PLUS_TARD); assert.ok(i > 0); assert.match(b.slice(b.lastIndexOf('<article', i), i), /^<article class="titre" data-titre="\w+" data-code="[A-Z]{2}" hidden data-silence="2027-01-02T09:00Z\/2027-01-04T09:00Z">/);
  for (const l of LANGUES) for (const f of noms.filter((x) => x.startsWith(`${l}/flux/`))) assert.ok(!lire(f).includes(TITRE_PLUS_TARD), `${l} ${f}`);
});

test('un titre se montre seulement dans une langue où il existe, avec sa traduction dite', () => {
  const s = page('/fr/italie'); assert.ok(s.includes('nous n’avons pas de traduction sûre de ses titres')); assert.ok(s.includes('Traduction automatique'));
  for (const a of attr(page('/fr/france'), /(<article class="titre"[\s\S]*?<\/article>)/g)) if (/data-o lang="(?!fr)/.test(a)) assert.fail(`un titre étranger sans traduction : ${a.slice(0, 300)}`);
});

test('la version de sommeil ne contient plus un seul titre, ni dans une page, ni dans un fichier', async () => {
  const sortie = path.join(D, 'sommeil'); await construire({ edition: path.join(D, 'edition'), sortie, essai: true, sommeil: true, fils: 2, dire: () => {} });
  const { titres } = JSON.parse(fs.readFileSync(path.join(D, 'edition', 'edition.json'), 'utf8')); assert.ok(titres.length > 100); const mots = new Set(titres.flatMap((x) => [x.o, ...Object.values(x.t)]).map((s) => nettoyer(s)).filter((s) => s.length > 15));
  const adresses = new Set(); const restes = new Set(); let articles = 0;
  for (const f of fs.readdirSync(sortie, { recursive: true, withFileTypes: true })) {
    if (!f.isFile() || /\.(woff2|png)$/.test(f.name)) continue;
    const s = fs.readFileSync(path.join(f.parentPath, f.name), 'utf8'); articles += f.name.endsWith('.html') && s.includes('data-titre="') ? 1 : 0; for (const [u] of s.matchAll(/https:\/\/[^"<>\s\\]+/g)) adresses.add(u.replaceAll('&amp;', '&'));
    for (const x of s.split(/[<>"]/)) { const y = x.replaceAll('&#39;', "'").replaceAll('&amp;', '&').trim(); if (mots.has(y)) restes.add(`${f.name} : ${y}`); }
  }
  assert.deepEqual([...restes], []); assert.deepEqual(titres.filter((x) => adresses.has(x.u)).map((x) => x.u), []); assert.equal(articles, 0);
  assert.equal(JSON.parse(fs.readFileSync(path.join(sortie, 'etat.json'), 'utf8')).sommeil, true);
  const s = fs.readFileSync(path.join(sortie, 'fr/france.html'), 'utf8'); assert.ok(s.includes('ne se met plus à jour') && s.includes('pays parlent') && !s.includes('Prochaine mise à jour'));
});

test('chaque absence a sa raison', () => {
  assert.ok(page('/fr/coree-du-nord').includes('Nous vérifions encore nos sources sur ce pays')); assert.ok(page('/fr/tuvalu').includes('le monde regarde ailleurs')); assert.ok(page('/fr/pays/tuvalu').includes('Nous ne lisons aucun journal de ce pays'));
  assert.ok(page('/fr/pays/palaos').includes('Nous n’avons pas pu lire la presse de ce pays')); assert.ok(page('/fr/passe-inapercu/andorre').includes('Il en faut au moins 5')); assert.ok(page('/fr/france').includes('trente jours'));
});

test('sans JavaScript, tout se lit et se parcourt', () => {
  const s = sansScripts(page('/fr/france'));
  for (const x of ['pays parlent', 'Œil ouvert', 'Cinq titres à lire', 'Ce qui change', 'Lire l’article traduit']) assert.ok(s.includes(x), x);
  const yeux = attr(s, /<li data-etat="ouvert" data-pays="[A-Z]{2}"[^>]*><a href="#([A-Z]{2})"/g); assert.ok(yeux.length > 50); for (const c of yeux) assert.ok(s.includes(`<div id="${c}" data-de=`), `${c} : son œil ne mène à rien`);
  assert.equal((s.match(/<li data-etat=/g) ?? []).length, 220);
});

test('les flux RSS sont du XML valide, avec des liens chez les médias', () => {
  const fluxs = noms.filter((f) => f.includes('/flux/')); assert.ok(fluxs.length >= 1320);
  for (const f of [...fluxs.filter((_, i) => i % 9 === 0), 'fr/flux/france.xml', 'plan.xml', 'plan-ar.xml']) {
    const s = lire(f); valide(s, f); if (!f.includes('flux')) continue;
    for (const k of ['title', 'link', 'description', 'lastBuildDate']) assert.match(s, new RegExp(`<channel>[\\s\\S]*<${k}>[^<]+</${k}>`), `${f} ${k}`);
    assert.ok(attr(s, /<item>[\s\S]*?<link>([^<]+)<\/link>/g).every((u) => /^https:\/\/www\.journal-\d+\.[a-z]{2}\.example\//.test(u)), f); assert.ok(attr(s, /<pubDate>([^<]+)</g).every((d) => Date.parse(d) > 0)); const g = attr(s, /<guid[^>]*>([^<]+)</g); assert.equal(new Set(g).size, g.length);
  }
});
// Un lecteur de XML tout simple, mais strict : balises fermées dans l'ordre, signes échappés, aucun caractère interdit.
function valide(s, f) {
  assert.ok(s.startsWith('<?xml version="1.0" encoding="UTF-8"?>'), f); assert.ok(!/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/.test(s), f); const pile = [];
  for (const [b, texte] of s.replace(/^<\?.*\?>/, '').matchAll(/<[^>]*>|([^<]+)/g)) {
    if (texte) { assert.ok(!/&(?!(amp|lt|gt|quot|#39);)/.test(texte) && !texte.includes('>'), `${f} : ${texte.slice(0, 80)}`); continue; }
    assert.match(b, /^<\/?[a-z:]+( [a-z:A-Z]+="[^"<]*")*\/?>$/i, f); if (b.startsWith('</')) assert.equal(pile.pop(), b.slice(2, -1), f); else if (!b.endsWith('/>')) pile.push(b.slice(1).split(/[ >]/)[0]);
  }
  assert.deepEqual(pile, [], f);
}

test('les fichiers pour les machines disent ce qu’il faut', () => {
  const r = lire('robots.txt'); for (const x of ['GPTBot', 'ClaudeBot', 'Google-Extended', 'CCBot']) assert.ok(r.includes(`User-agent: ${x}\n`)); assert.ok(r.includes('User-agent: *\nAllow: /\n') && r.includes(`Sitemap: ${SITE}/plan.xml`) && !/Googlebot|bingbot/i.test(r));
  assert.match(lire('llms.txt'), /^# 195 Eyes\n\n> /); assert.match(lire('.well-known/security.txt'), /\nExpires: 2027-06-29T09:00:00Z\n/);
  for (const l of LANGUES) { const m = JSON.parse(lire(attr(page(`/${l}/`), /<link rel="manifest" href="\/([^"]+)">/g)[0])); assert.equal(m.lang, l); for (const i of m.icons) assert.ok(fs.existsSync(path.join(sortie, i.src))); }
  const [t, ...x] = lire('donnees/195-eyes.com-2026-12-31.csv').trimEnd().split('\n'); assert.equal(t.split(',').length, 8); assert.ok(x.length > 500 && x.every((y) => /^2026-12-31,[A-Z]{2},[A-Z]{2}(,\d*){5}$/.test(y)));
  assert.ok(!JSON.stringify(JSON.parse(lire('donnees/195-eyes.com-2026-12-31.json'))).includes('invent'), 'aucun titre dans les chiffres');
});

test('la preuve mène chez les médias, et la recherche répond en deux petits fichiers', () => {
  const s = page('/fr/france'); const [u] = attr(s, /data-preuve="\/([^"]+)"/g); const x = JSON.parse(lire(u)); for (const { liste } of Object.values(x)) for (const y of liste) assert.match(y[1], /^https:\/\//);
  const { cherche, sujets } = JSON.parse(lire(attr(s, /src="\/(x\/base-fr[^"]+)"/g)[0]).match(/"casiers":(\{[^}]+\})/)[1]); assert.ok(fs.existsSync(path.join(sortie, `d/cherche/${cherche - 1}.json`)) && fs.existsSync(path.join(sortie, `d/sujets/ar/${sujets - 1}.json`)));
  assert.ok(JSON.parse(lire(`d/sujets/fr/${35865 % sujets}.json`)).Q35865.p.length > 100);
});

test('ni nom, ni chemin, ni compte dans ce qui est servi', () => {
  for (const f of noms) if (/\.(html|xml|json|js|css|txt|webmanifest)$/.test(f)) { const s = lire(f); assert.ok(!/[A-Z]:\\\\?Users|\/Users\/|__proto__/.test(s), f); for (const m of s.match(/[\w.+-]+@[\w-]+\.[a-z]+/g) ?? []) assert.match(m, /^(contact|security)@195-eyes\.com$/, `${f} : ${m}`); }
});

test('la même édition donne les mêmes octets, quel que soit le nombre de fils', async () => {
  const texte = (f) => /\.(html|xml|json|csv|txt|js|css|webmanifest|svg)$|^_/.test(f); const avant = new Map(noms.map((f) => [f, sha(texte(f) ? lire(f) : fs.readFileSync(path.join(sortie, f)))]));
  await faire({ fils: 3 }); assert.deepEqual(tous(), noms); for (const f of noms) assert.equal(sha(fs.readFileSync(path.join(sortie, f))), avant.get(f), f);
});

test('le nom de l’éditeur : sur six pages, posé à la fin, et jamais s’il est anonyme', async () => {
  const copie = path.join(D, 'copie'); const nom = 'Camille Exemple-Inventé'; const mentions = LANGUES.map((l) => bilan.pages.find((p) => p.genre === 'mentions' && p.l === l).f);
  for (const f of [...mentions, 'fr/methode.html', ...noms.filter((x) => x.startsWith('x/'))]) { fs.mkdirSync(path.dirname(path.join(copie, f)), { recursive: true }); fs.copyFileSync(path.join(sortie, f), path.join(copie, f)); }
  const empreinte = () => tous(copie).map((f) => sha(fs.readFileSync(path.join(copie, f)))).join(); const avant = empreinte();
  assert.equal(await poserMentions({ edition, textes, sortie: copie, nom: `anonyme ${nom}` }), 0); assert.equal(empreinte(), avant);
  assert.equal(await poserMentions({ edition, textes, sortie: copie, nom }), 6); const avec = tous(copie).filter((f) => fs.readFileSync(path.join(copie, f), 'utf8').includes(nom)); assert.deepEqual(avec, [...mentions].sort()); assert.ok(avec.every((f) => fs.readFileSync(path.join(copie, f), 'utf8').includes('content="noindex"')));
  await assert.rejects(() => poserMentions({ edition, textes, sortie: copie, nom: '' }), /absent/);
});

test('une faute arrête tout, et l’ancien site reste en place', async () => {
  const e = JSON.parse(fs.readFileSync(path.join(edition, 'edition.json'), 'utf8')); const essai = async (change, message) => { const x = structuredClone(e); change(x); const d = path.join(D, 'cassee'); fs.mkdirSync(d, { recursive: true }); fs.writeFileSync(path.join(d, 'edition.json'), JSON.stringify(x)); await assert.rejects(() => faire({ edition: d }), message); };
  await essai((x) => { x.format = 2; }, /format inconnu/); await essai((x) => { x.vues.FR.n++; }, /pays annoncés/); await essai((x) => { x.vues.FR.cinq = [999_999]; }, /n'existe pas/); await essai((x) => { x.titres[3].h = 'hier'; }, /pas une date/); await essai((x) => { delete x.lus[Object.keys(x.vues.FR.parlent)[0]]; }, /aucun journal/);
  const { total } = BUDGETS.autre; BUDGETS.autre.total = 1000; try { await assert.rejects(() => faire(), /total \d+, 1000 au plus/); } finally { BUDGETS.autre.total = total; }
  // Pour publier, rien ne manque : ni une langue, ni ce que la loi demande. Et aucun lien ne mène à une page absente.
  const moins = path.join(D, 'moins'); fs.cpSync(textes, moins, { recursive: true }); fs.rmSync(path.join(moins, 'de.json')); await assert.rejects(() => faire({ textes: moins, essai: false }), /pas de textes en de/);
  const sansTelephone = path.join(D, 'sans-telephone'); fs.cpSync(new URL('../referentiel', import.meta.url), sansTelephone, { recursive: true }); fs.rmSync(path.join(sansTelephone, 'mesures.json'), { force: true }); fs.cpSync(edition, path.join(D, 'muette'), { recursive: true }); fs.rmSync(path.join(D, 'muette/mesures.json')); await assert.rejects(() => faire({ edition: path.join(D, 'muette'), referentiel: sansTelephone, essai: false }), /telephone_hebergeur manque/);
  const faits = [{ f: 'fr/ici.html', octets: 1 }]; const une = { u: '/fr/ici', f: 'fr/ici.html', genre: 'pays', liens: ['/fr/ici', '/fr/nulle-part'], html: 1, total: 1, requetes: 1, js: 1 }; assert.deepEqual(verifier(null, faits, [une], { poids: {}, css: 'x' }, new Set()).fautes, ['lien mort : /fr/nulle-part, dans /fr/ici']);
  const autre = path.join(D, 'autre'); fs.mkdirSync(autre); fs.writeFileSync(path.join(autre, 'a.txt'), 'x'); await assert.rejects(() => faire({ sortie: autre }), /autre chose/); assert.deepEqual(tous(), noms);
});
