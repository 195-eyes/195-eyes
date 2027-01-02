// Les yeux de la page. Le mur est une vraie liste de liens : la toile se peint dessous, et chaque lien se pose exactement sur son œil. Le clic,
// le clavier et les lecteurs d'écran n'ont donc besoin de rien d'autre. Si la peinture ne vient pas, la liste se montre, en texte.
import { Yeux, graineDe, hasard } from './gouache.js';
import { MATIERE, enMode, place, teinte } from './matiere.js';
import { semer } from './places.js';
import { zones } from './zones.js';

const racine = document.documentElement; const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const arrete = () => racine.classList.contains('arret'); const large = () => innerWidth >= 1200; const murs = new Map(); const visages = new Map();
// La planche des petits yeux, et la peinture d'un œil vu de près : chacune se demande une fois, quand un œil en a besoin.
let planche; const peinture = () => (planche ??= (async () => { const i = new Image(); i.src = IMAGES.gouache; await i.decode(); MATIERE.planche = i; })());
const grand = (r) => r * Math.min(devicePixelRatio || 1, 2) > MATIERE.unite * MATIERE.seuil; const prendre = (code, r) => (grand(r) ? Yeux.portrait(MATIERE, Yeux.main(MATIERE, code)).promesse : peinture());
const rate = () => racine.classList.add('sans-yeux');
const couleurs = (y) => { const t = teinte(y.code); return { ...y, teinte: t, clos: `${t}0` }; };

