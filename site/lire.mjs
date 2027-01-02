// Lit l'édition, le référentiel et les textes. Ce qui vient d'un inconnu est nettoyé et vérifié ici, une fois ; ce qui casserait le
// site arrête la construction, et la page d'avant reste en ligne. L'édition est décrite dans chaine/edition/FORMAT.md.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { LANGUES, carte } from './adresses.mjs';
import { lien, nettoyer } from './commun/echapper.js';
import { parler } from './commun/mots.js';
import { enSilence } from './commun/silence.js';

export const RACINE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const relire = (f) => JSON.parse(fs.readFileSync(f, 'utf8'));
const essayer = (f, defaut) => (fs.existsSync(f) ? relire(f) : defaut);
const exiger = (vrai, quoi) => { if (!vrai) throw new Error(`édition refusée : ${quoi}`); };
const date = (h, quoi) => { const n = typeof h === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?Z$/.test(h) ? Date.parse(h) : NaN; exiger(n > 0, `${quoi} n'est pas une date`); return n; };
const nombre = (x, quoi) => { exiger(typeof x === 'number' && Number.isFinite(x) && x >= 0, `${quoi} n'est pas un nombre`); return x; };
const HEURE = 3_600_000;
const LUS = 50; const REGARDS = 100; const TITRES = 100; const REFUSES = 0.1; // en dessous, ou au-dessus pour la part de titres refusés, ce n'est pas un jour calme, c'est une panne
const GARDE = 48 * HEURE; // un titre a un jour, deux dans une vue gardée d'avant. Les six jours d'attente de l'horloge font huit jours au plus
// Des heures de silence : des paires de dates, le début avant la fin. Une paire à l'envers laisserait passer le titre.
export function periodes(x, quoi) {
  exiger(Array.isArray(x) && x.length > 0, quoi);
  for (const p of x) { exiger(Array.isArray(p) && p.length === 2, quoi); exiger(date(p[0], quoi) < date(p[1], quoi), `${quoi} finit avant de commencer`); }
  return x;
}

// Les textes du site : `<langue>.json`, `pays-<langue>.json`, et les autres noms qu'on tape pour un pays. Une langue entière qui manque prend
// l'anglais, et la construction le dit : `provisoire` empêche de publier par mégarde (construire.mjs).
export function lireTextes(dossier = path.join(RACINE, 'site/textes')) {
  const provisoire = LANGUES.filter((l) => !fs.existsSync(path.join(dossier, `${l}.json`)) || !fs.existsSync(path.join(dossier, `pays-${l}.json`)));
  const ici = (l) => (provisoire.includes(l) ? 'en' : l);
  const textes = Object.fromEntries(LANGUES.map((l) => [l, relire(path.join(dossier, `${ici(l)}.json`))]));
  comparerCles(textes);
  const paysDe = Object.fromEntries(LANGUES.map((l) => [l, relire(path.join(dossier, `pays-${ici(l)}.json`))]));
  const autres = relire(path.join(dossier, 'autres-noms.json'));
  for (const l of LANGUES) {
    const { commun } = textes[l];
    for (const k of Object.keys(paysDe[l].FR)) if (!commun.vous?.[k]) throw new Error(`textes ${l} : « votre pays » n'a pas la forme ${k}`);
    // Une page accepte les noms de sa langue, les noms anglais, et ceux qui servent partout (« USA »).
    commun.autres_noms = Object.fromEntries(Object.entries(autres).map(([c, x]) => [c, [...new Set([...(x.partout ?? []), ...(x[l] ?? []), ...(x.en ?? [])])]]).filter(([, xs]) => xs.length));
  }
  return { textes, paysDe, liens: relire(path.join(dossier, 'liens.json')), provisoire };
}
// Les six langues, clé pour clé : une clé qui manque arrête la construction. Les formes d'un pluriel ne comptent pas, l'arabe en a six.
const FORMES = new Set(['zero', 'one', 'two', 'few', 'many', 'other']);
const cles = (o, d = '') => Object.entries(o).flatMap(([k, v]) => (v && typeof v === 'object' && !(Object.keys(v).length && Object.keys(v).every((x) => FORMES.has(x)))
  ? cles(v, `${d}${k}.`) : [`${d}${k}`]));
