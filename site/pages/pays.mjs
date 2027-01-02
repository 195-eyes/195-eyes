// Les trois pages d'un pays : ce que les autres disent de lui, ce que sa presse n'a presque pas dit, et sa fiche.
import { controle } from '../commun/titre.js';
import { assez, cadre, compter, formes, lister, montrer, nomPays, titre, unParPays } from './cadre.mjs';

// Par part, mais une part faite de moins de cinq articles vient après : un seul article dans une petite presse ne passe pas devant tout.
const parPart = (parlent) => Object.entries(parlent).sort((a, b) => (b[1].articles >= 5) - (a[1].articles >= 5) || b[1].part - a[1].part || (a[0] < b[0] ? -1 : 1));
const moins = (site) => (site.auMoins ? '_moins' : '');

// L'état de chaque œil du mur : ouvert, fermé (« rien trouvé de sûr »), vide (« aucun journal lu »), échec, ou « moi ».
// « attendent » : les presses dont les titres ne sont pas encore relus. Leur œil n'est pas fermé, leur place attend.
// `sujet` : ici, un œil ouvert parle d'un sujet, pas du pays choisi. Ce n'est pas la même phrase.
export function mur(site, l, ouverts, moi = null, attendent = {}, sujet = false) {
  const t = site.paroles[l]; const f = formes(site, l, moi); const max = Math.max(1e-9, ...Object.values(ouverts));
  return site.pays.map(({ code, statut }) => {
    const attend = code !== moi && ouverts[code] === undefined && attendent[code] !== undefined; const etat = code === moi ? 'moi' : ouverts[code] !== undefined ? 'ouvert' : attend ? 'vide' : site.lus[code] ? 'ferme' : site.echecs.has(code) ? 'echec' : 'vide';
    return { code, nom: nomPays(site, l, code), territoire: statut === 'territoire', etat, dit: etat === 'moi' ? t('commun.choix.votre_pays') : attend ? t('commun.oeil.attente', formes(site, l, code, '2')) : moi || etat !== 'ouvert' ? t(`commun.oeil.${etat === 'ouvert' && sujet ? 'en_parle' : etat}`, { ...f, ...formes(site, l, code, '2') }) : null, part: ouverts[code] === undefined ? 0 : Math.sqrt(ouverts[code] / max) };
  }).sort((a, b) => t.collation.compare(a.nom, b.nom));
}

// Un événement n'a pas de nom à lui : c'est un titre de presse qui le représente, et son média est toujours écrit.
export function evenement(site, l, k) {
  const e = site.evenements[k];
  const [x] = montrer(site, [e.tete, ...e.t].filter((n) => n != null), l, 1);
  return x && { code: k, n: e.pays.length, pays: e.pays, tete: titre(site, x, l) };
}

export const regardes = (site, l, combien) => Object.entries(site.vues).filter(([, v]) => v.n).sort((a, b) => b[1].n - a[1].n || (a[0] < b[0] ? -1 : 1)).slice(0, combien)
  .map(([c, v]) => ({ code: c, nom: nomPays(site, l, c), n: v.n, u: site.adresse('aujourdhui', l, c) }));

export const compte = (site, l, c, n) => (n ? site.paroles[l](`aujourdhui.compte${moins(site)}`, { n, ...formes(site, l, c) }) : site.paroles[l]('aujourdhui.vide'));

