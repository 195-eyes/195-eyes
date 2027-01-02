// Toutes les adresses du site : courtes, traduites, en anglais pour l'arabe. Une page garde son adresse pour toujours.
export const SITE = 'https://195-eyes.com';
export const LANGUES = ['fr', 'en', 'es', 'pt', 'ar', 'de'];
export const ONGLETS = ['aujourdhui', 'sujets', 'comparer', 'inapercu', 'pays', 'donnees'];
export const ECRITES = ['comment', 'methode', 'apropos', 'mentions', 'confidentialite', 'robot'];

// Un nom devenu adresse. L'allemand écrit « oe » pour « ö » ; les autres perdent leurs accents.
export function abreger(nom, l) {
  let s = nom.toLowerCase();
  if (l === 'de') s = s.replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue');
  return s.replace(/ß/g, 'ss').replace(/œ/g, 'oe').replace(/æ/g, 'ae').replace(/ø/g, 'o').replace(/ı/g, 'i').replace(/&/g, ' ')
    .normalize('NFKD').replace(/\p{M}/gu, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60).replace(/-+$/, '');
}

// Deux objets de même nom ne partagent jamais une adresse : le second prend son code.
export function reperes(objets, mots) {
  const r = Object.fromEntries(LANGUES.map((l) => [l, new Map()]));
  for (const l of LANGUES) {
    const pris = new Set([...Object.values(mots[l]), '404', 'index', 'flux', 'robot', '']);
    for (const { code, noms } of objets) {
      let s = abreger(noms[l === 'ar' ? 'en' : l] ?? noms.en ?? '', l);
      if (pris.has(s)) s = `${s ? `${s}-` : ''}${code.toLowerCase()}`;
      if (pris.has(s)) throw new Error(`deux pages à la même adresse : ${l}/${s}`);
      pris.add(s);
      r[l].set(code, s);
    }
  }
  return r;
}

// Une adresse se demande par genre de page : adresse('inapercu', 'fr', 'BR') → /fr/passe-inapercu/bresil
// `mots` : le nom de chaque genre dans chaque langue, écrit dans les textes (« seo.adresses »).
export function carte(pays, sujets, mots) {
  const p = reperes(pays, mots); const s = reperes(sujets, mots);
  return (genre, l, code) => {
    if (genre === 'aujourdhui') return code ? `/${l}/${p[l].get(code)}` : `/${l}/`;
    if (genre === 'racine') return '/';
    if (genre === 'sujet') return s[l].has(code) ? `/${l}/${mots[l].sujets}/${s[l].get(code)}` : `/${l}/${mots[l].sujets}#${code}`;
    if (genre === 'flux') return `/${l}/flux/${p[l].get(code)}.xml`;
    if (genre === 'flux-sujet') return `/${l}/flux/${mots[l].sujets}/${s[l].get(code)}.xml`;
    const mot = genre === 'robot' ? 'robot' : mots[l][genre];
    if (!/^[a-z0-9-]+$/.test(mot ?? '')) throw new Error(`adresse inconnue : ${l} ${genre}`);
    return code ? `/${l}/${mot}/${p[l].get(code)}` : `/${l}/${mot}`;
  };
}
// L'adresse servie n'a pas « .html » : l'hébergeur l'enlève. Le fichier, lui, l'a.
export const fichier = (u) => (u.endsWith('/') ? `${u.slice(1)}index.html` : /\.[a-z]+$/.test(u) ? u.slice(1) : `${u.slice(1)}.html`);
