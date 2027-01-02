// LA GOUACHE DE NUIT. Tout ce qui se voit est dans ce dossier ; le reste de site/ n'en sait rien.
// Pour changer de design : écrire un autre dossier qui exporte le même objet `peau`, et le nommer dans site/construire.mjs.
//   corps(vue, t)  le contenu de <body> pour une page ; `vue` vient de site/pages/, déjà traduite et triée
//   css, polices   les fichiers communs ; `policesDe(l)` : celles qu'une page de cette langue peut demander, `precharger(l)` : tout de suite
//   navigateur     les modules que le navigateur reçoit : `morceaux.js` (mêmes dessins qu'ici) et `mur.js` (les yeux peints)
//   images         les peintures ; `peintes` : celles que le code demande ; `pesee(page)` : ce qu'une page charge d'abord, puis après
//   image          l'image du jour, chargée au premier appui
//   icones         les icônes ; `partage` : l'image de partage
// Le contrat avec site/navigateur/ tient dans des attributs. Dans la page : data-onglet, data-mon-pays, data-choisir, data-depart,
// data-langue, data-suivre, data-suivis, data-image, data-arret, data-preuve, data-de, data-heure, data-tu, data-hors-ligne, data-copie, data-retard, data-devine, data-mur,
// data-vers-vous, data-ligne, data-remplacer, data-cherche, data-propositions, data-reponse, data-repos, data-choix, data-matrice, data-table,
// data-copier-texte. Dans un titre : data-titre, data-p, data-m, data-o, data-t, data-lien, data-copier, data-signaler, data-silence.
// `v.tot` : un petit script à poser juste après chaque bloc du haut qui écrit une heure ou le pays, `v.suite` : un autre, après chaque
// groupe de titres visible. Sans eux, les heures changeraient sous les yeux du lecteur, et des lignes bougeraient. Classes posées sur <html> : `js`, `arret` (yeux immobiles), `attend` (le contenu attend la base, à cacher).
// Aucun style dans une balise : la politique de contenu le refuse. `.si-js` : ce qui n'a de sens qu'avec JavaScript.
import { html } from '../commun/echapper.js';
import { isoler } from '../commun/mots.js';
import { ecrire } from '../commun/silence.js';
import { auto, dateHeure, droit, marque, moment, mur, reponse, suivre, titre, titres, visage } from './morceaux.js';

const dessins = html`<svg class="dessins" aria-hidden="true"><defs>
<symbol id="ouvert" viewBox="0 0 24 24"><path class="touche" d="M.5 13C3.5 6.5 8 4.2 12.5 4.2 17.5 4.2 21 7.5 23.5 12.5 20.5 18 16.5 20 12 20 7.5 20 3 17.5 .5 13Z"/><path fill="#efe9da" stroke="#1d262e" stroke-width=".9" d="M2.5 13C7 7.8 17 7.6 21.5 12.6 17.5 18.2 7 18.2 2.5 13Z"/><circle cx="12" cy="12.9" r="3.9" fill="#1a2027"/></symbol>
<symbol id="ferme" viewBox="0 0 24 24"><path class="touche" d="M.5 13C3.5 7 8 5 12.5 5 17.5 5 21 8 23.5 12.5 20.5 17.5 16.5 19 12 19 7.5 19 3 17 .5 13Z"/><path class="cil" fill="none" stroke-width="1.4" stroke-linecap="round" d="M3 13.5C8 17.2 16 17.2 21 13.2"/></symbol>
<symbol id="vide" viewBox="0 0 24 24"><path class="touche" stroke-width=".8" d="M1.5 13C4.5 7.5 8 6 12.5 6 17 6 20 8.5 22.5 12.5 20 17 16.5 18.5 12 18.5 7.5 18.5 4 16.5 1.5 13Z"/></symbol>
<symbol id="touche" viewBox="0 0 24 24"><path fill="currentColor" d="M1.5 12.5C4 7.5 8.5 6 12.5 6.2 17.5 6.4 20.5 9 22.8 12.3 20 16.5 16.5 18 12 18 7.5 18 4 16.3 1.5 12.5Z"/></symbol>
</defs></svg>`;
const dessin = (id) => html`<svg class="s s-${id}" aria-hidden="true"><use href="#${id}"/></svg>`;
const soleil = html`<svg class="soleil" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.6" fill="currentColor"/><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M12 2.5V4.5M12 19.5V21.5M2.5 12H4.5M19.5 12H21.5M5.3 5.3L6.7 6.7M17.3 17.3L18.7 18.7M5.3 18.7L6.7 17.3M17.3 6.7L18.7 5.3"/></svg><svg class="lune" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M20.5 14.8A9 9 0 1 1 9.2 3.5 7.2 7.2 0 0 0 20.5 14.8Z"/></svg>`;

