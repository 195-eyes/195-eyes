// Les yeux à la gouache. La paupière et le blanc sont peints d'avance (une petite planche, et un fichier par « main » pour les yeux vus de
// près) ; l'ouverture, l'iris et les traits du pinceau fin sont tracés ici : chaque œil a son dessin, à toute taille et à toute ouverture.
import { pigments } from './matiere.js';

const TAU = Math.PI * 2, borne = (x, a, b) => Math.min(b, Math.max(a, x)), doux = t => t * t * (3 - 2 * t), pose = t => 1 - Math.pow(1 - t, 3), mel = (a, b, t) => a + (b - a) * t;

export const hasard = graine => { let a = graine >>> 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
export const graineDe = s => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); h ^= h >>> 15; h = Math.imul(h, 2246822507); return (h ^ h >>> 13) >>> 0; };
const rvb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const melange = (a, b, t) => { const p = rvb(a), q = rvb(b); return `rgb(${p.map((v, i) => Math.round(v + (q[i] - v) * t)).join(" ")})`; };


// Un trait de pinceau fin : un faisceau de poils qui se resserre aux deux bouts et sèche en route. f(s) donne le chemin, w(s) la demi-largeur.
function trait(x, f, w, couleur, al, o = {}) {
  const n = o.n || 22, poils = o.poils || 0, tr = o.tremble || 0, a = [], b = [], h = [al() * TAU, al() * TAU, al() * TAU, al() * TAU], P = [];
  for (let i = 0; i <= n; i++) { const s = i / n, [px, py] = f(s), [qx, qy] = f(Math.min(1, s + .01)), [ox, oy] = f(Math.max(0, s - .01)), d = Math.hypot(qx - ox, qy - oy) || 1, nx = -(qy - oy) / d, ny = (qx - ox) / d, dep = tr * (Math.sin(s * 5.1 + h[0]) * .6 + Math.sin(s * 11.3 + h[1]) * .4), l = w(s) * (1 + .16 * Math.sin(s * 9 + h[2]) + .10 * Math.sin(s * 23 + h[3])); P.push([px + nx * dep, py + ny * dep, nx, ny, l]); a.push([px + nx * (dep - l), py + ny * (dep - l)]); b.push([px + nx * (dep + l), py + ny * (dep + l)]); }
  x.fillStyle = x.strokeStyle = couleur;
  if (!poils) { x.beginPath(); a.forEach((p, i) => i ? x.lineTo(p[0], p[1]) : x.moveTo(p[0], p[1])); for (let i = b.length - 1; i >= 0; i--) x.lineTo(b[i][0], b[i][1]); x.closePath(); x.fill(); return; }
  // De près : le corps du trait, plein au début, puis les poils un à un.
  const fin = o.plein ?? .62, L = Math.max(2, Math.round(n * fin)); x.beginPath(); a.slice(0, L + 1).forEach((p, i) => i ? x.lineTo(p[0], p[1]) : x.moveTo(p[0], p[1])); for (let i = L; i >= 0; i--) { const e = i > L - 3 ? .5 : 1; x.lineTo(mel(P[i][0], b[i][0], e), mel(P[i][1], b[i][1], e)); } x.closePath(); x.fill();
  x.lineCap = "round"; x.lineJoin = "round"; const base = x.globalAlpha;
  for (let j = 0; j < poils; j++) {
    const u = (j + .5) / poils * 2 - 1 + (al() - .5) * .8 / poils, s0 = al() * .05 * (1 + Math.abs(u)), s1 = 1 - Math.pow(al(), 1.6) * (.34 + .16 * Math.abs(u)), i0 = Math.floor(s0 * n), i1 = Math.ceil(s1 * n), lw = Math.max(...P.map(p => p[4])) * 2 / poils * (1.0 + al() * .7);
    x.lineWidth = lw; x.globalAlpha = base * (.82 + .18 * al()); x.beginPath(); for (let i = i0; i <= i1; i++) { const p = P[i], q = u * p[4] * 1.02, z = [p[0] + p[2] * q, p[1] + p[3] * q]; i > i0 ? x.lineTo(z[0], z[1]) : x.moveTo(z[0], z[1]); } x.stroke();
  }
  x.globalAlpha = base;
}
// Un disque posé au pinceau : son bord n'est pas un cercle de compas.
function tache(x, r, c, al, mou = .025, cx = 0, cy = 0) { const h = [al() * TAU, al() * TAU, al() * TAU]; x.beginPath(); for (let i = 0; i <= 48; i++) { const t = i / 48 * TAU, q = r * (1 + mou * (Math.sin(2 * t + h[0]) * .6 + Math.sin(3 * t + h[1]) * .5 + Math.sin(7 * t + h[2]) * .25)); x.lineTo(cx + Math.cos(t) * q, cy + Math.sin(t) * q); } x.closePath(); x.fillStyle = c; x.fill(); }