// L'introduction d'un pays : quatre phrases au plus, faites de ses chiffres. Une phrase sans donnée ne se montre pas.
export function introduire(site, l, c) {
  const t = site.paroles[l]; const f = formes(site, l, c); const v = site.vues[c]; const x = site.fiches[c]; const lu = site.lus[c]; const r = [];
  if (!v || v.attente) return r;
  const attendent = Object.values(v.reste); // les presses dont les titres ne sont pas encore relus
  const jours = (x?.courbe ?? []).filter((n) => n !== null).sort((a, b) => a - b);
  if (jours.length >= 20) {
    const mediane = jours[Math.floor(jours.length / 2)]; const moitie = Object.keys(site.lus).length / 2;
    const p = (cle, n) => r.push(t(`pays.intro.${cle}`, { n, ...f }));
    if (jours[0] > moitie) p('souvent');
    else {
      if (mediane <= 3) { p('rare', Math.max(1, jours[Math.ceil(jours.length * 0.9) - 1])); } else p('ordinaire', mediane);
      // Tant que des titres attendent leur relecture, le compte peut encore monter : ni « moins », ni « comme d'habitude ».
      if (!v.n) p('jour_zero'); else if (v.n > mediane * 1.25) p('jour_plus', v.n); else if (!attendent.length) p(v.n < mediane * 0.75 ? 'jour_moins' : 'jour_pareil', v.n);
    }
  }
  const sur = ([, y]) => !attendent.some((part) => part >= y.part); // une presse pas encore relue pouvait passer devant
  const gros = parPart(v.parlent).filter(([, y]) => y.articles >= 5);
  if (gros.length && sur(gros[0])) {
    r.push(t('pays.intro.premier', { ...f, ...formes(site, l, gros[0][0], '2'), part: t.part(gros[0][1].part) }));
    const proches = gros.slice(1, 4).filter(([, y]) => y.part >= gros[0][1].part / 3);
    if (proches.length > 1) r.push(t('pays.intro.suivants', { ...f, ...listes(site, l, proches.map(([k]) => k)) }));
  }
  if (r.length < 4 && lu) {
    const ailleurs = Math.max(0, ...Object.values(site.vues).map((y) => y.reste[c] ?? 0));
    if (x?.regarde?.length && x.regarde.slice(0, 3).every(([, p]) => (p ?? 0) > ailleurs)) r.push(t('pays.intro.sa_presse', { ...f, ...listes(site, l, x.regarde.slice(0, 3).map(([k]) => k)) }));
    else if (x?.sujets?.length) r.push(t('pays.intro.ses_sujets', { ...f, sujets: lister(l, x.sujets.slice(0, 3).map(([q]) => site.sujetsCourants[q][l])) }));
    else r.push(t('pays.intro.lecture', { ...f, medias: compter(t, 'medias', lu.medias) }));
  }
  return r.slice(0, 4);
}
// « De l'Allemagne, de l'Italie et des États-Unis » : toutes les formes d'une langue, en liste.
const listes = (site, l, cs) => { const xs = cs.map((c) => formes(site, l, c)); return Object.fromEntries(Object.keys(xs[0]).map((k) => [`liste_${k}`, lister(l, xs.map((x) => x[k]))])); };

export function aujourdhui(site, l, c, { parPays = 3 } = {}) {
  const t = site.paroles[l]; const f = formes(site, l, c); const v = site.vues[c];
  const base = { code: c, moi: c, seo: 'pays', indexer: assez(site, c), fil: [{ nom: f.nom, u: site.adresse('aujourdhui', l, c) }], flux: site.adresse('flux', l, c) };
  if (!v || v.attente) return cadre(site, l, 'aujourdhui', { ...base, indexer: false, corps: { attente: true, n: 0, mur: mur(site, l, {}, c, v?.reste), ailleurs: regardes(site, l, 10) } });
  const parlent = parPart(v.parlent).map(([de, x]) => {
    const g = formes(site, l, de, '2'); const xs = montrer(site, x.t, l, parPays);
    return {
      code: de, nom: g.nom2, titre: t('aujourdhui.fiche.titre', { ...f, ...g }), compte: t('aujourdhui.fiche.compte', { articles: compter(t, 'articles', x.articles), medias: compter(t, 'medias', x.medias), part: t.part(x.part) }),
      articles: compter(t, 'articles', x.articles), titres: xs.map((y) => titre(site, y, l)), raison: xs.length ? null : x.t.length ? `${t('commun.etats.sans_traduction', { ...f, ...g })} ${t('commun.etats.sans_traduction_detail')}` : t(x.tus ? 'commun.etats.tu' : 'commun.etats.sans_titre', { ...f, ...g }), part: x.part, preuve: site.preuves?.[c]?.[de] ?? null,
    };
  });
  const cinq = montrer(site, v.cinq[l], l, 5, unParPays()).map((x) => titre(site, x, l));
  return cadre(site, l, 'aujourdhui', {
    ...base, heureVue: v.heure,
    corps: {
      n: v.n, compte: compte(site, l, c, v.n), image: v.n ? t(`partage.image_phrase${moins(site)}`, { n: v.n, ...f }) : null, intro: introduire(site, l, c), parlent, cinq,
      mur: mur(site, l, Object.fromEntries(Object.entries(v.parlent).map(([k, x]) => [k, x.part])), c, v.reste),
      recul: site.recul, enCours: Object.keys(v.reste).length > 0, change: v.change.slice(0, 3).map((x) => changement(site, l, x, c)), apart: { n: v.apart.n, attente: !!v.apart.attente, titres: montrer(site, v.apart.t, l, 4).map((x) => titre(site, x, l)) },
      ailleurs: v.n ? [] : regardes(site, l, 10),
      // Ce que « Vos pays » montre en premier, sans rien demander de plus au réseau.
      nombres: Object.fromEntries(Object.entries(site.vues).filter(([, x]) => x.n).map(([k, x]) => [k, x.n])),
    },
  });
}