const nLangue = (v) => v.langues.find((x) => x.l === v.l).nom;
const tete = (v, t) => html`<a class="passer" href="#contenu">${t('commun.boutons.aller_contenu')}</a>
<header class="tete"><a class="logo" href="${v.onglets[0].u}" data-onglet="aujourdhui"><bdi dir="ltr">${t.brut('commun.nom')}</bdi></a>
<nav class="onglets" aria-label="${t('commun.nom')}"><ul>${v.onglets.map((o) => html`<li><a href="${o.u}" data-onglet="${o.cle}"${o.ici && html` aria-current="page"`}>${o.nom}</a></li>`)}</ul></nav>
<div class="reglages"><a class="mon-pays" href="${v.onglets[4].u}" data-choisir>${v.moi && html`<span data-votre>${t('commun.choix.pays_affiche')}</span>`} <b data-mon-pays>${v.moi ? v.f.nom : t('commun.choix.chercher_pays')}</b></a>
<details class="langues"><summary><span class="cache">${t('commun.choix.changer_langue')}</span> ${nLangue(v)}</summary><ul>${v.langues.map((x) => html`<li><a href="${x.u}" hreflang="${x.l}" lang="${x.l}" dir="${x.sens}" data-langue="${x.l}"${x.l === v.l && html` aria-current="true"`}>${x.nom}</a></li>`)}</ul></details><button type="button" class="si-js mode" data-mode aria-pressed="false" aria-label="${t('commun.boutons.mode_clair')}" title="${t('commun.boutons.mode_clair')}">${soleil}</button></div></header>`;

