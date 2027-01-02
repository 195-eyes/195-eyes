// Les budgets de poids, mesurés sur chaque page par la construction. Une page trop lourde arrête tout : la page d'avant reste en ligne.
// Ce qui est compté : la première visite, sans rien en mémoire. gzip pèse un peu plus que ce que l'hébergeur envoie vraiment.
import { gzipSync } from 'node:zlib';

const KO = 1024;
export const BUDGETS = {
  accueil: { total: 450 * KO, js: 90 * KO, requetes: 10 },
  autre: { total: 320 * KO, js: 60 * KO, requetes: 8 },
  petit: 90 * KO, // un petit fichier demandé après un geste
  fichiers: 10_000, octets: 20 * KO * KO, // l'hébergeur refuse au-delà de 20 000 fichiers et de 25 Mio par fichier
};

export function peser(v, s, peau, communs) {
  const html = gzipSync(s).length;
  const pris = new Set([communs.css, communs.icones['icone.svg'], communs.langues[v.l].manifeste, ...peau.policesDe(v.l).map((p) => communs.polices[p]), ...[...s.matchAll(/<script type="module"[^>]* src="([^"]+)"/g)].map((m) => m[1])]);
  const js = [...pris].filter((u) => u.endsWith('.js')).reduce((n, u) => n + communs.poids[u], 0);
  return { html, js, total: html + [...pris].reduce((n, u) => n + communs.poids[u], 0), requetes: 1 + pris.size };
}
export const sorte = (x) => (x.genre === 'aujourdhui' ? 'accueil' : 'autre');
export const depasse = (x) => { const b = BUDGETS[sorte(x)]; return ['total', 'js', 'requetes'].filter((k) => x[k] > b[k]); };

// Un grand pays a beaucoup de titres. Plutôt que d'arrêter le site, sa page en montre deux par pays, puis un ; la preuve garde tout.
export function ajuster(essayer, garder) {
  let x;
  for (const n of [3, 2, 1]) { x = essayer(n); x.parPays = n; if (!depasse(x).includes('total')) break; }
  garder(x);
}
