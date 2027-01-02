// Pose le nom de l'éditeur sur les six pages « Mentions légales » d'un site déjà construit, juste avant l'envoi chez l'hébergeur.
//
//   EDITEUR_NOM=… node site/mentions.mjs <edition> <sortie> [--comptages <dossier>]
//
// Le nom ne vit que dans cette variable et dans ces six fichiers : ni la construction, ni un journal, ni un artefact ne le voient. S'il
// commence par « anonyme », les pages déjà construites sont les bonnes : elles disent la formule sans nom, et rien n'est touché.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { LANGUES, fichier } from './adresses.mjs';
import { nettoyer } from './commun/echapper.js';
import { PEAU, chargerPeau, faireCommuns } from './construire.mjs';
import { lireSite, lireTextes } from './lire.mjs';
import { page } from './page.mjs';
import { ecrite } from './pages/ecrites.mjs';
import { depasse, peser } from './poids.mjs';

export async function poserMentions({ edition, sortie, nom, comptages, textes, referentiel, peau = PEAU }) {
  const editeur = nettoyer(nom ?? '', 100); if (!editeur) throw new Error('EDITEUR_NOM absent : les mentions légales ne partent pas sans lui');
  if (/^anonyme/i.test(editeur)) return 0;
  const site = lireSite({ edition, comptages, referentiel, textes: lireTextes(textes) }); const dessin = await chargerPeau(peau);
  const { communs, enligne, depart } = faireCommuns(site, dessin); const outils = { communs, enligne, depart, ...communs };
  const la = new Set(fs.readdirSync(sortie, { recursive: true }).map((x) => x.replaceAll('\\', '/')));
  for (const l of LANGUES) {
    const v = ecrite(site, l, 'mentions', { editeur }); const f = path.join(sortie, fichier(v.u));
    // Mêmes fichiers communs, sinon la page demanderait un style ou un script qui n'existe pas dans ce dossier.
    if (!la.has(path.relative(sortie, f).replaceAll('\\', '/')) || !la.has(communs.langues[l].base.slice(1))) throw new Error(`${l} : ce dossier ne vient pas de cette édition`);
    const s = page(v, site.paroles[l], dessin, outils);
    if (!s.includes('195') || depasse({ genre: 'mentions', ...peser(v, s, dessin, communs) }).length) throw new Error(`${l} : page des mentions refusée`);
    fs.writeFileSync(f, s);
  }
  return LANGUES.length;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const a = process.argv.slice(2); const i = a.indexOf('--comptages'); const comptages = i < 0 ? undefined : a.splice(i, 2)[1]; const [edition, sortie] = a;
  if (!edition || !sortie) { console.error('EDITEUR_NOM=… node site/mentions.mjs <edition> <sortie> [--comptages <dossier>]'); process.exit(2); }
  try { const n = await poserMentions({ edition, sortie, comptages, nom: process.env.EDITEUR_NOM }); console.log(n ? `mentions légales : ${n} pages écrites` : 'mentions légales : sans nom, rien à changer'); } catch (e) { console.error(e.message); process.exit(1); }
}
