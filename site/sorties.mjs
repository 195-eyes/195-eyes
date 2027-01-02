// Ce que le site donne aux machines : flux RSS, plans, robots, chiffres à télécharger, réglages de l'hébergeur.
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { LANGUES, SITE } from './adresses.mjs';
import { xml } from './commun/echapper.js';
import { formes, montrer, nomPays } from './pages/cadre.mjs';

/* ---- Flux RSS ---- */
const MAX = 30;
// Beaucoup de lecteurs de flux lisent ces deux champs comme du HTML, une fois le XML ouvert. La description s'échappe donc deux fois ;
// le titre, que d'autres montrent tel quel, n'a plus de chevrons.
const sansChevrons = (s) => String(s).replaceAll('<', '‹').replaceAll('>', '›');
function rss(site, l, { titre, detail, u, page, titres }) {
  const t = site.paroles[l]; const date = (h) => new Date(h).toUTCString();
  // Un lecteur de flux garde ce qu'il a lu et ne sait pas se taire : un titre dont un silence n'est pas fini n'y entre jamais.
  const vus = new Set(); const liste = titres.filter((x) => !x.silence && !vus.has(x.id) && vus.add(x.id)).slice(0, MAX);
  return `${xml`<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:dc="http://purl.org/dc/elements/1.1/">
<channel>
<title>${titre}</title>
<link>${SITE}${page}</link>
<atom:link href="${SITE}${u}" rel="self" type="application/rss+xml"/>
<description>${detail}</description>
<language>${l === 'pt' ? 'pt-BR' : l}</language>
<lastBuildDate>${date(site.heure)}</lastBuildDate>
<ttl>180</ttl>
${liste.map((x) => { const traduit = x.l.split('-')[0] !== l && x.t[l]; return xml`<item>
<title>${nomPays(site, l, x.de)}${l === 'fr' ? ' : ' : ': '}${sansChevrons(traduit || x.o)}</title>
<link>${x.u}</link>
<guid isPermaLink="false">195-eyes.com/${x.id}</guid>
<pubDate>${date(x.h)}</pubDate>
<dc:creator>${x.m}</dc:creator>
<description>${`${xml`${x.m}${traduit && xml`. ${x.o}. ${t('commun.titre.automatique')}`}`}`}</description>
</item>
`; })}</channel>
</rss>
`}`;
}
export function flux(site, l, c) {
  const t = site.paroles[l]; const f = formes(site, l, c); const v = site.vues[c];
  const places = v && !v.attente ? [...v.cinq[l], ...Object.values(v.parlent).sort((a, b) => b.part - a.part).flatMap((x) => x.t.slice(0, 2))] : [];
  return rss(site, l, { titre: t('suivre.flux.pays_titre', f), detail: v?.attente ? t('commun.etats.verification') : t('suivre.flux.pays_detail'), u: site.adresse('flux', l, c), page: site.adresse('aujourdhui', l, c), titres: montrer(site, places, l, MAX * 2) });
}
export const fluxSujet = (site, l, q) => rss(site, l, {
  titre: site.paroles[l]('suivre.flux.sujet_titre', { sujet: site.nomsSujets[q][l] }), detail: site.paroles[l]('suivre.flux.pays_detail'), u: site.adresse('flux-sujet', l, q), page: site.adresse('sujet', l, q), titres: montrer(site, site.sujets[q].t, l, MAX * 2),
});

