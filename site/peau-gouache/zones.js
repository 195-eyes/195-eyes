// La place du doigt : 24 pixels au moins, et jamais l'un sur l'autre. Quand deux zones se touchent, celle d'un lien passe d'abord.
// Le pays du lecteur n'est pas un lien : sa case porte son nom, et garde toute sa largeur.
export function zones(liste, ici) {
  const z = liste.filter((p) => ici.has(p.code) && p.etat !== 'moi').map((p) => { const y = ici.get(p.code); return { code: p.code, x: y.x, y: y.y, l: Math.max(13, y.r * .92), h: Math.max(13, y.r * .62), lien: p.lien }; });
  // Deux yeux trop serrés : leurs zones s'écartent de quelques pixels, pas les yeux.
  const liens = z.filter((q) => q.lien);
  for (let tour = 0, bouge = true; bouge && tour < 40; tour++) {
    bouge = false;
    for (const [i, a] of liens.entries()) for (const b of liens.slice(i + 1)) {
      const x = b.x - a.x; const y = b.y - a.y; const c = Math.abs(x) > Math.abs(y) ? 'x' : 'y'; const d = c === 'x' ? x : y; const manque = 24.4 - Math.abs(d); if (manque <= .1) continue;
      const pas = (d < 0 ? -1 : 1) * manque / 2; a[c] -= pas; b[c] += pas; bouge = true;
    }
  }
  for (const [i, a] of z.entries()) for (const b of z.slice(i + 1)) {
    const x = Math.abs(a.x - b.x); const y = Math.abs(a.y - b.y); if (x >= a.l + b.l || y >= a.h + b.h) continue;
    const c = (Math.min(x, 24.2) - Math.min(y, 24.2) || x / (a.l + b.l) - y / (a.h + b.h)) > 0 ? 'l' : 'h'; const d = c === 'l' ? x : y; const bas = (q) => (q.lien ? Math.min(12.1, d / 2) : 0);
    const part = a.lien === b.lien ? d * a[c] / (a[c] + b[c]) : a.lien ? Math.min(a[c], d) : d - Math.min(b[c], d); const va = Math.min(Math.max(part, bas(a)), d - bas(b)); a[c] = Math.min(a[c], va); b[c] = Math.min(b[c], d - va);
  }
  return new Map(z.map((q) => [q.code, q]));
}
