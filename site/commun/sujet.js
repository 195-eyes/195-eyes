// La réponse à « quels pays parlent de ce sujet ? » : la même dans une page toute prête et dans la recherche du navigateur.
// `brut` : { c: code, n: nom, p: [[pays, articles, médias, première heure]…], t: [titres pliés] }
import { controle, deplier, lienTraduit, memeLangue } from './titre.js';

export function reponse(brut, l, nomPays, lus, auMoins = false) {
  const pays = brut.p.map(([code, articles, medias, depuis]) => ({ code, nom: nomPays(code), articles, medias, depuis }));
  const premier = [...pays].sort((a, b) => (a.depuis < b.depuis ? -1 : a.depuis > b.depuis ? 1 : a.code < b.code ? -1 : 1))[0];
  return { code: brut.c, nom: brut.n, n: pays.length, lus, auMoins, pays, premier: premier.code, depuis: premier.depuis, titres: brut.t.map(deplier).map((x) => vueTitre(x, l, nomPays)) };
}

// Un titre déplié, tel que la peau l'attend. Les mots surlignés n'existent que dans « Comparer ».
export const vueTitre = (x, l, nomPays) => ({
  ...x, pays: nomPays(x.de), etat: controle(x.etat, nomPays), ut: memeLangue(x.l, l) ? null : lienTraduit(x.u, l), mots: { o: [[x.o, false]], t: x.t && [[x.t, false]] },
});
