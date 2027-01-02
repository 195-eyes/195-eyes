// Écrit dans la page, juste après le haut : ce qui doit être juste dès le premier affichage, sans attendre la base. La page se montre
// donc tout de suite, et la suite n'y déplace rien.
import { dater } from '../commun/dates.js';

const d = document.documentElement; const { moi, genre } = document.body.dataset; const t = dater(d.lang);
const lire = (k) => { try { return localStorage.getItem(`195.${k}`); } catch { return null; } };
const tous = (s) => document.querySelectorAll(s);
globalThis.heures195 = () => { for (const e of tous('[data-heure]:not([data-fait])')) if (!e.closest('details:not([open])')) { e.textContent = t[e.dataset.heure](e.dateTime); e.dataset.fait = ''; } };
// Un titre qui devra se taire, ou qui vient de se taire, part caché. Hors de ses heures de silence il se montre ici, avant le premier
// affichage : plus tard, il pousserait ce qu'on lit déjà.
globalThis.paroles195 = () => { const m = Date.now(); for (const e of tous('[data-silence][hidden]')) if (!e.dataset.silence.split(' ').some((p) => { const [a, b] = p.split('/'); return Date.parse(a) <= m && m < Date.parse(b); })) e.hidden = false; };
globalThis.heures195();
const nom = !moi && lire(`nom.${d.lang}`);
if (nom) for (const e of tous('[data-mon-pays]')) e.textContent = nom;
if (moi && !lire('pays') && document.referrer === `${location.origin}/`) for (const e of tous('[data-devine]')) e.hidden = false;
// Une mise à jour en retard de plus d'une heure se dit, même si plus rien ne tourne derrière le site.
for (const e of tous('[data-retard]')) e.hidden = !navigator.onLine || 'copie' in d.dataset || Date.now() < Date.parse(e.dataset.retard) + 36e5;
// Un titre ne se montre pas plus de huit jours, même si tout s'est arrêté derrière le site. Le plus vieux de la page peut avoir deux jours.
for (const e of tous('[data-retard]')) if (Date.now() > Date.parse(e.dataset.retard) + 5.8 * 864e5) d.classList.add('perime');
// Un silence fini ne s'annonce plus, même si aucune mise à jour n'est venue depuis.
for (const e of tous('[data-tu]')) if (Date.parse(e.dataset.tu) <= Date.now()) e.hidden = true;
// Un silence annoncé d'avance commence à son heure, sauf si un autre, déjà en cours, a sa phrase.
for (const e of tous('[data-prevu]')) { const m = Date.now(); const [a, b] = e.dataset.prevu.split('/').map(Date.parse); e.hidden = m < a || m >= b || [...tous('[data-tu]')].some((x) => Date.parse(x.dataset.tu) > m); }
// Des suivis passent devant : cette page-là attend la base avant de se montrer, quatre secondes au plus.
if (moi && genre === 'aujourdhui' && lire('suivis') && !d.dataset.pret) { d.classList.add('attend'); setTimeout(() => d.classList.remove('attend'), 4000); }
