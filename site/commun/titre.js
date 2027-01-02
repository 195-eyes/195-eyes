// Un titre de presse, tel qu'une page le montre : prêt à la construction, ou déplié d'un petit fichier par le navigateur.
import { nettoyer } from './echapper.js';

export const memeLangue = (a, l) => a.split('-')[0].toLowerCase() === l;
// Montrable dans une langue : écrit dans cette langue, ou traduit vers elle.
export const dansLangue = (x, l) => memeLangue(x.l, l) || !!x.t[l];

// Un service public de traduction, par un simple lien. C'est le seul endroit où son adresse est écrite.
export const lienTraduit = (u, l) => `https://translate.google.com/translate?sl=auto&tl=${l === 'pt' ? 'pt-BR' : l}&u=${encodeURIComponent(u)}`;

// Les caractères à surligner sont comptés en signes, dans le titre tel que la chaîne l'a lu. Si le nettoyage a changé autre chose
// que des bords, on ne sait plus où ils sont : dans le doute, rien n'est surligné.
export function morceaux(brut, propre, plages) {
  if (!plages?.length || !brut) return [[propre, false]];
  const c = [...brut]; const r = []; let fin = 0;
  for (const [a, b] of [...plages].sort((x, y) => x[0] - y[0])) {
    if (!(a >= fin && b > a && b <= c.length)) return [[propre, false]];
    if (a > fin) r.push([c.slice(fin, a).join(''), false]);
    r.push([c.slice(a, b).join(''), true]);
    fin = b;
  }
  if (fin < c.length) r.push([c.slice(fin).join(''), false]);
  const nets = r.map(([s, m]) => [nettoyer(`|${s}|`, 1e4).slice(1, -1), m]);
  return nets.map(([s]) => s).join('') === propre ? nets : [[propre, false]];
}

// Qui contrôle ce média : le nom de l'État, et s'il s'agit d'un média privé dont la ligne est contrôlée (« MA* », chaine/registre.py).
export const controle = (e, nom) => (e ? { nom: nom(e.slice(0, 2)), prive: e.endsWith('*') } : null);

// Ce qu'un petit fichier garde d'un titre, dans une langue : une liste courte, sans nom de champ.
export const plier = (x, l) => { const v = [x.id, x.u, x.m, x.de, x.h, x.l, x.o, memeLangue(x.l, l) ? 0 : x.t[l], x.reprises || 0, x.etat || 0, x.silence || 0, x.proprio || 0, x.reponse || 0]; while (!v.at(-1)) v.pop(); return v; };
export const deplier = ([id, u, m, de, h, l, o, t, reprises, etat, silence, proprio, reponse]) => ({ id, u, m, de, h, l, o, t: t || null, reprises: reprises || 0, etat: etat || null, silence: silence || null, proprio: proprio || null, reponse: reponse || null });
