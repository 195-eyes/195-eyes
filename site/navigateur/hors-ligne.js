// Le petit programme de fond. Il ne sert qu'à relire, sans réseau, la dernière page « Aujourd'hui » ouverte. Sa copie s'efface après huit jours.
// RIEN : la phrase « aucune page n'est gardée », dans les six langues, posée par la construction.
const NOM = 'derniere-page'; const DUREE = 8 * 864e5; const DATE = '/hors-ligne/date'; const PAGE = '/hors-ligne/page'; const OU = '/hors-ligne/adresse';
const mot = (s) => new Response(s);
const jeune = async (c) => { const d = await c.match(DATE); return !!d && Date.now() - Number(await d.text()) < DUREE; };
// Une seule chose à la fois : sinon le balayage du démarrage peut effacer la copie pendant qu'elle s'écrit.
let file = Promise.resolve();
const tour = (f) => { const r = file.then(f); file = r.catch(() => {}); return r; };
const balayer = () => tour(async () => { if (await caches.has(NOM) && !await jeune(await caches.open(NOM))) await caches.delete(NOM); });

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(balayer().then(() => self.clients.claim())));
self.addEventListener('message', (e) => {
  // La page est celle qui écrit, d'après le navigateur, pas celle qu'elle dit être. Ses fichiers se lisent dans son HTML et son style : le message dit seulement lesquels elle a pris.
  const { fichiers } = e.data ?? {}; if (e.origin !== self.location.origin || !e.source?.id || !Array.isArray(fichiers)) return;
  e.waitUntil((async () => {
    const u = new URL((await self.clients.get(e.source.id))?.url ?? '/', self.location.origin); const page = u.pathname;
    if (u.origin !== self.location.origin || !/^\/[a-z]{2}\/[a-z0-9-]+$/.test(page)) return;
    const html = await fetch(page); if (!html.ok || html.redirected) return;
    const nommes = (s) => [...new Set(s.match(/\/x\/[\w-][\w.-]*/g) ?? [])]; const source = await html.text(); const siens = nommes(source);
    const styles = await Promise.all(siens.filter((f) => /\.(css|js)$/.test(f)).map(async (f) => (await fetch(f)).text()));
    const communs = [...new Set([...siens, ...nommes(styles.join('\n'))])].filter((f) => fichiers.includes(f)).slice(0, 20);
    const reste = await Promise.all(communs.map((f) => fetch(f)));
    if (reste.some((r) => !r.ok)) return;
    // La copie sait qu'elle en est une : la page le dira, même si l'appareil se croit en ligne.
    const texte = source.replace('<html ', '<html data-copie ');
    await tour(async () => {
      await caches.delete(NOM);
      const c = await caches.open(NOM);
      // La date vient en dernier : sans elle, la copie ne compte pas. Une écriture coupée ne laisse donc jamais une moitié de page.
      await Promise.all([c.put(PAGE, new Response(texte, { headers: [...html.headers].filter(([k]) => !/^content-(encoding|length)$/.test(k)) })), c.put(OU, mot(page)), ...communs.map((f, i) => c.put(f, reste[i]))]);
      await c.put(DATE, mot(String(Date.now())));
    });
  })().catch(() => {}));
});
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== self.location.origin) return;
  const page = e.request.mode === 'navigate';
  if (!page && !u.pathname.startsWith('/x/')) return;
  e.respondWith(fetch(e.request).catch(async (erreur) => {
    await balayer();
    const c = await caches.has(NOM) && await caches.open(NOM);
    // Une autre adresse mène à celle de la page gardée : le titre, l'adresse et le contenu parlent toujours du même pays.
    const ou = c && page && await (await c.match(OU))?.text();
    if (ou && u.pathname !== ou) return Response.redirect(ou, 302);
    const r = c && await c.match(page ? PAGE : u.pathname);
    if (r) return r;
    if (page) return new Response(RIEN[u.pathname.slice(1, 3)] ?? RIEN.en, { status: 503, headers: { 'content-type': 'text/plain; charset=utf-8' } });
    throw erreur;
  }));
});