/* ---- Le mur ---- */
// Ouvert : plus sa presse en parle, plus l'œil est grand. Un pays non lu garde sa place, un peu plus petite.
const taille = (p) => (p.etat === 'ouvert' ? 1.14 + .86 * p.part : p.etat === 'ferme' ? .80 : .72);
function composer(boite, liste) {
  const L = boite.clientWidth; const H = boite.clientHeight; const scene = boite.dataset.mur; const bureau = large(); const tel = L < 760;
  const la = boite.getBoundingClientRect(); const haut = document.querySelector('.haut'); const entete = haut?.querySelector('.entete'); const e = haut?.getBoundingClientRect();
  if (scene === 'seul') { const r = H / 1.34; return { l: L, h: H, yeux: [{ code: liste[0].code, x: L / 2, y: r * .78, r }], regard: { x: L / 2 + 50, y: 1600 }, force: .13 }; }
  if (scene === 'rang') {
    // Sept yeux en arc, posés au-dessus de la feuille ; sur un téléphone ou une tablette, quatre puis trois. Le plus important est au milieu.
    const n = liste.length; const ordre = liste.map((_, i) => i).sort((a, b) => Math.abs(a - (n - 1) / 2) - Math.abs(b - (n - 1) / 2) || a - b); const yeux = []; const M = bureau ? Math.min(L - 60, 1380) : L - (L < 420 ? 6 : 20);
    const haut4 = bureau ? n : Math.ceil(n / 2); const R = Math.min(bureau ? 84 : 62, M / haut4 / 2.3); const case_ = (M - R * 2.2) / Math.max(1, haut4 - 1);
    liste.forEach((p, rg) => { const i = ordre[rg]; const q = bureau ? i : rg; const ligne = q < haut4 ? 0 : 1; const nb = ligne ? n - haut4 : haut4; const k = ligne ? q - haut4 : q; const u = nb > 1 ? k / (nb - 1) - .5 : 0;
      const r = R * (p.etat === 'ouvert' ? .74 + .26 * p.part : .8); yeux.push({ code: p.code, x: L / 2 + u * (M - R * 2.2) * (ligne ? .74 : 1), y: bureau ? 62 + 46 * (2 * u) ** 2 : R * .8 + 6 + ligne * (R * 1.5 + (L < 420 ? 84 : 48)) + (L < 420 && k % 2 ? 18 : 0), r, nom: null }); if (!bureau) p.li.style.setProperty('--case', `${Math.round(case_ * (ligne ? .74 * (haut4 - 1) / Math.max(1, nb - 1) : 1)) - 6}px`); });
    for (const y of yeux) y.nom = y.y + y.r * .62;
    return { l: L, h: H, yeux, regard: { x: L / 2, y: bureau ? 420 : H + 300 } };
  }
  const moi = liste.find((p) => p.etat === 'moi'); const autres = liste.filter((p) => p !== moi); const rayon = moi && Math.min(74, 20 + moi.nom.length * 5.2);
  // Le texte a sa clairière : la largeur de la feuille, à partir de la hauteur du titre.
  const trou = bureau && e ? { x0: e.left - la.left - 14, x1: e.right - la.left + 14, y0: e.top - la.top - 12 } : null;
  if (scene === 'manque') {
    // « Passé inaperçu » : ceux qui en parlent sont là, les yeux ouverts, autour du grand œil fermé du pays.
    const t = Object.fromEntries(autres.filter((p) => p.etat === 'ouvert').map((p) => [p.code, .9 + .28 * hasard(graineDe(p.code))()]));
    const r = bureau ? (trou.y0 - 46) / 1.55 : Math.min(160, L * .27); const centre = { code: moi.code, x: L / 2, y: bureau ? 24 + r * .78 : H / 2, r, ouvert: 0, vide: false, cils: 7 };
    return { l: L, h: H, yeux: semer({ grille: bureau ? 'large' : 'haute', tailles: t, boite: bureau ? { x: 26, y: 6, l: L - 52, h: H - 20 } : { x: 6, y: 4, l: L - 12, h: H - 8 }, trou, fixes: [centre], plein: bureau ? .47 : .54 }), noms: { [moi.code]: centre.y + r * .51 }, regard: centre };
  }
  const tailles = Object.fromEntries(autres.map((p) => [p.code, taille(p)]));
  if (bureau) {
    // Un nom prend la place de trois yeux : au-dessus du texte, il ne se montre qu'au passage.
    const dessus = (code) => { const [a, b] = place('large', code); const x = 26 + (L - 52) * (.02 + .96 * a / 21.5); return 4 + (H - 16) * (.03 + .94 * b / 9) < trou.y0 + 20 && x > trou.x0 - 90 && x < trou.x1 + 90; };
    const nommes = new Set(boite.dataset.nommes?.split(' ')); const noms = Object.fromEntries(autres.filter((p) => nommes.has(p.code) && p.etat === 'ouvert' && !dessus(p.code)).map((p) => [p.code, p.nom.length * (racine.dir === 'rtl' ? 3.9 : 4.7)]));
    const yeux = semer({ grille: 'large', tailles, boite: { x: 26, y: 4, l: L - 52, h: H - 16 }, trou, vous: moi && { code: moi.code, r: rayon }, noms });
    const r = (document.querySelector('.entete .regarde') ?? entete.querySelector('h1')).getBoundingClientRect();
    return { l: L, h: H, yeux, regard: { x: r.left + r.width / 2 - la.left, y: r.top + r.height / 2 - la.top } };
  }
  // Sur un téléphone, le mur est plus large que l'écran et se fait glisser. Il s'ouvre là où l'on voit le plus d'yeux ouverts, près de vous.
  const k = tel ? 1 : 1.12; const l = Math.max(L * 1.02, 1560 * k); const h = H - 12; let v = null;
  const yeux = semer({ grille: 'longue', tailles, boite: { x: 14, y: 4, l: l - 28, h }, vous: moi && { code: moi.code, r: rayon } }); v = yeux.find((y) => y.vous);
  let vise = v?.x ?? l / 2; let note = -1e9; const ouverts = new Set(autres.filter((p) => p.etat === 'ouvert').map((p) => p.code));
  if (!v) for (let x = L / 2; x <= l - L / 2; x += 16) { const n = yeux.filter((y) => ouverts.has(y.code) && Math.abs(y.x - x) < L / 2 - y.r * .6).length; if (n > note) { note = n; vise = x; } }
  return { l, h: H, yeux, regard: v ?? { x: vise, y: -260 }, vise };
}

