// L'horloge de 195 Eyes. Elle se réveille toutes les demi-heures, regarde si la fabrique a travaillé, la relance si besoin, et écrit
// quand rien n'y fait. Au bout de six jours sans édition, elle met en ligne la version de sommeil : le même site, sans ses titres, qui ne
// doivent pas vivre plus de huit jours. Aucune adresse publique : seulement ce réveil. Elle ne se souvient de rien : tout se déduit de l'heure.
const FABRIQUE = 'https://api.github.com/repos/195-eyes/195-eyes/actions';
const MINUTE = 60_000;
const HEURE = 60 * MINUTE;
const JOUR = 24 * HEURE;
export const PERIODE = 30 * MINUTE;
const RYTHME = 2 * HEURE + 50 * MINUTE; // une mise à jour toutes les trois heures
const TROP = 9 * HEURE; // trois mises à jour manquées
const RAPPEL = 3 * JOUR; // une seconde chance, si le premier message s'est perdu
const FIN = 6 * JOUR; // les plus vieux titres d'une édition ont déjà deux jours (site/lire.mjs)
const ECHEC = FIN + 12 * HEURE; // elle a essayé vingt-quatre fois d'endormir le site : il faut quelqu'un
const HEBERGEUR = 'https://api.cloudflare.com/client/v4';
const RATEES = new Set(['failure', 'timed_out', 'startup_failure', 'cancelled']);

/** Ce qu'il faut faire, d'après l'état de la fabrique et l'heure de la dernière édition vue sur le site.
 *  « etat » : celui du travail chez GitHub, ou rien si GitHub n'a pas répondu en entier. */
export function decider({ maintenant, etat, courses = [], edition, dort = false }) {
  const r = [];
  if (etat === 'disabled_inactivity') r.push({ geste: 'rallumer' }); // coupé à la main : quelqu'un l'a voulu (docs/urgence.md)
  const [derniere] = courses;
  const enCours = courses.find((c) => c.status !== 'completed');
  if (etat !== 'active' && etat !== 'disabled_inactivity') {
    // Rien à lancer : ou bien on ne sait pas ce qui tourne, ou bien tout est coupé exprès.
  } else if (enCours) {
    if (maintenant - Date.parse(enCours.run_started_at ?? enCours.created_at) > RYTHME) r.push({ geste: 'arreter', id: enCours.id });
  } else if (!derniere || maintenant - Date.parse(derniere.created_at) >= RYTHME) {
    r.push({ geste: 'lancer' });
  } else if (RATEES.has(derniere.conclusion) && derniere.run_attempt < 3) {
    r.push({ geste: 'relancer', id: derniere.id });
  }
  // Le site dit lui-même de quand il date. S'il ne répond pas : la dernière mise à jour réussie.
  const vue = edition ?? Math.max(...courses.filter((c) => c.conclusion === 'success').map((c) => Date.parse(c.updated_at)));
  const age = maintenant - vue;
  const passe = (limite) => age >= limite && age - PERIODE < limite; // le moment où l'on passe une limite n'arrive qu'une fois
  if (passe(TROP) || passe(RAPPEL)) r.push({ geste: 'ecrire', depuis: vue, quoi: 'retard' });
  // Seulement si le site lui-même dit son âge : une panne de lecture ne doit pas endormir un site qui va bien.
  if (edition && !dort && age >= FIN) r.push({ geste: 'endormir' });
  // Les titres auraient dû s'effacer, et nous n'en savons rien ou n'y arrivons pas : un message par jour.
  if (!dort && age >= ECHEC && Math.floor((age - ECHEC) / JOUR) !== Math.floor((age - PERIODE - ECHEC) / JOUR)) r.push({ geste: 'ecrire', depuis: vue, quoi: 'titres' });
  return r;
}

export function message(depuis, quoi = 'retard') {
  const quand = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'long', timeStyle: 'short', timeZone: 'Europe/Paris' }).format(depuis);
  if (quoi === 'titres') {
    return {
      subject: '195 Eyes : des titres trop vieux sont peut-être encore en ligne',
      text: [
        `Ce qui se passe : la dernière mise à jour date du ${quand}, heure de Paris. La machine devait effacer les titres toute seule, et elle n’y arrive pas, ou elle ne peut pas le vérifier.`,
        'Ce que voient les visiteurs : les titres se cachent tout seuls dans leur navigateur, mais ils restent dans les fichiers du site.',
        'Ce qu’il faut faire : retirer le site d’Internet, ou le remettre en marche. Les deux gestes sont dans docs/urgence.md.',
        'Si tu as encore Claude Code, colle cette phrase dans le dossier du site : « Les titres de 195 Eyes ne s’effacent pas : lis docs/urgence.md et répare. »',
        'Tu recevras ce message une fois par jour tant que ce n’est pas réglé.',
      ].join('\n\n'),
    };
  }
  return {
    subject: '195 Eyes : le site ne se met plus à jour',
    text: [
      `Ce qui se passe : la dernière mise à jour date du ${quand}, heure de Paris. La machine a essayé de se relancer toute seule, sans y arriver.`,
      'Ce que voient les visiteurs : le site marche, avec les titres de cette heure-là. Il affiche cette heure.',
      'Si tu ne fais rien : la machine continue d’essayer toutes les demi-heures. Au bout de six jours, les titres s’effacent et il reste les chiffres.',
      'Si tu as encore Claude Code, colle cette phrase dans le dossier du site : « Le site 195 Eyes ne se met plus à jour : lis docs/pannes.md, trouve pourquoi et répare. »',
      'Si ça dure, tu recevras un seul rappel, au bout de trois jours.',
    ].join('\n\n'),
  };
}

