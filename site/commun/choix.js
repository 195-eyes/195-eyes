// Le lien « Copier mes choix » vient d'un inconnu : seuls des codes connus passent, et ils s'ajoutent sans rien effacer.
// `x` : ce que l'appareil suit déjà ; `connu(code)` : ce pays existe-t-il ; `noms(codes)` : les noms des sujets, demandés au site.
export async function accueillir(hache, x, { connu, noms, MAX, Q }) {
  const h = new URLSearchParams(hache.slice(1)); if (!h.has('p') && !h.has('s')) return null;
  const codes = (k) => [...new Set((h.get(k) ?? '').slice(0, 400).split('.').filter(Boolean))];
  const demandes = { p: codes('p'), s: codes('s') }; const bons = demandes.p.filter(connu);
  const p = [...new Set([...x.p, ...bons])].slice(0, MAX);
  const nouveaux = demandes.s.filter((q) => Q.test(q) && !x.s.includes(q)); const place = nouveaux.slice(0, MAX - x.s.length);
  let sus = {}; if (place.length) try { sus = await noms(place); } catch { /* sans réseau, aucun sujet inconnu n'entre */ }
  const s = [...x.s, ...place.filter((q) => sus[q])];
  const recus = demandes.p.filter((c) => p.includes(c)).length + demandes.s.filter((q) => s.includes(q)).length;
  // « Aucun choix connu » et « trop de choix » ne sont pas la même chose.
  const plein = bons.some((c) => !p.includes(c)) || nouveaux.length > place.length;
  return { suivis: { ...x, p, s, noms: { ...x.noms, ...sus } }, dit: plein ? 'recus_plein' : recus === 0 ? 'recus_rien' : recus < demandes.p.length + demandes.s.length ? 'recus_partie' : 'recus' };
}
