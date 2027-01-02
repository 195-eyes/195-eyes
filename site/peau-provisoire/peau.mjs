// LA PEAU PROVISOIRE. Tout ce qui se voit est dans ce dossier ; le reste de site/ n'en sait rien.
// Pour changer de design : écrire un autre dossier qui exporte le même objet `peau`, et le nommer dans site/construire.mjs.
//   corps(vue, t)  le contenu de <body> pour une page ; `vue` vient de site/pages/, déjà traduite et triée
//   css, polices   les fichiers communs ; `policesDe(l)` : celles qu'une page de cette langue peut demander, `precharger(l)` : tout de suite
//   navigateur     les modules que le navigateur reçoit : `morceaux.js` (mêmes dessins qu'ici) et `mur.js` (la vie des yeux)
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
import { auto, dateHeure, droit, moment, mur, oeil, proprio, reponse, suivre, titre, titres } from './morceaux.js';

const dessins = html`<svg class="dessins" aria-hidden="true"><defs>
${[1, 2, 3, 4].map((n) => { const h = [3.5, 6, 8.5, 11][n - 1]; const d = `M3 17C12 ${17 - h * 1.35} 36 ${17 - h * 1.35} 45 17 36 ${17 + h * 1.35} 12 ${17 + h * 1.35} 3 17Z`; return html`<symbol id="o${n}" viewBox="0 0 48 32"><clipPath id="c${n}"><path d="${d}"/></clipPath><g class="paupiere"><path class="blanc" d="${d}"/><g clip-path="url(#c${n})"><g class="iris"><circle cx="24" cy="17" r="8.5"/><circle class="pupille" cx="24" cy="17" r="3.6"/></g></g><path class="trait" d="${d}"/></g></symbol>`; })}
<symbol id="o0" viewBox="0 0 48 32"><path class="trait" d="M4 14C13 23 35 23 44 14"/></symbol>
<symbol id="ov" viewBox="0 0 48 32"><circle class="creux" cx="24" cy="16" r="9"/></symbol>
<symbol id="om" viewBox="0 0 48 32"><circle class="moi" cx="24" cy="16" r="9"/></symbol>
</defs></svg>`;

const nLangue = (v) => v.langues.find((x) => x.l === v.l).nom;
const tete = (v, t) => html`<a class="passer" href="#contenu">${t('commun.boutons.aller_contenu')}</a>
<header class="tete"><a class="logo" href="${v.onglets[0].u}" data-onglet="aujourdhui"><svg viewBox="0 0 48 32" aria-hidden="true"><use href="#o3"/></svg><bdi dir="ltr">${t.brut('commun.nom')}</bdi></a>
<nav class="onglets" aria-label="${t('commun.nom')}"><ul>${v.onglets.map((o) => html`<li><a href="${o.u}" data-onglet="${o.cle}"${o.ici && html` aria-current="page"`}>${o.nom}</a></li>`)}</ul></nav>
<div class="reglages"><a class="bouton" href="${v.onglets[4].u}" data-choisir>${v.moi && html`<span data-votre>${t('commun.choix.votre_pays')}</span>`} <b data-mon-pays>${v.moi ? v.f.nom : t('commun.choix.chercher_pays')}</b></a>
<details class="langues"><summary aria-label="${t('commun.choix.changer_langue')} (${nLangue(v)})">${nLangue(v)}</summary><ul>${v.langues.map((x) => html`<li><a href="${x.u}" hreflang="${x.l}" lang="${x.l}" dir="${x.sens}" data-langue="${x.l}"${x.l === v.l && html` aria-current="true"`}>${x.nom}</a></li>`)}</ul></details></div></header>`;

const pied = (v, t) => html`<footer class="pied"><p class="slogan">${t('commun.slogan')}</p><ul>${v.pied.map((p) => html`<li><a href="${p.u}">${p.nom}</a></li>`)}<li><a href="mailto:contact@195-eyes.com?subject=${encodeURIComponent(t('erreurs.signaler.objet', { page: v.titre }))}&amp;body=${encodeURIComponent(t('erreurs.signaler.corps_page', { adresse: v.canonique, date: t.date(v.heure, 'UTC'), heure: t.heure(v.heure, 'UTC') }))}">${t('commun.pied.signaler')}</a></li>${v.flux && html`<li><a href="${v.flux}" type="application/rss+xml">${t('suivre.flux.titre')}</a></li>`}</ul>
<button type="button" class="si-js" data-arret data-non="${t('commun.boutons.arreter')}" data-oui="${t('commun.boutons.relancer')}">${t('commun.boutons.arreter')}</button></footer>`;