const enTete = (s, l) => (/^\p{Ll}\p{Lu}/u.test(s) ? s : s.replace(/^\p{Ll}/u, (c) => c.toLocaleUpperCase(l)));
export function comparerCles(t) {
  // Les formes de « votre pays » et les autres noms des pays changent d'une langue à l'autre : chacune a les siens.
  const de = (l) => new Set(cles(t[l] ?? {}).filter((k) => !/^commun\.(vous|autres_noms)\./.test(k))); const fr = de('fr');
  for (const l of LANGUES) {
    const ici = de(l);
    const manque = [...fr].filter((k) => !ici.has(k)); const trop = [...ici].filter((k) => !fr.has(k));
    if (manque.length || trop.length) throw new Error(`textes ${l} : ${manque.length} clés manquent (${manque.slice(0, 5).join(', ')}), ${trop.length} en trop (${trop.slice(0, 5).join(', ')})`);
  }
}

// « l'Iran » devient « l’Iran », comme dans nos textes. Jamais dans un titre d'origine : il reste celui du journal.
const soigner = (s, l) => (l === 'fr' ? s.replace(/(?<=\p{L})'(?=\p{L})/gu, '’') : s);
// Le pays qui contrôle un média, avec « * » s'il est privé (chaine/registre.py) ; rien d'autre ne passe.
export const controleur = (e, codes) => (typeof e === 'string' && /^..\*?$/.test(e) && codes.has(e.slice(0, 2)) ? e : null);
function lireTitre(x, i, codes, heure) {
  if (!codes.has(x.de)) return null;
  const u = lien(x.u, x.s);
  const o = nettoyer(x.o); const m = nettoyer(x.m || x.s, 80);
  if (!u || !o || !m) return null;
  const silence = x.silence == null ? null : periodes(x.silence, `titres[${i}].silence`);
  const t = Object.fromEntries(Object.entries(x.t ?? {}).filter(([l]) => LANGUES.includes(l)).map(([l, s]) => [l, soigner(nettoyer(s), l)]).filter(([, s]) => s));
  const l = /^[a-z]{2,3}(-[a-z0-9]{2,8})*$/i.test(x.l ?? '') ? x.l : 'und';
  const h = date(x.h, `titres[${i}].h`); if (h > heure + HEURE || h < heure - GARDE) return null;
  return { i, id: String(x.id).replace(/[^0-9a-z]/gi, ''), u, m, s: x.s, de: x.de, h: x.h, l, o, t, brut: { o: String(x.o), ...x.t }, reprises: x.reprises ?? 0, etat: controleur(x.etat, codes), proprio: x.proprio ? nettoyer(x.proprio, 90) : null, silence };
}

// Le droit de réponse : ce qu'une personne nommée dans un titre demande d'écrire à côté, cinquante lignes au plus. « u » est l'adresse de
// l'article, « du » et « au » les jours où la réponse se montre. Ce texte ne vit pas dans le dépôt, qui garde tout pour toujours : le secret
// REPONSES l'apporte au moment de construire. La réponse reste sur la page légale même si le titre a déjà quitté le site.
const LIGNES = 50; const SIGNES = 90;
export function lireReponses(f, heure) {
  const r = essayer(f, { reponses: [] }).reponses.map((x, i) => {
    const quoi = `reponses[${i}]`; const texte = String(x.texte ?? '').split('\n').map((s) => nettoyer(s, 2 * LIGNES * SIGNES)).filter(Boolean);
    exiger(URL.canParse(x.u) && x.u.startsWith('https://') && /^\d{4}-\d\d-\d\d$/.test(x.du) && /^\d{4}-\d\d-\d\d$/.test(x.au) && x.du <= x.au, quoi);
    exiger(texte.length && texte.reduce((n, s) => n + Math.ceil([...s].length / SIGNES), 0) <= LIGNES, `${quoi} : cinquante lignes au plus`);
    return { u: new URL(x.u).href, du: x.du, au: x.au, l: /^[a-z]{2,3}$/.test(x.l) ? x.l : 'und', texte };
  });
  const jour = new Date(heure).toISOString().slice(0, 10); return r.filter((x) => x.du <= jour && jour <= x.au);
}

// `sommeil` : le même site, sans un seul titre. L'horloge le met en ligne si plus rien ne se met à jour : un titre ne vit que huit jours.
export function lireSite({ edition, comptages, sommeil = false, textes: { textes, paysDe, liens, provisoire }, referentiel = path.join(RACINE, 'referentiel') }) {
  const e = relire(path.join(edition, 'edition.json'));
  exiger(e.format === 1, 'format inconnu');
  const pays = relire(path.join(referentiel, 'pays.json')).pays;
  const codes = new Set(pays.map((p) => p.code));
  const noms = Object.fromEntries(pays.map((p) => [p.code, p.noms]));
  const heure = date(e.heure, 'heure'); const prochaine = date(e.prochaine, 'prochaine');
  exiger(prochaine > heure && prochaine - heure <= 48 * HEURE, 'prochaine');

  // Un titre dont le silence touche le temps de cette édition n'y entre pas du tout. Celui dont le silence viendra plus tard y entre
  // caché : la page le montre seule, et le cache seule le moment venu, même si aucune édition ne suit.
  const fin = prochaine + 3 * HEURE;
  let tus = 0; let finSilence = 0;
  // Pendant un silence, la chaîne enlève elle-même ces titres : il n'en reste aucun ici, et c'est elle qui le dit.
  if (e.silence && !sommeil) { const [a, b] = periodes([e.silence], 'silence')[0].map(Date.parse); if (a <= fin && b > heure) finSilence = b; }
  const seTaisent = new Set(); // ceux-là existent et se taisent : la page doit le dire, pas inventer une autre raison
  const reponses = Map.groupBy(lireReponses(path.join(referentiel, 'reponses.json'), heure), (x) => x.u);
  const titres = e.titres.map((x, i) => {
    const t = sommeil ? null : lireTitre(x, i, codes, heure);
    if (t) t.reponse = reponses.get(t.u) ?? null;
    if (t?.silence && enSilence(t.silence, heure, fin)) { tus++; seTaisent.add(i); for (const [a, b] of t.silence) if (Date.parse(a) <= fin) finSilence = Math.max(finSilence, Date.parse(b)); return null; }
    if (t?.silence) t.silence = t.silence.filter(([, b]) => Date.parse(b) > heure);
    if (t && !t.silence?.length) t.silence = null;
    return t;
  });
  // La preuve cite les mêmes articles sans leurs heures de silence : elles se retrouvent par l'adresse.
  const silences = new Map(e.titres.filter((x) => x.silence).map((x) => [x.u, x.silence]));
  const refuses = sommeil ? 0 : titres.filter((t) => !t).length - tus;
  const place = (n, quoi) => { exiger(Number.isInteger(n) && n >= 0 && n < titres.length, `${quoi} : le titre ${n} n'existe pas`); return n; };
  const places = (liste, quoi) => (liste ?? []).map((n) => place(n, quoi)).filter((n) => titres[n]);

  // Une édition vide se construirait, et le site dirait « 0 pays » : elle est refusée, et la page d'avant reste.
  const sansVue = [...codes].filter((c) => !e.vues?.[c]); exiger(!sansVue.length, `vues : ${sansVue.length} pays manquent (${sansVue.slice(0, 5).join(', ')})`);
  exiger(Object.entries(e.lus ?? {}).filter(([c, x]) => codes.has(c) && x.medias > 0).length >= LUS, `moins de ${LUS} pays lus`);
  exiger(Object.values(e.vues).reduce((n, v) => n + (v.n || 0), 0) >= REGARDS, `moins de ${REGARDS} regards d’un pays sur un autre`);
  exiger(Object.values(e.vues).filter((v) => v.n > 0).length >= LUS, `moins de ${LUS} pays racontés ailleurs`);
  exiger(sommeil || titres.filter(Boolean).length >= TITRES, `moins de ${TITRES} titres`);
  exiger(refuses <= titres.length * REFUSES, `${refuses} titres refusés sur ${titres.length}`);

  const lus = {};
  for (const [c, x] of Object.entries(e.lus)) if (codes.has(c) && nombre(x.articles, `lus.${c}`) >= 0 && nombre(x.medias, `lus.${c}`) > 0) lus[c] = { medias: x.medias, reconnus: nombre(x.reconnus, `lus.${c}`), articles: x.articles };
  // Un pays dont la lecture a échoué n'est pas un pays sans journal : sa place le dit.
  const echecs = new Set((e.echecs ?? []).filter((c) => codes.has(c) && !lus[c]));

  const evenements = {};
  for (const [k, x] of Object.entries(e.evenements ?? {})) {
    const t = places(x.t, `evenements.${k}`);
    if (x.tete !== undefined) place(x.tete, `evenements.${k}.tete`);
    evenements[k] = { code: k, tete: titres[x.tete] ? x.tete : null, sujets: x.sujets ?? [], pays: (x.pays ?? []).filter((c) => codes.has(c)), t };
  }

  // Les chiffres mesurés : ceux du dépôt (examens, réglages), puis ceux du jour. Une phrase dont le chiffre manque ne se montre pas.
  const mesures = { ...essayer(path.join(referentiel, 'mesures.json'), {}), ...essayer(path.join(edition, 'mesures.json'), {}) };
  // Une absence ne se lit que là où nous lisons assez, et jamais d'une liste dont nous ne reconnaissons rien.
  const absences = (x, c) => {
    if (!lus[c]) return null;
    if (!(mesures.medias_minimum > 0 && lus[c].medias >= mesures.medias_minimum)) return { raison: 'medias' }; // un seuil qui manque ferme la porte, il ne l'ouvre pas
    if (!Array.isArray(x)) return x ?? null; // rien d'écrit n'est pas « rien trouvé »
    const bons = x.filter((y) => evenements[y.evenement]).map((y) => ({ evenement: y.evenement, n: nombre(y.n, `vues.${c}.inapercu`), articles: Number.isInteger(y.articles) ? y.articles : null, t: places(y.t, `vues.${c}.inapercu`).filter((n) => titres[n].de !== c) }));
    return x.length && !bons.length ? null : bons;
  };
  const vues = {};
  for (const [c, v] of Object.entries(e.vues)) {
    if (!codes.has(c)) continue;
    const reste = Object.fromEntries(Object.entries(v.reste ?? {}).filter(([de]) => codes.has(de) && de !== c).map(([de, p]) => [de, nombre(p, `vues.${c}.reste`)])); // ces presses attendent leur relecture
    if (v.attente) { vues[c] = { attente: true, reste, inapercu: absences(v.inapercu, c) }; continue; }
    const parlent = {};
    for (const [de, x] of Object.entries(v.parlent ?? {})) {
      exiger(codes.has(de) && de !== c, `vues.${c}.parlent.${de}`);
      exiger(lus[de], `vues.${c} : ${de} parle, mais nous n'en lisons aucun journal`);
      parlent[de] = { t: places(x.t, `vues.${c}.parlent.${de}`).filter((n) => titres[n].de === de), articles: nombre(x.articles, `vues.${c}.${de}`), medias: nombre(x.medias, `vues.${c}.${de}`), reconnus: nombre(x.reconnus ?? 0, `vues.${c}.${de}`), part: nombre(x.part, `vues.${c}.${de}`), tus: (x.t ?? []).some((n) => seTaisent.has(n)) };
      exiger(x.part <= 1, `vues.${c}.${de} : une part de plus de cent pour cent`);
    }
    exiger(v.n === Object.keys(parlent).length, `vues.${c} : ${v.n} pays annoncés, ${Object.keys(parlent).length} donnés`);
    vues[c] = {
      n: v.n, reste, parlent, heure: v.heure && date(v.heure, `vues.${c}.heure`) ? v.heure : null,
      cinq: Object.fromEntries(LANGUES.map((l) => [l, places((Array.isArray(v.cinq) ? v.cinq : v.cinq?.[l]) ?? [], `vues.${c}.cinq`).filter((n) => titres[n].de !== c)])),
      change: (v.change ?? []).filter((x) => codes.has(x.de) && x.de !== c && nombre(x.fois, `vues.${c}.change`) > 0),
      apart: v.apart?.attente ? { n: 0, t: [], attente: true } : v.apart ? { n: nombre(v.apart.n, `vues.${c}.apart`), t: places(v.apart.t, `vues.${c}.apart`).filter((n) => titres[n].de !== c) } : { n: 0, t: [] },
      inapercu: absences(v.inapercu, c),
    };
  }

  // Un sujet n'existe que si le dictionnaire lui donne un nom dans les six langues : sinon la recherche ne répond rien.
  const dico = essayer(path.join(edition, 'sujets.json'), null) ?? essayer(path.join(referentiel, 'sujets.json'), {}); // une édition d'essai apporte ses propres sujets
  const nommes = Object.entries(dico.sujets ?? dico).filter(([k, x]) => /^Q\d{1,12}$/.test(k) && LANGUES.every((l) => (x.noms ?? x.nom)?.[l]))
    .map(([code, x]) => { const noms = Object.fromEntries(LANGUES.map((l) => [l, soigner(nettoyer((x.noms ?? x.nom)[l], 80), l)])); return { code, noms: Object.fromEntries(LANGUES.map((l) => [l, enTete(noms[l], l)])), courants: noms, mots: x.mots ?? {}, grand: !!x.grand }; });
  const connus = new Set(nommes.map((x) => x.code));
  const sujets = {};
  for (const [q, x] of Object.entries(e.sujets ?? {})) {
    if (!connus.has(q)) continue;
    const par = Object.entries(x.pays).filter(([c]) => lus[c]).map(([c, [a, m, h]]) => { date(h, `sujets.${q}`); return [c, a, m, h]; });
    if (par.length) sujets[q] = { code: q, pays: par.sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)), t: places(x.t, `sujets.${q}`) };
  }
  const duJour = (e.du_jour ?? []).filter((q) => sujets[q]).slice(0, 10);
  const pages = [...new Set([...duJour, ...nommes.filter((x) => x.grand && sujets[x.code]).map((x) => x.code)])];

  const fiches = {};
  for (const [c, x] of Object.entries(e.pays ?? {})) {
    if (!codes.has(c)) continue;
    exiger(!x.courbe || x.courbe.length <= 31, `pays.${c}.courbe`);
    exiger([...(x.regarde ?? []), ...(x.regarde_par ?? []).filter(Array.isArray)].every(([, p]) => p == null || nombre(p, `pays.${c}.regarde`) <= 1), `pays.${c} : une part de plus de cent pour cent`);
    fiches[c] = {
      sujets: (x.sujets ?? []).filter(([q]) => connus.has(q)), courbe: (x.courbe ?? []).map((n) => (n === null ? null : nombre(n, `pays.${c}.courbe`))),
      grands: (x.grands ?? []).filter(([d]) => lien(`https://${d}/`, d)).map(([d, m, s, p]) => [d, nettoyer(m, 80), controleur(s, codes), p ? nettoyer(p, 90) : null]),
      regarde: (x.regarde ?? []).filter(([d]) => codes.has(d)), regarde_par: (x.regarde_par ?? []).map((d) => (Array.isArray(d) ? d : [d, null])).filter(([d]) => codes.has(d)),
    };
  }

  // Un dixième des regards attend encore : les classements peuvent changer, et la page le dit.
  const compter = (f) => Object.values(vues).reduce((n, v) => n + f(v), 0);
  const enCours = compter((v) => Object.keys(v.reste).length) * 10 > compter((v) => v.n ?? 0);
  // « Ce qui change » se compare aux trente jours d'avant : sans eux, la page le dit au lieu de répondre « rien ».
  const recul = Math.max(0, ...Object.values(fiches).map((x) => x.courbe.slice(0, -1).filter((n) => n !== null).length)) >= 24;
  const comparer = (e.comparer ?? []).filter((x) => evenements[x.evenement]?.tete != null).slice(0, 3).map((x) => ({
    evenement: x.evenement, lignes: x.lignes.filter((y) => titres[place(y.t, 'comparer')]).map((y) => ({ t: y.t, mots: y.mots ?? {} })),
  })).filter((x) => x.lignes.length >= 2);

  const adresse = carte(pays, nommes.filter((x) => pages.includes(x.code)), Object.fromEntries(LANGUES.map((l) => [l, textes[l].seo.adresses])));
  // « Inflation » quand le nom est seul ou commence une ligne, « inflation » au milieu d'une phrase.
  const nomsSujets = Object.fromEntries(nommes.map((x) => [x.code, x.noms])); const sujetsCourants = Object.fromEntries(nommes.map((x) => [x.code, x.courants]));
  const paroles = Object.fromEntries(LANGUES.map((l) => [l, parler(l, textes[l])]));
  return {
    edition, comptages, sommeil, reponses, provisoire, sujetsCourants, paysDe, silencieux: new Set(), silences, liens, auMoins: e.au_moins === true, enCours, mesures, heure: e.heure, prochaine: e.prochaine, sources: e.sources ?? {}, pays, codes, noms, lus, echecs, titres, vues, evenements, comparer, sujets, duJour, pages, nommes, nomsSujets, fiches, recul, aEvenements: !!e.evenements, adresse, textes, paroles,
    compte: { refuses, tus }, silencePrevu: titres.flatMap((x) => x?.silence ?? []).sort(([a], [b]) => Date.parse(a) - Date.parse(b))[0] ?? null, silence: finSilence ? new Date(finSilence).toISOString() : null, silenceEntier: !!e.silence && !!finSilence && !tus, // la chaîne a aussi retiré ces articles des comptes
  };
}
