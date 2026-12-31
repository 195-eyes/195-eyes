// Le petit programme de fond. Il ne sert qu'à relire, sans réseau, la dernière page « Aujourd'hui » ouverte. Sa copie s'efface après huit jours.
// RIEN : la phrase « aucune page n'est gardée », dans les six langues, posée par la construction.
const NOM = 'derniere-page'; const DUREE = 8 * 864e5; const DATE = '/hors-ligne/date';
const jeune = async (c) => { const d = await c.match(DATE); return !!d && Date.now() - Number(await d.text()) < DUREE; };
const balayer = async () => { if (await caches.has(NOM) && !await jeune(await caches.open(NOM))) await caches.delete(NOM); };

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(balayer().then(() => self.clients.claim())));
self.addEventListener('message', (e) => {
  const { page, fichiers } = e.data ?? {};
  if (e.origin !== self.location.origin || typeof page !== 'string' || !/^\/[a-z]{2}\/[a-z0-9-]+$/.test(page) || !Array.isArray(fichiers)) return;
  e.waitUntil((async () => {
    const communs = fichiers.filter((f) => typeof f === 'string' && /^\/x\/[\w.-]+$/.test(f)).slice(0, 20);
    const [html, ...reste] = await Promise.all([page, ...communs].map((f) => fetch(f)));
    if (!html.ok || html.redirected || reste.some((r) => !r.ok)) return;
    await caches.delete(NOM);
    const c = await caches.open(NOM);
    await Promise.all([c.put('/hors-ligne/page', html), ...communs.map((f, i) => c.put(f, reste[i])), c.put(DATE, new Response(String(Date.now())))]);
  })().catch(() => {}));
});
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== self.location.origin) return;
  const page = e.request.mode === 'navigate';
  if (!page && !u.pathname.startsWith('/x/')) return;
  e.respondWith(fetch(e.request).catch(async (erreur) => {
    await balayer();
    const r = await caches.has(NOM) && await (await caches.open(NOM)).match(page ? '/hors-ligne/page' : u.pathname);
    if (r) return r;
    if (page) return new Response(RIEN[u.pathname.slice(1, 3)] ?? RIEN.en, { status: 503, headers: { 'content-type': 'text/plain; charset=utf-8' } });
    throw erreur;
  }));
});
