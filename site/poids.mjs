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

// Ce que l'alphabet étendu couvre : la page ne demande ce fichier que si l'un de ces signes s'y trouve, comme le fait le navigateur.
const ETENDU = /[\u0100-\u0151\u0154-\u0177\u0179-\u017f\u0192\u01a0\u01a1\u01af\u01b0\u0218-\u021b\u02c6-\u02dd\u1e80-\u1e85\u1e9e\u1ea0-\u1ef9]/;
// Les requêtes sont celles du premier écran ; le poids compte aussi les images qui viennent quand on descend (`apres`).
export function peser(v, s, peau, communs) {
  const html = gzipSync(s).length; const images = peau.pesee?.(s) ?? { avant: [], apres: [] }; const adresse = (f) => communs.images[f];
  const manifeste = s.includes('rel="manifest"') ? [communs.langues[v.l].manifeste] : [];
  const pris = new Set([communs.css, ...(s.includes(`href="${communs.icones['icone.svg']}"`) ? [communs.icones['icone.svg']] : []), ...manifeste, ...peau.policesDe(v.l).filter((p) => !p.endsWith('etendu') || ETENDU.test(s)).map((p) => communs.polices[p]), ...images.avant.map(adresse), ...[...s.matchAll(/<script type="module"[^>]* src="([^"]+)"/g)].map((m) => m[1])]);
  const somme = (us) => us.reduce((n, u) => n + communs.poids[u], 0); const js = somme([...pris].filter((u) => u.endsWith('.js')));
  return { html, js, total: html + somme([...pris, ...images.apres.map(adresse)]), requetes: 1 + pris.size };
}
export const sorte = (x) => (x.genre === 'aujourdhui' ? 'accueil' : 'autre');
export const depasse = (x) => { const b = BUDGETS[sorte(x)]; return ['total', 'js', 'requetes'].filter((k) => x[k] > b[k]); };

// Un grand pays a beaucoup de titres. Plutôt que d'arrêter le site, sa page en montre deux par pays, puis un ; la preuve garde tout.
export function ajuster(essayer, garder) {
  let x;
  for (const n of [3, 2, 1]) { x = essayer(n); x.parPays = n; if (!depasse(x).includes('total')) break; }
  garder(x);
}
