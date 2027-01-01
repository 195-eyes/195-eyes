// Le seul endroit du site où un texte devient du HTML, du XML ou du JSON posé dans une page. Il sert à la construction et dans
// le navigateur. Les titres viennent d'inconnus : html`…` échappe tout ce qu'on lui donne, sauf ce qu'il a fabriqué lui-même.
const SIGNES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
class Sur {
  #s;
  constructor(s) { this.#s = s; }
  toString() { return this.#s; }
}
const texte = (v) => (v == null || v === false || v === true ? '' : Array.isArray(v) ? v.map(texte).join('')
  : v instanceof Sur ? `${v}` : String(v).replace(/[&<>"']/g, (c) => SIGNES[c]));

export const html = (morceaux, ...v) => new Sur(morceaux.reduce((s, m, i) => s + texte(v[i - 1]) + m));
export const xml = html;
// Un bloc de données dans une page : « < » s'écrit autrement, donc rien ne peut fermer la balise.
export const json = (o) => new Sur(JSON.stringify(o).replace(/[<>&\u2028\u2029]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}`));
// Seulement pour un fichier du dépôt (un dessin, un script) ; un essai tient la liste de ceux qui s'en servent.
export const duDepot = (s) => new Sur(String(s));
export const estSur = (v) => v instanceof Sur;

// Ni caractère de contrôle, ni inversion du sens de lecture, ni lettre invisible. Les deux jointures (200C, 200D) restent : le persan
// et les langues de l'Inde en ont besoin. Les accents empilés s'arrêtent à six.
const INVISIBLES = /[\p{Noncharacter_Code_Point}\p{Cc}\p{Cs}\p{Co}\u00ad\u061c\u180e\u200b\u200e\u200f\u202a-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb\u{e0000}-\u{e007f}]/gu;
export function nettoyer(s, max = 300) {
  const t = String(s ?? '').replace(/[\t\n\v\f\r\u0085\u2028\u2029]+/g, ' ').replace(INVISIBLES, '').replace(/(\p{M}{6})\p{M}+/gu, '$1').replace(/ {2,}/g, ' ').trim();
  const c = [...t];
  return c.length > max ? `${c.slice(0, max - 1).join('').trimEnd()}…` : t;
}

// Un lien vers un article : https, chez le média et nulle part ailleurs. Sinon rien.
export function lien(u, domaine) {
  let a; let d;
  try { a = new URL(u); d = new URL(`https://${domaine}/`).hostname; } catch { return null; }
  if (a.protocol !== 'https:' || a.username || a.password || a.port || a.href.length > 2000 || !d.includes('.')) return null;
  return a.hostname === d || a.hostname.endsWith(`.${d}`) ? a.href : null;
}

// Dans le navigateur, la politique de contenu refuse toute chaîne posée comme du HTML ; cette porte est la seule.
const regle = globalThis.trustedTypes?.createPolicy('yeux', {
  createHTML: (s) => s,
  createScriptURL: (s) => { if (s !== '/hors-ligne.js') throw new TypeError('script inconnu'); return s; },
});
const signer = (h) => { if (!(h instanceof Sur)) throw new TypeError('ce texte n’est pas passé par html`…`'); return regle ? regle.createHTML(`${h}`) : `${h}`; };
export const poser = (el, h) => { el.innerHTML = signer(h); };
export const programme = () => (regle ? regle.createScriptURL('/hors-ligne.js') : '/hors-ligne.js');
