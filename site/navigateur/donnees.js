// Le tableau complet « qui parle de qui » : un seul fichier, demandé quand on choisit un pays. Chaque colonne se trie.
const { $, demander, formes, html, l, nomPays, pays, poser, t } = globalThis.outils195;
const forme = $('[data-matrice]'); const place = $('[data-table]', forme); let lignes = []; let tri = [2, -1]; let regarde;
const collation = new Intl.Collator(l);

function dessiner() {
  const [k, s] = tri; const ordre = [...lignes].sort((a, b) => s * (k ? a[k] - b[k] : collation.compare(a[0], b[0])));
  const tetes = [t('donnees.colonnes.regarde_par'), t('donnees.colonnes.medias'), t('donnees.colonnes.part'), t('donnees.colonnes.articles')];
  poser(place, html`<div class="tableau" tabindex="0" role="region" aria-label="${t('donnees.qui.parle_de', formes(regarde))}"><table><caption>${t('donnees.qui.parle_de', formes(regarde))}</caption><thead><tr>${tetes.map((n, i) => html`<th scope="col" aria-sort="${i === k ? (s > 0 ? 'ascending' : 'descending') : 'none'}"><button type="button" data-tri="${i}" title="${t('donnees.trier', { colonne: n })}">${n}</button></th>`)}</tr></thead>
<tbody>${ordre.map(([nom, m, p, a]) => html`<tr><th scope="row">${nom}</th><td>${t.n(m)}</td><td>${t.part(p)}</td><td>${t.n(a)}</td></tr>`)}</tbody></table></div>`);
}
forme.addEventListener('submit', (e) => e.preventDefault());
forme.addEventListener('change', async (e) => {
  if (!pays.has(e.target.value)) return;
  regarde = e.target.value;
  try { const x = await demander(forme.dataset.matrice); lignes = (x.parts[regarde] ?? []).map(([i, p, a]) => [nomPays(x.codes[i]), x.medias[i], p / 1e6, a]); dessiner(); } catch { poser(place, html`<p>${t('erreurs.imprevu')}</p>`); }
});
place.addEventListener('click', (e) => { const b = e.target.closest('[data-tri]'); if (!b) return; const k = Number(b.dataset.tri); tri = [k, tri[0] === k ? -tri[1] : k ? -1 : 1]; dessiner(); $(`[data-tri="${k}"]`, place).focus(); });
