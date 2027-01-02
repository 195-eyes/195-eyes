// Un code à scanner, dessiné sur place : octets, correction M, versions 1 à 13 (331 octets). Rend une grille de vrais et de faux.
// Norme ISO/IEC 18004. Par version : octets de correction par bloc, puis [nombre de blocs, octets de données].
const BLOCS = [0, [10, [1, 16]], [16, [1, 28]], [26, [1, 44]], [18, [2, 32]], [24, [2, 43]], [16, [4, 27]], [18, [4, 31]], [22, [2, 38], [2, 39]], [22, [3, 36], [2, 37]], [26, [4, 43], [1, 44]], [30, [1, 50], [4, 51]], [22, [6, 36], [2, 37]], [22, [8, 37], [1, 38]]];
const REPERES = [0, [], [18], [22], [26], [30], [34], [22, 38], [24, 42], [26, 46], [28, 50], [30, 54], [32, 58], [34, 62]];
const EXP = []; const LOG = [];
for (let i = 0, x = 1; i < 255; i++) { EXP[i] = EXP[i + 255] = x; LOG[x] = i; x = x << 1 ^ (x > 127 ? 0x11d : 0); }

function correction(donnees, n) {
  let g = [1];
  for (let i = 0; i < n; i++) { const h = [...g, 0]; g.forEach((c, j) => { h[j + 1] ^= c ? EXP[LOG[c] + i] : 0; }); g = h; }
  const r = [...donnees, ...Array(n).fill(0)];
  for (let i = 0; i < donnees.length; i++) if (r[i]) { const k = LOG[r[i]]; g.forEach((c, j) => { r[i + j] ^= EXP[LOG[c] + k]; }); }
  return r.slice(donnees.length);
}
const reste = (v, g, bits) => { let r = v << bits; for (let i = 31 - Math.clz32(r); i >= bits; i = 31 - Math.clz32(r)) r ^= g << (i - bits); return r; };
const MASQUES = [(y, x) => (y + x) % 2, (y) => y % 2, (_, x) => x % 3, (y, x) => (y + x) % 3, (y, x) => ((y >> 1) + Math.floor(x / 3)) % 2, (y, x) => y * x % 2 + y * x % 3, (y, x) => (y * x % 2 + y * x % 3) % 2, (y, x) => ((y + x) % 2 + y * x % 3) % 2];

export function coder(texte) {
  const octets = [...new TextEncoder().encode(texte)];
  const capacite = (v) => BLOCS[v].slice(1).reduce((n, [b, d]) => n + b * d, 0);
  const v = BLOCS.findIndex((_, i) => i && octets.length + (i > 9 ? 3 : 2) <= capacite(i));
  if (v < 1) throw new Error('trop long pour un code');
  // Mode octets, longueur, données, fin, puis les deux octets de remplissage de la norme.
  const bits = []; const mettre = (x, n) => { for (let i = n - 1; i >= 0; i--) bits.push(x >> i & 1); };
  mettre(4, 4); mettre(octets.length, v > 9 ? 16 : 8); octets.forEach((o) => mettre(o, 8)); mettre(0, 4); while (bits.length % 8) bits.push(0);
  const d = []; for (let i = 0; i < bits.length; i += 8) d.push(parseInt(bits.slice(i, i + 8).join(''), 2));
  for (let i = 0; d.length < capacite(v); i++) d.push(i % 2 ? 17 : 236);
  const [ec, ...groupes] = BLOCS[v]; const blocs = []; let p = 0;
  for (const [n, t] of groupes) for (let i = 0; i < n; i++) { const b = d.slice(p, p += t); blocs.push([b, correction(b, ec)]); }
  const suite = [];
  for (const k of [0, 1]) for (let i = 0; i < Math.max(...blocs.map((b) => b[k].length)); i++) for (const b of blocs) if (i < b[k].length) suite.push(b[k][i]);

  const t = 17 + 4 * v; const g = Array.from({ length: t }, () => Array(t).fill(null));
  const carre = (y, x, r, f) => { for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) if (g[y + j]?.[x + i] !== undefined) g[y + j][x + i] = f(Math.max(Math.abs(i), Math.abs(j))); };
  for (const [y, x] of [[3, 3], [3, t - 4], [t - 4, 3]]) carre(y, x, 4, (q) => q !== 2 && q !== 4);
  const r = v > 1 ? [6, ...REPERES[v]] : [];
  for (const y of r) for (const x of r) if (!(y === 6 && x === 6) && !(y === 6 && x === r.at(-1)) && !(y === r.at(-1) && x === 6)) carre(y, x, 2, (q) => q !== 1);
  for (let i = 8; i < t - 8; i++) { g[6][i] ??= i % 2 === 0; g[i][6] ??= i % 2 === 0; }
  const format = (m) => { const f = (m << 10 | reste(m, 0x537, 10)) ^ 0x5412; for (let i = 0; i < 15; i++) { const b = !!(f >> i & 1); const a = i < 6 ? i : i < 8 ? i + 1 : t - 15 + i; g[a][8] = b; const c = i < 8 ? t - 1 - i : i === 8 ? 7 : 14 - i; g[8][c] = b; } g[t - 8][8] = true; };
  format(0);
  if (v > 6) { const f = v << 12 | reste(v, 0x1f25, 12); for (let i = 0; i < 18; i++) { const b = !!(f >> i & 1); const a = Math.floor(i / 3); const c = t - 11 + i % 3; g[a][c] = b; g[c][a] = b; } }
  const libres = []; let k = 0;
  for (let x = t - 1, haut = true; x > 0; x -= 2, haut = !haut) { if (x === 6) x--; for (let i = 0; i < t; i++) for (const c of [x, x - 1]) { const y = haut ? t - 1 - i : i; if (g[y][c] === null) { libres.push([y, c]); g[y][c] = !!(suite[k >> 3] >> (7 - k % 8) & 1); k++; } } }
  let mieux = null;
  for (let m = 0; m < 8; m++) {
    const tourner = () => { for (const [y, x] of libres) if (!MASQUES[m](y, x)) g[y][x] = !g[y][x]; };
    tourner(); format(m);
    const s = peine(g); if (!mieux || s < mieux[0]) mieux = [s, g.map((l) => [...l])];
    tourner();
  }
  return mieux[1];
}
function peine(g) {
  const t = g.length; let s = 0; let noirs = 0;
  for (const m of [g, g[0].map((_, x) => g.map((l) => l[x]))]) for (const l of m) {
    const mots = l.map((c) => (c ? 1 : 0)).join('');
    for (const q of mots.match(/0{5,}|1{5,}/g) ?? []) s += q.length - 2;
    for (let i = 0; i + 11 <= t; i++) { const q = mots.slice(i, i + 11); if (q === '10111010000' || q === '00001011101') s += 40; }
  }
  for (let y = 0; y < t; y++) for (let x = 0; x < t; x++) { if (g[y][x]) noirs++; if (y && x && g[y][x] === g[y - 1][x] && g[y][x] === g[y][x - 1] && g[y][x] === g[y - 1][x - 1]) s += 3; }
  return s + 10 * Math.floor(Math.abs(noirs * 20 - t * t * 10) / (t * t));
}