const cacheIris = new Map();
function disqueTeint(im, [sx, sy, l, h], c) { const t = document.createElement("canvas"); t.width = l; t.height = h; const x = t.getContext("2d"), pose = () => x.drawImage(im, sx, sy, l, h, 0, 0, l, h); pose(); x.globalCompositeOperation = "multiply"; x.fillStyle = c; x.fillRect(0, 0, l, h); x.globalCompositeOperation = "destination-in"; pose(); return t; }
function iris(code, r, style, S) {
  const peint = S && S.disque, cle = code + Math.round(r) + style.nom + (peint ? "p" : ""); if (cacheIris.has(cle)) return cacheIris.get(cle);
  const n = Math.ceil(r * 1.06) + 1, t = document.createElement("canvas"); t.width = t.height = n * 2; const x = t.getContext("2d"), al = hasard(graineDe(code) ^ 77); x.translate(n, n);
  const [A, B] = pigments(code), encre = style.pupille, clair = style.clair;
  if (peint) {
    const { r: q, rayon } = S.disque, d = (c, R, a) => { x.save(); x.rotate(a); const k = R / rayon; x.drawImage(disqueTeint(S.im, q, c), -q[2] * k / 2, -q[3] * k / 2, q[2] * k, q[3] * k); x.restore(); };
    d(melange(A.h, encre, .55), r, 2.1); d(melange(A.h, clair, .16), r * .90, 0); d(melange(B.h, clair, .22), r * .59, 1.1 + al()); d(melange(encre, clair, .05), r * .43, 3); cacheIris.set(cle, t); return t;
  }
  tache(x, r, melange(A.h, encre, .52), al, .018); tache(x, r * .90, A.h, al, .022);
  if (r > 26) { // des coups de pinceau qui tournent, chacun avec sa charge
    const m = Math.round(borne(r * .5, 16, 64)); x.lineCap = "round";
    for (let i = 0; i < m; i++) { const q = .60 + al() * .27, a = al() * TAU, e = .5 + al() * 1.5, k = al(); x.beginPath(); x.arc(0, 0, r * q, a, a + e); x.lineWidth = r * (.012 + al() * .036); x.globalAlpha = .20 + al() * .35; x.strokeStyle = k < .55 ? melange(A.h, clair, .30 + al() * .22) : melange(A.h, encre, .26); x.stroke(); }
    x.globalAlpha = 1; x.lineCap = "butt";
    // la lumière de la fenêtre, plus claire en haut à gauche
    x.globalAlpha = .34; for (let i = 0; i < 5; i++) { x.beginPath(); x.arc(0, 0, r * (.64 + i * .055), Math.PI * (.98 + al() * .1), Math.PI * (1.50 + al() * .12)); x.lineWidth = r * .045; x.strokeStyle = melange(A.h, clair, .45); x.stroke(); } x.globalAlpha = 1;
  } else { x.beginPath(); x.arc(0, 0, r * .74, Math.PI * .95, Math.PI * 1.6); x.lineWidth = r * .24; x.strokeStyle = melange(A.h, clair, .30); x.stroke(); }
  tache(x, r * .585, melange(B.h, clair, .12), al, .03); if (r > 26) for (let i = 0; i < 12; i++) { const a = al() * TAU; x.beginPath(); x.arc(0, 0, r * (.44 + al() * .12), a, a + .8 + al()); x.lineWidth = r * .02; x.globalAlpha = .4; x.strokeStyle = melange(B.h, i % 2 ? clair : encre, .3); x.stroke(); } x.globalAlpha = 1;
  tache(x, r * .43, encre, al, .03);
  cacheIris.set(cle, t); return t;
}