// Là où un nom trop long pour sa case peut se couper, avec un trait d'union que le navigateur n'écrit que s'il s'en sert.
const COUPES = /(?<=\p{L}{3})(?=(?:afrikanische|africaine|africana|kanische|mazedonien|kaledonien|guinea|inseln|stein|stadt|land|landaise|niques|dschan|[nk]ist[aáã][no]|quistão|rrússia)(?!\p{L}))|(?<=\p{L}{3})(?=afrikanische)/gu;

async function dresser(boite) {
  const liste = $$('li', boite).map((li) => ({ li, code: li.dataset.pays, etat: li.dataset.etat, part: Number(li.dataset.part ?? 0), nom: li.querySelector('span').textContent, lien: !!li.querySelector('a') }));
  if (!liste.length || !boite.clientWidth) return;
  const seul = boite.dataset.mur === 'seul'; try { await (seul ? prendre(liste[0].code, composer(boite, liste).yeux[0].r) : peinture()); } catch { rate(); return; }
  // Une planche arrivée trop tard : la liste est déjà là, et elle y reste.
  if (!boite.isConnected || !boite.clientWidth || racine.classList.contains('sans-yeux')) return;
  if (boite.dataset.mur === 'rang') for (const p of liste) { const span = p.li.querySelector('span:not(.cache)'); span.textContent = span.textContent.replaceAll('\u00ad', '').replace(COUPES, '\u00ad'); }
  const s = composer(boite, liste); const etats = new Map(liste.map((p) => [p.code, p])); let m = murs.get(boite);
  if (!m) { m = new Yeux(boite, { matiere: MATIERE, densite: 2, arrete }); m.sansClin = boite.dataset.mur === 'manque'; murs.set(boite, m); }
  const yeux = s.yeux.filter((y) => !y.vous).map((y) => { const p = etats.get(y.code); return couleurs({ vide: p.etat === 'vide' || p.etat === 'echec', ouvert: p.etat === 'ouvert' ? (boite.dataset.mur === 'seul' ? .62 : .34 + .24 * p.part) : 0, ...y }); });
  m.poser(s.l, s.h, yeux); m.regarder(s.regard, { immediat: true, force: s.force });
  const ici = new Map(s.yeux.map((y) => [y.code, y])); const places = zones(liste, ici); const ul = boite.querySelector('ul'); ul.style.width = `${s.l}px`;
  for (const p of liste) {
    const y = ici.get(p.code); p.li.hidden = !y; if (!y) continue; const { l: w, h: d, x, y: milieu } = places.get(p.code) ?? { l: y.r, h: Math.max(13, y.r * .62), x: y.x, y: y.y }; const nom = y.nom ?? s.noms?.[p.code];
    Object.assign(p.li.style, { left: `${x - w}px`, top: `${milieu - d}px`, width: `${w * 2}px`, height: `${d * 2}px` }); p.li.classList.toggle('nomme', !!nom); if (nom) p.li.style.setProperty('--nom', `${nom - milieu + d}px`);
  }
  boite.classList.add('peint');
  // Un nom en un seul long mot, sous l'œil du bord, rentre dans l'écran au lieu d'y perdre sa dernière lettre.
  if (boite.dataset.mur === 'rang') {
    const noms = liste.filter((p) => ici.has(p.code)).map((p) => { const span = p.li.querySelector('span:not(.cache)'); const { x } = ici.get(p.code); const w = span.offsetWidth / 2 + 3; return { p, span, x, w, g: 0 }; });
    const poser = (n, g) => { n.g = Math.round(Math.min(Math.max(g, n.w - n.x), s.l - n.w - n.x)); };
    const ecrire = () => { for (const n of noms) n.p.li.style.setProperty('--glisse', `${n.g}px`); };
    for (const n of noms) { n.p.li.style.setProperty('--glisse', '0px'); poser(n, 0); } ecrire();
    // Deux voisins dont les lettres se touchent s'écartent un peu, chacun de son côté ; en quelques passes, pour ne pas en pousser un contre le suivant.
    for (const n of noms) { const r = document.createRange(); r.selectNodeContents(n.span); n.r = r.getBoundingClientRect(); n.d = n.g; }
    const cotes = noms.flatMap((a) => noms.filter((c) => a.x < c.x && Math.min(a.r.bottom, c.r.bottom) - Math.max(a.r.top, c.r.top) > 3).map((c) => [a, c]));
    for (let k = 0; k < 6; k++) for (const [a, c] of cotes) { const trop = a.r.right + a.g - a.d + 5 - (c.r.left + c.g - c.d); if (trop > 0) { poser(a, a.g - trop / 2); poser(c, c.g + trop / 2); } }
    ecrire();
  }
  // Un mur sans lien, plus large que l'écran, doit pouvoir glisser au clavier.
  const glisse = !large() && !boite.querySelector('a') && boite.scrollWidth > boite.clientWidth + 1;
  for (const [k, v] of [['tabindex', '0'], ['role', 'group'], ['aria-label', document.querySelector('h1')?.textContent.trim() ?? '']]) { if (glisse) boite.setAttribute(k, v); else boite.removeAttribute(k); }
  if (s.vise) boite.scrollLeft = s.vise - boite.clientWidth / 2;
}

