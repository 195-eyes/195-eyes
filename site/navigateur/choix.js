// « Mes pays et mes sujets » : ce que ce navigateur garde, un lien pour l'emporter ailleurs, un code à scanner, et tout effacer.
const { $, FICHIERS, MAX, Q, charger, html, l, pays, poser, suivis, t } = globalThis.outils195;
const place = $('[data-choix]');
const enLien = ({ p, s }) => `${location.origin}${location.pathname}#p=${p.join('.')}&s=${s.join('.')}`;

// Le lien vient d'un inconnu : seuls des codes connus passent, vingt au plus, et ils s'ajoutent sans rien effacer.
async function accueillir() {
  const h = new URLSearchParams(location.hash.slice(1)); if (!h.has('p') && !h.has('s')) return null;
  history.replaceState(null, '', location.pathname);
  const codes = (k) => (h.get(k) ?? '').slice(0, 400).split('.');
  const x = suivis.lire(); const demandes = [...codes('p'), ...codes('s')].filter(Boolean);
  x.p = [...new Set([...x.p, ...codes('p').filter((c) => pays.has(c))])].slice(0, MAX);
  const nouveaux = [...new Set(codes('s').filter((q) => Q.test(q) && !x.s.includes(q)))].slice(0, MAX - x.s.length);
  let noms = {}; try { noms = await suivis.noms(nouveaux); } catch { /* sans réseau, aucun sujet inconnu n'entre */ }
  x.s.push(...nouveaux.filter((q) => noms[q])); Object.assign(x.noms, noms);
  suivis.garder(x);
  const recus = demandes.filter((c) => x.p.includes(c) || x.s.includes(c)).length;
  return t(recus === 0 ? 'suivre.recus_rien' : recus < demandes.length ? 'suivre.recus_partie' : 'suivre.recus');
}

async function dessiner(message) {
  const x = suivis.lire(); const vide = !x.p.length && !x.s.length;
  const ligne = (sorte, code, nom, u) => html`<li><a href="${u}">${nom}</a> <button type="button" data-oter="${sorte}:${code}">${t(`suivre.arreter_${sorte}`)}</button></li>`;
  poser(place, html`${message && html`<p role="status">${message}</p>`}${vide ? html`<p>${t('suivre.vide')}</p>` : html`
<section><h2>${t('suivre.mes_pays')}</h2><ul>${x.p.map((c) => ligne('pays', c, pays.get(c).nom, `/${l}/${pays.get(c).adresse}`))}</ul></section>
<section><h2>${t('suivre.mes_sujets')}</h2><ul>${x.s.map((q) => ligne('sujet', q, x.noms[q]?.[l] ?? q, `${FICHIERS.sujets_}#${q}`))}</ul></section>
<section><h2>${t('suivre.copier')}</h2><p>${t('suivre.copier_detail')}</p><p class="gestes"><button type="button" data-copier-choix>${t('suivre.copier')}</button></p><p>${t('suivre.code')}</p><div data-code></div></section>`}<p>${t('suivre.effacer_detail')}</p><p class="gestes"><button type="button" data-tout-effacer>${t('suivre.effacer')}</button></p>`);
  if (vide) return;
  const { coder } = await charger('qr'); const g = coder(enLien(x)); const n = g.length + 8;
  const d = g.map((r, y) => r.map((c, i) => (c ? `M${i + 4} ${y + 4}h1v1h-1z` : '')).join('')).join('');
  poser($('[data-code]'), html`<svg class="code" viewBox="0 0 ${n} ${n}" role="img" aria-label="${t('suivre.code')}" shape-rendering="crispEdges"><path d="${d}"/></svg>`);
}

place.addEventListener('click', async (e) => {
  const oter = e.target.closest('[data-oter]'); if (oter) { await suivis.basculer(...oter.dataset.oter.split(':')); dessiner(); }
  const copier = e.target.closest('[data-copier-choix]'); if (copier) { try { await navigator.clipboard.writeText(enLien(suivis.lire())); copier.textContent = t('suivre.copie'); } catch { copier.textContent = t('partage.echec_copie'); } }
  if (e.target.closest('[data-tout-effacer]')) {
    // Tout : les suivis, le pays, la langue, l'arrêt des animations, et la page gardée pour lire hors ligne.
    for (const s of [localStorage, sessionStorage]) for (const k of Object.keys(s)) if (k.startsWith('195.')) s.removeItem(k);
    document.documentElement.classList.remove('arret');
    await caches?.delete('derniere-page').catch(() => {});
    for (const r of await navigator.serviceWorker?.getRegistrations?.() ?? []) await r.unregister();
    dessiner(t('suivre.efface'));
  }
});
const lire = async () => { const m = await accueillir(); if (m) dessiner(m); };
addEventListener('hashchange', lire); dessiner(); lire();
