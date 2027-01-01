// Les mots du site : `t('compte', { n: 56, de: 'de la France' })`. Un texte est une chaîne, ou un objet de formes (« one », « few »,
// « other »…) choisies par `n`. Les chiffres sont occidentaux partout, même en arabe.
import { dater, locale } from './dates.js';
import { html } from './echapper.js';

// « 195 Eyes » commence par un chiffre : dans une phrase arabe, il se lirait « Eyes 195 ». Le nom et l'adresse y sont donc isolés. `t` les
// entoure de deux signes invisibles (U+2066 et U+2069), pour un titre d'onglet, un flux, un e-mail ou un partage ; `isoler` en fait un
// <bdi> dans une page. Une adresse entière (« https://195-eyes.com/ar ») reste intacte : elle doit pouvoir se copier.
export const entourer = (s, l) => (l === 'ar' ? s.replace(/(^|[^\w/.@\u2066-])(195 Eyes|195EyesBot|(?:contact@)?195-eyes\.com)/g, '$1\u2066$2\u2069') : s);
export const isoler = (s) => (/\u2066/.test(s) ? html`${s.split(/\u2066([^\u2066\u2069]*)\u2069/).map((x, i) => (i % 2 ? html`<bdi dir="ltr">${x}</bdi>` : x))}` : s);

export function parler(l, textes) {
  // Ces outils de langue coûtent cher à fabriquer sur un petit téléphone : chacun naît à son premier usage, une seule fois.
  const outils = {}; const outil = (nom, faire) => (outils[nom] ??= faire());

  const n = (x) => outil('n', () => new Intl.NumberFormat(locale(l), { maximumFractionDigits: 1 })).format(x);
  const phrase = (cle, v) => {
    const x = cle.split('.').reduce((o, k) => o?.[k], textes);
    const s = x && typeof x === 'object' ? (v?.n === 0 && x.zero) || x[outil('pluriel', () => new Intl.PluralRules(l)).select(v?.n ?? 0)] || x.other : x;
    if (typeof s !== 'string') throw new Error(`${l} : le texte « ${cle} » manque`);
    return entourer(s, l);
  };
  const valeur = (v, k) => { if (!(k in (v ?? {}))) throw new Error(`${l} : {${k}} manque`); return typeof v[k] === 'number' ? n(v[k]) : v[k]; };
  const t = (cle, v) => phrase(cle, v).replace(/\{(\w+)\}/g, (_, k) => valeur(v, k));
  // La même phrase, en HTML : les mots sont échappés, ce qu'on y glisse aussi, sauf un morceau déjà sûr.
  t.h = (cle, v) => { const m = phrase(cle, v).split(/\{(\w+)\}/); return html`${m.map((x, i) => (i % 2 ? valeur(v, x) : x))}`; };
  t.a = (cle) => { try { return phrase(cle, { n: 1 }) !== ''; } catch { return false; } };
  t.brut = (cle) => cle.split('.').reduce((o, k) => o?.[k], textes);
  t.n = n;
  // Une part minuscule garde un chiffre : « 1 article, soit 0 % » serait faux.
  const minime = (x) => outil('minime', () => new Intl.NumberFormat(locale(l), { style: 'percent', maximumSignificantDigits: 1 })).format(x);
  t.part = (x) => { if (x > 0 && x < 0.00005) return minime(x); const d = x < 0.01 ? 2 : x < 0.1 ? 1 : 0; return outil(`part${d}`, () => new Intl.NumberFormat(locale(l), { style: 'percent', maximumFractionDigits: d })).format(x); };
  Object.assign(t, dater(l));
  t.jour = (j) => t.date(`${j.slice(0, 10)}T00:00Z`, 'UTC');
  Object.defineProperty(t, 'collation', { get: () => outil('collation', () => new Intl.Collator(l)) });
  t.l = l;
  return t;
}

// Toutes les formes d'un pays, et les mêmes avec une majuscule. `suffixe` : « 2 » pour l'autre pays de la phrase.
const majuscule = (s) => s.replace(/^\p{Ll}/u, (c) => c.toUpperCase());
export const etendre = (x, suffixe = '') => Object.fromEntries(Object.entries(x).flatMap(([k, v]) => [[k + suffixe, v], [majuscule(k) + suffixe, majuscule(v)]]));

// Le sens de lecture d'une langue. Son écriture, si elle est dite (« pa-Arab », « ks-Deva »), compte plus que la langue.
const DROITE = new Set(['ar', 'arc', 'ckb', 'dv', 'fa', 'he', 'iw', 'ks', 'nqo', 'pnb', 'ps', 'sd', 'syr', 'ug', 'ur', 'yi']);
export const sens = (l) => { const [langue, ...reste] = l.toLowerCase().split('-'); const e = reste.find((x) => x.length === 4); return (e ? /^(arab|aran|hebr|nkoo|rohg|syrc|thaa)$/.test(e) : DROITE.has(langue)) ? 'rtl' : 'ltr'; };

// Pour chercher : sans accent, sans majuscule, et les lettres arabes qu'on écrit de plusieurs façons ramenées à une seule.
export const simple = (s) => s.normalize('NFKD').replace(/[\p{M}\u0640]/gu, '').toLowerCase().replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه')
  .replace(/ß/g, 'ss').replace(/œ/g, 'oe').replace(/æ/g, 'ae').replace(/ø/g, 'o').replace(/ı/g, 'i').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
