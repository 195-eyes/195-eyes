// La recherche d'un sujet, dans les six langues : deux petits fichiers au plus. Rien de ce qui est tapé ne quitte l'appareil,
// sauf le numéro du casier demandé, qui range des centaines de mots ensemble.
import { casier, cles, convient, motsDe } from '../commun/chercher.js';
import { reponse as repondre } from '../commun/sujet.js';

const { $, $$, FICHIERS, Q, demander, formes, heures, html, l, marquerSuivis, mur, nomPays, poser, reponse, suivis, t, taire, trouver } = globalThis.outils195;
const { casiers, langues } = FICHIERS; const rang = langues.indexOf(l);
const champ = $('#q'); const boite = $('[data-propositions]'); const place = $('[data-reponse]'); const lus = Number(document.body.dataset.lus);
let trouves = []; let page; let tour = 0;

async function proposer() {
  page = null; const n = ++tour; const mots = motsDe(champ.value); const [cle] = cles(champ.value);
  if (!cle || cle.length < 2) { trouves = []; poser(boite, html``); return; }
  let liste; try { liste = await demander(`/d/cherche/${casier(cle, casiers.cherche)}.json`); } catch { if (n === tour) poser(boite, html`<li>${t('sujets.panne')}</li>`); return; }
  if (n !== tour) return;
  // Une ligne : le code, le nombre de pays, les six noms, puis les autres mots qui le trouvent.
  const exact = mots.join(' ');
  trouves = liste.filter(([, , noms, autres]) => convient(mots, [...noms, ...(autres ?? [])]))
    .sort((a, b) => b[2].some((s) => motsDe(s).join(' ') === exact) - a[2].some((s) => motsDe(s).join(' ') === exact) || b[1] - a[1]).slice(0, 8);
  // Un pays n'est pas un sujet : sa page est proposée d'abord. Entrée l'ouvre s'il est seul (« Corée » en désigne deux) et si aucun sujet ne porte ce mot.
  const lieux = trouver(champ.value).slice(0, 3); page = lieux.length === 1 && !trouves[0]?.[2].some((s) => motsDe(s).join(' ') === exact) && `/${l}/${lieux[0].adresse}`;
  poser(boite, trouves.length || lieux.length ? html`${lieux.map((p) => html`<li><a href="/${l}/${p.adresse}">${p.nom}</a></li>`)}${trouves.map(([q, k, noms]) => html`<li><button type="button" data-sujet-choisi="${q}"><span>${noms[rang]}</span> <span class="note">${k ? t('commun.nombres.pays', { n: k }) : ''}</span></button></li>`)}` : html`<li>${t('sujets.inconnu')} ${t('sujets.inconnu_detail')}</li>`);
}

async function montrer(q, nom) {
  if (!Q.test(q)) return;
  let x; try { x = (await demander(`/d/sujets/${l}/${Number(q.slice(1)) % casiers.sujets}.json`))[q]; } catch { poser(place, html`<p>${t('sujets.panne')}</p>`); return; }
  poser(boite, html``); history.replaceState(null, '', `#${q}`);
  // Un sujet connu dont personne ne parle aujourd'hui garde son nom : ce n'est pas un sujet inconnu.
  if (!x && !nom) try { nom = (await suivis.noms([q]))[q]?.[l]; } catch { /* sans réseau, la réponse reste « inconnu » */ }
  const parlent = new Set((x?.p ?? []).map(([c]) => c));
  if (x) { const r = repondre(x, l, nomPays, lus, 'auMoins' in document.body.dataset); poser(place, reponse({ ...r, formes2: formes(r.premier, '2') }, t, { muets: Number(place.dataset.muets) })); heures(place); taire(); marquerSuivis(place); }
  else poser(place, html`<section class="reponse"><h2 id="reponse-nom" tabindex="-1">${nom ?? t('sujets.inconnu')}</h2>${nom && html`<p class="gros">${t('sujets.aucun')}</p>`}</section>`);
  // Les yeux changent de sujet : la ligne au-dessus d'eux aussi. Son lien descend à la réponse, et garde l'adresse du sujet.
  const premier = $('.premier'); place.id = q;
  if (premier) { poser(premier, html`<a href="#${q}">${$('#reponse-nom').textContent}</a> <span class="note">${parlent.size ? t('commun.nombres.pays', { n: parlent.size }) : t('sujets.aucun')}</span>`); premier.hidden = false; }
  const m = $('[data-mur]');
  if (m) { const y = $$('li', m).map((li) => ({ code: li.dataset.pays, nom: li.querySelector('span').textContent, etat: parlent.has(li.dataset.pays) ? 'ouvert' : ['vide', 'echec'].includes(li.dataset.etat) ? li.dataset.etat : 'ferme', part: 0.6 })); const d = document.createElement('div'); poser(d, mur(y, t)); m.replaceWith(d.firstElementChild); for (const r of $$('[data-repos]')) r.hidden = false; }
  $('#reponse-nom').focus({ preventScroll: true });
}

let attente;
champ.addEventListener('input', () => { clearTimeout(attente); attente = setTimeout(proposer, 160); });
$('[data-cherche]').addEventListener('submit', async (e) => { e.preventDefault(); clearTimeout(attente); await proposer(); if (page) location.href = page; else if (trouves.length) montrer(trouves[0][0], trouves[0][2][rang]); });
boite.addEventListener('click', (e) => { const b = e.target.closest('[data-sujet-choisi]'); if (b) montrer(b.dataset.sujetChoisi, b.querySelector('span').textContent); });
const adresse = () => { const q = location.hash.slice(1); if (Q.test(q)) montrer(q); };
addEventListener('hashchange', adresse); adresse();
