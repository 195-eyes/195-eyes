// L'image du jour, dessinée sur l'appareil au moment où le visiteur appuie. Rien n'est envoyé.
// `formes` : la phrase, le nombre, la date et l'adresse, déjà écrits dans la bonne langue.
const TAILLES = { carre: [1080, 1080], haut: [1080, 1920] };

export async function dessiner(format, { phrase, date, slogan, rtl, ouverts, total }) {
  const [L, H] = TAILLES[format] ?? TAILLES.carre;
  await document.fonts.load('600 80px "Yeux Latin"', phrase); if (rtl) await document.fonts.load('600 80px "Yeux Arabe"', phrase);
  const toile = Object.assign(document.createElement('canvas'), { width: L, height: H }); const x = toile.getContext('2d');
  const police = (g, t) => `${g} ${t}px "Yeux Latin", "Yeux Arabe", system-ui, sans-serif`;
  x.fillStyle = '#2b3038'; x.fillRect(0, 0, L, H);
  const colonnes = H > L ? 13 : 20; const pas = (L - 160) / colonnes; const rangs = Math.ceil(total / colonnes); const haut = H - 230 - rangs * pas * 0.62;
  x.lineWidth = 3; x.lineCap = 'round';
  for (let i = 0; i < total; i++) {
    const cx = 80 + pas * (i % colonnes + 0.5); const cy = haut + pas * 0.62 * Math.floor(i / colonnes); const w = pas * 0.3; const o = ouverts[i];
    x.strokeStyle = o ? '#eef1f4' : '#6d7682'; x.beginPath(); x.moveTo(cx - w, cy);
    if (o) { x.quadraticCurveTo(cx, cy - w, cx + w, cy); x.quadraticCurveTo(cx, cy + w, cx - w, cy); } else x.quadraticCurveTo(cx, cy + w * 0.7, cx + w, cy);
    x.stroke();
    if (o) { x.fillStyle = '#eef1f4'; x.beginPath(); x.arc(cx, cy, w * 0.3, 0, 7); x.fill(); }
  }
  x.fillStyle = '#eef1f4'; x.textBaseline = 'top'; x.direction = rtl ? 'rtl' : 'ltr'; x.textAlign = 'start';
  const bord = rtl ? L - 80 : 80; let taille = 104; let lignes;
  do { x.font = police(600, taille); lignes = couper(x, phrase, L - 160); taille -= 6; } while (90 + lignes.length * taille * 1.18 > haut - 70 && taille > 40);
  lignes.forEach((s, i) => x.fillText(s, bord, 90 + i * (taille + 6) * 1.18));
  x.font = police(400, 34); x.fillStyle = '#c9d2dc'; x.textBaseline = 'alphabetic';
  x.fillText(date, bord, H - 116); x.fillText(slogan, bord, H - 66);
  // L'adresse, en entier, avec son tiret, toujours de gauche à droite.
  x.direction = 'ltr'; x.textAlign = rtl ? 'right' : 'left'; x.font = police(600, 44); x.fillStyle = '#eef1f4'; x.fillText('195-eyes.com', bord, H - 168);
  return new Promise((ok) => { toile.toBlob(ok, 'image/png'); });
}
function couper(x, s, largeur) {
  const r = ['']; for (const m of s.split(' ')) { const essai = r.at(-1) ? `${r.at(-1)} ${m}` : m; if (x.measureText(essai).width > largeur && r.at(-1)) r.push(m); else r[r.length - 1] = essai; }
  return r;
}