export function changement(site, l, x, c) {
  const t = site.paroles[l]; const sujet = site.sujetsCourants[x.sujet]?.[l];
  // Zéro article n'est pas « 18 fois moins ». Et quand l'habitude est de moins d'un article, « 92 fois plus » ne veut rien dire : « plus que d'habitude » suffit.
  if (!x.articles) return { phrase: t('aujourdhui.change.zero', { ...formes(site, l, c), ...formes(site, l, x.de, '2') }), sujet: null, preuve: null };
  const n = x.sens !== 'moins' && x.articles / x.fois < 1 ? 1 : Math.round(x.fois * 10) / 10;
  return {
    phrase: t(`aujourdhui.change.${x.sens === 'moins' ? 'moins' : 'plus'}`, { n, ...formes(site, l, c), ...formes(site, l, x.de, '2') }), sujet: sujet ? t('aujourdhui.change.sujet', { sujet }) : null,
    preuve: t('aujourdhui.change.preuve', { articles: compter(t, 'articles', x.articles), medias: compter(t, 'medias', x.medias) }),
  };
}

export function inapercu(site, l, c) {
  const t = site.paroles[l]; const f = formes(site, l, c); const v = site.vues[c];
  const base = { code: c, moi: c, seo: 'inapercu', indexer: false, fil: [{ nom: t('commun.onglets.inapercu'), u: site.adresse('inapercu', l) }, { nom: f.nom, u: site.adresse('inapercu', l, c) }] };
  if (!v || (v.attente && v.inapercu === null)) return cadre(site, l, 'inapercu', { ...base, corps: { attente: true, liste: [], mur: mur(site, l, {}, c) } });
  if (!site.aEvenements) return cadre(site, l, 'inapercu', { ...base, corps: { absent: true, liste: [], mur: mur(site, l, {}, c) } });
  // Aucun média lu n'est pas « trop peu de médias » : le français écrirait « 1 média » pour zéro.
  const seuil = site.mesures.medias_minimum; const lu = site.lus[c]?.medias;
  if (lu && v.inapercu?.raison === 'cherche') return cadre(site, l, 'inapercu', { ...base, corps: { peu: [t('inapercu.pas_cherche', f), t('inapercu.pas_cherche_detail')], liste: [], mur: mur(site, l, {}, c) } });
  if (!lu || v.inapercu?.raison === 'medias') return cadre(site, l, 'inapercu', { ...base, corps: { peu: lu ? [t('commun.etats.peu_medias', f), seuil && t('inapercu.peu_medias_detail', { medias: compter(t, 'medias', lu), medias_minimum: seuil })].filter(Boolean) : [t(`commun.etats.${site.echecs.has(c) ? 'lecture_echouee' : 'aucun_journal'}`)], liste: [], mur: mur(site, l, {}, c) } });
  if (!Array.isArray(v.inapercu)) return cadre(site, l, 'inapercu', { ...base, corps: { absent: true, liste: [], mur: mur(site, l, {}, c) } });
  const liste = v.inapercu.map((x) => {
    const e = evenement(site, l, x.evenement); const pays = site.evenements[x.evenement].pays.filter((k) => k !== c);
    return e && {
      ...e, pays, compte: t('inapercu.compte', { n: x.n }), presse: x.articles === null ? null : x.articles ? t('inapercu.presse_compte', { ...f, articles: compter(t, 'articles', x.articles) }) : t('inapercu.presse_zero', f),
      titres: montrer(site, x.t, l, 3).map((y) => titre(site, y, l)),
    };
  }).filter(Boolean);
  // Des sujets, mais aucun titre lisible dans cette langue : dire « aucun sujet absent » serait faux.
  const attente = v.inapercu.filter(({ evenement: k }) => site.evenements[k].tete !== null || site.evenements[k].t.length).length;
  const attendent = liste.length || !v.inapercu.length ? null : attente ? t('inapercu.sans_traduction', { n: attente, ...f }) : t('inapercu.sans_titre', f);
  return cadre(site, l, 'inapercu', { ...base, corps: { attendent, liste, mur: mur(site, l, Object.fromEntries((liste[0]?.pays ?? []).map((k) => [k, 1])), c, {}, true) } });
}

