// Ce que le site ne doit jamais dire, ni laisser passer : une fausse absence, un titre pendant un silence, une vieille page qui se croit
// neuve, un flux piégé, un lien glissé. Une édition inventée, changée d'une seule chose à la fois ; aucune construction entière.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test, { after } from 'node:test';
import { runInNewContext } from 'node:vm';
import { LANGUES, fichier } from '../site/adresses.mjs';
import { assembler } from '../site/assembler.mjs';
import { accueillir } from '../site/commun/choix.js';
import { html, nettoyer } from '../site/commun/echapper.js';
import { deplier } from '../site/commun/titre.js';
import { parler } from '../site/commun/mots.js';
import { chargerPeau, faireCommuns } from '../site/construire.mjs';
import { CAS, HEURE, TITRE_HOSTILE, TITRE_PLUS_TARD, TITRE_TETE_TARD, TITRE_TU, fabriquer } from '../site/essais/edition-inventee.mjs';
import { lireEntetes, sansScripts } from '../site/essais/servir.mjs';
import { RACINE, lireSite, lireTextes } from '../site/lire.mjs';
import { page } from '../site/page.mjs';
import { ecrite } from '../site/pages/ecrites.mjs';
import * as monde from '../site/pages/monde.mjs';
import { aujourdhui, changement, fiche, inapercu, mur } from '../site/pages/pays.mjs';
import { preuve, titre } from '../site/peau-gouache/morceaux.js';
import { csv, entetes, flux, lireJour } from '../site/sorties.mjs';
import { faire } from '../site/taches.mjs';

const D = fs.mkdtempSync(path.join(os.tmpdir(), 'yeux-')); after(() => fs.rmSync(D, { recursive: true, force: true })); let n = 0;
const textes = lireTextes(); const peau = await chargerPeau('peau-gouache'); const plus = (h) => `${new Date(Date.parse(HEURE) + h * 36e5).toISOString().slice(0, 16)}Z`;
// Une édition où une seule chose change, lue comme la construction la lit, et ses pages.
function lire(change, { mesures = { medias_minimum: 5 }, ...o } = {}) {
  const edition = path.join(D, `e${n++}`); fabriquer(edition, { leger: true, change, ...o }); fs.writeFileSync(path.join(edition, 'mesures.json'), JSON.stringify(mesures));
  const site = lireSite({ edition, textes }); let c; const outils = () => { if (!c) { const x = faireCommuns(site, peau); c = { ...x, ...x.communs }; } return c; };
  return { site, voir: (v) => page(v, site.paroles[v.l], peau, outils()), outils };
}
const simple = lire(); const texte = (s) => sansScripts(s).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