const entete = (nom, phrase, reste) => html`<header class="entete"><h1>${isoler(nom)}</h1>${phrase && html`<p>${isoler(phrase)}</p>`}${reste}</header>`;
const note = (s) => html`<p class="note">${s}</p>`;
// Un événement est représenté par un titre : s'il doit se taire, tout le bloc se tait avec lui, et sans script il reste caché.
const tu = (x) => x.silence && html` hidden data-silence="${ecrire(x.silence)}"`;
const etat = (t, k) => html`<p>${t(`commun.etats.${k}`)} ${t.a(`commun.etats.${k}_detail`) && t(`commun.etats.${k}_detail`)}</p>`;
const silence = (v, t) => html`<p class="note" data-tu="${v.silence ?? ''}"${v.silenceEntier && html` data-entier`}${!v.silence && html` hidden`}>${v.silence && html`${t(v.silenceEntier ? 'commun.etats.silence' : 'commun.etats.silence_titres', { date: t.date(v.silence, 'Europe/Paris'), heure: t.heure(v.silence, 'Europe/Paris') })} ${t('commun.etats.silence_detail')}`}</p>`;
const maj = (v, t) => html`<p class="maj">${t.h('commun.maj.date', dateHeure(v.heure, t))}.${!v.sommeil && html` ${t.h('commun.maj.prochaine', { heure: moment(v.prochaine, t, 'heure') })}`}</p>
${v.sommeil && note(t('commun.etats.sommeil'))}
${v.heureVue && note(t.h('commun.etats.pays_ancien', dateHeure(v.heureVue, t)))}
${['gdelt', 'flux', 'traduction'].map((s) => ['absent', 'partiel'].includes(v.sources[s]) && note(t(`commun.etats.${s}_${v.sources[s]}`)))}${silence(v, t)}${!v.sommeil && html`<p class="note" data-retard="${v.prochaine}" hidden>${t.h('commun.etats.page_ancienne', dateHeure(v.heure, t))}</p>`}<p class="note" data-hors-ligne hidden>${t.h('commun.etats.hors_ligne', dateHeure(v.heure, t))}</p><p class="note" data-copie hidden>${t.h('commun.etats.copie', dateHeure(v.heure, t))}</p>${v.tot}`;

const legende = (t, f) => html`<ul class="legende">${[['ouvert', 0.6], ['ferme', 0], ['vide', 0]].map(([e, p]) => html`<li>${oeil(e, p)} ${t(`aujourdhui.mur.${e}`, f)}</li>`)}</ul>`;
const classement = (xs, t) => html`<ol class="classement">${xs.map((x) => html`<li><a href="${x.u}">${x.nom}</a> <span class="note">${t(x.unite ?? 'commun.nombres.pays', { n: x.n })}</span></li>`)}</ol>`;
const table = (nom, tetes, lignes) => html`<div class="tableau" tabindex="0" role="region" aria-label="${nom}"><table><caption>${nom}</caption><thead><tr>${tetes.map((x) => html`<th scope="col">${x}</th>`)}</tr></thead><tbody>${lignes.map(([a, ...r]) => html`<tr><th scope="row">${a}</th>${r.map((x) => html`<td>${x}</td>`)}</tr>`)}</tbody></table></div>`;
const ecarts = (xs) => html`<ul class="change">${xs.map((x) => html`<li>${x.u ? html`<a href="${x.u}">${x.phrase}</a>` : x.phrase} ${x.sujet} <span class="note">${x.preuve}</span></li>`)}</ul>`;
const ailleurs = (c, t) => c.ailleurs.length > 0 && html`<section><h2>${t('aujourdhui.vide_ou')}</h2>${classement(c.ailleurs, t)}</section>`;
const partager = (t) => html`<button type="button" class="si-js" data-image="carre">${t('partage.image')} (${t('partage.format_carre')})</button><button type="button" class="si-js" data-image="haut">${t('partage.image')} (${t('partage.format_haut')})</button>`;