// Pour l'image à partager : les pays du mur, avec le même œil qu'à l'écran, toujours de nuit. Ils regardent le texte, en dessous.
export async function tableau(l, h) {
  await peinture(); const liste = $$('[data-mur] li').map((li) => ({ code: li.dataset.pays, etat: li.dataset.etat, part: Number(li.dataset.part ?? 0) })).filter((p) => p.etat !== 'moi'); const etats = new Map(liste.map((p) => [p.code, p]));
  const yeux = semer({ grille: 'large', tailles: Object.fromEntries(liste.map((p) => [p.code, taille(p)])), boite: { x: 24, y: 24, l: l - 48, h: h - 36 }, plein: .66 });
  enMode('sombre');
  try { return Yeux.tableau(MATIERE, l, h, yeux.map((y) => { const p = etats.get(y.code); return couleurs({ ...y, vide: p.etat === 'vide' || p.etat === 'echec', ouvert: p.etat === 'ouvert' ? .34 + .24 * p.part : 0, gx: (l / 2 - y.x) / l * .3, gy: .05 }); })); } finally { enMode(racine.dataset.mode); }
}

/* ---- Un œil seul, près d'un texte : peint une fois, il ne bouge pas ---- */
const guet = new IntersectionObserver((l) => { for (const { target: e, isIntersecting: vu } of l) if (vu) { guet.unobserve(e); peindre(e); } }, { rootMargin: '900px' });
const guetPres = new IntersectionObserver((l) => { for (const { target: e, isIntersecting: vu } of l) if (vu) { guetPres.unobserve(e); peindre(e); } }, { rootMargin: '160px' });
const guetter = (e) => (e.classList.contains('petit') ? guetPres : guet).observe(e);
async function peindre(e) {
  const { code, ouvert = '.54', gx = '.1' } = e.dataset; const r = e.clientWidth / 2.12; const toile = e.firstElementChild ?? e.appendChild(document.createElement('canvas')); toile.style.cssText = 'width:100%;height:100%';
  // Un petit œil se contente de la planche ; un grand demande sa peinture à lui.
  try { await prendre(code, r); } catch { return; }
  if (!e.isConnected || !e.clientWidth) return;
  visages.set(e, Yeux.seul(toile, MATIERE, couleurs({ code, r, ouvert: Number(ouvert), gx: Number(gx), gy: .03 })));
}
// Sous le premier écran, chaque titre a dans la marge l'œil du pays qui l'a écrit : d'un côté, puis de l'autre, jamais l'un sur l'autre.
function marges() {
  for (const e of $$('.garde')) { visages.delete(e); e.remove(); } if (!large()) return;
  // Une page qu'on quitte peut perdre son contenu avant que ce travail différé ne passe.
  const main = document.querySelector('main')?.getBoundingClientRect(); const col = document.querySelector('.haut')?.getBoundingClientRect(); if (!main || !col) return;
  const bord = 14; const aile = Math.min(col.left, innerWidth - col.right) - bord; if (aile < 130) return; const mur = document.querySelector('.mur'); const fond = mur ? mur.getBoundingClientRect().bottom - main.top : 60; const bas = [fond, fond]; let cote = 0; const neufs = [];
  // Un titre rangé dans un bloc fermé ne se mesure pas : le demander coûterait une mise en page à chacun.
  for (const [i, a] of $$('main .titre').filter((x) => !x.closest('details:not([open])')).entries()) {
    if (!a.offsetParent || !a.dataset.code) continue; const q = a.getBoundingClientRect(); const r = Math.min(168, aile * .37) * [1, .80, .92, .74, .86][i % 5]; const y = q.top - main.top + Math.min(q.height * .42, 90);
    const d = [cote, 1 - cote].find((k) => y - r * .8 > bas[k] + 16); if (d === undefined) continue; cote = 1 - d; bas[d] = y + r * .8; neufs.push([a, d, r, y - (q.top - main.top), (d ? col.right - q.right : q.left - col.left) + bord + (aile - 2.12 * r) * [.42, .60, .30, .55, .48][i % 5]]);
  }
  for (const [a, d, r, y, x] of neufs) { const e = document.createElement('span'); e.className = 'garde'; e.setAttribute('aria-hidden', 'true'); Object.assign(e.dataset, { code: a.dataset.code, gx: d ? '-.2' : '.2' }); e.style.cssText = `width:${2.12 * r}px;height:${1.6 * r}px;top:${y - r * .8}px;${d ? 'left' : 'right'}:calc(100% + ${x}px)`; a.append(e); guet.observe(e); }
}