// Sur téléphone : trois pages sous le pouce, et tout le reste dans le menu. Il s'ouvre sans script.
const trait = (d) => html`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const SIGNES = [html`<path d="M2.5 12.5C6.5 6.5 17.5 6.5 21.5 12.5 17.5 18 6.5 18 2.5 12.5Z"/><circle cx="12" cy="12.3" r="2.8" fill="currentColor"/>`, html`<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/>`, html`<rect x="3" y="5" width="7.5" height="14" rx="1"/><rect x="13.5" y="5" width="7.5" height="14" rx="1"/>`].map(trait);
const onglet = (o, signe) => html`<a href="${o.u}" data-onglet="${o.cle}"${o.ici && html` aria-current="page"`}>${signe}<span>${o.nom}</span></a>`;
const barre = (v, t) => html`<nav class="barre" aria-label="${t('commun.boutons.menu_court')}">${v.onglets.slice(0, 3).map((o, i) => onglet(o, SIGNES[i]))}<button type="button" popovertarget="menu"${v.onglets.slice(3).some((o) => o.ici) && html` class="ici"`}>${trait(html`<path d="M4 7H20M4 12H20M4 17H20"/>`)}<span>${t('commun.boutons.menu_court')}</span></button></nav>
<div id="menu" popover><nav aria-label="${t('commun.nom')}">${v.onglets.map((o) => onglet(o))}</nav><button type="button" class="si-js mode nomme" data-mode>${soleil}<span class="vers-clair">${t('commun.boutons.mode_clair')}</span><span class="vers-sombre">${t('commun.boutons.mode_sombre')}</span></button><button type="button" class="fermer" popovertarget="menu" popovertargetaction="hide">${t('commun.boutons.fermer')}</button></div>`;

const pied = (v, t) => html`<footer class="pied"><p class="slogan">${t('commun.slogan')}</p><ul>${v.pied.slice(1).map((p) => html`<li><a href="${p.u}">${p.nom}</a></li>`)}<li><a href="mailto:contact@195-eyes.com?subject=${encodeURIComponent(t('erreurs.signaler.objet', { page: v.titre }))}&amp;body=${encodeURIComponent(t('erreurs.signaler.corps_page', { adresse: v.canonique, date: t.date(v.heure, 'UTC'), heure: t.heure(v.heure, 'UTC') }))}">${t('commun.pied.signaler')}</a></li></ul>
<button type="button" class="si-js" data-arret data-non="${t('commun.boutons.arreter')}" data-oui="${t('commun.boutons.relancer')}">${t('commun.boutons.arreter')}</button></footer>`;

// Au bas de ce qu'on lit : ses choix, et le flux de la page.
const garder = (v, t) => html`<p class="garder">${v.genre !== 'choix' && html`<a href="${v.pied[0].u}">${v.pied[0].nom}</a>`}${v.flux && html`<a href="${v.flux}" type="application/rss+xml">${t('suivre.flux.titre')}</a>`}</p>`;

const entete = (nom, phrase, reste) => html`<header class="entete"><h1>${isoler(nom)}</h1>${phrase && html`<p>${isoler(phrase)}</p>`}${reste}</header>`;
const note = (s) => html`<p class="note">${s}</p>`;
// Un événement est représenté par un titre : s'il doit se taire, tout le bloc se tait avec lui, et sans script il reste caché.
const tu = (x) => x.silence && html` hidden data-silence="${ecrire(x.silence)}"`;
const etat = (t, k) => html`<p>${t(`commun.etats.${k}`)} ${t.a(`commun.etats.${k}_detail`) && t(`commun.etats.${k}_detail`)}</p>`;
// Un silence encore à venir a déjà sa phrase, cachée : elle se montre à l'heure, avant le premier affichage.
const prevu = (v, t) => v.silencePrevu && html`<p class="note" data-prevu="${ecrire([v.silencePrevu])}" hidden>${t('commun.etats.silence_titres', { date: t.date(v.silencePrevu[1], 'Europe/Paris'), heure: t.heure(v.silencePrevu[1], 'Europe/Paris') })} ${t('commun.etats.silence_detail')}</p>`;
const silence = (v, t) => html`<p class="note" data-tu="${v.silence ?? ''}"${v.silenceEntier && html` data-entier`}${!v.silence && html` hidden`}>${v.silence && html`${t(v.silenceEntier ? 'commun.etats.silence' : 'commun.etats.silence_titres', { date: t.date(v.silence, 'Europe/Paris'), heure: t.heure(v.silence, 'Europe/Paris') })} ${t('commun.etats.silence_detail')}`}</p>`;
const maj = (v, t) => html`<p class="maj"><span>${t.h('commun.maj.date', dateHeure(v.heure, t))}.</span>${!v.sommeil && html` <span>${t.h('commun.maj.prochaine', { heure: moment(v.prochaine, t, 'heure') })}</span>`}</p>
${v.sommeil && note(t('commun.etats.sommeil'))}
${v.heureVue && note(t.h('commun.etats.pays_ancien', dateHeure(v.heureVue, t)))}
${['gdelt', 'flux', 'traduction'].map((s) => ['absent', 'partiel'].includes(v.sources[s]) && note(t(`commun.etats.${s}_${v.sources[s]}`)))}${silence(v, t)}${prevu(v, t)}${!v.sommeil && html`<p class="note" data-retard="${v.prochaine}" hidden>${t.h('commun.etats.page_ancienne', dateHeure(v.heure, t))}</p>`}<p class="note" data-hors-ligne hidden>${t.h('commun.etats.hors_ligne', dateHeure(v.heure, t))}</p><p class="note" data-copie hidden>${t.h('commun.etats.copie', dateHeure(v.heure, t))}</p>${v.tot}`;

const REGIONS = [['AM', 'eau'], ['EU', 'fumee'], ['AF', 'ocre'], ['AS', 'mauve'], ['OC', 'sauge']];
const regions = (t) => html`<ul class="regions">${REGIONS.map(([k, c]) => html`<li class="t-${c}">${dessin('touche')} ${t(`commun.regions.${k}`)}</li>`)}</ul>`;
const legende = (t, f) => html`<div class="legende"><ul>${['ouvert', 'ferme', 'vide'].map((e) => html`<li>${dessin(e)} ${t(`aujourdhui.mur.${e}`, f)}</li>`)}</ul>${regions(t)}<p class="note glisse">${t('aujourdhui.mur.glisser')}</p></div>`;
// Le nombre en grand, puis ce que tous les yeux regardent : le nom du pays.
const compter = (s, f) => {
  const m = s.match(/^(\D*?)([\d٠-٩]+(?:[.,٬٫\u202f\u00a0][\d٠-٩]+)*)(.*)$/s); const reste = m ? m[3] : s;
  const nom = Object.values(f).filter((x) => typeof x === 'string' && x.length > 2 && reste.includes(x)).sort((a, b) => b.length - a.length)[0]; const [a, b] = nom ? reste.split(nom) : [reste, ''];
  return html`${m && html`${m[1]}<b>${m[2]}</b>`}${a}${nom && html`<span class="regarde">${nom}</span>`}${b}`;
};
// Une page : le haut, le mur s'il y en a un, puis ce qui se lit, posé sur sa feuille.
const pose = (scene, haut, lecture) => ({ scene, haut, lecture });
const classement = (xs, t) => html`<ol class="classement">${xs.map((x) => html`<li><a href="${x.u}">${x.nom}</a> <span class="note">${t(x.unite ?? 'commun.nombres.pays', { n: x.n })}</span></li>`)}</ol>`;
const table = (nom, tetes, lignes) => html`<div class="tableau" tabindex="0" role="region" aria-label="${nom}"><table><caption>${nom}</caption><thead><tr>${tetes.map((x) => html`<th scope="col">${x}</th>`)}</tr></thead><tbody>${lignes.map(([a, ...r]) => html`<tr><th scope="row">${a}</th>${r.map((x) => html`<td>${x}</td>`)}</tr>`)}</tbody></table></div>`;
const ecarts = (xs) => html`<ul class="change">${xs.map((x) => html`<li>${x.u ? html`<a href="${x.u}">${x.phrase}</a>` : x.phrase} ${x.sujet} ${x.preuve && html`<span class="note">${x.preuve}</span>`}</li>`)}</ul>`;
const ailleurs = (c, t) => c.ailleurs.length > 0 && html`<section><h2>${t('aujourdhui.vide_ou')}</h2>${classement(c.ailleurs, t)}</section>`;
const partager = (t) => html`<button type="button" class="si-js" data-image="carre">${t('partage.image')} (${t('partage.format_carre')})</button><button type="button" class="si-js" data-image="haut">${t('partage.image')} (${t('partage.format_haut')})</button>`;

function aujourdhui(v, t) {
  const c = v.corps; const { f } = v;
  if (c.attente) return pose('', entete(f.nom, null, html`${etat(t, 'verification')}${maj(v, t)}`), ailleurs(c, t));
  return pose('foule', html`<header class="entete compte"><h1>${compter(c.compte, f)}</h1>${c.n ? html`<p>${t('aujourdhui.sur_lus', { lus: v.nLus })}</p>` : html`<p>${t('aujourdhui.vide_detail', f)}</p>`}<p class="note si-js" data-devine hidden>${t('commun.choix.devine')}</p>${c.enCours && note(t('commun.etats.en_cours'))}${maj(v, t)}</header>
