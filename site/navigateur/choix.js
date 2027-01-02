// « Mes pays et mes sujets » : ce que ce navigateur garde, un lien pour l'emporter ailleurs, un code à scanner, et tout effacer.
import { accueillir as recevoir } from '../commun/choix.js';

const { $, FICHIERS, MAX, Q, charger, html, l, pays, poser, suivis, t } = globalThis.outils195;
const place = $('[data-choix]');
const enLien = ({ p, s }) => `${location.origin}${location.pathname}#p=${p.join('.')}&s=${s.join('.')}`;

async function accueillir() {
  const r = await recevoir(location.hash, suivis.lire(), { connu: (c) => pays.has(c), noms: suivis.noms, MAX, Q }); if (!r) return null;
  history.replaceState(null, '', location.pathname); suivis.garder(r.suivis);
  return t(`suivre.${r.dit}`);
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
    for (const s of ['localStorage', 'sessionStorage']) try { for (const k of Object.keys(window[s])) if (k.startsWith('195.')) window[s].removeItem(k); } catch { /* un navigateur qui refuse la réserve n'a rien gardé */ }
    document.documentElement.classList.remove('arret'); delete document.documentElement.dataset.mode;
    await caches?.delete('derniere-page').catch(() => {});
    for (const r of await navigator.serviceWorker?.getRegistrations?.() ?? []) await r.unregister();
    dessiner(t('suivre.efface'));
  }
});
const lire = async () => { const m = await accueillir(); if (m) dessiner(m); };
addEventListener('hashchange', lire); dessiner(); lire();
