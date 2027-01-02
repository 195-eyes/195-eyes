// Les morceaux de page que la construction ET le navigateur dessinent. Ils reçoivent des données et rendent du html`…`.
// Les attributs « data- » sont le contrat avec site/navigateur/ : une autre peau les garde et change tout le reste.
import { html } from '../commun/echapper.js';
import { sens } from '../commun/mots.js';
import { ecrire } from '../commun/silence.js';

// En français, « : », « ? », « ! », « ; », « % » et les guillemets ne partent jamais seuls à la ligne.
const coller = (s, l) => (l === 'fr' ? s.replace(/ ([:;?!»%])/g, '\u00a0$1').replace(/« /g, '«\u00a0') : s);
const marquer = (xs, l) => xs.map(([s, m]) => (m ? html`<mark>${coller(s, l)}</mark>` : coller(s, l)));

// Une date écrite en temps universel ; la base la remet à l'heure de l'appareil. `data-heure` dit laquelle des trois façons d'écrire.
export const moment = (h, t, sorte = 'moment') => html`<time datetime="${h}" data-heure="${sorte}">${t[sorte](h, 'UTC')}</time>`;
export const dateHeure = (h, t) => ({ date: moment(h, t, 'date'), heure: moment(h, t, 'heure') });

// Un œil : 0 fermé, 1 à 4 de plus en plus ouvert ; « vide » : la place d'un pays dont nous ne lisons aucun journal.
export const oeil = (etat, part = 0) => {
  const n = etat === 'vide' || etat === 'echec' ? 'v' : etat === 'ouvert' ? 1 + Math.min(3, Math.floor(part * 4)) : etat === 'moi' ? 'm' : 0;
  return html`<svg class="oeil o${n}" viewBox="0 0 48 32" aria-hidden="true"><use href="#o${n}"/></svg>`;
};

// Le mur est une vraie liste : chaque œil a son nom et ce qu'il veut dire (`dit`). `u` : où mène un œil ouvert.
export const mur = (yeux, t, u = null) => html`<ul class="mur" data-mur>${yeux.map((y) => {
  const dedans = html`${oeil(y.etat, y.part)}<span>${y.nom}</span>${y.dit && html`<span class="cache">${y.dit}</span>`}`;
  return html`<li data-etat="${y.etat}" data-pays="${y.code}"${y.dit && html` title="${y.dit}"`}>${y.etat === 'ouvert' && u ? html`<a href="${u(y)}">${dedans}</a>` : html`<div>${dedans}</div>`}</li>`;
})}</ul>`;

// Le nom du propriétaire garde son sens de lecture à lui, au milieu d'une phrase arabe.
export const proprio = (nom, t) => { const [a, b] = t('commun.titre.proprio', { nom: '\u0000' }).split('\u0000'); return html`${a}<bdi>${nom}</bdi>${b ?? ''}`; };
export const droit = (r) => r.texte.map((s) => html`<p lang="${r.l}" dir="auto">${s}</p>`);
const repondu = (x, t) => x.reponse && html`<details class="droit"><summary>${t('commun.titre.reponse')}</summary>${x.reponse.map(droit)}</details>`;
// À qui est ce média. Dans la preuve, le pays est celui de la ligne : il ne se répète pas.
const marque = (x, t, pays = null) => html`${x.etat && html` <span class="etat">${t('commun.titre.etat')}${pays && ` (${pays})`}</span>`}${x.proprio && html` <span class="etat">${proprio(x.proprio, t)}</span>`}`;
export function titre(x, t) {
  const l = t.l; const grand = x.t ? marquer(x.mots.t, l) : marquer(x.mots.o, x.l);
  return html`<article class="titre" data-titre="${x.id}"${x.silence && html` hidden data-silence="${ecrire(x.silence)}"`}>
<p class="qui"><b data-p>${x.pays}</b> <bdi data-m>${x.m}</bdi>${marque(x, t, x.etat)} ${moment(x.h, t)}</p>
<h3><a href="${x.u}" target="_blank" rel="noopener nofollow" data-lien${x.t ? html` data-t` : html` data-o lang="${x.l}"`}>${grand}</a></h3>
${x.t && html`<p class="origine" lang="${x.l}" dir="${sens(x.l)}" data-o>${marquer(x.mots.o, x.l)}</p>`}
${repondu(x, t)}
${x.reprises > 1 && html`<p class="reprise">${t('commun.titre.reprises', { n: x.reprises })}</p>`}
<p class="gestes">${x.ut && html`<a href="${x.ut}" target="_blank" rel="noopener nofollow">${t('commun.titre.lire_traduit')}</a>`}<button type="button" data-copier class="si-js">${t('commun.titre.copier')}</button><button type="button" data-signaler class="si-js">${t('commun.pied.signaler')}</button></p>
</article>`;
}
export const auto = (xs, t) => xs.some((x) => x.t) && html`<p class="note">${t('commun.titre.automatique')}</p>`;
export const titres = (xs, t) => html`<div class="titres">${xs.map((x) => titre(x, t))}</div>${auto(xs, t)}`;

export const suivre = (sorte, code, t) => { const non = t(`suivre.suivre_${sorte}`); return html`<button type="button" class="si-js suivre" data-suivre="${sorte}:${code}" data-non="${non}" data-oui="${t(`suivre.arreter_${sorte}`)}">${non}</button>`; };

// La preuve : tous les articles des médias reconnus d'un pays, puis le compte des autres.
export function preuve({ liste, autres }, t) {
  return html`<h3>${t('aujourdhui.preuve.titre')}</h3><ul class="preuve">${liste.map((x) => html`<li${x.silence && html` hidden data-silence="${ecrire(x.silence)}"`}><a href="${x.u}" target="_blank" rel="noopener nofollow"${x.o && html` lang="${x.l}" dir="${sens(x.l)}"`}>${x.o || t('aujourdhui.preuve.sans_titre')}</a> <span><bdi>${x.m}</bdi>, ${moment(x.h, t)}</span>${marque(x, t)}${repondu(x, t)}</li>`)}</ul>
${autres?.articles > 0 && html`<p>${t('aujourdhui.preuve.autres', { n: autres.articles, autres_medias: t('commun.nombres.autres_medias', { n: autres.medias }) })}</p>`}`;
}

// La réponse à un sujet. `muets` : combien de pays dont nous ne lisons aucun journal.
export function reponse(r, t, { muets = 0 } = {}) {
  return html`<section class="reponse" aria-labelledby="reponse-nom"><h2 id="reponse-nom" tabindex="-1">${r.nom}</h2>
<p class="gros">${t(`sujets.compte${r.auMoins ? '_moins' : ''}`, { n: r.n, lus: r.lus })}</p>
<p>${t.h('sujets.depuis', { ...dateHeure(r.depuis, t), ...r.formes2 })}</p><p>${suivre('sujet', r.code, t)}</p>
${r.titres.length > 0 && html`<h3>${t('sujets.titres')}</h3>${titres(r.titres, t)}`}
<details><summary>${t('sujets.qui')}</summary><ul class="colonnes">${r.pays.map((p) => html`<li>${p.nom} <span class="note">${t('commun.nombres.articles', { n: p.articles })}</span></li>`)}</ul></details>
${muets > 0 && html`<p class="note">${t('sujets.non_lus', { n: muets })}</p>`}</section>`;
}
