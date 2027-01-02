// Les correctifs des actions de GitHub entrent seuls, une fois leurs essais verts. Une fois par jour :
//   node scripts/dependances.mjs        (ROBOT_ID, ROBOT_CLE, dans l'environnement « dependances », réservé à main)
// Dependabot propose ; ce programme ne lui fait pas confiance. Il ne fusionne que si chaque ligne changée remplace l'empreinte d'une action
// que nous utilisons déjà par celle d'une version plus récente du même grand numéro, et si cette empreinte est bien celle que l'auteur de
// l'action a publiée. Tout le reste attend une personne (docs/pannes.md, 8).
import crypto from 'node:crypto';
import { pathToFileURL } from 'node:url';

const API = 'https://api.github.com'; const DEPOT = '/repos/195-eyes/195-eyes';
const EXIGES = ['Essais', 'Secrets, mots interdits, identité', 'Sécurité des workflows', 'CodeQL'];
const BONS = new Set(['success', 'neutral', 'skipped']);
const LIGNE = /^\s*(?:- )?uses: ([\w.-]+\/[\w.-]+)((?:\/[\w.-]+)*)@([0-9a-f]{40}) # v(\d+)\.(\d+)\.(\d+)$/;

/** Les actions que cette proposition remplace, ou la raison de ne pas y toucher. « fichiers » : ce que GitHub dit de la différence avec main. */
export function lire(fichiers) {
  const vues = new Map();
  if (!fichiers.length) return { refus: 'rien ne change' };
  for (const f of fichiers) {
    if (!/^\.github\/workflows\/[\w-]+\.yml$/.test(f.filename) || f.status !== 'modified' || !f.patch) return { refus: 'un autre fichier que nos workflows' };
    const moins = []; const plus = [];
    for (const l of f.patch.split('\n')) if (l[0] === '-') moins.push(l.slice(1)); else if (l[0] === '+') plus.push(l.slice(1));
    if (moins.length !== plus.length || f.changes !== moins.length + plus.length) return { refus: 'des lignes ajoutées, enlevées ou non montrées' };
    for (const [i, l] of plus.entries()) {
      const a = moins[i].match(LIGNE); const b = l.match(LIGNE);
      if (!a || !b || a[1] !== b[1] || a[2] !== b[2] || moins[i].split('uses:')[0] !== l.split('uses:')[0]) return { refus: 'autre chose que la version d’une action' };
      const [x, y] = [a, b].map((m) => m.slice(4).map(Number));
      if (x[0] !== y[0]) return { refus: 'un nouveau grand numéro' };
      if (y[1] < x[1] || (y[1] === x[1] && y[2] <= x[2])) return { refus: 'une version plus ancienne' };
      vues.set(`${b[1]} v${y.join('.')}`, { depot: b[1], version: `v${y.join('.')}`, empreinte: b[3] });
    }
  }
  return { actions: [...vues.values()] };
}

/** Vrai si chaque contrôle exigé est là et vert, et si aucun autre n'est rouge ou en cours. */
export const verts = (controles) => EXIGES.every((n) => controles.some((c) => c.name === n)) && controles.every((c) => c.status === 'completed' && BONS.has(c.conclusion));

export async function passer(appel, dire = console.log) {
  const faits = [];
  for (const { number: n, user, head, base } of await appel('GET', `${DEPOT}/pulls?state=open&per_page=50`)) {
    if (user.login !== 'dependabot[bot]' || head.repo?.full_name !== '195-eyes/195-eyes' || base.ref !== 'main') continue;
    const { actions, refus } = lire(await appel('GET', `${DEPOT}/pulls/${n}/files?per_page=100`));
    if (refus) { dire(`${n} : attend une personne (${refus})`); continue; }
    let faux = null;
    for (const a of actions) if ((await appel('GET', `/repos/${a.depot}/commits/${a.version}`)).sha !== a.empreinte) faux = a.depot;
    if (faux) { dire(`::warning::${n} : l'empreinte de ${faux} n'est pas celle de son auteur`); continue; }
    const { check_runs: controles } = await appel('GET', `${DEPOT}/commits/${head.sha}/check-runs?per_page=100&filter=latest`);
    const { behind_by: retard } = await appel('GET', `${DEPOT}/compare/main...${head.sha}`);
    if (retard) { await appel('PUT', `${DEPOT}/pulls/${n}/update-branch`, { expected_head_sha: head.sha }); dire(`${n} : remise à jour, fusion au prochain passage`); continue; }
    if (!verts(controles)) { dire(`${n} : ses contrôles ne sont pas tous verts`); continue; }
    // L'empreinte : si quelqu'un a changé la branche depuis la lecture, GitHub refuse.
    await appel('PUT', `${DEPOT}/pulls/${n}/merge`, { sha: head.sha, merge_method: 'squash', commit_title: `Actions de GitHub : ${actions.map((a) => `${a.depot} ${a.version}`).join(', ')} (#${n})`, commit_message: '' });
    dire(`${n} : fusionnée`); faits.push(n);
    break; // les autres sont maintenant en retard sur main
  }
  return faits;
}

/** Un jeton d'une heure, pour ce dépôt seulement, avec le strict nécessaire. */
async function jeton(id, cle) {
  const b = (o) => Buffer.from(JSON.stringify(o)).toString('base64url'); const t = Math.floor(Date.now() / 1000);
  const tete = `${b({ alg: 'RS256', typ: 'JWT' })}.${b({ iat: t - 60, exp: t + 300, iss: id })}`;
  const appel = appeler(`${tete}.${crypto.sign('RSA-SHA256', Buffer.from(tete), cle).toString('base64url')}`);
  const { id: ici } = await appel('GET', '/orgs/195-eyes/installation');
  return (await appel('POST', `/app/installations/${ici}/access_tokens`, { repositories: ['195-eyes'], permissions: { contents: 'write', pull_requests: 'write', workflows: 'write', checks: 'read' } })).token;
}

function appeler(auth) {
  return async (methode, chemin, corps) => {
    const r = await fetch(API + chemin, { method: methode, headers: { authorization: `Bearer ${auth}`, accept: 'application/vnd.github+json', 'x-github-api-version': '2022-11-28', 'user-agent': '195-eyes' }, body: corps && JSON.stringify(corps) });
    if (!r.ok) throw new Error(`${methode} ${chemin} : ${r.status}`);
    return r.json();
  };
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  if (!process.env.ROBOT_CLE) console.log('::warning::pas de clé : rien ne se fusionne'); else await passer(appeler(await jeton(process.env.ROBOT_ID, process.env.ROBOT_CLE)));
}