${mur(c.mur, t, { u: (y) => `#${y.code}`, nommes: [...new Set(c.cinq.map((x) => x.de))] })}${legende(t, f)}`, html`<div class="debut">${c.intro.length > 0 && html`<p>${c.intro.join(' ')}</p>`}<p class="gestes">${suivre('pays', v.code, t)}${c.image && html`<span class="gestes" data-phrase="${c.image}">${partager(t)}</span>`}</p></div>
<section class="suivis si-js" data-suivis hidden><h2>${t('aujourdhui.suivis')}</h2><ul></ul></section>
${c.cinq.length > 0 && html`<section><h2>${c.cinq.some((x) => x.silence) ? t('aujourdhui.titres') : c.cinq.length === 5 ? t('aujourdhui.cinq') : t('aujourdhui.moins_de_cinq', { n: c.cinq.length })}</h2>${titres(c.cinq, t)}</section>${v.suite}`}
<section><h2>${t('aujourdhui.change.titre')}</h2>${c.change.length ? ecarts(c.change) : note(t(c.recul ? (c.enCours ? 'aujourdhui.change.en_cours' : 'aujourdhui.change.rien') : 'aujourdhui.change.attente'))}</section>
${c.parlent.length > 0 && html`<section class="parlent"><h2>${t('donnees.qui.parle_de', f)}</h2>${note(t('aujourdhui.tri'))}${c.parlent.map((p) => html`<details name="pays"><summary>${p.nom} <span class="note">${p.articles}</span></summary><div id="${p.code}" data-de="${p.nom}"><h3>${p.titre}</h3><p>${p.compte}</p>${p.raison ? !v.sommeil && note(p.raison) : titres(p.titres, t)}${p.preuve && html`<p><button type="button" class="si-js" data-preuve="${p.preuve}">${t('commun.boutons.preuve')}</button></p>`}</div></details>`)}</section>`}
${ailleurs(c, t)}
<section><h2>${t('aujourdhui.apart.titre')}</h2>${c.apart.n ? html`${note(t('aujourdhui.apart.compte', { n: c.apart.n }))}${titres(c.apart.titres, t)}${v.suite}` : note(t(c.apart.attente ? 'aujourdhui.apart.en_cours' : 'aujourdhui.apart.vide'))}</section>
<p class="fin">${t('aujourdhui.fin')}</p>`);
}
const choisir = (v, t) => html`<p class="gestes"><a class="bouton plein" href="${v.onglets[4].u}" data-choisir data-depart>${t('commun.choix.chercher_pays')}</a></p>`;
const accueil = (v, t) => { const c = v.corps; const ou = new Map(c.pays.map((p) => [p.code, p.u])); return pose('foule', html`${entete(t('commun.slogan'), v.description, html`${choisir(v, t)}${maj(v, t)}`)}
${mur(c.mur, t, { u: (y) => ou.get(y.code) })}<div class="legende">${regions(t)}<p class="note glisse">${t('aujourdhui.mur.glisser')}</p></div>`, html`<section><h2>${t('aujourdhui.vide_ou')}</h2>${classement(c.regardes, t)}${c.enCours && note(t('commun.etats.en_cours'))}</section>
${jour(c, t)}
<section><h2>${t('pays.liste')}</h2><ul class="colonnes">${c.pays.map((p) => html`<li><a href="${p.u}">${p.nom}</a></li>`)}</ul></section>`); };

const jour = (c, t) => c.sujets.length > 0 && html`<section><h2>${t('sujets.du_jour')}</h2>${classement(c.sujets, t)}</section>`;
const nonLus = (c, t) => c.muets.length > 0 && html`<details><summary>${t('sujets.non_lus', { n: c.muets.length })}</summary><p>${c.muets.map((m) => m.nom).join(t.l === 'ar' ? '، ' : ', ')}</p></details>`;
// Le mur attend la question : avant elle, un œil fermé dirait « rien trouvé » alors que rien n'a été cherché.
const sujets = (v, t) => pose('foule', html`${entete(v.onglets[1].nom, v.onglets[1].phrase, html`<p class="premier"${!v.corps.premier && html` hidden`}>${v.corps.premier && html`<a href="${v.corps.premier.u}">${v.corps.premier.nom}</a> <span class="note">${t('commun.nombres.pays', { n: v.corps.premier.n })}</span>`}</p>${maj(v, t)}`)}<form class="cherche si-js" role="search" data-cherche><label for="q">${t('sujets.question')}</label><input id="q" type="search" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="60" placeholder="${t('sujets.exemple')}" aria-describedby="q-aide"><p id="q-aide" class="note">${t('sujets.langues')}</p><ul data-propositions></ul></form><noscript><p>${t('commun.etats.sans_js')}</p></noscript><div data-repos${!v.corps.premier && html` hidden`}>${mur(v.corps.premier ? v.corps.premier.mur : v.corps.mur, t)}</div>`, html`<div data-reponse aria-live="polite" data-muets="${v.corps.muets.length}"></div>${jour(v.corps, t)}${nonLus(v.corps, t)}`);
const sujet = (v, t) => pose('foule', html`${entete(v.titre, null, maj(v, t))}${mur(v.corps.mur, t)}`, html`${reponse(v.corps.reponse, t)}${v.suite}${nonLus(v.corps, t)}${jour(v.corps, t)}`);

const comparer = (v, t) => pose(v.corps.evenements.length && !v.corps.evenements[0].tete.silence ? 'rang' : '', html`${entete(v.onglets[2].nom, v.onglets[2].phrase, maj(v, t))}${v.corps.evenements.length > 0 && rang(v.corps.evenements[0].lignes.map((x) => ({ code: x.de, nom: x.pays, etat: 'ouvert', part: .5, u: `#${v.corps.evenements[0].code}-${x.de}` })), t, v.corps.evenements[0].tete)}`, html`${v.corps.evenements.length === 0 && !v.sommeil && html`<p>${t('comparer.vide')} ${t('comparer.vide_detail')}</p>`}
${v.corps.evenements.map((e) => html`<section class="evenement" id="${e.code}"${tu(e.tete)}><h2 class="presse">${e.tete.t ?? e.tete.o}</h2><p>${e.intro}</p><ol class="sept">${e.lignes.map((x) => html`<li id="${e.code}-${x.de}" data-ligne="${x.pays}">${titre(x, t)}${e.autres.length > 0 && html`<button type="button" class="si-js" data-remplacer>${t('comparer.remplacer')}</button>`}</li>`)}</ol>${v.suite}${auto([...e.lignes, ...e.autres], t)}
${e.autres.length > 0 && html`<details><summary>${t('comparer.remplacer_par')}</summary><ul class="autres">${e.autres.map((x) => html`<li data-ligne="${x.pays}">${titre(x, t)}</li>`)}</ul></details>`}</section>`)}
${note(t('comparer.note'))}<section><h2>${t('comparer.choix')}</h2><p>${t('comparer.choix_detail')}</p></section>`);

function inapercu(v, t) {
  const c = v.corps; const { f } = v;
  if (c.monde) return pose(c.liste.length && !c.liste[0].tete.silence ? 'rang' : '', html`${entete(v.onglets[3].nom, v.onglets[3].phrase, html`${choisir(v, t)}${maj(v, t)}`)}${c.liste.length > 0 && rang(c.liste[0].sept.map((m) => ({ ...m, etat: 'ferme', part: 0 })), t, c.liste[0].tete)}`, html`<p>${t('inapercu.rien_detail')}</p>${c.liste.length === 0 && c.pasCherche && note(t('inapercu.pas_cherche_detail'))}