/* ---- Les chiffres à télécharger ---- */
const DOSSIER = (site) => site.comptages ?? path.join(site.edition, 'comptages');
// Un fichier par jour, puis un par mois ; le plus récent d'abord.
export const jours = (site) => (site.jours ??= fs.existsSync(DOSSIER(site)) ? fs.readdirSync(DOSSIER(site)).map((f) => f.match(/^(\d{4}-\d\d(?:-\d\d)?)\.json$/)?.[1]).filter(Boolean).sort().reverse() : []);
// Un pays qui n'a pas réussi son examen n'a aucun chiffre ici non plus : son compte pourrait être faux.
const examine = (site, c) => !site.vues?.[c]?.attente || Object.keys(site.vues[c].reste ?? {}).length > 0;
export const lireJour = (site, j) => { const { lus, regards, reste, sujets } = JSON.parse(fs.readFileSync(path.join(DOSSIER(site), `${j}.json`), 'utf8')); const sans = (x) => Object.fromEntries(Object.entries(x).filter(([c]) => examine(site, c))); return { lus, regards: sans(regards), ...(reste && { reste: sans(reste) }), sujets }; };
export function csv(jour, { lus, regards }) {
  const r = ['jour,pays_regarde,pays_qui_regarde,articles,medias,articles_a_part,articles_lus,medias_lus'];
  for (const [c, x] of Object.entries(regards).sort()) for (const [de, [a, m, p]] of Object.entries(x).sort()) r.push([jour, c, de, a, m, p ?? 0, ...(lus[de] ?? ['', ''])].map((v) => (/^[\w.-]*$/.test(v) ? v : '')).join(','));
  return `${r.join('\n')}\n`;
}

/* ---- Moteurs et robots ---- */
export function plans(site, pages) {
  const r = {};
  for (const l of LANGUES) {
    const ici = pages.filter((p) => p.indexer && p.l === l && p.canonique === SITE + p.u && p.u !== '/').sort((a, b) => (a.u < b.u ? -1 : 1));
    r[`plan-${l}.xml`] = `${xml`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${ici.map((p) => xml`<url><loc>${p.canonique}</loc>${p.vit && xml`<lastmod>${site.heure}</lastmod>`}</url>
`)}</urlset>
`}`;
  }
  r['plan.xml'] = `${xml`<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${LANGUES.map((l) => xml`<sitemap><loc>${SITE}/plan-${l}.xml</loc><lastmod>${site.heure}</lastmod></sitemap>
`)}</sitemapindex>
`}`;
  return r;
}

// Ceux qui prennent des pages pour entraîner un modèle. Les moteurs et les assistants qui citent leur source restent les bienvenus.
const ENTRAINEMENT = ['AI2Bot', 'Amazonbot', 'Applebot-Extended', 'anthropic-ai', 'Bytespider', 'CCBot', 'ClaudeBot', 'cohere-training-data-crawler', 'Diffbot', 'FacebookBot', 'Google-Extended', 'GPTBot', 'ICC-Crawler', 'img2dataset', 'meta-externalagent', 'omgili', 'PanguBot', 'Timpibot', 'Webzio-Extended'];
const ASSISTANTS = ['ChatGPT-User', 'Claude-SearchBot', 'Claude-User', 'DuckAssistBot', 'MistralAI-User', 'OAI-SearchBot', 'Perplexity-User', 'PerplexityBot'];
export function robots(site) {
  const mentions = LANGUES.map((l) => `Disallow: ${site.adresse('mentions', l)}`).join('\n');
  return `# Les moteurs et les assistants sont les bienvenus. Les robots d'entraînement, non.
${ENTRAINEMENT.map((x) => `User-agent: ${x}`).join('\n')}
Disallow: /

${ASSISTANTS.map((x) => `User-agent: ${x}`).join('\n')}
Allow: /
Disallow: /d/
${mentions}

User-agent: *
Allow: /
Disallow: /d/

Sitemap: ${SITE}/plan.xml
`;
}

export function llms(site) {
  const t = site.paroles.en; const lus = Object.values(site.lus); const n = lus.reduce((s, x) => s + x.articles, 0);
  const ligne = (g, l = 'en') => `- [${site.paroles[l](`commun.onglets.${g}`)}](${SITE}${site.adresse(g, l)}): ${site.paroles[l](`commun.phrases.${g}`, formes(site, l, null))}`;
  return `# 195 Eyes

> ${t('commun.slogan')}

${t('seo.llms', { date: t.date(site.heure, 'UTC'), heure: t.heure(site.heure, 'UTC'), articles: t('commun.nombres.articles', { n }), lus: lus.length })}

## Pages

${['aujourdhui', 'sujets', 'comparer', 'inapercu', 'pays', 'donnees'].map((g) => ligne(g)).join('\n')}

## About

${['comment', 'methode', 'apropos', 'robot'].map((g) => `- [${t(`commun.pied.${g}`)}](${SITE}${site.adresse(g, 'en')})`).join('\n')}

## Languages

${LANGUES.map((l) => `- [${site.paroles[l]('commun.langue')}](${SITE}/${l}/)`).join('\n')}

## Optional

- [Data, CC BY 4.0](${SITE}${site.adresse('donnees', 'en')})
- [Sitemap](${SITE}/plan.xml)
`;
}