/* ---- Le départ, puis ce qui change ---- */
let largeur = 0; let hauteur = 0;
const tout = () => { largeur = innerWidth; hauteur = innerHeight; for (const b of $$('[data-mur]')) dresser(b); for (const e of $$('.visage')) guetter(e); (globalThis.requestIdleCallback ?? setTimeout)(marges); };
function partir() {
  tout();
  // La recherche d'un sujet remplace le mur et les titres : ils se repeignent.
  const principal = document.querySelector('main'); let attente; if (principal) new MutationObserver((l) => { if (!l.some((x) => (x.type === 'attributes' ? !x.target.hidden && (x.target.matches('[data-mur]') || x.target.querySelector('[data-mur]')) : [...x.addedNodes].some((n) => n.nodeType === 1 && !n.matches('canvas, .garde') && (n.matches('[data-mur], section, .titre') || n.querySelector('[data-mur], .titre')))))) return; clearTimeout(attente); attente = setTimeout(() => { for (const [b, m] of murs) if (!b.isConnected) { m.fermer(); murs.delete(b); } for (const b of $$('[data-mur]')) if (!murs.has(b)) dresser(b); for (const e of $$('.visage')) if (!visages.has(e)) guetter(e); marges(); }, 30); }).observe(principal, { childList: true, subtree: true, attributes: true, attributeFilter: ['hidden'] });
  document.addEventListener('toggle', (e) => { if (e.target.matches?.('main details:not(.plus)')) marges(); }, true);
  let t; addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => { if (innerWidth !== largeur || (large() && innerHeight !== hauteur)) tout(); }, 120); });
  new MutationObserver((l) => {
    if (l.some((x) => x.attributeName === 'data-mode')) { enMode(racine.dataset.mode); for (const m of murs.values()) m.repeindre(); for (const v of visages.values()) v.tout(); }
    if (l.some((x) => x.attributeName === 'class')) for (const m of murs.values()) m.arreter();
  }).observe(racine, { attributes: true, attributeFilter: ['class', 'data-mode'] });
}
export function commencer() {
  // Le bas de la nuit vient quand la page est déjà là.
  const bas = () => (globalThis.requestIdleCallback ?? setTimeout)(() => racine.classList.add('bas')); if (document.readyState === 'complete') bas(); else addEventListener('load', bas);
  partir();
}
