// Ce que le navigateur ajoute à une page déjà complète : le pays choisi, l'heure de l'appareil, le silence, la preuve, les suivis.
// La construction assemble ce fichier avec les morceaux de la peau, et lui donne TEXTES, PAYS et FICHIERS (voir assembler.mjs).
// Rien n'est envoyé : tout ce que le visiteur choisit reste dans son navigateur, sous des clés qui commencent par « 195. ».
import { designe, preparer } from '../commun/chercher.js';
import { html, poser, programme } from '../commun/echapper.js';
import { etendre, parler, simple } from '../commun/mots.js';
import { enSilence, lirePaires } from '../commun/silence.js';
import { deplier } from '../commun/titre.js';
import { mur, preuve, reponse } from '../peau/morceaux.js';
import { vivre } from '../peau/mur.js';
import { tableau } from '../peau/yeux.js';

const racine = document.documentElement; const corps = document.body; const l = racine.lang; const t = parler(l, TEXTES);
const $ = (s, r = document) => r.querySelector(s); const $$ = (s, r = document) => [...r.querySelectorAll(s)];

// PAYS : [code, adresse, nom anglais, toutes les formes du pays dans cette langue]
const pays = new Map(PAYS.map(([code, adresse, en, formes]) => [code, { code, adresse, en, nom: formes.nom, formes }]));
const formes = (c, suffixe) => etendre(pays.get(c).formes, suffixe);
const nomPays = (c) => pays.get(c)?.nom ?? c;

/* ---- Ce qui se garde ---- */
// Un navigateur réglé pour tout refuser lance une erreur dès qu'on nomme la réserve : elle se nomme ici, à l'abri, jamais ailleurs.
const lire = (k, ou = 'localStorage') => { try { return window[ou].getItem(`195.${k}`); } catch { return null; } };
const garder = (k, v, ou = 'localStorage') => { try { if (v == null) window[ou].removeItem(`195.${k}`); else window[ou].setItem(`195.${k}`, v); } catch { /* un navigateur qui ne garde rien montre quand même tout */ } };
const ici = corps.dataset.moi;
if (ici) garder('pays', ici, 'sessionStorage');
// Le pays choisi passe avant celui qu'on vient de lire : lire le Japon ne change pas « votre pays ».
const moi = () => [ici, lire('pays'), lire('pays', 'sessionStorage')].find((c) => pays.has(c)) ?? null;

// Les suivis : dix pays et dix sujets au plus. Relus à chaque fois comme s'ils venaient d'un inconnu.
const MAX = 10; const Q = /^Q\d{1,12}$/;
const suivis = {
  lire() {
    let x; try { x = JSON.parse(lire('suivis')) ?? {}; } catch { x = {}; }
    const liste = (y) => (Array.isArray(y) ? [...new Set(y)] : []);
    const s = liste(x.s).filter((q) => Q.test(q)).slice(0, MAX);
    return { p: liste(x.p).filter((c) => pays.has(c)).slice(0, MAX), s, noms: Object.fromEntries(s.map((q) => [q, x.noms?.[q]]).filter(([, n]) => n && typeof n === 'object')) };
  },
  garder(x) { garder('suivis', x.p.length + x.s.length ? JSON.stringify(x) : null); },
  a: (sorte, code) => suivis.lire()[sorte === 'pays' ? 'p' : 's'].includes(code),
  // Le nom d'un sujet se garde dans les six langues : la page l'affiche ensuite sans rien demander.
  async noms(codes) {
    const r = {};
    for (const q of codes.filter((x) => Q.test(x)).slice(0, MAX)) { const n = (await demander(`/d/noms/${Number(q.slice(1)) % FICHIERS.casiers.noms}.json`))[q]; if (Array.isArray(n)) r[q] = Object.fromEntries(FICHIERS.langues.map((k, i) => [k, String(n[i])])); }
    return r;
  },
  async basculer(sorte, code) {
    const x = suivis.lire(); const k = sorte === 'pays' ? 'p' : 's';
    if (x[k].includes(code)) x[k] = x[k].filter((c) => c !== code);
    else if (x[k].length >= MAX) return false;
    else { x[k].push(code); if (k === 's') Object.assign(x.noms, await suivis.noms([code])); }
    suivis.garder(x); return true;
  },
};

const reponses = new Map();
function demander(u) {
  if (!reponses.has(u)) reponses.set(u, fetch(u, { credentials: 'omit' }).then((r) => { if (!r.ok) throw new Error(`${u} : ${r.status}`); return r.json(); }).catch((e) => { reponses.delete(u); throw e; }));
  return reponses.get(u);
}
const charger = (nom) => import(FICHIERS[nom]);