// La forme d'une main : le contour peint, et le bord des paupières pour une ouverture donnée. Unité : la demi-largeur de l'œil.
const arc = (u, p, q) => { const v = 1 - Math.pow(Math.min(1, Math.abs(u)), p); return v <= 0 ? 0 : Math.pow(v, q); };
const bas = (m, u) => (m.cy || 0) + m.hb * arc(u, 2, m.qb || 1);
const haut = (m, u, o) => bas(m, u) - o * (m.hb + m.ht) * arc(u + (m.bi ?? m.sk ?? 0) * (1 - u * u), m.pt || 2.6, m.qt || .9);

const teintees = new Map(), portraits = new Map();
function teinter(im, couleur) { const cle = couleur + (im.src || "").slice(-40) + im.width; if (teintees.has(cle)) return teintees.get(cle); const t = document.createElement("canvas"); t.width = im.width; t.height = im.height; const x = t.getContext("2d"); x.drawImage(im, 0, 0); x.globalCompositeOperation = "multiply"; x.fillStyle = couleur; x.fillRect(0, 0, t.width, t.height); x.globalCompositeOperation = "destination-in"; x.drawImage(im, 0, 0); teintees.set(cle, t); return t; }

export class Yeux {
  constructor(hote, o) {
    this.hote = hote; this.o = o; this.m = o.matiere; this.places = new Map(); this.actifs = new Set(); this.visible = true;
    this.fond = document.createElement("canvas"); this.vie = document.createElement("canvas");
    for (const t of [this.fond, this.vie]) { t.setAttribute("aria-hidden", "true"); t.className = "yeux-toile"; hote.append(t); }
    this.xf = this.fond.getContext("2d"); this.xv = this.vie.getContext("2d"); this.al = hasard(195); this.geste = performance.now(); this.dessin = 0; this.reste = [];
    for (const e of ["pointerdown", "pointermove", "keydown", "scroll"]) addEventListener(e, () => { this.geste = performance.now(); }, { passive: true });
    this.calme = matchMedia("(prefers-reduced-motion: reduce)"); this.calme.addEventListener("change", () => this.reveiller());
    new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; if (this.visible) this.reveiller(); }).observe(hote);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) this.reveiller(); });
  }
  get fige() { return this.o.arrete() || this.calme.matches; }
  pres(p) { if (this.m.portrait) Yeux.portrait(this.m, p.main ?? Yeux.main(this.m, p.code)); }
  // Les mêmes yeux, peints une fois sur une toile à part : l'image à partager.
  static tableau(m, l, h, liste) {
    const [fond, vie] = [0, 1].map(() => Object.assign(document.createElement("canvas"), { width: l, height: h })); const e = Object.assign(Object.create(Yeux.prototype), { m, d: 1, o: { arrete: () => true }, places: new Map(), actifs: new Set(), xf: fond.getContext("2d"), xv: vie.getContext("2d") });
    for (const q of liste) { const g = graineDe(q.code), al = hasard(g), p = { o: q.ouvert, but: q.ouvert, gx: 0, gy: 0, clin: null, v: 0, graine: g, main: Yeux.main(m, q.code), couche: 0, miroir: 1, tourne: (al() - .5) * (m.tourne ?? .16), plat: 1 + (al() - .5) * (m.plat ?? .16), ...q }; e.socle(e.xf, p); e.oeil(p, false); }
    e.xf.setTransform(1, 0, 0, 1, 0, 0); e.xf.drawImage(vie, 0, 0); return fond;
  }
  static main(m, code) { return graineDe(code) % m.mains.length; }
  static portrait(m, n) { const s = m.portrait.src(n); if (!portraits.has(s)) { const i = new Image(), q = { im: i, pret: false }; q.promesse = new Promise(ok => { i.onload = () => { (i.decode ? i.decode() : Promise.resolve()).catch(() => {}).then(() => { q.pret = true; ok(); }); }; i.onerror = () => ok(); }); i.src = s; portraits.set(s, q); } return portraits.get(s); }
  poser(l, h, liste, { immediat = true } = {}) {
    const d = Math.min(devicePixelRatio || 1, this.o.densite || 2, this.m.dense ? this.m.dense(l, h) : 9); this.l = l; this.h = h; this.d = d;
    for (const t of [this.fond, this.vie]) if (t.width !== Math.round(l * d) || t.height !== Math.round(h * d)) { t.width = Math.round(l * d); t.height = Math.round(h * d); t.style.width = l + "px"; t.style.height = h + "px"; }
    const avant = this.places; this.places = new Map(); this.actifs.clear();
    for (const q of liste) {
      const v = avant.get(q.code), g = graineDe(q.code), al = hasard(g);
      this.places.set(q.code, { o: q.ouvert || 0, gx: 0, gy: 0, bx: 0, by: 0, prochain: 0, clin: null, glisse: null, leve: null, v: 0, graine: g, main: Yeux.main(this.m, q.code), couche: g >>> 9 & 1, miroir: 1, tourne: (al() - .5) * (this.m.tourne ?? .16), plat: 1 + (al() - .5) * (this.m.plat ?? .16), ...(v && !immediat ? { o: v.o, gx: v.gx, gy: v.gy, bx: v.bx, by: v.by } : {}), ...q, but: q.ouvert || 0 });
    }
    this.tout(); const t = performance.now(); for (const p of this.places.values()) p.prochain = t + 700 + this.al() * 8000; this.reveiller();
  }
  ordre() { return [...this.places.values()].sort((a, b) => (a.z || 0) - (b.z || 0)); }
  // Tout repeindre : une seule fois par image, même si plusieurs demandes arrivent ensemble.
  tout() { this.neuf = true; if (!this.rang) this.rang = requestAnimationFrame(t => this.pas(t)); }
  toutPeindre() { this.neuf = false; const vus = this.decor(); this.xv.setTransform(1, 0, 0, 1, 0, 0); this.xv.clearRect(0, 0, this.vie.width, this.vie.height); for (const p of vus) this.oeil(p, false); }
  // D'abord ce que l'écran montre, d'un coup. Les yeux hors de l'écran viennent aux images suivantes, les plus proches en premier.
  decor() {
    this.xf.setTransform(1, 0, 0, 1, 0, 0); this.xf.clearRect(0, 0, this.fond.width, this.fond.height); const b = this.vie.getBoundingClientRect(), k = b.width / this.l || 1, vus = [], loin = [];
    for (const p of this.ordre()) { const x = b.left + p.x * k, y = b.top + p.y * k, r = p.r * k * 1.2 + 40, e = Math.max(-x - r, x - r - innerWidth, -y - r, y - r - innerHeight); p.attente = e > 0; if (p.attente) loin.push([e, p]); else { vus.push(p); this.socle(this.xf, p); } }
    this.reste = loin.sort((a, b) => a[0] - b[0]).map(q => q[1]); return vus;
  }
  finir() { const fin = performance.now() + (this.fige ? 30 : 6); while (this.reste.length && performance.now() < fin) { const p = this.reste.shift(); if (!p.attente || this.places.get(p.code) !== p) continue; p.attente = false; this.socle(this.xf, p); this.oeil(p); } }
  repere(x, p) { const d = this.d, c = Math.cos(p.tourne) * d, s = Math.sin(p.tourne) * d; x.setTransform(c * p.miroir, s * p.miroir, -s * p.plat, c * p.plat, p.x * d, p.y * d); }
  // De près, le fichier de la main ; au mur, la petite planche.
  source(p) { const m = this.m; if (m.portrait && p.r * this.d > m.unite * (m.seuil || 1.7)) { const q = Yeux.portrait(m, p.main); if (q.pret) return { im: q.im, ...m.portrait }; const vus = this.attend || (this.attend = new Set()); if (!vus.has(q)) { vus.add(q); q.promesse.then(() => { if (this.xf) this.arrive(q); else this.tout(); }); } } const [l, h] = m.cote, k = n => ({ r: [(n % m.colonnes) * l, Math.floor(n / m.colonnes) * h, l, h], c: m.centre }); return { im: m.planche, unite: m.unite, lid: k(p.main + p.couche * m.mains.length), blanc: k(2 * m.mains.length + p.graine % m.blancs) }; }
  // Une main vient d'arriver : on ne repeint que les yeux qui l'attendaient.
  arrive(q) { if (!q.pret || this.neuf) return; for (const p of this.places.values()) if (!p.vide && !p.cache && !p.attente && this.source(p).im === q.im) { this.socle(this.xf, p); this.oeil(p); } }
  vignette(x, p, S, { r, c }, im) { const k = p.r / S.unite; x.drawImage(im, ...r, -c[0] * k, -c[1] * k, r[2] * k, r[3] * k); }
  couleur(p) { return p.but > .05 ? p.teinte : p.clos || p.teinte; }
  socle(x, p) {
    if (p.cache) return; this.repere(x, p); const m = this.m;
    if (p.vide) { m.creux ? m.creux(x, p, this, { trait, bas, hasard, contour }) : 0; return; }
    const S = this.source(p); if (!S.im) return; if (m.ombre) m.ombre(x, p, this, S, { trait, hasard, contour, teinter });
    this.vignette(x, p, S, S.lid, teinter(S.im, m.palette[this.couleur(p)] || this.couleur(p)));
  }
  // On efface, puis on ne peint que dans ce qu'on a effacé. Le bord tombe sur des points entiers de l'écran : un demi-point mal effacé s'accumulerait à chaque clignement.
  zone(x, p, effacer) {
    const d = this.d, a = p.r * (this.m.emprisel || 1.05) * d, b = p.r * (this.m.emprise || .9) * d, cx = Math.round(p.x * d), cy = Math.round(p.y * d), pas = Math.max(1, Math.round(b / 24)), y0 = Math.round(cy - b), y1 = Math.round(cy + b); x.save(); x.setTransform(1, 0, 0, 1, 0, 0); x.beginPath();
    for (let y = y0; y < y1; y += pas) { const h = Math.min(pas, y1 - y), v = (y + h / 2 - cy) / b, l = a * Math.sqrt(Math.max(0, 1 - v * v)), g = Math.round(cx - l), D = Math.round(cx + l); if (D > g) x.rect(g, y, D - g, h); }
    x.clip(); if (effacer) x.clearRect(Math.floor(cx - a) - 1, y0 - 1, Math.ceil(a * 2) + 3, y1 - y0 + 2);
  }
  oeil(p, effacer = true) {
    if (p.cache || p.vide) return; const x = this.xv, R = Math.round(p.r * this.d);
    if (p.o > .001 || p.clin || R > 90) { this.zone(x, p, effacer); this.peindre(x, p); x.restore(); return; }
    // Un petit œil fermé ne regarde rien : son trait est peint une fois par main et par taille, puis reposé.
    const Q = Math.max(6, Math.ceil(R / 6) * 6), e = p.r * this.d / Q, cle = p.main + "/" + Q + "/" + p.v + "/" + (p.cils || 0), n = Math.ceil(Q * 1.25), r = this.repos || (this.repos = new Map()); let t = r.get(cle);
    if (!t) { t = document.createElement("canvas"); t.width = t.height = n * 2; const y = t.getContext("2d"), a = this.repere; this.repere = () => y.setTransform(this.d, 0, 0, this.d, n, n); this.peindre(y, { ...p, r: Q / this.d, o: 0, but: 0, graine: p.main * 7919 }); this.repere = a; if (r.size > 160) r.clear(); r.set(cle, t); }
    this.zone(x, p, effacer); this.repere(x, p); const k = n * e / this.d; x.drawImage(t, -k, -k, k * 2, k * 2); x.restore();
  }
  peindre(x, p) {
    const m = this.m, r = p.r, M = m.mains[p.main]; this.repere(x, p);
    let o = Math.pow(p.o, m.eveil || 1); if (o > 0) o = Math.min(1, o * (1 + borne(-p.gy * 2.4, -.10, .30))); if (p.clin) o *= 1 - p.clin.k; const c = M.c, N = 20, gros = r * this.d > 90; if (gros) o *= m.repos ?? 1; const al = hasard(p.graine + 991 * p.v), tr = r * (m.tremble ?? .010) + (m.souffle ? .22 : .05), encre = p.but > .05 ? m.encre : m.encreClos;
    const Xi = u => u * c * r, H = u => haut(M, u, o) * r, B = u => bas(M, u) * r;
    if (o > .03) {
      const S = this.source(p); x.save(); x.beginPath(); for (let i = 0; i <= N; i++) { const u = i / N * 2 - 1; x.lineTo(Xi(u), H(u)); } for (let i = N; i >= 0; i--) { const u = i / N * 2 - 1; x.lineTo(Xi(u), B(u)); } x.closePath(); x.clip();
      x.fillStyle = m.blanc; x.fillRect(-r, -r, 2 * r, 2 * r); if (S.im) this.vignette(x, p, S, S.blanc, m.blancTeinte ? teinter(S.im, m.blancTeinte) : S.im);
      const ri = r * (M.ri || m.iris), ix = p.gx * r * p.miroir, iy = B(0) - ri * (m.assise ?? .84) + p.gy * r, rd = Math.max(5, ri * this.d), rq = Math.pow(2, Math.ceil(Math.log2(rd) * 3 - .05) / 3), im = iris(p.code, rq, m.style, S), k = im.width / this.d * rd / rq; // peu de tailles différentes : un iris déjà peint ressert
      // Le regard tourne avec le globe : l'iris se resserre un peu sur les côtés, et la lumière reste à gauche.
      x.translate(ix, iy); x.scale(p.miroir * (1 - .55 * p.gx * p.gx), 1 / p.plat); x.drawImage(im, -k / 2, -k / 2, k, k); x.scale(p.miroir / (1 - .55 * p.gx * p.gx), p.plat); x.translate(-ix, -iy);
      // L'ombre de la paupière sur le blanc : une touche, pas un dégradé.
      x.fillStyle = m.ombreBlanc; const e = r * (m.epaisOmbre ?? .10) * Math.min(1, .4 + o); x.beginPath(); for (let i = 0; i <= N; i++) { const u = i / N * 2 - 1; x.lineTo(Xi(u), H(u) - 2); } for (let i = N; i >= 0; i--) { const u = i / N * 2 - 1; x.lineTo(Xi(u), H(u) + e * (.35 + .65 * arc(u, 2, .5)) * (1 + .12 * Math.sin(u * 7 + p.graine % 6))); } x.closePath(); x.fill();
      // Le reflet : la même touche ronde pour tous, en haut à gauche de la prunelle. Si la paupière descend, il descend avec elle.
      const q = Math.max(ri * (m.reflet ?? .15), .75 / this.d), hx = ix - ri * .30, hy = Math.max(iy - ri * .30, haut(M, borne(hx / r / c, -1, 1), o) * r + q * 1.5); if (hy < B(0) - q) { x.save(); x.translate(hx, hy); x.rotate(-.5); x.beginPath(); x.ellipse(0, 0, q * 1.12, q * .94, 0, 0, TAU); x.fillStyle = m.lumiere; x.fill(); x.restore(); }
      x.restore();
    }
    // Les traits. Le bord de la paupière est le trait principal ; il dépasse un peu, comme une main sûre.
    const poils = gros ? Math.round(borne(r * this.d / 22, 5, 15)) : 0, W = r * (m.trait || .05) * (gros ? borne(1.12 - r * this.d / 900, .66, 1) : 1), debut = M.d0 ?? .06, bout = M.d1 ?? .10;
    const f = s => { const u = mel(-1 - debut, 1 + bout, s), v = borne(u, -1, 1); return [u * c * r, (o > .03 ? H(v) : B(v)) + (Math.abs(u) - 1 > 0 ? (Math.abs(u) - 1) * r * (u > 0 ? m.chute ?? .10 : m.nez ?? .16) : 0)]; };
    const prof = s => W * (.30 + .70 * Math.pow(Math.sin(Math.PI * Math.pow(s, .82)), .7)) * (s > .96 ? (1 - s) * 25 : s < .03 ? .4 + s * 20 : 1);
    if (o <= .03) { trait(x, f, s => prof(s) * (gros ? .46 : m.epaisClos ?? .85), encre, al, { n: gros ? 48 : 18, poils, tremble: tr }); if ((M.cils || p.cils) && r * this.d > (m.cilsDes || 26)) for (let i = 0, n = p.cils || M.cils; i < n; i++) { const u = mel(-.66, .70, (i + .5) / n) + (al() - .5) * .05, lx = u * c * r, ly = B(u), a = Math.PI / 2 - u * .62 + (al() - .5) * .16, l = r * (gros ? .10 : .13) * (1 + al() * .4); trait(x, s => [lx + Math.cos(a) * l * s, ly + Math.sin(a) * l * s], s => W * (gros ? .24 : .52) * (1 - s * .8), encre, al, { n: 6, tremble: tr * .3 }); } return; }
    trait(x, f, prof, encre, al, { n: gros ? 48 : 18, poils, tremble: tr });
    if (r * this.d > 17) { x.globalAlpha = m.basAlpha ?? .55; trait(x, s => { const u = mel(M.b0 ?? -.72, M.b1 ?? .92, s); return [u * c * r, B(u) + r * .012]; }, s => W * .42 * Math.sin(Math.PI * Math.min(.999, s * .92 + .08)), encre, al, { n: gros ? 32 : 12, poils: poils >> 1, tremble: tr }); x.globalAlpha = 1; }
    if (r * this.d > 17 && M.pli) { x.globalAlpha = m.pliAlpha ?? .5; const g = M.pli; trait(x, s => { const u = mel(-.86, .90, s); return [u * c * r * 1.0, H(u) - r * g * (.45 + .55 * arc(u, 2, .6)) * (1.06 - .5 * o)]; }, s => W * .46 * Math.pow(Math.sin(Math.PI * Math.min(.999, s * .95 + .03)), .8), encre, al, { n: gros ? 36 : 12, poils: poils >> 1, tremble: tr }); x.globalAlpha = 1; }
  }
  regarder(cible, { immediat = false, force = .24 } = {}) {
    const c = typeof cible === "string" ? this.places.get(cible) : cible; if (!c) return; const t = performance.now();
    for (const p of this.places.values()) {
      const q = p.regard || c, dx = q.x - p.x, dy = q.y - p.y, d = Math.hypot(dx, dy) || 1, f = p === c ? 0 : (p.force ?? force) * Math.min(1, .35 + d / (Math.max(this.l, this.h) * .5)), bx = dx / d * f, by = dy / d * f * .5;
      // Un œil fermé qui le reste tourne sans qu'on le voie : rien à repeindre.
      if (immediat || this.fige || p.vide || p.o < .001 && p.but < .001 && !p.clin) { p.gx = p.bx = bx; p.gy = p.by = by; } else { p.glisse = { t0: t + this.al() * 160, d: 640 + this.al() * 200, x0: p.gx, y0: p.gy }; p.bx = bx; p.by = by; this.actifs.add(p); }
    }
    if (immediat || this.fige) this.tout(); this.reveiller();
  }
  ouvrir(etats, { immediat = false } = {}) {
    const t = performance.now(); for (const p of this.places.values()) { const o = p.garde ?? etats[p.code] ?? 0; if (Math.abs(o - p.but) < .005) continue; p.but = o; if (immediat || this.fige) p.o = o; else { p.leve = { t0: t + this.al() * 420, d: o > p.o ? 620 + this.al() * 260 : 260, o0: p.o }; this.actifs.add(p); } }
    if (immediat || this.fige) this.tout(); else this.decor(); this.reveiller();
  }
  // « Arrêter les animations » : chaque œil se pose tout de suite, dans son état final.
  arreter() { if (!this.o.arrete()) { this.reveiller(); return; } for (const p of this.places.values()) { p.clin = p.leve = p.glisse = null; p.o = p.but; p.gx = p.bx; p.gy = p.by; p.souffle = 0; } this.actifs.clear(); this.tout(); }
  // Le mode clair ou sombre change les couleurs, pas les places.
  repeindre() { this.repos?.clear(); this.tout(); }
  fermer() { cancelAnimationFrame(this.rang); this.l = 0; this.fond.remove(); this.vie.remove(); }
  reveiller() { if (!this.rang) this.rang = requestAnimationFrame(t => this.pas(t)); }
  pas(t) {
    this.rang = 0; if (!this.l) return; if (this.neuf) this.toutPeindre(); else if (this.reste.length) this.finir(); if (this.reste.length) this.reveiller(); if (document.hidden || !this.visible) return; if (this.fige && !this.actifs.size) return;
    const m = this.m, lent = t - this.geste > 10000 ? 2 : 1, libres = [...this.places.values()].filter(p => !p.cache && !p.vide && !p.fixe && !p.attente), plafond = Math.max(1, Math.floor(this.places.size / (m.part || 12))); let bougent = 0;
    for (const p of this.places.values()) if (p.clin || p.souffle > t || p.glisse || p.leve) bougent++;
    if (!this.fige) {
      for (const p of libres) if (p.but > .05 && t > p.prochain && !p.leve && !p.glisse) {
        if (bougent >= plafond) break; p.prochain = t + (2600 + -Math.log(1 - this.al() * .96) * 4400) * lent;
        if (!this.sansClin && this.al() < .80) { p.clin = { t0: t, k: 0, d1: 90 + this.al() * 30, d2: 210 + this.al() * 120 }; if (!(p.souffle > t)) bougent++; }
        else { if (!(p.souffle > t)) bougent++; const v = this.al() * TAU; p.glisse = { t0: t, d: 460, x0: p.gx, y0: p.gy }; p.ex = Math.cos(v) * .06; p.ey = Math.sin(v) * .03; } this.actifs.add(p);
      }
      // Le trait respire : deux ou trois dessins par seconde, un œil sur douze au plus, puis il passe à d'autres.
      if (m.souffle && t > this.dessin) {
        this.dessin = t + m.souffle * lent; while (bougent < plafond && libres.length) { const p = libres[Math.floor(this.al() * libres.length)]; if (p.souffle > t) { bougent++; continue; } p.souffle = t + 2200 + this.al() * 2600; bougent++; }
        for (const p of libres) if (p.souffle > t) { p.v = (p.v + 1) % 3; p.arefaire = true; this.actifs.add(p); }
      }
    }
    // Peindre un œil coûte : on s'arrête au bout de quelques millièmes de seconde, et les autres passent à l'image suivante.
    const fin = performance.now() + (m.temps || 3.5), file = [...this.actifs];
    for (const p of file) {
      if (performance.now() > fin) break; this.actifs.delete(p);
      let fini = true, change = !!p.arefaire, cran = m.cran ? Math.floor((t + p.graine % m.cran) / m.cran) : 0; p.arefaire = false;
      if ((p.leve || p.glisse) && (!m.cran || cran !== p.cran)) { p.cran = cran; change = true; } else if (p.leve || p.glisse) { if (change) this.oeil(p); this.actifs.add(p); continue; }
      if (p.leve) { const k = borne((t - p.leve.t0) / p.leve.d, 0, 1); p.o = p.leve.o0 + (p.but - p.leve.o0) * (p.but > p.leve.o0 ? pose(k) : doux(k)); if (k >= 1) p.leve = null; else fini = false; }
      if (p.glisse) { const k = borne((t - p.glisse.t0) / p.glisse.d, 0, 1), e = doux(k); p.gx = p.glisse.x0 + (p.bx + (p.ex || 0) - p.glisse.x0) * e; p.gy = p.glisse.y0 + (p.by + (p.ey || 0) - p.glisse.y0) * e; if (k >= 1) { p.glisse = null; p.ex = p.ey = 0; } else fini = false; }
      if (p.clin) {
        const c = p.clin; let u = t - c.t0, k;
        if (m.saccade) { const i = Math.floor(u / m.saccade), D = [.42, 1, 1, .72, .38, .14]; k = i < D.length ? D[i] : 0; if (k !== c.k) change = true; if (i >= D.length) { p.clin = null; change = true; } else fini = false; if (p.clin) c.k = k; }
        else { c.k = u < c.d1 ? pose(u / c.d1) : u < c.d1 + 40 ? 1 : 1 - pose(borne((u - c.d1 - 40) / c.d2, 0, 1)); change = true; if (u > c.d1 + 40 + c.d2) p.clin = null; else fini = false; }
      }
      if (change) this.oeil(p); if (!fini) this.actifs.add(p);
    }
    if (!this.fige || this.actifs.size) this.reveiller();
  }
}
// Le contour peint de l'œil, pour l'ombre et la place vide.
function contour(x, m, r, k = 1) { x.beginPath(); for (let i = 0; i <= 40; i++) { const u = i / 40 * 2 - 1; x.lineTo(u * r * k, -m.hu * arc(u + (m.sk || 0) * (1 - u * u), m.pu, m.qu) * r * k); } for (let i = 40; i >= 0; i--) { const u = i / 40 * 2 - 1; x.lineTo(u * r * k, m.hl * arc(u, m.pl, m.ql) * r * k); } x.closePath(); }
// Un œil seul, peint une fois sur sa propre toile : près d'un texte, rien ne bouge.
Yeux.seul = (toile, matiere, p) => { const l = toile.clientWidth, h = toile.clientHeight, d = Math.min(devicePixelRatio || 1, 2); toile.width = Math.round(l * d); toile.height = Math.round(h * d); const y = Object.create(Yeux.prototype), g = graineDe(p.code), al = hasard(g); y.m = matiere; y.o = {}; y.d = d; y.l = l; y.h = h; const q = { o: p.ouvert || 0, but: p.ouvert || 0, gx: 0, gy: 0, v: 0, graine: g, main: Yeux.main(matiere, p.code), couche: g >>> 9 & 1, miroir: 1, tourne: (al() - .5) * (matiere.tourne ?? .16), plat: 1 + (al() - .5) * (matiere.plat ?? .16), x: l / 2, y: h / 2, ...p }; const x = toile.getContext("2d"); y.tout = () => { x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, toile.width, toile.height); y.socle(x, q); if (!q.vide) y.peindre(x, q); }; y.tout(); return y; };
