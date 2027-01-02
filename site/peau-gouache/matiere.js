// La matière : huit façons de peindre un œil, cinq familles de terres (une par grande région), et les couleurs des deux modes.
// La construction donne IMAGES, les adresses des planches peintes.
import { PAYS_PEINTS } from './pays.js';

const MAINS = [{hu:0.64,pu:2.1,qu:0.72,hl:0.44,pl:2.1,ql:0.72,sk:0.1,c:0.86,hb:0.27,qb:1.0,ht:0.46,pt:2.1,qt:0.92,pli:0.13,cils:0,cy:0.02},
  {hu:0.74,pu:2.3,qu:0.58,hl:0.5,pl:2.2,ql:0.62,sk:-0.08,c:0.85,hb:0.3,qb:1.0,ht:0.48,pt:2.3,qt:0.86,pli:0.15,cils:5,cy:0.0},
  {hu:0.54,pu:2.0,qu:0.82,hl:0.4,pl:2.0,ql:0.8,sk:0.14,c:0.88,hb:0.24,qb:1.0,ht:0.42,pt:2.0,qt:0.98,pli:0.11,cils:0,cy:0.03},
  {hu:0.7,pu:2.5,qu:0.54,hl:0.46,pl:2.3,ql:0.62,sk:0.04,c:0.86,hb:0.27,qb:0.9,ht:0.5,pt:2.5,qt:0.8,pli:0.16,cils:6,cy:0.02},
  {hu:0.62,pu:2.1,qu:0.66,hl:0.54,pl:2.3,ql:0.6,sk:-0.12,c:0.86,hb:0.33,qb:1.0,ht:0.4,pt:2.1,qt:0.9,pli:0.12,cils:0,cy:-0.02},
  {hu:0.78,pu:2.2,qu:0.62,hl:0.44,pl:2.1,ql:0.7,sk:0.12,c:0.85,hb:0.26,qb:1.0,ht:0.53,pt:2.1,qt:0.9,pli:0.18,cils:5,cy:0.04},
  {hu:0.6,pu:2.4,qu:0.62,hl:0.48,pl:2.1,ql:0.68,sk:0.0,c:0.88,hb:0.29,qb:1.0,ht:0.38,pt:2.4,qt:0.84,pli:0.12,cils:0,cy:0.0},
  {hu:0.68,pu:2.0,qu:0.74,hl:0.44,pl:2.4,ql:0.62,sk:-0.16,c:0.86,hb:0.27,qb:1.0,ht:0.46,pt:2.0,qt:0.96,pli:0.14,cils:4,cy:0.02}];
// Un regard posé : la paupière monte en rond au-dessus de l'iris, à peine de biais, sans second trait au-dessus.
for (const m of MAINS) Object.assign(m, { bi: m.sk * .3, pt: 2.05, qt: .80, ht: Math.max(.44, Math.min(.52, m.ht)), pli: 0 });

// Quatorze pigments, et c'est tout. Une couleur de drapeau devient le pigment le plus proche ; le rouge devient terre.
const PIGMENTS = ['#3f5a93', '#4d7fae', '#6fa8bd', '#3c4f6e', '#3d7f85', '#3f8168', '#7d9a6a', '#6f7440', '#c99a3f', '#dcb45e', '#a8694a', '#9c5848', '#75597c', '#8b98a3'];
const TEINTES = ['fumee', 'ocre', 'eau', 'mauve', 'sauge']; const GRILLES = { large: 5, longue: 9, haute: 13 };
const fiche = new Map(Array.from({ length: PAYS_PEINTS.length / 17 }, (_, i) => PAYS_PEINTS.slice(i * 17, i * 17 + 17)).map((s) => [s.slice(0, 2), s]));
export const pigments = (code) => [3, 4].map((i) => ({ h: PIGMENTS[parseInt(fiche.get(code)?.[i] ?? 'd', 16)] }));
export const teinte = (code) => TEINTES[fiche.get(code)?.[2] ?? 0];
// La place d'un pays sur une grille : près de sa vraie direction, sans carte ni frontière.
export const place = (grille, code) => { const s = fiche.get(code); const i = GRILLES[grille]; return s ? [parseInt(s.slice(i, i + 2), 36) / 2, parseInt(s.slice(i + 2, i + 4), 36) / 2] : [0, 0]; };

// Claires si l'œil est ouvert ; s'il dort, presque la couleur du fond.
const SOMBRE = { palette: { fumee: '#9db7c6', ocre: '#d8c190', mauve: '#c0b0be', sauge: '#b0c1a0', eau: '#9cc3ba', fumee0: '#43535f', ocre0: '#545146', mauve0: '#4c4b59', sauge0: '#47524b', eau0: '#3c5456' }, encreClos: '#8c9ca4', creuse: ['rgb(20 25 30 / .62)', 'rgb(120 138 146 / .34)'] };
const CLAIR = { palette: { fumee: '#7da3ba', ocre: '#d3ac5c', mauve: '#b294ae', sauge: '#93ab74', eau: '#6dab9d', fumee0: '#b0bec6', ocre0: '#c9bfa5', mauve0: '#bfb3be', sauge0: '#b6c0ab', eau0: '#a9c1bb' }, encreClos: '#5a6973', creuse: ['rgb(90 104 114 / .16)', 'rgb(70 84 94 / .55)'] };

export const MATIERE = {
  colonnes: 5, cote: [160, 121], unite: 64, centre: [80, 62.7], blancs: 4, mains: MAINS, encre: '#202a33', blanc: '#e9e4d6', blancTeinte: '#f3ecdc', ombreBlanc: 'rgb(54 70 84 / .30)', lumiere: '#fbf7ea',
  iris: .37, trait: .027, chute: .02, nez: .02, repos: .92, tourne: .05, assise: .90, style: { nom: 'nuit', pupille: '#1a2027', clair: '#f0e8d4' }, souffle: 400, saccade: 78, cran: 78, part: 13, eveil: .55, emprise: .735, emprisel: 1.01,
  get seuil() { return innerWidth < 760 ? 2.4 : 1.7; },
  portrait: { src: (n) => IMAGES[`main-${n}`], unite: 360, lid: { r: [0, 0, 900, 684], c: [450, 352.8] }, blanc: { r: [0, 686, 680, 300], c: [340, 172.8] }, disque: { r: [682, 686, 303, 303], rayon: 138 } },
  // Un pays non lu : la peinture manque. Il reste le dessous et le bord de la touche d'à côté.
  creux(x, p, y, o) { const m = MAINS[p.main]; const { r } = p; o.contour(x, m, r, .92); x.fillStyle = this.creuse[0]; x.fill(); x.save(); x.beginPath(); x.rect(-r * 1.1, r * .02, r * 2.2, r); x.clip(); o.contour(x, m, r, .92); x.lineWidth = Math.max(.8, r * .035); x.strokeStyle = this.creuse[1]; x.stroke(); x.restore(); },
};
export const enMode = (mode) => Object.assign(MATIERE, mode === 'clair' ? CLAIR : SOMBRE);
enMode(document.documentElement.dataset.mode);