/* ---- L'heure et le silence ---- */
// Une grande page a cinq cents heures, presque toutes dans des blocs fermés : celles-là attendent que le bloc s'ouvre.
const heures = (r) => { for (const e of $$('[data-heure]', r)) if (!e.closest('details:not([open])')) e.textContent = t[e.dataset.heure](e.dateTime); };
document.addEventListener('toggle', (e) => { if (e.target.open) heures(e.target); }, true);
let reveil;
function taire() {
  const m = Date.now(); let tu = 0; let suite = Infinity;
  for (const e of $$('[data-silence]')) {
    const paires = lirePaires(e.dataset.silence);
    e.hidden = enSilence(paires, m);
    for (const [a, b] of paires) if (enSilence([[a, b]], m)) tu = Math.max(tu, Date.parse(b));
    for (const h of paires.flat().map(Date.parse)) if (h > m) suite = Math.min(suite, h);
  }
  // Celui qui était annoncé d'avance a sa propre phrase, déjà écrite : elle suffit, sauf si l'édition en annonce un autre.
  for (const e of $$('[data-prevu]')) {
    const [a, b] = e.dataset.prevu.split('/').map(Date.parse);
    for (const h of [a, b]) if (h > m) suite = Math.min(suite, h);
    e.hidden = m < a || m >= b || $$('[data-tu]').some((x) => Date.parse(x.dataset.tu) > m);
    // Un autre silence finit plus tard : une seule phrase, la sienne
    if (!e.hidden) { if (tu <= b) tu = 0; else e.hidden = true; }
  }
  // Le silence que l'édition annonce elle-même compte aussi, et sa phrase s'en va quand il finit.
  for (const e of $$('[data-tu]')) { const b = Date.parse(e.dataset.tu); if (b > m) { tu = Math.max(tu, b); suite = Math.min(suite, b); } else if (!tu) e.hidden = true; }
  // La phrase dit l'heure de Paris, partout : c'est celle de la loi.
  if (tu) for (const e of $$('[data-tu]')) { const quand = { date: t.date(tu, 'Europe/Paris'), heure: t.heure(tu, 'Europe/Paris') }; e.textContent = `${'entier' in e.dataset ? t('commun.etats.silence', quand) : t('commun.etats.silence_titres', quand)} ${t('commun.etats.silence_detail')}`; e.hidden = false; }
  clearTimeout(reveil);
  if (suite < Infinity) reveil = setTimeout(taire, Math.min(suite - m + 50, 2 ** 31 - 1));
}

// Une page restée ouverte toute la nuit dit qu'elle a pris du retard. Hors ligne, c'est l'autre phrase qui parle.
let prevenir;
function retarder() {
  clearTimeout(prevenir);
  for (const e of $$('[data-retard]')) { const d = Date.parse(e.dataset.retard) + 36e5 - Date.now(); e.hidden = !navigator.onLine || 'copie' in racine.dataset || d > 0; if (d > 0) prevenir = setTimeout(retarder, Math.min(d + 50, 2 ** 31 - 1)); }
}

/* ---- Les gestes ---- */
const phraseCitation = (a) => {
  const x = (s) => $(`[data-${s}]`, a)?.textContent.trim(); const lien = $('[data-lien]', a); const h = $('time', a);
  return t(x('t') ? 'partage.citation' : 'partage.citation_origine', { media: x('m'), nom: x('p'), titre: x('o'), traduction: x('t') ?? '', date: t.date(h.dateTime, 'UTC'), adresse: lien.href });
};
const dire = (b, s) => { b.dataset.avant ??= b.textContent; b.textContent = s; clearTimeout(b.retour); b.retour = setTimeout(() => { b.textContent = b.dataset.avant; }, 4000); };

// Le bouton change de mots : « Suivre », puis « Ne plus suivre ». Lui donner aussi un état ferait dire l'inverse à un lecteur d'écran.
function marquerSuivis(r = document) {
  for (const b of $$('[data-suivre]', r)) { const oui = suivis.a(...b.dataset.suivre.split(':')); b.dataset.suivi = oui; b.textContent = oui ? b.dataset.oui : b.dataset.non; }
}
function marquerArret() { const a = racine.classList.contains('arret'); for (const b of $$('[data-arret]')) { b.textContent = a ? b.dataset.oui : b.dataset.non; } }