export function fiche(site, l, c) {
  const t = site.paroles[l]; const f = formes(site, l, c); const x = site.fiches[c] ?? {}; const lu = site.lus[c]; const v = site.vues[c];
  const vers = ([k, part], u) => ({ code: k, nom: nomPays(site, l, k), part, dit: part == null ? null : t('pays.part', { part: t.part(part) }), u });
  const page = site.adresse('aujourdhui', l, c);
  const parle = v && !v.attente ? (x.regarde_par?.length ? x.regarde_par : parPart(v.parlent).map(([k, y]) => [k, y.part])).slice(0, 10).map((y) => vers(y, `${page}#${y[0]}`)) : [];
  return cadre(site, l, 'pays', {
    code: c, seo: 'fiche', vars: f, indexer: assez(site, c) && !!lu && !!x.sujets?.length, flux: site.adresse('flux', l, c), page: f,
    fil: [{ nom: t('commun.onglets.pays'), u: site.adresse('pays', l) }, { nom: f.nom, u: site.adresse('pays', l, c) }],
    corps: {
      fiche: true, territoire: site.pays.find((p) => p.code === c).statut === 'territoire', medias: lu ? t('pays.medias_lus', { n: lu.medias }) : null, echec: site.echecs.has(c), attente: !!v?.attente, u: page, phrase: t('commun.phrases.aujourdhui', f), intro: introduire(site, l, c),
      sujets: (x.sujets ?? []).slice(0, 10).map(([q, n]) => ({ code: q, nom: site.nomsSujets[q][l], n, u: site.adresse('sujet', l, q) })),
      regarde: (x.regarde ?? []).filter(([k]) => site.vues[k]?.parlent?.[c]).slice(0, 10).map((y) => vers(y, `${site.adresse('aujourdhui', l, y[0])}#${c}`)),
      // « Qui parle le plus » est un classement : il attend que toutes les presses qui pouvaient y entrer soient relues.
      quiParle: t(Object.values(v?.reste ?? {}).some((part) => part >= (parle.at(-1)?.part ?? 0)) ? 'donnees.qui.parle_de' : 'pays.qui_parle', f), regardePar: parle, courbe: x.courbe ?? [], legende: t('pays.courbe_legende', f),
      grands: (x.grands ?? []).map(([d, m, s, p]) => ({ domaine: d, nom: m, etat: controle(s, (k) => nomPays(site, l, k)), proprio: p })),
    },
  });
}
