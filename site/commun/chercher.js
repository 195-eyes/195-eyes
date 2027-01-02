// La recherche d'un sujet, en deux petits fichiers : l'un d'après les trois premières lettres d'un mot, l'autre d'après le sujet choisi. La
// construction les range et le navigateur les retrouve avec les mêmes trois fonctions.
import { simple } from './mots.js';

// En arabe, « التضخم » et « تضخم » sont le même mot : l'article ne compte pas.
export const motsDe = (s) => simple(s).split(' ').filter(Boolean).map((m) => m.replace(/^ال(?=..)/, ''));
// Ce qui range un nom : les trois premières lettres de chacun de ses mots, ou le mot entier s'il est plus court (« IA »).
export const cles = (s) => { const m = motsDe(s); const longs = m.filter((x) => x.length > 2); return (longs.length ? longs : m).map((x) => x.slice(0, 3)); };
export const casier = (cle, combien) => { let h = 2166136261; for (const c of cle) h = Math.imul(h ^ c.codePointAt(0), 16777619); return ((h ^ (h >>> 15)) >>> 0) % combien; };
// Le nom d'un pays, tapé comme il vient : sans accent ni majuscule, avec ou sans espaces (« hongkong », « U.S.A. »), avec ou sans l'article
// arabe. Le début de chaque mot compte : « arabes » trouve « Émirats arabes unis ». `preparer` se fait une fois, `designe` à chaque lettre tapée.
export const preparer = (noms) => noms.map((s) => [simple(s).split(' '), motsDe(s)]);
export const designe = (tape, noms) => { const q = [simple(tape).replaceAll(' ', ''), motsDe(tape).join('')]; return noms.some((n) => n.some((m, k) => m.some((_, i) => m.slice(i).join('').startsWith(q[k])))); };
export const convient = (mots, noms) => noms.some((s) => { const ici = motsDe(s); return mots.every((m) => ici.some((x) => x.startsWith(m))); });