// Le mode sombre est celui de départ ; le clair se choisit, et se garde dans ce navigateur. La barre du navigateur prend la couleur du fond.
function marquerMode() { const clair = racine.dataset.mode === 'clair'; for (const b of $$('button[data-mode][aria-pressed]')) b.setAttribute('aria-pressed', clair); $('meta[name="theme-color"]')?.setAttribute('content', getComputedStyle(racine).getPropertyValue('--fond').trim()); }

function choisirPays(c) {
  garder('pays', c); garder('pays', c, 'sessionStorage');
  const g = corps.dataset.genre;
  if (g === 'aujourdhui' || g === 'inapercu') location.href = versPays(c, g); else presenter();
}
const versPays = (c, g = 'aujourdhui') => `${g === 'inapercu' ? FICHIERS.inapercu : `/${l}`}/${pays.get(c).adresse}`;
// Le pays connu change les liens et le nom de la tête, jamais le contenu d'une page de pays.
function presenter() {
  const m = moi(); if (!m) return;
  const p = pays.get(m); if (lire('pays') === m) garder(`nom.${l}`, p.nom);
  for (const e of $$('[data-mon-pays]')) e.textContent = p.nom;
  for (const g of ['aujourdhui', 'inapercu']) for (const e of $$(`[data-onglet="${g}"]`)) e.setAttribute('href', versPays(m, g));
  const v = $('[data-vers-vous]');
  // Le premier bouton y mène déjà
  if (v) { const c = v.dataset.versVous; if (c === m) v.remove();
    else poser(v, html`<a class="bouton" href="${versPays(m)}#${c}">${t('pays.dit_de_vous', { ...formes(c), ...formes(m, '2') })}</a>`); }
}

// La seule boîte du site : un titre, « Fermer », ce qu'on veut, une liste.
function boite(id, titre, milieu = null) {
  $('dialog')?.remove(); const d = corps.appendChild(document.createElement('dialog')); d.setAttribute('aria-labelledby', id);
  poser(d, html`<header><h2 id="${id}">${titre}</h2><button type="button" data-fermer>${t('commun.boutons.fermer')}</button></header>${milieu}<ul></ul>`);
  return d;
}
// Le nom du pays, son nom anglais, son adresse (« oesterreich ») et les noms qu'on tape sans qu'ils soient ici (« Angleterre »). Un nom qui
// en désigne deux (« Congo ») les montre tous. L'article ne compte qu'écrit en entier : « la » seul chercherait la moitié des pays.
let tous;
const trouver = (q) => {
  const s = simple(q); const autres = t.brut('commun.autres_noms'); tous ??= [...pays.values()].map((p) => ({ ...p, noms: preparer([p.nom, p.en, p.adresse, ...(autres[p.code] ?? [])]), article: simple(p.formes.pays) }));
  return tous.filter((p) => designe(q, p.noms) || (s.includes(' ') && p.article.startsWith(s)));
};
function dialogue() {
  const m = moi();
  const liste = (q) => {
    const r = trouver(q);
    return r.length ? r.map((p) => html`<li><button type="button" data-pays-choisi="${p.code}"${p.code === m && html` aria-current="true"`}>${p.nom}</button></li>`) : html`<li>${t('commun.choix.aucun_pays')}</li>`;
  };
  const d = boite('choisir-titre', t('commun.choix.changer_pays'), html`<label for="choisir-q">${t('commun.choix.chercher_pays')}</label><input id="choisir-q" type="search" autocomplete="off" spellcheck="false">`);
  poser($('ul', d), html`${liste('')}`);
  $('input', d).addEventListener('input', (e) => poser($('ul', d), html`${liste(e.target.value)}`));
  d.showModal();
}

