// L'image à partager, peinte sur l'appareil au moment où le visiteur appuie. Rien n'est envoyé.
// En haut, les yeux du mur ; dessous, la même feuille que sur la page, avec la phrase, la date, le logo et l'adresse.
const TAILLES = { carre: [1080, 1080, 500], haut: [1080, 1920, 1010] };
const CREME = '#f3ecdd'; const GRIS = '#c2ccd0';

const charger = async (src) => { const i = new Image(); i.src = src; await i.decode(); return i; };
export async function dessiner(format, { phrase, date, slogan, rtl, fond, tableau }) {
  const [L, H, yeux] = TAILLES[format] ?? TAILLES.carre;
  await Promise.all(['400', '600'].flatMap((g) => [`${g} 80px "Yeux Latin"`, ...(rtl ? [`${g} 80px "Yeux Arabe"`] : [])]).map((p) => document.fonts.load(p, phrase)));
  const adresse = /url\((["']?)(.+)\1\)/.exec(getComputedStyle(document.documentElement).getPropertyValue('--logo'))[2];
  const [nuit, mur, logo] = await Promise.all([charger(fond), tableau(L, yeux), charger(adresse)]);
  const toile = Object.assign(document.createElement('canvas'), { width: L, height: H }); const x = toile.getContext('2d');
  const police = (g, t) => `${g} ${t}px "Yeux Latin", "Yeux Arabe", system-ui, sans-serif`;
  x.fillStyle = '#2b333a'; x.fillRect(0, 0, L, H); const k = Math.max(L / nuit.width, H / nuit.height); x.drawImage(nuit, (L - nuit.width * k) / 2, (H - nuit.height * k) / 2, nuit.width * k, nuit.height * k); x.drawImage(mur, 0, 0);
  const haut = yeux + 16; const bas = H - 44; x.fillStyle = 'rgb(74 88 98 / .62)'; x.fillRect(60, haut, L - 120, bas - haut); x.strokeStyle = 'rgb(243 236 221 / .46)'; x.lineWidth = 2.5; x.strokeRect(78, haut + 18, L - 156, bas - haut - 36);
  x.textAlign = 'center'; x.textBaseline = 'alphabetic'; const pied = bas - 64; const place = pied - (format === 'haut' ? 270 : 200) - haut - 60; let taille = format === 'haut' ? 124 : 92; let lignes;
  do { taille -= 4; x.font = police(600, taille); lignes = couper(x, phrase, L - 260); } while (lignes.length * taille * 1.16 > place && taille > 40);
  x.direction = rtl ? 'rtl' : 'ltr'; x.fillStyle = CREME; const y0 = haut + 60 + (place - lignes.length * taille * 1.16) / 2 + taille * 0.86; lignes.forEach((s, i) => x.fillText(s, L / 2, y0 + i * taille * 1.16));
  x.font = police(400, 32); x.fillStyle = GRIS; x.fillText(date, L / 2, pied - 142); if (format === 'haut') x.fillText(slogan, L / 2, pied - 190);
  const h = 54; const l = Math.round(h * logo.width / logo.height); const t = Object.assign(document.createElement('canvas'), { width: l, height: h }); const y = t.getContext('2d'); y.drawImage(logo, 0, 0, l, h); y.globalCompositeOperation = 'source-in'; y.fillStyle = CREME; y.fillRect(0, 0, l, h); x.drawImage(t, Math.round((L - l) / 2), pied - 108);
  // L'adresse, en entier, avec son tiret, toujours de gauche à droite.
  x.direction = 'ltr'; x.font = police(600, 34); x.fillStyle = CREME; x.fillText('195-eyes.com', L / 2, pied);
  return new Promise((ok) => { toile.toBlob(ok, 'image/png'); });
}
function couper(x, s, largeur) {
  const r = ['']; for (const m of s.split(' ')) { const essai = r.at(-1) ? `${r.at(-1)} ${m}` : m; if (x.measureText(essai).width > largeur && r.at(-1)) r.push(m); else r[r.length - 1] = essai; }
  return r;
}