function aujourdhui(v, t) {
  const c = v.corps; const { f } = v;
  if (c.attente) return html`${entete(f.nom, null, html`${etat(t, 'verification')}${maj(v, t)}`)}${ailleurs(c, t)}`;
  return html`<header class="entete compte"><h1>${c.compte}</h1>${c.n ? html`<p>${t('aujourdhui.sur_lus', { lus: v.nLus })}</p>` : html`<p>${t('aujourdhui.vide_detail', f)}</p>`}<p class="note si-js" data-devine hidden>${t('commun.choix.devine')}</p>${maj(v, t)}${c.intro.length > 0 && html`<p>${c.intro.join(' ')}</p>`}
<p class="gestes">${suivre('pays', v.code, t)}${c.image && html`<span class="gestes" data-phrase="${c.image}">${partager(t)}</span>`}</p></header>
<section class="suivis si-js" data-suivis hidden><h2>${t('aujourdhui.suivis')}</h2><ul></ul></section>
${mur(c.mur, t, (y) => `#${y.code}`)}${legende(t, f)}
${c.cinq.length > 0 && html`<section><h2>${c.cinq.some((x) => x.silence) ? t('aujourdhui.titres') : c.cinq.length === 5 ? t('aujourdhui.cinq') : t('aujourdhui.moins_de_cinq', { n: c.cinq.length })}</h2>${titres(c.cinq, t)}</section>${v.suite}`}
<section><h2>${t('aujourdhui.change.titre')}</h2>${c.change.length ? ecarts(c.change) : note(t(`aujourdhui.change.${c.recul ? 'rien' : 'attente'}`))}</section>
${c.parlent.length > 0 && html`<section class="parlent"><h2>${t('donnees.qui.parle_de', f)}</h2>${c.parlent.map((p) => html`<details name="pays"><summary>${p.nom} <span class="note">${p.articles}</span></summary><div id="${p.code}" data-de="${p.nom}"><h3>${p.titre}</h3><p>${p.compte}</p>${p.raison ? !v.sommeil && note(p.raison) : titres(p.titres, t)}${p.preuve && html`<p><button type="button" class="si-js" data-preuve="${p.preuve}">${t('commun.boutons.preuve')}</button></p>`}</div></details>`)}</section>`}
${ailleurs(c, t)}
<section><h2>${t('aujourdhui.apart.titre')}</h2>${c.apart.n ? html`${note(t('aujourdhui.apart.compte', { n: c.apart.n }))}${titres(c.apart.titres, t)}${v.suite}` : note(t('aujourdhui.apart.vide'))}</section>
<p class="fin">${t('aujourdhui.fin')}</p>`;
}
const choisir = (v, t) => html`<p class="gestes"><a class="bouton plein" href="${v.onglets[4].u}" data-choisir data-depart>${t('commun.choix.chercher_pays')}</a></p>`;
const accueil = (v, t) => { const c = v.corps; const ou = new Map(c.pays.map((p) => [p.code, p.u])); return html`${entete(t('commun.slogan'), v.description, html`${choisir(v, t)}${maj(v, t)}`)}
<section><h2>${t('aujourdhui.vide_ou')}</h2>${classement(c.regardes, t)}</section>
${mur(c.mur, t, (y) => ou.get(y.code))}
${jour(c, t)}
<section><h2>${t('pays.liste')}</h2><ul class="colonnes">${c.pays.map((p) => html`<li><a href="${p.u}">${p.nom}</a></li>`)}</ul></section>`; };

const jour = (c, t) => c.sujets.length > 0 && html`<section><h2>${t('sujets.du_jour')}</h2>${classement(c.sujets, t)}</section>`;
const nonLus = (c, t) => c.muets.length > 0 && html`<details><summary>${t('sujets.non_lus', { n: c.muets.length })}</summary><p>${c.muets.map((m) => m.nom).join(t.l === 'ar' ? '، ' : ', ')}</p></details>`;
// Le mur attend la question : avant elle, un œil fermé dirait « rien trouvé » alors que rien n'a été cherché.
const sujets = (v, t) => html`${entete(v.onglets[1].nom, v.onglets[1].phrase, maj(v, t))}<form class="cherche si-js" role="search" data-cherche><label for="q">${t('sujets.question')}</label><input id="q" type="search" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="60" placeholder="${t('sujets.exemple')}" aria-describedby="q-aide"><p id="q-aide" class="note">${t('sujets.langues')}</p><ul data-propositions></ul></form><noscript><p>${t('commun.etats.sans_js')}</p></noscript>
<div data-reponse aria-live="polite" data-muets="${v.corps.muets.length}"></div><div data-repos hidden>${mur(v.corps.mur, t)}</div>${jour(v.corps, t)}${nonLus(v.corps, t)}`;
const sujet = (v, t) => html`${entete(v.titre, null, maj(v, t))}${mur(v.corps.mur, t)}${reponse(v.corps.reponse, t)}${v.suite}${nonLus(v.corps, t)}${jour(v.corps, t)}`;

const comparer = (v, t) => html`${entete(v.onglets[2].nom, v.onglets[2].phrase, maj(v, t))}
${v.corps.evenements.length === 0 && !v.sommeil && html`<p>${t('comparer.vide')} ${t('comparer.vide_detail')}</p>`}
${v.corps.evenements.map((e) => html`<section class="evenement" id="${e.code}"${tu(e.tete)}><h2 class="presse">${e.tete.t ?? e.tete.o}</h2><p>${e.intro}</p><ol class="sept">${e.lignes.map((x) => html`<li data-ligne="${x.pays}">${titre(x, t)}${e.autres.length > 0 && html`<button type="button" class="si-js" data-remplacer>${t('comparer.remplacer')}</button>`}</li>`)}</ol>${v.suite}${auto([...e.lignes, ...e.autres], t)}
${e.autres.length > 0 && html`<details><summary>${t('comparer.remplacer_par')}</summary><ul class="autres">${e.autres.map((x) => html`<li data-ligne="${x.pays}">${titre(x, t)}</li>`)}</ul></details>`}</section>`)}
${note(t('comparer.note'))}<section><h2>${t('comparer.choix')}</h2><p>${t('comparer.choix_detail')}</p></section>`;

function inapercu(v, t) {
  const c = v.corps; const { f } = v;
  if (c.monde) return html`${entete(v.onglets[3].nom, v.onglets[3].phrase, html`${choisir(v, t)}${maj(v, t)}`)}<p>${t('inapercu.rien_detail')}</p>
${c.liste.map((e) => html`<section${tu(e.tete)}><h2 class="presse">${e.tete.t ?? e.tete.o}</h2><p class="gros">${e.compte}</p>${titres([e.tete], t)}${v.suite}<details><summary>${t('inapercu.manque', { n: e.manque.length })}</summary><ul class="colonnes">${e.manque.map((m) => html`<li><a href="${m.u}">${m.nom}</a></li>`)}</ul></details></section>`)}${note(t('inapercu.note'))}
<section><h2>${t('pays.liste')}</h2><ul class="colonnes">${c.pays.map((p) => html`<li><a href="${p.u}">${p.nom}</a></li>`)}</ul></section>`;
  // « Le monde en parle. La presse française, presque pas » : seulement quand la page a de quoi le montrer.
  return html`${c.liste.length ? entete(t('inapercu.titre', f), null, maj(v, t)) : entete(v.onglets[3].nom, f.nom, maj(v, t))}
${c.attente ? etat(t, 'verification') : c.absent ? html`<p>${t('commun.etats.lecture_echouee_detail')}</p>` : c.peu ? html`<p>${c.peu.join(' ')}</p>` : c.attendent ? html`<p>${c.attendent}</p>` : c.liste.length === 0 ? html`<p>${t('inapercu.rien', f)} ${t('inapercu.rien_detail')}</p>` : html`${c.liste.map((e, i) => html`<section${tu(e.tete)}><h2 class="presse">${e.tete.t ?? e.tete.o}</h2><p class="gros">${e.compte}</p>${i === 0 && mur(c.mur, t)}${e.presse && html`<p>${e.presse}</p>`}<h3>${t('inapercu.rattraper')}</h3>${titres(e.titres, t)}${v.suite}</section>`)}${note(t('inapercu.note'))}`}`;
}

const barres = (c, t, fin) => {
  const xs = c.courbe; const max = Math.max(1, ...xs.map((n) => n ?? 0)); const jours = xs.map((_, i) => new Date(Date.parse(fin) - (xs.length - 1 - i) * 864e5).toISOString());
  return html`<p>${c.legende}</p><svg class="courbe" viewBox="0 0 ${xs.length * 10} 60" role="img" aria-label="${c.legende}">${xs.map((n, i) => n !== null && html`<rect x="${i * 10 + 2}" y="${(56 - (n / max) * 54).toFixed(1)}" width="6" height="${((n / max) * 54 + 2).toFixed(1)}"/>`)}</svg><details><summary>${t('donnees.tableau')}</summary>${table(c.legende, [t('donnees.colonnes.jour'), t('commun.onglets.pays')], xs.map((n, i) => [t.jour(jours[i]), n === null ? t('pays.courbe_manque') : t.n(n)]))}</details>`;
};
const partages = (xs) => html`<ul class="partages">${xs.map((x) => html`<li>${oeil('ouvert', Math.sqrt((x.part ?? 0) / Math.max(1e-9, ...xs.map((y) => y.part ?? 0))))} <a href="${x.u}">${x.nom}</a> <span class="note">${x.dit}</span></li>`)}</ul>`;
const liste = (v, t) => html`${entete(v.onglets[4].nom, v.onglets[4].phrase)}${[false, true].map((k) => html`<section><h2>${t(k ? 'commun.choix.territoires' : 'commun.onglets.pays')}</h2><ul class="colonnes">${v.corps.liste.filter((p) => p.territoire === k).map((p) => html`<li><a href="${p.u}">${p.nom}</a> ${p.medias > 0 && html`<span class="note">${t('pays.medias_lus', { n: p.medias })}</span>`}</li>`)}</ul></section>`)}`;
const fiche = (v, t) => { const c = v.corps; return html`${entete(v.page.nom, c.medias, html`${!c.medias && etat(t, c.echec ? 'lecture_echouee' : 'aucun_journal')}${c.territoire && note(t('pays.territoire'))}<p class="gestes"><a class="bouton" href="${c.u}">${c.phrase}</a>${suivre('pays', v.code, t)}</p>${maj(v, t)}${c.intro.length > 0 && html`<p>${c.intro.join(' ')}</p>`}`)}
<p class="si-js"${c.medias && html` data-vers-vous="${v.code}"`}><button type="button" data-pays-choisi="${v.code}">${t('pays.choisir')}</button></p>
${c.sujets.length > 0 && html`<section><h2>${t('pays.parle_aujourdhui')}</h2>${classement(c.sujets.map((x) => ({ ...x, unite: 'commun.nombres.articles' })), t)}</section>`}
${c.regarde.length > 0 && html`<section><h2>${t('pays.regarde')}</h2>${partages(c.regarde)}</section>`}
${c.attente ? etat(t, 'verification') : c.regardePar.length > 0 && html`<section><h2>${c.quiParle}</h2>${partages(c.regardePar)}</section>`}
${c.courbe.length > 0 && html`<section><h2>${t('pays.courbe')}</h2>${barres(c, t, v.heure)}</section>`}
${c.grands.length > 0 && html`<section><h2>${t('pays.medias')}</h2>${note(t('pays.medias_note'))}<ul class="colonnes">${c.grands.map((m) => html`<li><a href="https://${m.domaine}/" target="_blank" rel="noopener nofollow"><bdi>${m.nom}</bdi></a>${m.etat && html` <span class="etat">${t('commun.titre.etat')} (${m.etat})</span>`}${m.proprio && html` <span class="etat">${proprio(m.proprio, t)}</span>`}</li>`)}</ul></section>`}`; };

const donnees = (v, t) => { const c = v.corps; const max = c.regardes[0]?.n ?? 1; return html`${entete(v.onglets[5].nom, v.onglets[5].phrase, maj(v, t))}
<section><h2>${t('donnees.qui.titre')}</h2><p>${t('donnees.qui.phrase')}</p>${note(t('donnees.part_note'))}
<form class="si-js" data-matrice="${c.matrice}"><label for="qui">${t('commun.choix.chercher_pays')}</label> <select id="qui"><option value=""></option>${c.regardes.map((x) => html`<option value="${x.code}">${x.nom}</option>`)}</select><div data-table></div></form>
${table(t('aujourdhui.vide_ou'), [t('donnees.colonnes.regarde'), t('commun.onglets.pays'), t('donnees.colonnes.medias')], c.regardes.slice(0, 40).map((x) => [html`${oeil('ouvert', Math.sqrt(x.n / max))} <a href="${x.u}">${x.nom}</a>`, t.n(x.n), t.n(x.medias)]))}${note(t('donnees.oeil_note'))}</section>
<section><h2>${t('donnees.non_rendus.titre')}</h2><p>${t('donnees.non_rendus.phrase')}</p>${c.nonRendus.length ? html`<ul class="change">${c.nonRendus.map((x) => html`<li><a href="${x.u}">${x.phrase}</a></li>`)}</ul>` : note(t('donnees.non_rendus.vide'))}</section>
<section><h2>${t('donnees.monte.titre')}</h2><p>${t('donnees.monte.phrase')}</p>${c.monte.length ? ecarts(c.monte) : note(t('donnees.monte.vide'))}</section>
<section><h2>${t('donnees.telecharger.titre')}</h2><p>${t('donnees.telecharger.phrase')} ${c.licence}</p><ul class="colonnes">${c.fichiers.slice(0, 31).map((x) => html`<li>${x.date} <a href="${x.csv}" download>CSV</a> <a href="${x.json}" download>JSON</a></li>`)}</ul>${note(t('donnees.telecharger.anciens'))}${c.citation && html`<p><button type="button" class="si-js" data-copier-texte="${c.citation}">${t('donnees.telecharger.citer')}</button></p>`}</section>
<section id="mode"><h2>${c.mode.titre}</h2><div class="texte">${c.mode.regles.map((s) => html`<p>${s}</p>`)}</div></section>`; };

const ecrite = (v, t) => html`${entete(v.corps.nom)}<div class="texte">${v.corps.blocs.map((b) => (b.titre ? html`<h2>${b.titre}</h2>` : b.liste ? html`<ul>${b.liste.map((x) => html`<li>${x}</li>`)}</ul>` : b.reponses ? b.reponses.map((r) => html`<blockquote><p class="note">${t.jour(r.du)}</p>${droit(r)}</blockquote>`) : b.code ? html`<pre tabindex="0"><code dir="ltr">${b.code}</code></pre>` : html`<p>${b.texte}</p>`))}</div>`;
const choix = (v, t) => { const c = v.corps; return html`${entete(c.nom, c.intro, html`<p>${c.prive}</p>`)}<noscript><p>${t('commun.etats.sans_js')}</p></noscript><div class="si-js" data-choix></div>
<section class="texte"><h2>${c.accueil.titre}</h2><ul>${['android_1', 'android_2', 'iphone_1', 'iphone_2'].map((k) => html`<li>${c.accueil[k]}</li>`)}</ul>${note(c.accueil.note)}<h2>${c.flux.titre}</h2><p>${c.flux.detail}</p></section>`; };
const perdue = (v, t) => html`${entete(t('erreurs.introuvable'), t('erreurs.introuvable_detail'))}<ul class="colonnes"><li><a href="${v.corps.accueil}" data-onglet="aujourdhui">${t('erreurs.aller_accueil')}</a></li><li><a href="${v.corps.sujets}">${t('commun.onglets.sujets')}</a></li><li><a href="${v.corps.pays}">${t('commun.onglets.pays')}</a></li></ul>`;

// La racine : les six langues, pour un robot ou un navigateur sans JavaScript. Les autres sont déjà partis vers leur page.
const racine = (v) => html`<main id="contenu"><header class="entete"><h1><bdi dir="ltr">195 Eyes</bdi></h1></header><ul class="racine">${v.portes.map((p) => html`<li lang="${p.l}" dir="${p.sens}"><a href="${p.u}" hreflang="${p.l}"><b>${p.nom}</b> ${p.slogan}</a></li>`)}</ul></main>`;

const PAGES = { aujourdhui: (v, t) => (v.corps.accueil ? accueil : aujourdhui)(v, t), sujets, sujet, comparer, inapercu, pays: (v, t) => (v.corps.fiche ? fiche : liste)(v, t), donnees, choix, 404: perdue };

export const peau = {
  dossier: new URL('./', import.meta.url),
  css: 'peau.css',
  polices: ['yeux-latin-simple', 'yeux-latin-etendu', 'yeux-arabe-regular', 'yeux-arabe-semibold'],
  policesDe: (l) => (l === 'ar' ? ['yeux-arabe-regular', 'yeux-arabe-semibold'] : ['yeux-latin-simple', 'yeux-latin-etendu']),
  precharger: (l) => (l === 'ar' ? ['yeux-arabe-regular', 'yeux-arabe-semibold'] : ['yeux-latin-simple']),
  licences: ['MonaSans-OFL.txt', 'Plex-OFL.txt'],
  image: 'image.js',
  icones: ['icone.svg', 'icone-180.png', 'icone-192.png', 'icone-512.png'],
  partage: 'partage.png',
  couleur: '#2b3038',
  corps: (v, t) => v.genre === 'racine' ? racine(v) : html`${dessins}${tete(v, t)}${v.tot}<main id="contenu">${v.fil.length > 2 && html`<nav class="fil"><ol>${v.fil.slice(1, -1).map((x) => html`<li><a href="${x.u}">${x.nom}</a></li>`)}</ol></nav>`}${(PAGES[v.genre] ?? ecrite)(v, t)}</main>${pied(v, t)}`,
};