// La date de fin est obligatoire. Elle part de l'heure de l'édition, jamais de l'heure présente : deux constructions sont identiques.
export const securite = (site) => `Contact: mailto:security@195-eyes.com
Contact: https://github.com/195-eyes/195-eyes/security/advisories/new
Expires: ${new Date(Date.parse(site.heure) + 180 * 864e5).toISOString().slice(0, 19)}Z
Preferred-Languages: fr, en
Canonical: ${SITE}/.well-known/security.txt
Policy: https://github.com/195-eyes/195-eyes/blob/main/SECURITY.md
`;

// « dir: auto » : en arabe, le nom de l'application se lit de gauche à droite, et sa phrase de droite à gauche.
export const manifeste = (site, l, peau, icones) => { const t = site.paroles[l]; return `${JSON.stringify({
  id: '/', name: '195 Eyes', short_name: '195 Eyes', description: t('commun.slogan'), lang: l, dir: l === 'ar' ? 'auto' : 'ltr', start_url: '/', scope: '/', display: 'standalone', background_color: peau.couleur, theme_color: peau.couleur,
  icons: [{ src: icones['icone.svg'], type: 'image/svg+xml', sizes: 'any' }, ...[192, 512].flatMap((n) => ['any', 'maskable'].map((purpose) => ({ src: icones[`icone-${n}.png`], type: 'image/png', sizes: `${n}x${n}`, purpose })))],
})}\n`; };

/* ---- Les en-têtes (fichier `_headers` de l'hébergeur) ---- */
export const empreinteCsp = (s) => `'sha256-${createHash('sha256').update(s).digest('base64')}'`;
export function entetes(enligne) {
  const csp = [
    "default-src 'none'", `script-src 'self' ${Object.values(enligne).map(empreinteCsp).join(' ')}`, "style-src 'self'", "img-src 'self' data: blob:", "font-src 'self'", "connect-src 'self'", "manifest-src 'self'", "worker-src 'self'",
    "base-uri 'none'", "form-action 'none'", "frame-ancestors 'none'", "require-trusted-types-for 'script'", 'trusted-types yeux', 'upgrade-insecure-requests',
  ].join('; ');
  const permissions = ['accelerometer', 'autoplay', 'camera', 'display-capture', 'encrypted-media', 'fullscreen', 'geolocation', 'gyroscope', 'magnetometer', 'microphone', 'midi', 'payment', 'publickey-credentials-get', 'usb', 'xr-spatial-tracking'].map((x) => `${x}=()`).join(', ');
  // « ! Nom » enlève un en-tête posé par un motif plus large ; sans cela, l'hébergeur écrit les deux valeurs.
  const r = `/*
  Content-Security-Policy: ${csp}
  Strict-Transport-Security: max-age=63072000; includeSubDomains
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: strict-origin-when-cross-origin
  Cross-Origin-Opener-Policy: same-origin
  Cross-Origin-Embedder-Policy: require-corp
  Cross-Origin-Resource-Policy: same-origin
  Permissions-Policy: ${permissions}, web-share=(self), clipboard-write=(self)
/d/*
  X-Robots-Tag: noindex
/donnees/*
  ! Cross-Origin-Resource-Policy
  Cross-Origin-Resource-Policy: cross-origin
  Access-Control-Allow-Origin: *
/partage.png
  ! Cross-Origin-Resource-Policy
  Cross-Origin-Resource-Policy: cross-origin
  ! Cache-Control
  Cache-Control: public, max-age=86400
/p/*
  ! Cross-Origin-Resource-Policy
  Cross-Origin-Resource-Policy: cross-origin
  ! Cache-Control
  Cache-Control: public, max-age=86400
/x/*
  ! Cache-Control
  Cache-Control: public, max-age=31536000, immutable
`;
  const longue = r.split('\n').find((x) => x.length > 2000); if (longue) throw new Error(`_headers : une ligne de ${longue.length} signes, 2 000 au plus`);
  return r;
}
