// Se placer : chacun près de sa vraie direction, personne ne se touche, et le texte garde sa clairière. Les mêmes pays prennent toujours les
// mêmes places. Un œil est une ellipse : `plat` est le rapport entre sa largeur et sa hauteur.
import { graineDe, hasard } from './gouache.js';
import { place } from './matiere.js';

// `tailles` : la part de chaque pays ; `boite` : où ils vont ; `trou` : où est le texte ; `fixes` : ceux qui ne bougent pas ; `vous` : la
// place du pays du lecteur ; `noms` : la demi-largeur du nom de ceux qui le montrent.
export function semer({ grille, tailles, boite, trou = null, fixes = [], vous = null, noms = {}, plein = .70, plat = 1.36, tours = 100 }) {
  const codes = Object.keys(tailles).filter((k) => !fixes.some((f) => f.code === k)); const P = Object.fromEntries([...codes, ...(vous ? [vous.code] : [])].map((k) => [k, place(grille, k)]));
  const [X, Y] = { large: [21.5, 9], longue: [27.5, 7], haute: [11.5, 18] }[grille]; const { x, y, l, h } = boite; const tous = [...fixes];
  if (vous) {
    const [a, b] = P[vous.code]; const u = a / X; const e = vous.r / plat; let px = x + l * (.02 + .96 * u); let py = y + h * (.03 + .94 * b / Y);
    if (trou && py + e > trou.y0) { if (px > trou.x0 - vous.r && px < trou.x1 + vous.r) py = trou.y0 - e - 6; else px = u < .5 ? Math.min(px, trou.x0 - vous.r) : Math.max(px, trou.x1 + vous.r); }
    tous.push({ code: vous.code, vous: true, r: vous.r, x: Math.min(x + l - vous.r, Math.max(x + vous.r, px)), y: Math.min(y + h - e, Math.max(y + e, py)) });
  }
  const liste = codes.filter((k) => k !== vous?.code);
  const aire = l * h - (trou ? Math.max(0, Math.min(trou.x1, x + l) - Math.max(trou.x0, x)) * Math.max(0, y + h - trou.y0) : 0) - tous.reduce((s, f) => s + Math.PI * f.r * f.r / plat, 0);
  const R = Math.sqrt(Math.max(1, aire) * plat * plein / (Math.PI * liste.reduce((s, k) => s + tailles[k] ** 2, 1e-9)));
  const yeux = liste.map((k) => {
    const al = hasard(graineDe(k)); const u = P[k][0] / X; const w = P[k][1] / Y; let px = x + l * (.02 + .96 * u); const py = y + h * (.03 + .94 * w);
    if (trou && py > trou.y0 - 10) px = u < .5 ? x + (trou.x0 - x) * (.03 + 1.88 * u) : trou.x1 + (x + l - trou.x1) * (.03 + 1.88 * (u - .5));
    return { code: k, x: px + (al() - .5) * 8, y: py + (al() - .5) * 8, r: noms[k] ? Math.max(tailles[k] * R + 16, 49, Math.min(92, noms[k] + 14)) : tailles[k] * R, vrai: noms[k] && Math.max(tailles[k] * R, 33), e1: al() * R * .9, e2: al() * R * .9, dur: 1 };
  }).concat(tous.map((f) => ({ ...f, dur: 0, e1: 0, e2: 0 })));
  yeux.sort((a, b) => a.x - b.x); const gros = Math.max(0, ...yeux.map((a) => a.r));
  // Au-dessus du texte, aucun trou : tant qu'un œil tient dans un vide, le voisin le plus proche qui dort encore sur un côté y vient.
  const combler = () => {
    if (!trou) return; const haut = (a) => a.y < trou.y0 && a.x > trou.x0 && a.x < trou.x1;
    // Seuls les yeux de cette bande comptent : les autres sont trop loin pour y toucher.
    const bande = yeux.filter((a) => a.y - a.r < trou.y0 && a.x + a.r > trou.x0 - 90 && a.x - a.r < trou.x1 + 90);
    for (let n = 0; n < 40; n++) {
      let mieux = 0; let cx = 0; let cy = 0;
      for (let v = y + 10; v < trou.y0 - 8; v += 9) for (let u = trou.x0 - 20; u < trou.x1 + 20; u += 12) {
        let d = Math.min((v - y) * plat, (trou.y0 - v) * plat); for (const a of bande) { d = Math.min(d, Math.hypot(a.x - u, (a.y - v) * plat) - a.r); if (d <= mieux) break; } if (d > mieux) { mieux = d; cx = u; cy = v; }
      }
      if (mieux < R * .58) return;
      const a = yeux.filter((b) => b.dur && !haut(b) && !noms[b.code] && b.r * .74 <= mieux).sort((b, c) => Math.hypot(b.x - cx, b.y - cy) - Math.hypot(c.x - cx, c.y - cy))[0]; if (!a) return;
      a.x = cx; a.y = cy; a.r = Math.min(a.r, mieux); a.e1 = a.e2 = 0; if (!bande.includes(a)) bande.push(a);
    }
  };
  const detendre = (fois, large) => { for (let n = 0; n < fois; n++) {
    for (let i = 1; i < yeux.length; i++) { const a = yeux[i]; let j = i - 1; while (j >= 0 && yeux[j].x > a.x) { yeux[j + 1] = yeux[j]; j--; } yeux[j + 1] = a; }
    const jeu = n < fois * large ? 1.13 : 1.06; let bouge = false;
    for (let i = 0; i < yeux.length; i++) for (let j = i + 1; j < yeux.length; j++) {
      const a = yeux[i]; const b = yeux[j]; const s = (a.r + b.r) * jeu; const dx = b.x - a.x; if (dx > (a.r + gros) * jeu + 4) break; if (dx > s || dx < -s) continue;
      const dy = (b.y - a.y) * plat; if (dy > s || dy < -s) continue; const d = Math.hypot(dx, dy) || 1; if (d >= s) continue;
      const e = (s - d) / d * .7; const pa = a.dur ? (b.dur ? b.r / (a.r + b.r) : 1) : 0; const pb = b.dur ? 1 - pa : 0;
      a.x -= dx * e * pa; a.y -= dy / plat * e * pa; b.x += dx * e * pb; b.y += dy / plat * e * pb; bouge = true;
    }
    for (const a of yeux) {
      if (!a.dur) continue; const ry = a.r / plat + 3;
      if (trou) { const x0 = trou.x0 - a.e1; const x1 = trou.x1 + a.e1; if (a.y + ry > trou.y0 && a.x + a.r > x0 && a.x - a.r < x1) { const g = a.x + a.r - x0; const d = x1 - a.x + a.r; const t = a.y + ry - trou.y0; if (t < g && t < d) a.y -= t; else if (g < d) a.x -= g; else a.x += d; } }
      a.x = Math.min(x + l - a.r - a.e2, Math.max(x + a.r + a.e2, a.x)); a.y = Math.min(y + h - ry - a.e1 * .8, Math.max(y + ry + a.e2 * .5, a.y));
    }
    if (!bouge) break;
  } };
  detendre(tours, .6); combler(); detendre(24, 0); combler();
  // S'il reste un chevauchement, les deux yeux se font un peu plus petits.
  for (let i = 0; i < yeux.length; i++) for (let j = i + 1; j < yeux.length; j++) { const a = yeux[i]; const b = yeux[j]; const s = (a.r + b.r) * 1.01; const dx = b.x - a.x; if (dx > a.r + gros + 2) break; const d = Math.hypot(dx, (b.y - a.y) * plat); if (d < s) { const k = Math.max(.6, d / s); if (a.dur) a.r *= k; if (b.dur) b.r *= k; } }
  for (const a of yeux) if (noms[a.code] && a.dur) { a.r = Math.min(a.vrai, a.r - 10); a.y -= 6; a.nom = a.y + a.r * .54 + 2; a.fixe = true; }
  // Un œil trop près d'un nom s'écarte un peu, puis rapetisse s'il le faut.
  for (let n = 0; n < 24; n++) {
    let touche = false;
    for (const a of yeux) {
      if (!a.nom) continue;
      for (const b of yeux) {
        if (b === a || !b.dur) continue; const dx = b.x - a.x; const dy = b.y - a.nom - 10; const ex = noms[a.code] + b.r + 3 - Math.abs(dx); const ey = 11 + b.r * .56 - Math.abs(dy); if (ex <= 0 || ey <= 0) continue;
        touche = true; if (b.nom) { b.r *= .97; b.nom = b.y + b.r * .54 + 2; continue; }
        if (ex < ey) b.x += Math.sign(dx || 1) * Math.min(ex, 2); else b.y += Math.sign(dy || 1) * Math.min(ey, 2);
        if (n > 8) b.r = Math.max(b.r * .97, tailles[b.code] * R * .55);
      }
    }
    if (!touche) break;
  }
  // Près d'une ligne de texte, un œil reste posé : rien ne bouge à côté de ce qu'on lit.
  for (const a of yeux) {
    a.fixe ||= !!trou && a.y > trou.y0 && a.x + a.r > trou.x0 - 58 && a.x - a.r < trou.x1 + 58;
    a.fixe ||= yeux.some((v) => v.vous && v !== a && Math.hypot(a.x - v.x, (a.y - v.y) * plat) < a.r + v.r + 26) || yeux.some((v) => v.nom && v !== a && Math.abs(a.x - v.x) < a.r + 66 && Math.abs(a.y - v.nom - 10) < a.r * .7 + 26);
  }
  return yeux;
}