const GESTES = {
  choisir: (b, e) => { e.preventDefault(); dialogue(); },
  paysChoisi: (b) => { b.closest('dialog')?.close(); choisirPays(b.dataset.paysChoisi); },
  fermer: (b) => b.closest('dialog').close(),
  langue: (b) => garder('langue', b.dataset.langue),
  copier: async (b) => { try { await navigator.clipboard.writeText(phraseCitation(b.closest('[data-titre]'))); dire(b, t('commun.titre.copie')); } catch { dire(b, t('partage.echec_copie')); } },
  copierTexte: async (b) => { try { await navigator.clipboard.writeText(b.dataset.copierTexte); dire(b, t('commun.titre.copie')); } catch { dire(b, t('partage.echec_copie')); } },
  signaler: (b) => { const a = b.closest('[data-titre]'); const h = corps.dataset.edition; const texte = t('erreurs.signaler.corps', { ...(ici ? formes(ici) : t.brut('commun.vous')), adresse: `${location.origin}${location.pathname}`, date: t.date(h, 'UTC'), heure: t.heure(h, 'UTC'), titre: `${$('[data-o]', a).textContent.trim()} (${$('[data-lien]', a).href})`, media: $('[data-m]', a).textContent.trim() }); location.href = `mailto:contact@195-eyes.com?subject=${encodeURIComponent(t('erreurs.signaler.objet', { page: document.title }))}&body=${encodeURIComponent(texte)}`; dire(b, 'contact@195-eyes.com'); },
  suivre: async (b) => {
    const [sorte, code] = b.dataset.suivre.split(':');
    try { if (await suivis.basculer(sorte, code)) marquerSuivis(); else dire(b, t(`suivre.limite_${sorte === 'pays' ? 'pays' : 'sujets'}`)); if (suivis.lire().p.length + suivis.lire().s.length && !lire('suivis')) dire(b, t('suivre.refuse')); } catch { dire(b, t('sujets.panne')); }
  },
  mode: () => { const clair = racine.dataset.mode !== 'clair'; if (clair) racine.dataset.mode = 'clair'; else delete racine.dataset.mode; garder('mode', clair ? 'clair' : null); marquerMode(); },
  arret: () => { const a = racine.classList.toggle('arret'); garder('arret', a ? '1' : null); marquerArret(); },
  preuve: async (b) => {
    try {
      const x = (await demander(b.dataset.preuve))[b.closest('[data-de]').id];
      const p = document.createElement('div'); poser(p, preuve({ liste: x.liste.map(deplier), autres: x.autres }, t)); heures(p); b.replaceWith(p); taire();
    } catch { dire(b, t('erreurs.imprevu')); }
  },
  image: async (b) => {
    try {
      const { dessiner } = await charger('image'); const mots = b.closest('[data-phrase]').dataset.phrase;
      const image = await dessiner(b.dataset.image, { phrase: mots, date: t('partage.image_date', { date: t.date(corps.dataset.edition) }), slogan: t('commun.slogan'), rtl: racine.dir === 'rtl', fond: IMAGES.nuit, tableau });
      const f = new File([image], `195-eyes.com-${corps.dataset.edition.slice(0, 10)}.png`, { type: 'image/png' });
      if (navigator.canShare?.({ files: [f] }) && matchMedia('(pointer: coarse)').matches) { await navigator.share({ files: [f] }).catch(() => {}); return; }
      const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(f), download: f.name }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60_000);
    } catch { dire(b, t('erreurs.imprevu')); }
  },
  // Les autres pays s'ouvrent dans la même boîte que le choix du pays : des boutons, donc rien ne part avant qu'on ait choisi.
  remplacer: (b) => {
    const li = b.closest('[data-ligne]'); const d = boite('remplacer-titre', t('comparer.remplacer_par'));
    poser($('ul', d), html`${$$('.autres [data-ligne]', li.closest('.evenement')).filter((x) => !$('[data-titre]', x).hidden).map((x) => html`<li><button type="button" data-par="${x.dataset.ligne}">${x.dataset.ligne}</button></li>`)}`);
    $('ul', d).addEventListener('click', (e) => {
      const par = e.target.closest('[data-par]')?.dataset.par; if (!par) return;
      const o = $$('.autres [data-ligne]', li.closest('.evenement')).find((x) => x.dataset.ligne === par); const [a, c] = [$('[data-titre]', li), $('[data-titre]', o)];
      a.replaceWith(c); o.prepend(a); [li.dataset.ligne, o.dataset.ligne] = [o.dataset.ligne, li.dataset.ligne];
      // L'œil du pays remplacé laisse sa place à celui du nouveau, et mène à son titre.
      const e7 = li.closest('.evenement'); li.id = `${e7.id}-${c.dataset.code}`; const m = $('[data-mur="rang"]');
      if (m && e7 === $('.evenement')) { const n = document.createElement('div'); poser(n, mur($$('.sept > li', e7).map((x) => ({ code: $('[data-titre]', x).dataset.code, nom: x.dataset.ligne, etat: 'ouvert', part: .5, u: `#${x.id}` })), t, { scene: 'rang', u: (y) => y.u })); m.replaceWith(n.firstElementChild); }
      d.close(); b.focus();
    });
    d.showModal();
  },
};
const NOMS = Object.keys(GESTES).map((g) => [g, `[data-${g.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}]`]);
let geste = Date.now();
document.addEventListener('click', (e) => {
  geste = Date.now();
  for (const [g, s] of NOMS) { const b = e.target.closest?.(s); if (b && b !== racine) { GESTES[g](b, e); return; } }
  for (const d of $$('.langues[open]')) if (!d.contains(e.target)) d.open = false;
});
for (const g of ['scroll', 'keydown', 'pointermove']) addEventListener(g, () => { geste = Date.now(); }, { passive: true });

