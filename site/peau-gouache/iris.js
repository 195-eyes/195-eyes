// L'iris : le drapeau du pays, ouvert autour de la pupille. Son centre fait le tour de la pupille : rien ne se cache derrière.
import { DRAPEAUX } from './drapeaux.js';

const TOUR = Math.PI * 2; const L = 36; const H = 27; const ENCRE = [26, 32, 39]; const PAPIER = [240, 232, 212]; const GRIS = [138, 127, 116]; const TROU = .43;
const vers = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t); const css = (c) => `rgb(${c.map(Math.round).join(' ')})`;
// Les vraies couleurs, calmées : le blanc devient un papier clair qui se détache du blanc de l'œil, le noir une ardoise, et le rouge perd de son feu.
const TONS = [[176, 66, 54], [221, 178, 72], [66, 130, 88], [58, 92, 146], [120, 168, 200], [204, 122, 58]];
const angle = ([r, v, b]) => { const M = Math.max(r, v, b); const d = M - Math.min(r, v, b) || 1; return ((M === r ? (v - b) / d : M === v ? 2 + (b - r) / d : 4 + (r - v) / d) * 60 + 360) % 360; };
function calmer(c) {
  const M = Math.max(...c); const m = Math.min(...c); if (m > 200) return [226, 224, 214]; if (M < 62) return [44, 52, 61]; if (M - m < 34) return vers(c, GRIS, .2);
  const a = angle(c); const loin = TONS.map((t) => { const e = Math.abs(angle(t) - a); return Math.min(e, 360 - e); }); const v = loin.indexOf(Math.min(...loin));
  const ton = v === 3 && c[1] + c[2] > 330 ? 4 : v === 4 && M < 190 ? 3 : v; return vers(vers(c, GRIS, .14), TONS[ton], v === 0 || v === 3 ? .62 : .42);
}
const dessins = new Map(DRAPEAUX.split(';').map((s) => [s.slice(0, 2), s]));
function drapeau(code) {
  const s = dessins.get(code); if (typeof s !== 'string') return s;
  const [c, g] = s.slice(2).split(':'); const teintes = c.match(/.{6}/g).map((h) => calmer([0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)))); const cases = new Uint8Array(L * H); const part = teintes.map(() => 0);
  for (let i = 0, k = 0; i < g.length; i += 2) { const n = parseInt(g[i + 1], 36); cases.fill(+g[i], k, k += n); part[+g[i]] += n; }
  const d = { cases, rvb: new Float64Array(teintes.flat()), fond: teintes[part.indexOf(Math.max(...part))] }; dessins.set(code, d); return d;
}
// Un point de l'iris va chercher sa couleur sur le drapeau, d'autant plus loin du centre qu'il est loin de la pupille. Le rapport se lit dans
// une table, rangée par le carré du rayon : ce calcul revient neuf fois par pixel.
const PAS = 1024; const LOIN = Float64Array.from({ length: PAS * 1.25 }, (_, i) => { const q = Math.sqrt((i + .5) / PAS); return Math.pow(Math.max(0, (q - TROU) / (.92 - TROU)), .86) / q; });

export function peindreIris(x, r, code, al, tache) {
  const d = drapeau(code); if (!d) return false;
  tache(x, r, css(vers(vers(d.fond, [80, 92, 104], .5), ENCRE, .62)), al, .016);
  // Un léger tremblé donne aux bandes le bord d'un pinceau ; chaque point se lit plusieurs fois, pour que ce bord reste lisse.
  const n = Math.ceil(r); const l = n * 2; const im = new ImageData(l, l); const f = [al() * 9, al() * 9, al() * 9, al() * 9]; const m = r > 9 ? .026 : 0; const pas = r < 60 ? 3 : 2; const fois = pas * pas;
  const droit = Float64Array.from({ length: l * pas }, (_, i) => ((i + .5) / pas - n) / r);
  const enX = droit.map((y) => m * (Math.sin(y * 5 + f[0]) + .35 * Math.sin(y * 13 + f[1]))); const enY = droit.map((x0) => m * (Math.sin(x0 * 5 + f[2]) + .35 * Math.sin(x0 * 12 + f[3]))); const { cases, rvb } = d;
  for (let j = 0; j < l; j++) for (let i = 0; i < l; i++) {
    const cx = i + .5 - n; const cy = j + .5 - n; const bord = r * .93 + 1; if (cx * cx + cy * cy > bord * bord) continue; let a = 0; let b = 0; let c = 0;
    for (let v = j * pas; v < (j + 1) * pas; v++) for (let u = i * pas; u < (i + 1) * pas; u++) {
      const X = droit[u] + enX[v]; const Y = droit[v] + enY[u]; const loin = LOIN[Math.min(LOIN.length - 1, (X * X + Y * Y) * PAS | 0)];
      const k = 3 * cases[Math.max(0, Math.min(H - 1, (.5 + Y * loin * .6) * H | 0)) * L + Math.max(0, Math.min(L - 1, (.5 + X * loin * .56) * L | 0))]; a += rvb[k]; b += rvb[k + 1]; c += rvb[k + 2];
    }
    const k = (j * l + i) * 4; im.data[k] = a / fois; im.data[k + 1] = b / fois; im.data[k + 2] = c / fois; im.data[k + 3] = 255;
  }
  const t = document.createElement('canvas'); t.width = t.height = l; t.getContext('2d').putImageData(im, 0, 0);
  x.save(); x.beginPath(); x.arc(0, 0, r * .915, 0, TOUR); x.clip(); x.drawImage(t, -n, -n);
  // De près, des coups de pinceau qui tournent, à peine visibles.
  if (r >= 20) {
    x.lineCap = 'round';
    for (let i = Math.round(Math.min(70, r * .7)); i > 0; i--) { const q = .47 + al() * .41; const a = al() * TOUR; x.beginPath(); x.arc(0, 0, r * q, a, a + .2 + al() * .6); x.lineWidth = r * (.010 + al() * .026); x.globalAlpha = .09 + al() * .13; x.strokeStyle = css(al() < .5 ? PAPIER : ENCRE); x.stroke(); }
    x.globalAlpha = 1;
  }
  // L'ombre de la paupière, puis la pupille.
  const g = x.createLinearGradient(0, -r, 0, r * .2); g.addColorStop(0, 'rgb(26 32 39 / .34)'); g.addColorStop(1, 'rgb(26 32 39 / 0)'); x.fillStyle = g; x.fillRect(-r, -r, 2 * r, 1.3 * r); x.restore();
  tache(x, r * .42, css(ENCRE), al, .028); return true;
}