// Chaque endroit où ce texte est écrit est-il dans un bloc caché qui porte ses heures ? Un petit lecteur de balises suffit.
function montre(s, quoi) {
  const pile = []; const r = [];
  for (const [b, t] of sansScripts(s).matchAll(/<[^>]*>|([^<]+)/g)) {
    if (t) { if (t.includes(quoi) && !pile.some((x) => / hidden /.test(x) && / data-silence="\d/.test(x))) r.push(t); continue; }
    if (b.startsWith('</')) { const nom = b.slice(2, -1); while (pile.length && !new RegExp(`^<${nom}[ >]`).test(pile.pop())); } else if (!/^<(?:!|meta|link|br|input|img)|\/>$/.test(b)) pile.push(b);
  }
  return r;
}

test('silence : un événement représenté par un titre tu se tait en entier, son grand titre aussi', () => {
  const { site, voir } = simple; const qui = Object.keys(site.vues).find((c) => Array.isArray(site.vues[c].inapercu) && site.vues[c].inapercu.some((x) => x.evenement === 'e2'));
  for (const l of LANGUES) for (const v of [monde.comparer(site, l), monde.inapercuMonde(site, l), inapercu(site, l, qui)]) { const s = voir(v); assert.ok(s.includes(TITRE_TETE_TARD), `${v.u} : l’essai ne regarde rien`); assert.deepEqual(montre(s, TITRE_TETE_TARD), [], v.u); }
  assert.deepEqual(montre(voir(aujourdhui(site, 'fr', 'BR')), TITRE_PLUS_TARD), []);
  assert.equal(montre('<section><h2>x</h2><p hidden data-silence="2027">x</p></section>', 'x').length, 1, 'ce lecteur voit une fuite');
});

test('silence : annoncé par l’édition seule, quand la chaîne a déjà retiré les titres', () => {
  const sans = (e) => { for (const x of e.titres) delete x.silence; }; assert.equal(lire(sans).site.silence, null);
  const { site, voir } = lire((e) => { sans(e); e.silence = [plus(-2), plus(20)]; }); assert.equal(Date.parse(site.silence), Date.parse(plus(20)));
  assert.match(texte(voir(aujourdhui(site, 'fr', 'FR'))), /Jusqu’au 1er janvier 2027 à 06:00, heure de Paris, nous ne montrons aucun titre/);
  assert.equal(lire((e) => { sans(e); e.silence = [plus(-20), plus(-1)]; }).site.silence, null, 'un silence fini ne s’annonce pas');
  assert.throws(() => lire((e) => { e.silence = ['hier', 'demain']; }), /silence n'est pas une date/); assert.throws(() => lire((e) => { e.silence = [plus(1)]; }), /silence/);
});

test('silence : des heures à l’envers, ou illisibles, arrêtent tout : elles laisseraient passer le titre', () => {
  for (const faux of [[[plus(9), plus(1)]], [['hier', 'demain']], [[plus(1)]], [], 'demain']) {
    assert.throws(() => lire((e) => { e.titres[e.vues.BR.cinq[1]].silence = faux; }), /silence/, JSON.stringify(faux));
    if (!faux.length || faux === 'demain') continue;
    const { site, outils } = lire((_, preuves) => { Object.values(preuves.DE)[0].liste[0][5] = faux; }); assert.throws(() => faire(site, ['pays', 'DE'], { peau, communs: outils() }), /preuves/, JSON.stringify(faux));
  }
  assert.throws(() => lire((e) => { e.silence = [plus(20), plus(-2)]; }), /finit avant/);
});

test('silence, adresse cassée, traduction qui manque : chacun sa raison, et le compte ne se dit pas enlevé s’il est là', () => {
  const t = textes.textes.fr.commun.etats; const fin = (x) => x.split('{du_pays}')[1].trim(); const pourTous = (f) => lire((e) => { for (const x of Object.values(e.vues.DE.parlent)) for (const i of x.t) f(e.titres[i]); });
  const dit = ({ site, voir }) => texte(voir(aujourdhui(site, 'fr', 'DE')));
  const tus = dit(pourTous((x) => { x.silence = [[plus(4), plus(40)]]; })); assert.ok(tus.includes(fin(t.tu))); assert.ok(!tus.includes(fin(t.sans_traduction))); assert.ok(tus.includes('nous ne montrons aucun titre')); assert.ok(!tus.includes('nous n’en comptons aucun'), 'les comptes sont encore là');
  const casses = dit(lire((e) => { const [x] = Object.values(e.vues.DE.parlent); for (const i of x.t) e.titres[i].u = 'https://ailleurs.example/'; })); assert.ok(casses.includes(fin(t.sans_titre))); assert.ok(!casses.includes(fin(t.tu)));
  const entier = lire((e) => { for (const x of e.titres) delete x.silence; e.silence = [plus(-2), plus(20)]; }); assert.ok(dit(entier).includes('nous n’en comptons aucun')); assert.match(entier.voir(aujourdhui(entier.site, 'fr', 'DE')), /data-tu="[^"]+" data-entier>/);
});

test('un titre de plus de deux jours, ou daté de demain, n’entre pas', () => {
  for (const [h, dedans] of [[-1.9 * 24, true], [-2.1 * 24, false], [0.5, true], [24, false]]) { const { site, voir } = lire((e) => { const x = e.titres[e.vues.DE.cinq[0]]; x.h = plus(h); x.o = 'Titre à dater'; x.l = 'fr'; }); assert.equal(voir(aujourdhui(site, 'fr', 'DE')).includes('Titre à dater'), dedans, `${h} h`); }
});

test('silence : la marge de trois heures après la mise à jour suivante, dans les pages, la recherche et la preuve', () => {
  const pose = (h) => lire((e, preuves) => { const x = e.titres[e.vues.DE.cinq[0]]; Object.assign(x, { o: 'Titre au bord du silence', l: 'fr', t: Object.fromEntries(LANGUES.map((l) => [l, 'Titre au bord du silence'])), silence: [[plus(h), plus(h + 20)]] }); preuves.DE[x.de].liste.unshift([x.o, 'Média inventé', x.u, x.h, 'fr']); for (const s of Object.values(e.sujets)) s.t.unshift(e.vues.DE.cinq[0]); });
  const partout = ({ site, voir, outils }) => [voir(aujourdhui(site, 'fr', 'DE')), ...[0, 1, 2, 3].flatMap((k) => faire(site, ['sujets', 'fr', k], { peau, communs: outils() }).map((x) => x.contenu)), ...faire(site, ['pays', 'DE'], { peau, communs: outils() }).map((x) => x.contenu)].join('\n');
  // L'édition vaut trois heures, puis trois heures de marge : un silence qui commence avant la fin de la sixième l'écarte.
  for (const h of [0, 5.9, 6]) assert.ok(!partout(pose(h)).includes('Titre au bord du silence'), `${h} h`);
  const s = partout(pose(6.1)); assert.ok(s.includes('Titre au bord du silence')); for (const f of s.split('\n').filter((x) => x.startsWith('{') && x.includes('Titre au bord'))) for (const [x] of f.matchAll(/\[[^[\]]*Titre au bord du silence[^[\]]*(?:\[\[[^\]]*\]\])?/g)) assert.match(x, /\[\["2026-12-31T15:06Z"/, 'un petit fichier donne le titre sans ses heures');
});

test('une absence : ni « aucun sujet » quand les titres attendent une traduction, ni l’inverse', () => {
  const qui = Object.keys(simple.site.vues).find((c) => simple.site.vues[c].inapercu?.length === 3); assert.ok(qui);
  const sans = lire((e) => { for (const { t, tete } of Object.values(e.evenements)) for (const i of [tete, ...t]) { e.titres[i].l = 'ja'; e.titres[i].t = { en: 'An invented title' }; } });
  const dits = { fr: 'Nous avons trouvé 3 grands sujets presque absents', es: '3 grandes temas casi ausentes', pt: '3 grandes temas quase ausentes', ar: '3 مواضيع كبيرة', de: '3 große Themen' };
  for (const [l, x] of Object.entries(dits)) { const s = texte(sans.voir(inapercu(sans.site, l, qui))); assert.ok(s.includes(x), `${l} : ${s.slice(0, 900)}`); assert.ok(!s.includes(sans.site.textes[l].inapercu.rien.split('{')[0].trim()), l); }
  assert.ok(!texte(sans.voir(inapercu(sans.site, 'en', qui))).includes('but we have no translation of'));
  const vide = lire((e) => { e.vues[qui].inapercu = []; }); assert.match(texte(vide.voir(inapercu(vide.site, 'fr', qui))), /nous n’avons trouvé aucun grand sujet absent/);
  const tus = lire((e) => { for (const { t, tete } of Object.values(e.evenements)) for (const i of [tete, ...t]) e.titres[i].silence = [[plus(4), plus(40)]]; }); for (const l of LANGUES) { const s = texte(tus.voir(inapercu(tus.site, l, qui))); const x = tus.site.textes[l].inapercu; assert.ok(s.includes(texte(x.sans_titre.split('}')[1])), l); assert.ok(!s.includes(x.rien.split('{')[0].trim()), l); }
});

test('une liste d’absences qui ne tient pas ne devient jamais « rien d’absent »', () => {
  const liste = simple.site.vues.DE && Object.values(simple.site.vues).map((v) => v.inapercu).find((x) => Array.isArray(x) && x.length); assert.ok(liste);
  const e1 = lire((e) => { for (const c of ['TV', 'PW', 'JP']) e.vues[c].inapercu = [{ evenement: c === 'JP' ? 'e999' : liste[0].evenement, n: 30, articles: 0, t: [] }]; e.vues.DE.inapercu = []; e.lus.DE.medias = 1; e.lus.DE.reconnus = 1; });
  for (const l of LANGUES) {
    const noms = monde.inapercuMonde(e1.site, l).corps.liste.flatMap((x) => x.manque.map((y) => y.code)); assert.ok(!noms.includes('TV') && !noms.includes('PW'), `${l} : ${noms}`);
    for (const c of ['JP', 'DE']) assert.ok(!texte(e1.voir(inapercu(e1.site, l, c))).includes(e1.site.textes[l].inapercu.rien.split('{')[0].trim()), `${l} ${c}`);
  }
});

test('les sept pays de « Passé inaperçu » changent avec le jour de l’édition, pas avec la langue', () => {
  const sept = (l, heure) => monde.inapercuMonde(Object.assign(Object.create(simple.site), { heure }), l).corps.liste.find((x) => x.manque.length >= 30)?.sept.map((x) => x.code).sort().join();
  const jours = ['2027-01-01T09:00Z', '2027-01-02T09:00Z', '2027-01-03T09:00Z'].map((h) => sept('fr', h)); assert.ok(jours[0]); assert.equal(new Set(jours).size, 3);
  assert.equal(sept('fr', '2027-01-01T21:00Z'), jours[0]); for (const l of LANGUES) assert.equal(sept(l, '2027-01-01T09:00Z'), jours[0], l);
});

test('un seuil absent ou illisible ferme « Passé inaperçu », et une raison inconnue ne s’invente pas un sens', () => {
  const x = lire((e) => { e.vues.JP.inapercu = []; e.vues.BR.inapercu = { raison: 'autre' }; }); const v = (c) => texte(x.voir(inapercu(x.site, 'fr', c))); const t = x.site.textes.fr;
  assert.ok(v('JP').includes(t.inapercu.rien.split('{')[0].trim())); const peu = t.commun.etats.peu_medias.split('{')[0].trim(); assert.ok(!v('BR').includes(peu) && !v('BR').includes(t.inapercu.rien.split('{')[0].trim()));
  for (const seuil of [null, 'cinq', 0]) { const y = lire((e) => { e.vues.JP.inapercu = []; }, { mesures: { medias_minimum: seuil } }); const s = texte(y.voir(inapercu(y.site, 'fr', 'JP'))); assert.ok(s.includes(peu) && !s.includes(t.inapercu.rien.split('{')[0].trim()), String(seuil)); }
});

test('une preuve vieille, ou de demain, n’entre pas ; une part impossible arrête tout ; un silence fini ne se dit plus', () => {
  const { site, outils } = lire((_, preuves) => { const x = Object.values(preuves.DE)[0].liste; const [o, m, u, , l] = x[0]; x.splice(0, x.length, [o, m, u, plus(-40 * 24), l], [o, m, `${u}/b`, plus(9 * 24), l], [o, m, `${u}/c`, plus(-2), l]); });
  const s = faire(site, ['pays', 'DE'], { peau, communs: outils() }).filter((x) => x.f.startsWith('d/preuves/')).map((x) => `${x.contenu}`).join(''); assert.ok(!s.includes(plus(-40 * 24)) && !s.includes(plus(9 * 24)) && s.includes('/c"'));
  assert.throws(() => lire((e) => { e.pays.LI = { ...e.pays.LI, regarde_par: [['FR', 3]] }; }), /plus de cent pour cent/);
  const fini = lire((e) => { for (const x of e.titres) delete x.silence; e.silence = [plus(-20), plus(-10)]; }).site; assert.deepEqual([fini.silence, fini.silenceEntier], [null, false]);
});

test('quand nous n’avons pas pu chercher une absence, la page ne dit pas qu’il n’y en a pas', () => {
  const { site, voir } = lire((e) => { e.vues.JP.inapercu = { raison: 'cherche' }; }); for (const l of LANGUES) { const s = texte(voir(inapercu(site, l, 'JP'))); const t = site.textes[l].inapercu; assert.ok(s.includes(texte(t.pas_cherche_detail)), l); assert.ok(!s.includes(t.rien.split('{')[0].trim()), l); }
});

test('une absence ne se déclare jamais dans une presse que nous n’avons pas lue', () => {
  const sans = lire((e) => { delete e.vues.JP.inapercu; for (const c of ['TV', 'PW', 'VA']) delete e.vues[c].inapercu; });
  for (const { site, voir } of [simple, sans]) for (const l of LANGUES) for (const c of ['TV', 'PW', 'VA', ...(site === sans.site ? ['JP'] : [])]) {
    const s = texte(voir(inapercu(site, l, c))); const { etats } = site.textes[l].commun; assert.ok(!s.includes(site.textes[l].inapercu.rien.split('{')[0].trim()), `${l} ${c}`);
    assert.ok(s.includes(c === 'JP' ? etats.lecture_echouee_detail : c === 'PW' ? etats.lecture_echouee : etats.aucun_journal), `${l} ${c}`);
  }
});

test('une édition vide, ou presque, est refusée : la page d’avant reste', () => {
  assert.throws(() => lire((e) => { e.vues = {}; }), /vues : 220 pays manquent/); assert.throws(() => lire((e) => { delete e.vues.LB; }), /1 pays manquent \(LB\)/); assert.throws(() => lire((e) => { delete e.vues; }), /pays manquent/);
  assert.throws(() => lire((e) => { e.lus = Object.fromEntries(Object.entries(e.lus).slice(0, 49)); }), /moins de 50 pays lus/); assert.throws(() => lire((e) => { delete e.lus; }), /moins de 50/);
  assert.throws(() => lire((e) => { for (const x of Object.values(e.lus).slice(49)) x.medias = 0; }), /moins de 50 pays lus/, 'un pays à zéro média n’est pas un pays lu');
  const unSeul = (e) => { for (const c of Object.keys(e.vues)) if (c !== 'BR') e.vues[c] = { n: 0, parlent: {}, cinq: [] }; }; assert.throws(() => lire(unSeul), /moins de 50 pays racontés ailleurs/); assert.throws(() => lire((e) => { unSeul(e); const p = e.vues.BR.parlent; e.vues.BR = { ...e.vues.BR, n: 1, parlent: Object.fromEntries(Object.entries(p).slice(0, 1)), cinq: [] }; }), /moins de 100 regards/);
  assert.throws(() => lire((e) => { e.titres = []; }), /moins de 100 titres/); assert.throws(() => lire((e) => { for (const x of e.titres) x.u = 'javascript:1'; }), /moins de 100 titres/); assert.throws(() => lire((e) => { e.titres.forEach((x, i) => { if (i % 5 === 0) x.u = 'http://ailleurs.example/'; }); }), /titres refusés/);
  assert.throws(() => lire((e) => { Object.values(e.vues.BR.parlent)[0].part = 3; }), /plus de cent pour cent/);
  assert.throws(() => lire((e) => { e.prochaine = plus(49); }), /prochaine/); assert.throws(() => lire((e) => { e.prochaine = plus(-1); }), /prochaine/); assert.ok(lire((e) => { e.prochaine = plus(48); }).site);
});

test('une vieille édition, une vieille vue, une source absente : la page le dit', () => {
  const { site, voir } = lire((e) => { e.vues.FR.heure = plus(-30); }, { sources: { gdelt: 'absent', flux: 'partiel' } }); const s = texte(voir(aujourdhui(site, 'fr', 'FR'))); const t = site.textes.fr.commun.etats; const dits = [t.gdelt_absent, t.flux_partiel, t.pays_ancien.split('{')[0].trim()].map(texte);
  for (const x of dits) assert.ok(s.includes(x), x); const sain = texte(simple.voir(aujourdhui(simple.site, 'fr', 'FR')));
  for (const x of dits) assert.ok(!sain.includes(x), x);
  // La page garde l'heure attendue, et le petit script du haut la compare à l'heure de l'appareil, même si plus rien ne tourne derrière.
  assert.ok(voir(aujourdhui(site, 'fr', 'FR')).includes(`data-retard="${site.prochaine}" hidden>`));
});

test('le mur dit la vérité : non lu, lecture ratée, rien trouvé, pays vérifié ; et un pays ne parle jamais de lui-même', () => {
  const { site, voir } = simple; const m = new Map(mur(site, 'fr', { DE: 0.1 }, 'FR').map((x) => [x.code, x]));
  assert.deepEqual([m.get('FR').etat, m.get('DE').etat, m.get(CAS.echec[0]).etat, m.get('VA').etat, m.get('BE').etat], ['moi', 'ouvert', 'echec', 'vide', 'ferme']); assert.equal(new Set(['PW', 'VA', 'BE'].map((c) => m.get(c).dit)).size, 3, 'trois raisons, trois phrases');
  assert.ok(monde.sujets(site, 'fr').corps.muets.every((x) => x.code !== 'PW') && monde.sujets(site, 'fr').corps.muets.some((x) => x.code === 'TV'), 'une lecture ratée n’est pas un pays sans journal');
  const attend = monde.accueil(site, 'fr').corps.mur.find((x) => x.code === 'KP'); assert.deepEqual([attend.etat, attend.dit], ['vide', 'Corée du Nord\u00a0: nous vérifions encore']);
  assert.match(texte(voir(aujourdhui(site, 'fr', 'KP'))), /Nous vérifions encore nos sources/); assert.ok(!/0 pays/.test(texte(voir(aujourdhui(site, 'fr', 'KP')))));
  assert.throws(() => lire((e) => { e.vues.FR.parlent.FR = e.vues.FR.parlent[Object.keys(e.vues.FR.parlent)[0]]; e.vues.FR.n++; }), /vues\.FR\.parlent\.FR/);
  const sien = lire((e) => { const i = e.titres.findIndex((x) => x.de === 'FR'); e.titres[i].o = 'Titre français sur la France'; e.titres[i].l = 'fr'; e.vues.FR.cinq = [i, ...e.vues.FR.cinq]; e.vues.FR.apart.t = [i]; }); assert.ok(!sien.voir(aujourdhui(sien.site, 'fr', 'FR')).includes('Titre français sur la France'));
});

test('une personne répond : sa réponse est à côté du titre, et sur la page légale même sans lui', () => {
  const ref = path.join(D, 'ref'); fs.cpSync(new URL('../referentiel', import.meta.url), ref, { recursive: true }); const poser = (reponses) => fs.writeFileSync(path.join(ref, 'reponses.json'), JSON.stringify({ reponses }));
  const edition = path.join(D, 'droit'); fabriquer(edition, { leger: true }); const e = JSON.parse(fs.readFileSync(path.join(edition, 'edition.json'), 'utf8')); const { u } = e.titres[e.vues.BR.cinq.fr?.[0] ?? e.vues.BR.cinq[0]];
  const r = (plus_ = {}) => ({ u, du: HEURE.slice(0, 10), au: '2099-01-01', l: 'pt', texte: 'Ce titre se trompe. <b>\nJe n’étais pas là.', ...plus_ }); const site = () => lireSite({ edition, textes, referentiel: ref }); const voir = (s, v) => page(v, s.paroles[v.l], peau, (() => { const x = faireCommuns(s, peau); return { ...x, ...x.communs }; })());
  poser([r(), r({ u: 'https://parti.example/a', texte: 'Une réponse dont le titre est parti.' })]); const s = site(); const p = voir(s, aujourdhui(s, 'fr', 'BR')); assert.match(p, /<details class="droit"><summary>Réponse de la personne concernée<\/summary><p lang="pt" dir="auto">Ce titre se trompe\. [^<]*<\/p><p/); assert.ok(!p.includes('titre est parti'));
  const f = path.join(edition, 'preuves', 'BR.json'); const p2 = JSON.parse(fs.readFileSync(f, 'utf8')); const [de] = Object.keys(p2); p2[de].liste.unshift(['Un titre', 'Média', u, HEURE, 'pt', 0, 'DE', 'Parti <i>inventé'], ['Un autre', 'Média', 'https://b.example/b', HEURE, 'pt', 0, 'ZZ']); fs.writeFileSync(f, JSON.stringify(p2));
  const c2 = faireCommuns(s, peau); const petit = JSON.parse(faire(s, ['pays', 'BR'], { peau, communs: { ...c2, ...c2.communs } }).find((x) => x.f === 'd/preuves/BR-0.json').contenu)[de]; const [un, deux] = `${preuve({ liste: petit.liste.slice(0, 2).map(deplier), autres: petit.autres }, s.paroles.fr)}`.split('</li>');
  assert.match(un, /Contrôlé par un État<.*Propriétaire.*inventé.*<details class="droit">.*Ce titre se trompe/s); assert.ok(!un.includes('<i>') && !/class="(etat|droit)"/.test(deux));
  for (const l of LANGUES) assert.ok(voir(s, ecrite(s, l, 'mentions')).includes('Une réponse dont le titre est parti.'), l);
  poser([r({ au: '2020-01-01', du: '2020-01-01' })]); const fini = site(); assert.equal(fini.reponses.size, 0); assert.ok(!voir(fini, ecrite(fini, 'fr', 'mentions')).includes('Les réponses publiées'));
  poser([r({ texte: 'x\n'.repeat(51) })]); assert.throws(site, /cinquante lignes/); poser([r({ u: 'http://parti.example/a' })]); assert.throws(site);
});

test('la traduction est en panne : les titres restent, dans leur langue, après ceux qui se lisent', () => {
  const casser = (e) => { const un = e.vues.BR.cinq[1]; for (const x of e.titres) { const ici = x === e.titres[un]; x.l = ici ? 'fr' : 'ja'; x.t = {}; } }; const cinq = (s) => aujourdhui(s, 'fr', 'BR').corps.cinq;
  const { site: normal } = lire(casser); assert.equal(cinq(normal).length, 1);
  const { site, outils } = lire((e) => { casser(e); e.sources.traduction = 'absent'; }); const xs = cinq(site); assert.deepEqual([xs[0].l, xs.length > 1, xs.slice(1).every((x) => x.l === 'ja' && !x.t)], ['fr', true, true]);
  const s = page(aujourdhui(site, 'fr', 'BR'), site.paroles.fr, peau, outils()); assert.match(s, /La traduction automatique n’a pas marché pour cette mise à jour/); assert.match(s, /<h3><a [^>]* data-o lang="ja"/); assert.ok(!s.includes('undefined'));
  for (const v of [monde.comparer(site, 'fr'), fiche(site, 'fr', 'BR'), inapercu(site, 'fr', 'BR')]) assert.ok(page(v, site.paroles.fr, peau, outils()).includes('</html>'));
});

test('un média d’État porte son étiquette, et un regard non rendu attend un compte prêt', () => {
  const etat = lire((e) => { const i = e.vues.BR.cinq[1]; e.titres[i].etat = e.titres[i].de; }); const s = etat.voir(aujourdhui(etat.site, 'fr', 'BR')); assert.match(s, /<span class="etat">Contrôlé par un État \(/);
  // Un média privé dont la ligne est contrôlée n'appartient pas à l'État : l'étiquette ne le laisse pas croire, et un signe de trop l'efface.
  const prive = lire((e) => { const i = e.vues.BR.cinq[1]; e.titres[i].etat = `${e.titres[i].de}*`; e.pays.JP.grands[0][2] = 'JP*'; }); for (const v of [aujourdhui(prive.site, 'fr', 'BR'), fiche(prive.site, 'fr', 'JP')]) assert.match(prive.voir(v), /<span class="etat">Privé, ligne contrôlée par un État \(/);
  const faux = lire((e) => { e.titres[e.vues.BR.cinq[1]].etat = 'JP**'; }); assert.ok(faux.site.titres.every((x) => x?.etat !== 'JP**'));
  const g = simple.voir(fiche(simple.site, 'fr', 'JP')); assert.match(g.slice(g.indexOf(simple.site.textes.fr.pays.medias)), /<span class="etat">[^<]*État[^<]*\(Japon\)/);
  const sien = lire((e) => { const i = e.vues.BR.cinq[1]; e.titres[i].proprio = 'Parti inventé <b>'; e.pays.JP.grands[0][3] = 'Ville de Nulle-Part'; }); assert.match(sien.voir(aujourdhui(sien.site, 'fr', 'BR')), /Propriétaire.: <bdi>Parti inventé [^<]*<\/bdi>/); assert.match(sien.voir(fiche(sien.site, 'ar', 'JP')), /<bdi>Ville de Nulle-Part<\/bdi>/);
  const { site } = simple; const ligne = monde.donnees(site, 'fr', []).corps.nonRendus; for (const x of ligne) assert.ok(site.vues[x.code] && !site.vues[x.code].attente);
  const [a] = ligne; if (a) { const x = lire((e) => { e.vues[a.code] = { attente: true }; }); assert.ok(!monde.donnees(x.site, 'fr', []).corps.nonRendus.some((y) => y.code === a.code), 'un compte pas prêt n’est pas un silence'); }
});

test('une traduction française prend l’apostrophe courbe, le titre d’origine ne change pas', () => {
  const { site } = lire((e) => { const x = e.titres[e.vues.BR.cinq[1]]; x.t.fr = "L'accord d'hier, dit '90"; x.o = "L'accord"; }); const x = site.titres.find((y) => y?.t.fr?.startsWith('L’accord'));
  assert.deepEqual([x?.t.fr, x?.o], ["L’accord d’hier, dit '90", "L'accord"]);
});

test('« à part » : pas encore relu ne se dit pas « rien trouvé », et la relecture en cours s’annonce sous le compte', () => {
  const dire = (f) => { const x = lire((e) => f(e.vues.BR, e)); return x.voir(aujourdhui(x.site, 'fr', 'BR')); }; const { en_cours: cours } = simple.site.textes.fr.commun.etats; const { vide, en_cours: reste } = simple.site.textes.fr.aujourdhui.apart;
  const attend = dire((v) => { v.apart = { attente: true }; delete v.reste; }); assert.ok(attend.includes(reste) && !attend.includes(vide));
  const rien = dire((v) => { delete v.apart; delete v.reste; }); assert.ok(!rien.includes(cours) && rien.includes(vide));
  // Sans trente jours de recul, c'est la seule phrase qui le dit : elle est dans l'en-tête.
  const jeune = dire((v, e) => { v.reste = { KE: 0.01 }; delete v.parlent.KE; v.n = Object.keys(v.parlent).length; v.change = []; for (const z of Object.values(e.pays)) delete z.courbe; }); assert.ok(jeune.slice(0, jeune.indexOf('</header>', jeune.indexOf('entete compte'))).includes(cours));
});

test('tant que des titres attendent leur relecture, la page ne dit jamais « moins que d’habitude »', () => {
  const intro = (reste, n) => { const x = lire((e) => { const v = e.vues.BR; v.parlent = Object.fromEntries(Object.entries(v.parlent).slice(0, n)); v.n = Object.keys(v.parlent).length; v.reste = reste; e.pays.BR.courbe = Array(30).fill(40); }); return x.voir(aujourdhui(x.site, 'fr', 'BR')); };
  const dit = (n) => simple.site.paroles.fr('pays.intro.jour_moins', { n });
  assert.ok(intro(undefined, 5).includes(dit(5))); assert.ok(!intro({ KE: 0.00001 }, 5).includes(dit(5)));
  assert.throws(() => intro({ KE: -1 }, 5), /reste/);
  // Et elle ne dit pas qui en parle le plus si une presse pas encore relue pouvait passer devant.
  const premier = (reste) => { const x = lire((e) => { const v = e.vues.BR; for (const y of Object.values(v.parlent)) y.articles = 9; delete v.parlent.KE; v.n = Object.keys(v.parlent).length; v.reste = reste; }); return aujourdhui(x.site, 'fr', 'BR').corps.intro.join(' '); };
  assert.match(premier({ KE: 0 }), /en parle le plus/); assert.doesNotMatch(premier({ KE: 1 }), /en parle le plus/);
  // « Parle peu » : jamais d'une presse dont les titres attendent.
  const [y] = monde.donnees(simple.site, 'fr', []).corps.nonRendus; assert.ok(y);
  const x = lire((e) => { const v = e.vues[y.code]; delete v.parlent[y.vers]; v.n = Object.keys(v.parlent).length; v.reste = { [y.vers]: 0.1 }; }); assert.ok(!monde.donnees(x.site, 'fr', []).corps.nonRendus.some((z) => z.code === y.code && z.vers === y.vers));
  const recent = lire((e) => { for (const z of Object.values(e.pays)) delete z.courbe; for (const v of Object.values(e.vues)) if (v.change) v.change = []; }); assert.ok(!recent.voir(monde.donnees(recent.site, 'fr', [])).includes(simple.site.textes.fr.donnees.monte.vide));
});

test('un pays sans journal lu ne promet pas ce que sa presse dit', () => {
  const s = (c) => simple.voir(fiche(simple.site, 'fr', c)); assert.ok(!s('TV').includes('data-vers-vous')); assert.ok(!s('PW').includes('data-vers-vous')); assert.ok(s('JP').includes('data-vers-vous="JP"'));
});

test('une part minuscule n’est jamais « 0 % »', () => {
  const part = parler('fr', {}).part; for (const x of [0.00004, 0.000012, 1e-7]) assert.match(part(x).replace(',', '.'), /[1-9]/, String(x)); assert.match(part(0), /^0/); assert.match(part(0.00005), /^0,01/); assert.match(part(0.123), /^12/);
});

test('un caractère interdit en XML ne sort pas, et un flux ne donne jamais de HTML', () => {
  assert.equal(nettoyer('a\uFFFEb\uFFFFc\uFDD0d\u{1FFFE}e'), 'abcde');
  const { site } = lire((e) => { const x = e.titres[e.vues.FR.cinq[0]]; x.o = `${TITRE_HOSTILE}\uFFFE`; x.l = 'de'; }); const s = flux(site, 'fr', 'FR'); assert.ok(!/[\uFFFE\uFFFF]/.test(s));
  const ouvrir = (x) => x.replaceAll('&lt;', '<').replaceAll('&gt;', '>').replaceAll('&quot;', '"').replaceAll('&#39;', "'").replaceAll('&amp;', '&');
  const champs = [...s.matchAll(/<(title|description)>([^<]*)<\/\1>/g)].map((m) => ouvrir(m[2])); assert.ok(champs.some((x) => x.includes('img src=x')), 'l’essai ne regarde rien'); for (const x of champs) assert.ok(!/<[a-z!/]/i.test(x), x);
  assert.ok(!s.includes(TITRE_TU) && !flux(simple.site, 'fr', 'BR').includes(TITRE_PLUS_TARD));
});

test('les choix reçus par un lien : connus seulement, ajoutés, et « trop » n’est pas « inconnu »', async () => {
  const o = { connu: (c) => /^(FR|BR|JP)$/.test(c) || /^[A-L]{2}$/.test(c), noms: async (qs) => Object.fromEntries(qs.filter((q) => q !== 'Q9').map((q) => [q, {}])), MAX: 10, Q: /^Q\d{1,12}$/ }; const vide = { p: [], s: [], noms: {} };
  const r = (h, x = vide, plus = {}) => accueillir(h, x, { ...o, ...plus }); assert.equal(await r('#autre'), null); assert.equal(await r(''), null);
  let x = await r('#p=FR.BR&s=Q1', { ...vide, p: ['JP'] }); assert.deepEqual([x.suivis.p, x.suivis.s, x.dit], [['JP', 'FR', 'BR'], ['Q1'], 'recus']);
  x = await r('#p=ZZ.FR&s=Q9.<b>'); assert.deepEqual([x.suivis.p, x.suivis.s, x.dit], [['FR'], [], 'recus_partie']); assert.equal((await r('#p=ZZ')).dit, 'recus_rien');
  const dix = { ...vide, p: ['AA', 'AB', 'AC', 'AD', 'AE', 'AF', 'AG', 'AH', 'AI', 'AJ'] }; x = await r('#p=FR', dix); assert.deepEqual([x.suivis.p, x.dit], [dix.p, 'recus_plein']); assert.equal((await r('#p=AA', dix)).dit, 'recus', 'déjà suivi');
  x = await r('#s=Q1', vide, { noms: async () => { throw new Error('réseau'); } }); assert.deepEqual([x.suivis.s, x.dit], [[], 'recus_rien']);
});

test('la porte du HTML et du programme de fond : un texte simple et un autre script sont refusés', async () => {
  // Le module lit `trustedTypes` en arrivant : une copie neuve, avec la règle d'un vrai navigateur.
  let regle; globalThis.trustedTypes = { createPolicy: (_, r) => (regle = r) }; const { poser, programme, html: h } = await import('../site/commun/echapper.js?regle'); delete globalThis.trustedTypes;
  assert.throws(() => poser({}, '<b>x</b>'), /pas passé/); assert.throws(() => poser({}, { toString: () => '<b>' }), /pas passé/); assert.throws(() => poser({}, html`<b>${1}</b>`), /pas passé/, 'une autre classe ne suffit pas');
  const el = {}; poser(el, h`<b>${'<i>'}</b>`); assert.equal(el.innerHTML, '<b>&lt;i&gt;</b>'); assert.equal(programme(), '/hors-ligne.js'); assert.throws(() => regle.createScriptURL('https://mechant.example/x.js'), /inconnu/); assert.throws(() => regle.createScriptURL('/x/base.js'), /inconnu/);
});

test('les en-têtes : ni cadre, ni formulaire, ni base, ni chaîne posée comme du code', () => {
  const csp = lireEntetes(entetes({}))('/fr/france'); const regles = csp['content-security-policy'].split('; ');
  for (const x of ["frame-ancestors 'none'", "form-action 'none'", "base-uri 'none'", "default-src 'none'", "require-trusted-types-for 'script'", 'trusted-types yeux', "connect-src 'self'", 'upgrade-insecure-requests']) assert.ok(regles.includes(x), x);
  assert.equal(csp['x-frame-options'], 'DENY'); assert.equal(csp['x-content-type-options'], 'nosniff'); assert.match(csp['strict-transport-security'], /max-age=\d{8}; includeSubDomains/);
  assert.equal(csp['cross-origin-opener-policy'], 'same-origin'); assert.equal(csp['referrer-policy'], 'strict-origin-when-cross-origin'); for (const x of ['camera=()', 'geolocation=()', 'microphone=()', 'payment=()']) assert.ok(csp['permissions-policy'].includes(x), x);
  // Partout où un lien mène chez un média : les titres, sa fiche, la preuve.
  const t = parler('fr', simple.site.textes.fr); const p = `${preuve({ liste: [{ u: 'https://a.example/', o: 'عنوان', l: 'ar', m: 'x', h: HEURE }], autres: null }, t)}`; assert.match(p, /lang="ar" dir="rtl"/);
  for (const s of [...LANGUES.map((l) => simple.voir(aujourdhui(simple.site, l, 'FR'))), simple.voir(fiche(simple.site, 'fr', 'JP')), p]) { const bs = [...s.matchAll(/<a [^>]*target="_blank"[^>]*>/g)]; assert.ok(bs.length); for (const [b] of bs) assert.match(b, /rel="noopener/, b); }
});

test('un pays qui n’a pas réussi son examen n’a aucun chiffre à télécharger', () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'jours-')); fs.writeFileSync(path.join(d, '2026-12-31.json'), JSON.stringify({ lus: { DE: [9, 3] }, regards: { IT: { DE: [3, 2] }, FR: { DE: [4, 2] }, JP: { DE: [5, 2] } }, reste: { IT: {}, JP: {} }, sujets: {} }));
  const x = lireJour({ comptages: d, vues: { IT: { attente: true, reste: {} }, JP: { attente: true, reste: { DE: 0.1 } }, FR: { reste: {} } } }, '2026-12-31');
  assert.deepEqual([Object.keys(x.regards), Object.keys(x.reste)], [['FR', 'JP'], ['JP']]);
});

test('dans « Comparer », un mot n’est jamais surligné sans vis-à-vis', () => {
  const { site } = simple; const lignes = site.comparer[0].lignes; const marques = (n) => { const v = monde.comparer({ ...site, comparer: [{ ...site.comparer[0], lignes: lignes.map((y, i) => (i < n ? y : { ...y, mots: {} })) }] }, 'fr'); return v.corps.evenements[0].lignes.filter((y) => (y.mots.t ?? y.mots.o).some(([, m]) => m)).length; };
  assert.ok(marques(lignes.length) >= 2); assert.equal(marques(1), 0);
});

test('un tableur n’exécute rien : une valeur qui commence une formule ne sort pas', () => {
  const s = csv('2026-12-31', { lus: { FR: [1, 2] }, regards: { '=1+1': { '@x': [1, '+2', '=HYPERLINK("x")'] }, FR: { DE: [3, 2, 0] } } }); for (const x of s.split('\n').slice(1).join(',').split(',')) assert.ok(!/^[=+@\t]/.test(x), x); assert.ok(s.includes('2026-12-31,FR,DE,3,2,0,'));
});

// Le petit programme de fond, avec un réseau et une réserve imaginaires.
function fond() {
  const pause = (n) => new Promise((ok) => { setTimeout(ok, n); }); // écrire et effacer prennent du temps, comme en vrai
  const reserves = new Map(); const gestes = {}; const etat = { reseau: true, maintenant: 1e12, ordre: [] }; const cle = (k) => new URL(k.url ?? k, 'https://195-eyes.com').pathname;
  const ouvrir = (nom) => { if (!reserves.has(nom)) reserves.set(nom, new Map()); const m = reserves.get(nom); return { put: async (k, r) => { await pause(5); etat.ordre.push(cle(k)); m.set(cle(k), r); }, match: async (k) => m.get(cle(k))?.clone() }; };
  const caches = { has: async (x) => reserves.has(x), open: async (x) => ouvrir(x), delete: async (x) => { await pause(5); return reserves.delete(x); } };
  const fetch = async (r) => { if (!etat.reseau) throw new TypeError('réseau'); const u = cle(r); return Object.assign(new Response(u.endsWith('.css') ? 'url("/x/p.woff2") url("/x/q.woff2")' : u.startsWith('/x/') ? 'fichier' : `<!DOCTYPE html>\n<html lang="fr">${u}<link href="/x/a.css"><script src="/x/absent.js"></script></html>`, { status: u === '/x/absent.js' ? 404 : 200, headers: { 'content-type': 'text/html', 'content-security-policy': "default-src 'none'" } }), {}); };
  const self = { location: new URL('https://195-eyes.com/hors-ligne.js'), addEventListener: (k, f) => { gestes[k] = f; }, skipWaiting: () => {}, clients: { claim: async () => {}, get: async (id) => id && { url: new URL(id, 'https://195-eyes.com').href } } };
  const Rep = class extends Response { static redirect(u, s) { return new Response(null, { status: s, headers: { location: u } }); } };
  runInNewContext(`const RIEN={fr:'rien ici',en:'nothing here'};\n${assembler(path.join(RACINE, 'site/navigateur/hors-ligne.js'))}`, { self, caches, fetch, Response: Rep, URL, Promise, Date: { now: () => etat.maintenant }, Number, String, Array });
  const attendre = async (k, e) => { let p; gestes[k]({ waitUntil: (x) => { p = x; }, respondWith: (x) => { p = x; }, ...e }); return p; };
  return { etat, reserves, demarrer: () => attendre('activate', {}), garder: (data, origin = 'https://195-eyes.com', qui = data?.page) => attendre('message', { data, origin, source: qui && { id: qui } }), demander: (u, mode = 'navigate') => attendre('fetch', { request: { url: `https://195-eyes.com${u}`, method: 'GET', mode } }) };
}
test('hors ligne : une seule page, à sa propre adresse, huit jours au plus', async () => {
  const f = fond(); await f.garder({ page: '/fr/france', fichiers: ['/x/a.css', '/x/p.woff2', '/x/inconnu.js', 'https://mechant.example/x/b.js', '/d/secret.json'] }); assert.equal(f.etat.ordre.at(-1), '/hors-ligne/date', 'la date vient en dernier'); assert.deepEqual([...f.reserves.get('derniere-page').keys()].sort(), ['/hors-ligne/adresse', '/hors-ligne/date', '/hors-ligne/page', '/x/a.css', '/x/p.woff2'], 'seulement ce que la page et son style nomment, et que le navigateur a pris');
  f.etat.reseau = false; const r = await f.demander('/fr/france'); assert.match(await r.text(), /^<!DOCTYPE html>\n<html data-copie lang="fr">/); assert.ok(r.headers.get('content-security-policy'));
  const autre = await f.demander('/de/spanien'); assert.deepEqual([autre.status, autre.headers.get('location')], [302, '/fr/france']);
  f.etat.maintenant += 8 * 864e5 - 1; assert.equal((await f.demander('/fr/france')).status, 200); f.etat.maintenant += 1; const fin = await f.demander('/fr/france'); assert.deepEqual([fin.status, await fin.text(), f.reserves.size], [503, 'rien ici', 0]);
  // Le balayage du démarrage arrive pendant que la copie s'écrit : elle reste entière.
  const d = fond(); await Promise.all([d.garder({ page: '/fr/france', fichiers: ['/x/a.css'] }), ...Array.from({ length: 30 }, async (_, i) => { await new Promise((ok) => { setTimeout(ok, i); }); await d.demarrer(); })]); assert.equal(d.reserves.get('derniere-page')?.size, 4);
  const h = fond(); await h.garder({ page: '/fr/france', fichiers: [] }, undefined, '/fr/japon'); h.etat.reseau = false; assert.equal((await h.demander('/fr/france')).headers.get('location'), '/fr/japon', 'la page gardée est celle qui écrit, pas celle qu’elle dit être');
  const k = fond(); await k.garder({ page: '/fr/france', fichiers: [] }, undefined, 'https://mechant.example/fr/france'); assert.equal(k.reserves.size, 0);
  const g = fond(); for (const x of [{ page: '//mechant.example/a', fichiers: [] }, { page: '/fr/comparer/x', fichiers: [] }, { page: '/fr/france' }, null]) await g.garder(x); await g.garder({ page: '/fr/france', fichiers: [] }, 'https://mechant.example'); await g.garder({ page: '/fr/france', fichiers: ['/x/absent.js'] }); assert.equal(g.reserves.size, 0, 'rien de douteux n’est gardé');
});

test('les fichiers des pages : chaque adresse de pays a le sien, dans chaque langue', () => { for (const l of LANGUES) assert.equal(new Set(simple.site.pays.map((p) => fichier(simple.site.adresse('aujourdhui', l, p.code)))).size, 220); });

test('un titre traduit se dit traduit, et l’original garde son sens de lecture', () => {
  const t = parler('fr', simple.site.textes.fr); const x = `${titre({ id: 'a', u: 'https://a.example/', m: 'x', pays: 'Y', h: HEURE, l: 'he', o: 'כותרת', t: 'Un titre', reprises: 0, mots: { o: [['כותרת', 0]], t: [['Un titre', 0]] } }, t)}`; assert.match(x, /<p class="origine" lang="he" dir="rtl" data-o>/);
  const { site, voir } = simple; for (const l of LANGUES) { const s = voir(monde.comparer(site, l)); for (const b of s.split('<section class="evenement"').slice(1)) if (/class="origine"/.test(b)) assert.ok(b.includes(site.textes[l].commun.titre.automatique), l); }
});

test('un sujet sans titre à montrer n’annonce pas de titres', () => {
  const t = parler('fr', simple.site.textes.fr); const q = simple.site.pages[0]; const v = monde.sujet(simple.site, 'fr', q); const nom = simple.site.textes.fr.sujets.titres; assert.ok(simple.voir(v).includes(`<h3>${nom}</h3>`));
  v.corps.reponse.titres = []; assert.ok(!simple.voir(v).includes(`<h3>${nom}</h3>`)); assert.ok(t);
});

test('une variation ne dit jamais un nombre qui ne veut rien dire', () => {
  const { site } = simple; const dire = (x) => changement(site, 'fr', { de: 'JP', sujet: null, medias: 2, ...x }, 'BR');
  const zero = dire({ sens: 'moins', fois: 18, articles: 0, medias: 0 }); assert.match(zero.phrase, /d’habitude.*Aujourd’hui, nous n’avons trouvé aucun article dont nous soyons sûrs\.$/); assert.equal(zero.preuve, null);
  assert.ok(!/\d/.test(dire({ sens: 'plus', fois: 92, articles: 46 }).phrase)); // l'habitude : un demi-article
  assert.match(dire({ sens: 'plus', fois: 5, articles: 50 }).phrase, / 5 fois plus/); assert.match(dire({ sens: 'moins', fois: 4, articles: 3 }).phrase, / 4 fois moins/);
});

test('la courbe dit son plus haut nombre, et rien quand tout est à zéro', () => {
  const dire = (courbe) => { const x = lire((e) => { e.pays.JP.courbe = courbe; }); return x.voir(fiche(x.site, 'fr', 'JP')); };
  assert.match(dire([...Array(29).fill(3), 12]), /Au plus haut\u00a0: 12 pays/); const zero = dire(Array(30).fill(0)); assert.ok(zero.includes('class="bornes') && !zero.includes('Au plus haut'));
});