/* ---- La page « Aujourd'hui » ---- */
function montrerSuivis() {
  const s = $('[data-suivis]'); if (!s) return;
  const x = suivis.lire(); const nombres = JSON.parse($('#nombres')?.textContent ?? '{}');
  const lignes = [...x.p.filter((c) => c !== ici).map((c) => html`<li><a href="${versPays(c)}">${nombres[c] ? t(`aujourdhui.compte${'auMoins' in corps.dataset ? '_moins' : ''}`, { n: nombres[c], ...formes(c) }) : nomPays(c)}</a></li>`), ...x.s.filter((q) => x.noms[q]).map((q) => html`<li><a href="${FICHIERS.sujets_}#${q}">${x.noms[q][l]}</a></li>`)];
  if (lignes.length) { poser($('ul', s), html`${lignes}`); s.hidden = false; }
  // Les pays suivis passent devant dans la liste de ceux qui parlent.
  for (const c of [...x.p].reverse()) { const d = document.getElementById(c)?.closest('details'); if (d) d.parentElement.insertBefore(d, d.parentElement.querySelector('details')); }
}

presenter(); heures(document); taire(); marquerSuivis(); marquerArret(); marquerMode(); montrerSuivis(); racine.dataset.pret = ''; racine.classList.remove('attend');
for (const e of ['visibilitychange', 'pageshow', 'focus']) addEventListener(e, () => { taire(); retarder(); });
const depart = $('[data-depart]');
if (depart) {
  let z; try { z = JSON.parse($('#depart').textContent).z[Intl.DateTimeFormat().resolvedOptions().timeZone]; } catch { z = null; }
  const m = moi() ?? (pays.has(z) ? z : null);
  if (m) { const g = corps.dataset.genre; depart.textContent = t(`commun.phrases.${g}`, formes(m)); depart.removeAttribute('data-choisir'); depart.setAttribute('href', versPays(m, g)); }
}
// « france#AL » : ses titres s'ouvrent ; et si ce pays ne dit rien de sûr aujourd'hui, son œil se montre et la page le dit.
function viser() {
  const c = location.hash.slice(1); if (!/^[A-Z]{2}$/.test(c) || corps.dataset.genre !== 'aujourdhui') return;
  const d = document.getElementById(c)?.closest('details'); if (d) { d.open = true; return; }
  const li = $(`[data-mur] li[data-pays="${c}"]`); if (!li?.title) return;
  $('[data-vise]')?.remove(); const p = document.createElement('p'); p.className = 'note'; p.dataset.vise = ''; p.setAttribute('role', 'status'); p.textContent = li.title;
  li.closest('[data-mur]').before(p); p.scrollIntoView({ block: 'center' });
}
addEventListener('hashchange', viser); viser();
// `data-copie` sur <html> : le petit programme de fond a servi sa copie. L'appareil peut se croire en ligne quand le site ne répond pas.
const reseau = () => { const copie = 'copie' in racine.dataset; for (const e of $$('[data-hors-ligne]')) e.hidden = navigator.onLine; for (const e of $$('[data-copie]')) if (e !== racine) e.hidden = !copie || !navigator.onLine; retarder(); };
reseau(); addEventListener('online', reseau); addEventListener('offline', reseau);
for (const m of $$('[data-mur]')) vivre(m, { arrete: () => racine.classList.contains('arret'), calme: () => Date.now() - geste > 10_000 });

if (ici && corps.dataset.genre === 'aujourdhui' && 'serviceWorker' in navigator) {
  addEventListener('load', async () => {
    try {
      await navigator.serviceWorker.register(programme()); const { active } = await navigator.serviceWorker.ready;
      const fichiers = [...new Set(performance.getEntriesByType('resource').map((r) => new URL(r.name)).filter((u) => u.origin === location.origin && u.pathname.startsWith('/x/')).map((u) => u.pathname))];
      if (navigator.onLine) active.postMessage({ fichiers });
    } catch { /* sans lui, la page marche pareil */ }
  });
}

// Ce que les modules d'une page (recherche, choix, données) prennent ici, sans charger deux fois la même chose.
globalThis.outils195 = { $, $$, FICHIERS, MAX, Q, charger, demander, formes, heures, html, l, marquerSuivis, mur, nomPays, pays, poser, reponse, suivis, t, taire, trouver };