const b64 = (x) => btoa(typeof x === 'string' ? x : String.fromCharCode(...new Uint8Array(x))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');

/** Un jeton d'une heure, qui ne sait que relancer les mises à jour de ce dépôt. */
async function jeton(env, maintenant) {
  const s = Math.floor(maintenant / 1000);
  const corps = `${b64(JSON.stringify({ alg: 'RS256', typ: 'JWT' }))}.${b64(JSON.stringify({ iat: s - 60, exp: s + 300, iss: env.APPLICATION }))}`;
  const der = Uint8Array.from(atob(env.CLE_APPLICATION.replace(/-----[^-]+-----|\s/g, '')), (c) => c.charCodeAt(0));
  const cle = await crypto.subtle.importKey('pkcs8', der, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['sign']);
  const signe = `${corps}.${b64(await crypto.subtle.sign('RSASSA-PKCS1-v1_5', cle, new TextEncoder().encode(corps)))}`;
  const r = await demander(`https://api.github.com/app/installations/${env.INSTALLATION}/access_tokens`, signe, 'POST', { repositories: ['195-eyes'], permissions: { actions: 'write' } });
  return (await r.json()).token;
}

async function demander(url, cle, method = 'GET', corps) {
  const r = await fetch(url, {
    method,
    headers: { authorization: `Bearer ${cle}`, accept: 'application/vnd.github+json', 'x-github-api-version': '2022-11-28', 'user-agent': '195-eyes-horloge', ...(corps && { 'content-type': 'application/json' }) },
    body: corps && JSON.stringify(corps),
    signal: AbortSignal.timeout(20_000),
  });
  if (!r.ok) throw new Error(`${method} ${new URL(url).pathname.split('/').slice(-2).join('/')} : ${r.status}`);
  return r;
}

/** L'heure de l'édition que voit un visiteur, et si le site dort déjà. */
async function vueSurLeSite(env) {
  try {
    const r = await fetch(`${env.SITE}/etat.json`, { headers: env.LAISSEZ_PASSER ? { 'x-laissez-passer': env.LAISSEZ_PASSER } : {}, signal: AbortSignal.timeout(20_000) });
    const { heure, sommeil } = await r.json(); const t = Date.parse(heure);
    return Number.isFinite(t) ? { edition: t, dort: sommeil === true } : {};
  } catch {
    return {};
  }
}

/** Met en ligne la dernière version de sommeil déposée par la fabrique (scripts/publier.mjs --deposer). La clé ne sait toucher qu'à ce Worker. */
async function endormir(env) {
  const base = `${HEBERGEUR}/accounts/${env.COMPTE}/workers/scripts/${env.WORKER}`;
  const versions = (await (await demander(`${base}/versions?deployable=true`, env.CLE_SITE)).json()).result?.items ?? [];
  const [choisie] = versions.filter((v) => v.annotations?.['workers/tag'] === 'sommeil').sort((a, b) => b.number - a.number);
  if (!choisie) throw new Error('aucune version de sommeil');
  await demander(`${base}/deployments`, env.CLE_SITE, 'POST', { strategy: 'percentage', versions: [{ version_id: choisie.id, percentage: 100 }] });
}

async function agir(g, cle, env) {
  const flux = `${FABRIQUE}/workflows/edition.yml`;
  if (g.geste === 'rallumer') await demander(`${flux}/enable`, cle, 'PUT');
  if (g.geste === 'lancer') await demander(`${flux}/dispatches`, cle, 'POST', { ref: 'main' });
  if (g.geste === 'relancer') await demander(`${FABRIQUE}/runs/${g.id}/rerun-failed-jobs`, cle, 'POST');
  if (g.geste === 'arreter') await demander(`${FABRIQUE}/runs/${g.id}/cancel`, cle, 'POST');
  if (g.geste === 'endormir') await endormir(env);
  if (g.geste === 'ecrire') {
    for (let n = 1; ; n++) {
      try { await env.COURRIER.send({ from: { email: 'contact@195-eyes.com', name: '195 Eyes' }, to: env.DESTINATAIRE, ...message(g.depuis, g.quoi) }); return; } catch (e) { if (n === 3) throw e; }
    }
  }
}

export default {
  async scheduled(reveil, env) {
    const maintenant = reveil.scheduledTime;
    const vue = await vueSurLeSite(env);
    let [etat, courses, cle] = [undefined, [], ''];
    try {
      cle = await jeton(env, maintenant);
      const { state } = await (await demander(`${FABRIQUE}/workflows/edition.yml`, cle)).json();
      courses = (await (await demander(`${FABRIQUE}/workflows/edition.yml/runs?branch=main&per_page=30`, cle)).json()).workflow_runs;
      etat = state; // seulement quand on sait aussi ce qui tourne
    } catch (e) {
      console.log(`GitHub ne répond pas : ${e.message}`);
    }
    // Un geste refusé n'empêche pas les suivants, surtout pas le message.
    for (const g of decider({ maintenant, etat, courses, ...vue })) {
      if (!cle && !['ecrire', 'endormir'].includes(g.geste)) continue;
      await agir(g, cle, env).then(() => console.log(g.geste), (e) => console.log(`${g.geste} : ${e.message}`));
    }
  },
};