${c.liste.map((e) => html`<section${tu(e.tete)}><h2 class="presse">${e.tete.t ?? e.tete.o}</h2><p class="gros">${e.compte}</p>${titres([e.tete], t)}${v.suite}<details><summary>${t('inapercu.manque', { n: e.manque.length })}</summary><ul class="colonnes">${e.manque.map((m) => html`<li><a href="${m.u}">${m.nom}</a></li>`)}</ul></details></section>`)}${note(t('inapercu.note'))}
<section><h2>${t('pays.liste')}</h2><ul class="colonnes">${c.pays.map((p) => html`<li><a href="${p.u}">${p.nom}</a></li>`)}</ul></section>`);
  // « Le monde en parle. La presse française, presque pas » : seulement quand la page a de quoi le montrer.
  // Un titre qui se taira pour une élection n'a pas ses yeux en haut : les cacher après coup ferait bouger la page.
  const e0 = c.liste[0]; const yeux = e0 && !e0.tete.silence;
  return pose(yeux ? 'manque' : '', html`${e0 ? entete(t('inapercu.titre', f), null, maj(v, t)) : entete(v.onglets[3].nom, f.nom, maj(v, t))}${yeux && html`<div class="autour">${mur(c.mur, t, { scene: 'manque' })}</div>`}`, html`${c.attente ? etat(t, 'verification') : c.absent ? html`<p>${t('commun.etats.lecture_echouee_detail')}</p>` : c.peu ? html`<p>${c.peu.join(' ')}</p>` : c.attendent ? html`<p>${c.attendent}</p>` : c.liste.length === 0 ? html`<p>${t('inapercu.rien', f)} ${t('inapercu.rien_detail')}</p>` : html`${c.liste.map((e) => html`<section${tu(e.tete)}><h2 class="presse">${e.tete.t ?? e.tete.o}</h2><p class="gros">${e.compte}</p>${e.presse && html`<p>${e.presse}</p>`}<h3>${t('inapercu.rattraper')}</h3>${titres(e.titres, t)}${v.suite}</section>`)}${note(t('inapercu.note'))}`}`);
}

const barres = (c, t, fin) => {
  const xs = c.courbe; const haut = Math.max(...xs.map((n) => n ?? 0)); const max = haut || 1; const jours = xs.map((_, i) => new Date(Date.parse(fin) - (xs.length - 1 - i) * 864e5).toISOString());
  return html`<p>${c.legende}</p><svg class="courbe" viewBox="0 0 ${xs.length * 10} 60" role="img" aria-label="${c.legende}">${xs.map((n, i) => n !== null && html`<rect x="${i * 10 + 2}" y="${(56 - (n / max) * 54).toFixed(1)}" width="6" height="${((n / max) * 54 + 2).toFixed(1)}"/>`)}</svg><p class="bornes note" dir="ltr"><span dir="auto">${t.jour(jours[0])}</span><span dir="auto">${t.jour(fin)}</span>${haut > 0 && html`<span dir="auto">${t('pays.courbe_haut', { pays: t('commun.nombres.pays', { n: haut }) })}</span>`}</p><details><summary>${t('donnees.tableau')}</summary>${table(c.legende, [t('donnees.colonnes.jour'), t('commun.onglets.pays')], xs.map((n, i) => [t.jour(jours[i]), n === null ? t('pays.courbe_manque') : t.n(n)]))}</details>`;
};
const partages = (xs) => html`<ul class="partages">${xs.map((x) => html`<li>${visage(x.code, Math.sqrt((x.part ?? 0) / Math.max(1e-9, ...xs.map((y) => y.part ?? 0))), 'petit')} <a href="${x.u}">${x.nom}</a> <span class="note">${x.dit}</span></li>`)}</ul>`;
const liste = (v, t) => pose('foule', html`${entete(v.onglets[4].nom, v.onglets[4].phrase, html`<div class="legende">${regions(t)}</div>`)}${mur(v.corps.liste.map((p) => ({ code: p.code, nom: p.nom, etat: p.medias > 0 ? 'ouvert' : 'vide', part: .25, u: p.u })), t, { u: (y) => y.u })}`, html`${[false, true].map((k) => html`<section><h2>${t(k ? 'commun.choix.territoires' : 'commun.onglets.pays')}</h2><ul class="colonnes">${v.corps.liste.filter((p) => p.territoire === k).map((p) => html`<li><a href="${p.u}">${p.nom}</a> ${p.medias > 0 && html`<span class="note">${t('pays.medias_lus', { n: p.medias })}</span>`}</li>`)}</ul></section>`)}`);
const fiche = (v, t) => { const c = v.corps; return pose('seul', html`${mur([{ code: v.code, nom: v.page.nom, etat: c.medias ? 'ouvert' : c.echec ? 'echec' : 'vide', part: 0 }], t, { scene: 'seul' })}${entete(v.page.nom, c.medias, html`${!c.medias && etat(t, c.echec ? 'lecture_echouee' : 'aucun_journal')}${c.territoire && note(t('pays.territoire'))}<p class="gestes"><a class="bouton" href="${c.u}">${c.phrase}</a>${suivre('pays', v.code, t)} <span class="si-js"${c.medias && html` data-vers-vous="${v.code}"`}><button type="button" data-pays-choisi="${v.code}">${t('pays.choisir')}</button></span></p>${maj(v, t)}${c.intro.length > 0 && html`<p>${c.intro.join(' ')}</p>`}`)}`, html`${c.sujets.length > 0 && html`<section><h2>${t('pays.parle_aujourdhui')}</h2>${classement(c.sujets.map((x) => ({ ...x, unite: 'commun.nombres.articles' })), t)}</section>`}
${c.regarde.length > 0 && html`<section><h2>${t('pays.regarde')}</h2>${partages(c.regarde)}</section>`}
${c.attente ? etat(t, 'verification') : c.regardePar.length > 0 && html`<section><h2>${c.quiParle}</h2>${partages(c.regardePar)}</section>`}
${c.courbe.length > 0 && html`<section><h2>${t('pays.courbe')}</h2>${barres(c, t, v.heure)}</section>`}
${c.grands.length > 0 && html`<section><h2>${t('pays.medias')}</h2>${note(t('pays.medias_note'))}<ul class="colonnes">${c.grands.map((m) => html`<li><a href="https://${m.domaine}/" target="_blank" rel="noopener nofollow"><bdi>${m.nom}</bdi></a>${marque(m, t)}</li>`)}</ul></section>`}`); };

const donnees = (v, t) => { const c = v.corps; const max = c.regardes[0]?.n ?? 1; return pose(c.regardes.length > 1 ? 'rang' : '', html`${entete(v.onglets[5].nom, v.onglets[5].phrase, maj(v, t))}${rang(c.regardes.slice(0, 7).map((x) => ({ code: x.code, nom: x.nom, etat: 'ouvert', part: Math.sqrt(x.n / max), u: x.u })), t)}`, html`<section><h2>${t('donnees.qui.titre')}</h2><p>${t('donnees.qui.phrase')}</p>${note(t('donnees.part_note'))}
<form class="si-js" data-matrice="${c.matrice}"><label for="qui">${t('commun.choix.chercher_pays')}</label> <select id="qui"><option value=""></option>${c.regardes.map((x) => html`<option value="${x.code}">${x.nom}</option>`)}</select><div data-table></div></form>
${table(t('aujourdhui.vide_ou'), [t('donnees.colonnes.regarde'), t('commun.onglets.pays'), t('donnees.colonnes.medias')], c.regardes.slice(0, 40).map((x) => [html`${visage(x.code, Math.sqrt(x.n / max), 'petit')} <a href="${x.u}">${x.nom}</a>`, t.n(x.n), t.n(x.medias)]))}${note(t('donnees.oeil_note'))}${c.enCours && note(t('commun.etats.en_cours'))}</section>
<section><h2>${t('donnees.non_rendus.titre')}</h2><p>${t('donnees.non_rendus.phrase')}</p>${c.nonRendus.length ? html`<ul class="change">${c.nonRendus.map((x) => html`<li><a href="${x.u}">${x.phrase}</a></li>`)}</ul>` : note(t('donnees.non_rendus.vide'))}</section>
<section><h2>${t('donnees.monte.titre')}</h2><p>${t('donnees.monte.phrase')}</p>${c.monte.length ? ecarts(c.monte) : note(t(c.recul ? (c.enCours ? 'commun.etats.en_cours' : 'donnees.monte.vide') : 'aujourdhui.change.attente'))}</section>
<section><h2>${t('donnees.telecharger.titre')}</h2><p>${t('donnees.telecharger.phrase')} ${c.licence}</p><ul class="colonnes">${c.fichiers.slice(0, 31).map((x) => html`<li>${x.date} <a href="${x.csv}" download>CSV</a> <a href="${x.json}" download>JSON</a></li>`)}</ul>${note(t('donnees.telecharger.anciens'))}${c.citation && html`<p><button type="button" class="si-js" data-copier-texte="${c.citation}">${t('donnees.telecharger.citer')}</button></p>`}</section>
<section id="mode"><h2>${c.mode.titre}</h2><div class="texte">${c.mode.regles.map((s) => html`<p>${s}</p>`)}</div></section>`); };

const ecrite = (v, t) => pose('', entete(v.corps.nom), html`<div class="texte">${v.corps.blocs.map((b) => (b.titre ? html`<h2>${b.titre}</h2>` : b.liste ? html`<ul>${b.liste.map((x) => html`<li>${x}</li>`)}</ul>` : b.reponses ? b.reponses.map((r) => html`<blockquote><p class="note">${t.jour(r.du)}</p>${droit(r)}</blockquote>`) : b.code ? html`<pre tabindex="0"><code dir="ltr">${b.code}</code></pre>` : html`<p>${b.texte}</p>`))}</div>`);
const choix = (v, t) => { const c = v.corps; return pose('', entete(c.nom, c.intro, html`<p>${c.prive}</p>`), html`<noscript><p>${t('commun.etats.sans_js')}</p></noscript><div class="si-js" data-choix></div>
<section class="texte"><h2>${c.accueil.titre}</h2><ul>${['android_1', 'android_2', 'iphone_1', 'iphone_2'].map((k) => html`<li>${c.accueil[k]}</li>`)}</ul>${note(c.accueil.note)}<h2>${c.flux.titre}</h2><p>${c.flux.detail}</p></section>`); };
const perdue = (v, t) => pose('', entete(t('erreurs.introuvable'), t('erreurs.introuvable_detail')), html`<ul class="colonnes"><li><a href="${v.corps.accueil}" data-onglet="aujourdhui">${t('erreurs.aller_accueil')}</a></li><li><a href="${v.corps.sujets}">${t('commun.onglets.sujets')}</a></li><li><a href="${v.corps.pays}">${t('commun.onglets.pays')}</a></li></ul>`);

// La racine : les six langues, pour un robot ou un navigateur sans JavaScript. Les autres sont déjà partis vers leur page.
const racine = (v) => html`<main id="contenu"><header class="entete"><h1><bdi dir="ltr">195 Eyes</bdi></h1></header><ul class="racine">${v.portes.map((p) => html`<li lang="${p.l}" dir="${p.sens}"><a href="${p.u}" hreflang="${p.l}"><b>${p.nom}</b> ${p.slogan}</a></li>`)}</ul></main>`;

const PAGES = { aujourdhui: (v, t) => (v.corps.accueil ? accueil : aujourdhui)(v, t), sujets, sujet, comparer, inapercu, pays: (v, t) => (v.corps.fiche ? fiche : liste)(v, t), donnees, choix, 404: perdue };

const MAINS = [0, 1, 2, 3, 4, 5, 6, 7].map((n) => `main-${n}`);
const main = (v, t) => {
  const p = (PAGES[v.genre] ?? ecrite)(v, t);
  return html`<main id="contenu" class="${p.scene ? `avec-mur ${p.scene}` : 'sans-mur'} g-${v.genre}"><div class="haut">${v.fil.length > 2 && html`<nav class="fil"><ol>${v.fil.slice(1, -1).map((x) => html`<li><a href="${x.u}">${x.nom}</a></li>`)}</ol></nav>`}${p.haut}</div><div class="lecture">${p.lecture}${garder(v, t)}</div></main>`;
};

const rang = (ys, t, tete = {}) => ys.length > 1 && !tete.silence && html`<div class="autour">${mur(ys, t, { scene: 'rang', u: (y) => y.u })}</div>`;
export const peau = {
  dossier: new URL('./', import.meta.url),
  css: 'peau.css',
  polices: ['yeux-latin-simple', 'yeux-latin-etendu', 'yeux-arabe-regular', 'yeux-arabe-semibold'],
  policesDe: (l) => (l === 'ar' ? ['yeux-arabe-regular', 'yeux-arabe-semibold'] : ['yeux-latin-simple', 'yeux-latin-etendu']),
  precharger: (l) => (l === 'ar' ? ['yeux-arabe-regular', 'yeux-arabe-semibold'] : ['yeux-latin-simple']),
  licences: ['MonaSans-OFL.txt', 'Plex-OFL.txt', 'flag-icons-MIT.txt'],
  images: ['gouache', ...MAINS, 'nuit-haut', 'nuit', 'nuit-haut-tel', 'nuit-tel', 'brume', 'brume-tel'],
  peintes: ['nuit', 'gouache', ...MAINS],
  // Ce qu'un premier écran demande, et ce qui vient quand on descend. Les yeux des marges, sur grand écran seulement, viennent encore après.
  pesee: (page) => {
    const mur = /data-mur="(?:foule|manque|rang)/.test(page); const petits = page.includes('class="visage petit"');
    return { avant: ['nuit-haut', ...(mur ? ['gouache'] : []), ...(page.includes('data-mur="seul"') ? ['main-0'] : [])], apres: ['nuit', ...(petits && !mur ? ['gouache'] : [])] };
  },
  image: 'image.js',
  icones: ['icone.svg', 'icone-192.png', 'icone-512.png'],
  partage: 'partage.png',
  couleur: '#2b333a',
  corps: (v, t) => v.genre === 'racine' ? racine(v) : html`${dessins}${tete(v, t)}${v.tot}${main(v, t)}${pied(v, t)}${barre(v, t)}`,
};
