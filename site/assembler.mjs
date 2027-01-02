// Réunit les petits modules du navigateur en un seul fichier, sans rien installer. Chaque module garde ses noms pour lui.
// Ce que le code accepte : `import { a, b as c } from './x.js'` sur une ligne, et `export const|let|function|class`. Le reste arrête tout.
import fs from 'node:fs';
import path from 'node:path';

const IMPORT = /^import \{([^}]+)\} from '(\.[^']+)';$/;

// `peau` : le dossier qui remplace « ../peau/ ». `donner` : ce fichier laisse ses morceaux aux suivants, qui les prennent (`pris` : la
// liste qu'il a remplie) au lieu de les porter une deuxième fois.
export function assembler(entree, { peau, donner = null, pris = null } = {}) {
  const faits = new Map(); const sortie = [];
  const passer = (fichier) => {
    if (pris?.has(fichier)) return `globalThis.morceaux195.${pris.get(fichier)}`;
    if (faits.has(fichier)) { if (!faits.get(fichier)) throw new Error(`imports en rond : ${path.basename(fichier)}`); return faits.get(fichier); }
    faits.set(fichier, null);
    const lignes = []; const noms = [];
    for (const brute of fs.readFileSync(fichier, 'utf8').replaceAll('\r', '').split('\n')) {
      const s = brute.trim();
      if (!s || s.startsWith('//') || /^\/\*.*\*\/$/.test(s)) continue;
      const i = s.match(IMPORT);
      if (i) {
        const vers = i[2].startsWith('../peau/') ? path.join(peau, i[2].slice(8)) : path.join(path.dirname(fichier), i[2]);
        lignes.push(`const {${i[1].split(',').map((x) => x.trim().replace(/ as /, ':')).join(',')}}=${passer(vers)};`); continue;
      }
      const e = s.match(/^export (?:async )?(?:const|let|function|class) ([\w$]+)/);
      if (e) noms.push(e[1]);
      if (/^(import|export) /.test(s) && !e) throw new Error(`${path.basename(fichier)} : ligne non comprise : ${s.slice(0, 80)}`);
      lignes.push(e ? s.slice(7) : s);
    }
    const nom = `m${[...faits.values()].filter(Boolean).length}`;
    faits.set(fichier, nom);
    const corps = lignes.join('\n');
    sortie.push(noms.length ? `const ${nom}=(()=>{${corps}\nreturn{${noms.join(',')}}})();` : fichier === entree ? corps : `{${corps}}`);
    return nom;
  };
  passer(entree);
  if (donner) { for (const [f, n] of faits) if (f !== entree) donner.set(f, n); const i = sortie.pop(); sortie.push(`globalThis.morceaux195={${[...donner.values()].join(',')}};`, i); }
  return `${sortie.join('\n')}\n`;
}
// Un petit script écrit dans la page : enfermé, pour ne laisser aucun nom derrière lui.
export const enferme = (entree) => `{${assembler(entree).trim()}}`;
// Le même, pour un fichier que le navigateur demande par import() : il rend ses fonctions.
export const module = (entree, o) => { const s = assembler(entree, o); const nom = s.match(/const (m\d+)=\(\(\)=>\{(?![\s\S]*const m\d+=\(\(\)=>)/)[1]; const noms = s.match(/\nreturn\{([^}]*)\}\}\)\(\);\n$/)[1]; return `${s}export const {${noms}}=${nom};\n`; };

// Les textes que le code du navigateur demande, et pas un de plus : t('a.b.c') et t(`a.b${x}`).
export function textesUtiles(code, textes) {
  const r = {};
  const poser = (c) => { const k = c.split('.'); let o = textes; let d = r; for (const [i, x] of k.entries()) { if (o?.[x] === undefined) return; if (i === k.length - 1) d[x] = o[x]; else { d = (d[x] ??= {}); o = o[x]; } } };
  const chemins = (o, d = '') => Object.entries(o).flatMap(([k, v]) => [`${d}${k}`, ...(v && typeof v === 'object' ? chemins(v, `${d}${k}.`) : [])]);
  const tous = chemins(textes);
  for (const [, c] of code.matchAll(/'([a-z_0-9]+(?:\.[a-z_0-9]+)+)'/gi)) if (tous.includes(c)) poser(c);
  for (const [, c] of code.matchAll(/`([a-z_0-9]+\.[a-z_0-9.]*)\$\{/gi)) for (const x of tous) if (x.startsWith(c)) poser(x);
  return r;
}

export const styles = (s) => s.replace(/\/\*[\s\S]*?\*\//g, '').split('\n').map((x) => x.trim()).filter(Boolean).join('\n');
