{
  // La racine choisit la langue et le pays avant le premier affichage, avec ce que dit l'appareil. Rien n'est envoyé.
  // Les robots restent ici : ils liraient sinon la page d'un seul pays à la place de la racine.
  const { a, z } = JSON.parse(document.getElementById('depart').textContent);
  const lire = (k) => { try { return localStorage.getItem(k); } catch { return null; } };
  const voulues = [lire('195.langue'), ...(navigator.languages ?? [navigator.language])].filter(Boolean);
  const l = voulues.map((x) => x.slice(0, 2).toLowerCase()).find((x) => a[x]) ?? 'en';
  let fuseau; try { fuseau = Intl.DateTimeFormat().resolvedOptions().timeZone; } catch {}
  const region = voulues.map((x) => x.split('-').find((y) => /^[A-Z]{2}$/.test(y))).find((x) => a[l][x]);
  const p = a[l][lire('195.pays')] ?? a[l][z[fuseau]] ?? a[l][region] ?? '';
  if (!/bot|crawl|spider|slurp|preview/i.test(navigator.userAgent)) location.replace(`/${encodeURIComponent(l)}/${encodeURIComponent(p)}`);
}
