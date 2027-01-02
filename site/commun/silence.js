// Le silence électoral. Un titre porte ses heures (`silence` : des paires de dates) ; il ne se montre pas pendant ces heures,
// même dans une vieille page restée ouverte ou relue hors ligne. Il reste caché tant qu'un script n'a pas prouvé qu'on peut le montrer.
export const enSilence = (paires, debut, fin = debut) => paires.some(([a, b]) => Date.parse(a) <= fin && Date.parse(b) > debut);
export const ecrire = (paires) => paires.map((p) => p.join('/')).join(' ');
export const lirePaires = (s) => s.split(' ').map((p) => p.split('/'));
