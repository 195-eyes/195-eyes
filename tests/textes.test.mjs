// Les mots du site : mêmes clés, mêmes variables, et la charte d'écriture tenue dans chaque langue présente.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { test } from 'node:test';
import { designe, preparer } from '../site/commun/chercher.js';
import { dater } from '../site/commun/dates.js';
import { entourer, etendre, isoler, parler, simple } from '../site/commun/mots.js';
import { lireTextes } from '../site/lire.mjs';
import { titrer } from '../site/pages/cadre.mjs';

const DOSSIER = new URL('../site/textes/', import.meta.url);
const lire = (nom, base = DOSSIER) => JSON.parse(fs.readFileSync(new URL(nom, base), 'utf8'));
const LANGUES = ['fr', 'en', 'es', 'pt', 'ar', 'de'].filter((l) => fs.existsSync(new URL(`${l}.json`, DOSSIER)));
const TEXTES = Object.fromEntries(LANGUES.map((l) => [l, lire(`${l}.json`)]));
const LIENS = lire('liens.json');
const AUTRES = lire('autres-noms.json');
const PAYS = lire('../referentiel/pays.json', new URL('../site/', import.meta.url)).pays;
const FORMES = ['nom', 'pays', 'du_pays', 'en_pays', 'presse'];
const CLDR = new Set(['zero', 'one', 'two', 'few', 'many', 'other']);

const pluriel = (x) => typeof x === 'object' && Object.keys(x).length > 0 && Object.keys(x).every((k) => CLDR.has(k));
/** Une ligne par texte : [clé, chaîne ou pluriel]. */
const plat = (x, k = '') => (typeof x === 'string' || pluriel(x) ? [[k, x]] : Object.entries(x).flatMap(([c, v]) => plat(v, k ? `${k}.${c}` : c)));
/** Les formes de « votre pays » : chaque langue a les siennes, comme pour un vrai pays. */
const communes = (lignes) => lignes.filter(([k]) => !k.startsWith('commun.vous.'));
const chaines = (x) => (typeof x === 'string' ? [x] : Object.values(x));
const variables = (s) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]);
/** « du_pays », « presse », « Presse » : le même pays, à la forme que la langue demande. */
const famille = (v) => {
  const bas = v[0].toLowerCase() + v.slice(1);
  if (/^liste_(\w+_)?pays$/.test(bas)) return 'liste_pays';
  const m = bas.match(/^(nom|(?:[a-z]+_)?(?:pays|presse)(?:_[a-z]+)?)(2?)$/);
  return m ? `pays${m[2]}` : v;
};
const liens = (s) => [...s.matchAll(/\]\((\w+)\)/g)].map((m) => m[1]);
const ensemble = (xs) => [...new Set(xs)].sort();

/** Ce que la charte refuse, dans toutes les langues. */
const PARTOUT = [
  [/[–—―]|(^|\s)-(\s|$)/m, 'tiret décoratif'],
  [/[!¡]/, 'point d’exclamation'],
  [/\p{Extended_Pictographic}/u, 'emoji'],
  [/[·•|]/, 'signe décoratif'],
  [/…|\.\.\./, 'points de suspension'],
  [/195 ?eyes ?\. ?com/i, 'adresse sans son tiret'],
  [/195[-\u00a0]Eyes(?!\.)|195eyes(?!bot)|195 eyes/, 'nom du site mal écrit'],
  [/ {2}|^ | $/m, 'espace en trop'],
  [/<\/?[a-z]/i, 'balise'],
];
/** Superlatifs, réclame, jargon ; puis ce que le site n'a pas et dont il ne parle pas ; puis un pays seul auteur d'un récit. */
const PAR_LANGUE = {
  fr: [
    [/découvr|plonge[rz]|explore[rz]|incroyable|exceptionnel|révolution|unique|meilleur|ultime|inédit|puissant|innovant|immersi|incontournable|passionnant|n[’']hésitez|au cœur d|à l[’']ère/i, 'réclame'],
    [/cliquez|oups|désolé|chargement|utilisateur|plateforme/i, 'jargon'],
    [/\b(sans|aucun|créer|votre|mon) compte\b|notification|newsletter|lettre d[’']information|inscri(re|vez|ption)|abonne/i, 'ce que le site n’a pas'],
    [/\bIA\b|intelligence artificielle/, 'mention de l’IA'],
    [/\{(pays|nom)2?\} (n[’']en |ne |n[’']|en )?(raconte|parle|dit|pense|écrit|voit|se tait|ignore)/i, 'un pays seul auteur d’un récit'],
    [/ne parlent? pas de (vous|votre)/i, 'un œil fermé ne dit pas cela'],
    [/ [:;?»%]|« /, 'espace ordinaire devant ou après un signe double'],
    [/'/, 'apostrophe droite'],
  ],
  en: [
    [/discover|dive in|explore|amazing|incredible|unique|\bbest\b|ultimate|powerful|seamless|unlock|cutting.edge|delve|groundbreaking|must.read|feel free/i, 'réclame'],
    [/click|oops|sorry|loading|\busers?\b|platform/i, 'jargon'],
    [/\b(no|your|an) account\b|sign (up|in)|subscri|notification|newsletter/i, 'ce que le site n’a pas'],
    [/\bAI\b|artificial intelligence/, 'mention de l’IA'],
    [/\{(pays|nom)2?\} (is|are|says|talks|tells|thinks|writes|sees|ignores)\b/i, 'un pays seul auteur d’un récit'],
    [/(not|n[’']t) talk(ing)? about (you|your)/i, 'un œil fermé ne dit pas cela'],
    [/'|"/, 'apostrophe ou guillemet droit'],
  ],
  es: [
    [/descubr|increíble|únic[oa]\b|mejor(es)?\b|revolucionari|haga clic|cargando|boletín|suscrib|notificaci|inteligencia artificial/i, 'réclame ou jargon'],
    [/\{(pays|nom)2?\} (cuenta|habla|dice|piensa)/i, 'un pays seul auteur d’un récit'],
  ],
  pt: [
    [/descubr|incrível|únic[oa]\b|melhor(es)?\b|revolucionári|clique|carregando|assine|notificaç|inteligência artificial/i, 'réclame ou jargon'],
    [/\{(pays|nom)2?\} (conta|fala|diz|pensa)/i, 'un pays seul auteur d’un récit'],
  ],
  de: [
    [/entdeck|unglaublich|einzigartig|\bbeste|revolutionär|klicken|wird geladen|abonnier|benachrichtigung|künstliche intelligenz/i, 'réclame ou jargon'],
    [/\{(pays|nom)2?\} (erzählt|spricht|sagt|denkt)/i, 'un pays seul auteur d’un récit'],
  ],
  ar: [[/اكتشف|مذهل|الأفضل|انقر|جار التحميل|إشعارات|الذكاء الاصطناعي/, 'réclame ou jargon']],
};
/** « Ce pays » s'afficherait aussi pour Porto Rico ou Hong Kong : on dit « ce pays ou territoire », ou on tourne la phrase autrement. */
const CE_PAYS = {
  fr: /\bce pays(?! ou territoire)/i, en: /\bth(is|at) country(?! or territory)/i, es: /\bes[et]e país(?! o territorio)/i, pt: /\b[dn]?es[st]e país(?! ou território)/i,
  ar: /(هذا|ذلك) البلد(?! أو الإقليم)/, de: /\bdies(es|em) Land(es)?\b(?! oder Gebiet)/i,
};
/** Ce que les gens tapent, et les pays qui doivent apparaître. */
const TAPES = {
  partout: [['usa', 'US'], ['U.S.A.', 'US'], ['uk', 'GB'], ['england', 'GB'], ['burma', 'MM'], ['czech republic', 'CZ'], ['swaziland', 'SZ'], ['holland', 'NL'], ['hongkong', 'HK'], ['turkey', 'TR'], ['ivory coast', 'CI'], ['congo', 'CG', 'CD'], ['korea', 'KP', 'KR'], ['guinea', 'GN', 'GQ', 'GW', 'PG'], ['sudan', 'SD', 'SS']],
  fr: [['etats unis d’amerique', 'US'], ['ÉTATS-UNIS', 'US'], ['amerique', 'US'], ['angleterre', 'GB'], ['grande bretagne', 'GB'], ['birmanie', 'MM'], ['hollande', 'NL'], ['cote d ivoire', 'CI'], ['rdc', 'CD'], ['centrafrique', 'CF'], ['république tchèque', 'CZ'], ['ile maurice', 'MU'], ['vietnam', 'VN'], ['vatican', 'VA'], ['emirats', 'AE'], ['corée', 'KP', 'KR'], ['guinée', 'GN', 'GQ', 'GW'], ['irlande', 'IE', 'GB']],
  en: [['america', 'US'], ['great britain', 'GB'], ['scotland', 'GB'], ['east timor', 'TL'], ['trinidad and tobago', 'TT'], ['saint lucia', 'LC'], ['dr congo', 'CD'], ['north korea', 'KP']],
  es: [['eeuu', 'US'], ['EE. UU.', 'US'], ['estados unidos de america', 'US'], ['inglaterra', 'GB'], ['gran bretaña', 'GB'], ['costa de marfil', 'CI'], ['birmania', 'MM'], ['timor oriental', 'TL'], ['suazilandia', 'SZ'], ['holanda', 'NL'], ['arabia saudita', 'SA'], ['corea', 'KP', 'KR']],
  pt: [['eua', 'US'], ['inglaterra', 'GB'], ['grã-bretanha', 'GB'], ['birmânia', 'MM'], ['holanda', 'NL'], ['irão', 'IR'], ['vietname', 'VN'], ['república checa', 'CZ'], ['suazilândia', 'SZ'], ['coreia', 'KP', 'KR'], ['guiné', 'GN', 'GQ', 'GW']],
  ar: [['الإمارات', 'AE'], ['امارات', 'AE'], ['أمريكا', 'US'], ['امريكا', 'US'], ['بريطانيا', 'GB'], ['انجلترا', 'GB'], ['السعودية', 'SA'], ['سعودية', 'SA'], ['المجر', 'HU'], ['سورية', 'SY'], ['بورما', 'MM'], ['الم', 'DE'], ['الكونغو', 'CG', 'CD'], ['كوريا', 'KP', 'KR'], ['غينيا', 'GN', 'GQ', 'GW'], ['السودان', 'SD', 'SS']],
  de: [['amerika', 'US'], ['großbritannien', 'GB'], ['grossbritannien', 'GB'], ['england', 'GB'], ['elfenbeinküste', 'CI'], ['birma', 'MM'], ['weissrussland', 'BY'], ['tschechische republik', 'CZ'], ['mazedonien', 'MK'], ['moldawien', 'MD'], ['swasiland', 'SZ'], ['osttimor', 'TL'], ['kongo', 'CG', 'CD'], ['vae', 'AE']],
};
const sansCode = (s) => s.replace(/`[^`]*`/g, 'code');
const fautes = (langue, s) => [...PARTOUT, ...PAR_LANGUE[langue]].filter(([m]) => m.test(sansCode(s))).map(([, nom]) => nom);

test('le français et l’anglais sont là', () => assert.ok(LANGUES.includes('fr') && LANGUES.includes('en')));

const REPERE = communes(plat(TEXTES.fr));
for (const l of LANGUES) {
  const lignes = plat(TEXTES[l]);

  test(`${l} : les mêmes clés que le français`, () => {
    assert.deepEqual(communes(lignes).map(([k]) => k).sort(), REPERE.map(([k]) => k).sort());
    assert.deepEqual(Object.keys(TEXTES[l].commun.vous).sort(), Object.keys(lire(`pays-${l}.json`).FR).sort(), 'commun.vous');
  });

  test(`${l} : les mêmes variables et les mêmes liens que le français`, () => {
    const ici = new Map(lignes);
    for (const [k, x] of REPERE) {
      const [a, b] = [x, ici.get(k)].map((y) => chaines(y ?? ''));
      assert.deepEqual(ensemble(b.flatMap(variables).map(famille)), ensemble(a.flatMap(variables).map(famille)), k);
      assert.deepEqual(ensemble(b.flatMap(liens)), ensemble(a.flatMap(liens)), k);
    }
  });

  test(`${l} : chaque pluriel a ses formes`, () => {
    // « many » ne sert qu'aux millions en français, espagnol et portugais : « other » le remplace.
    const formes = new Intl.PluralRules(l).resolvedOptions().pluralCategories.filter((c) => l === 'ar' || c !== 'many');
    for (const [k, x] of lignes) {
      if (typeof x === 'string') continue;
      for (const c of formes) assert.ok(x[c], `${k} : « ${c} » manque`);
      assert.ok(variables(x.other).includes('n'), `${k} : « other » doit dire {n}`);
      for (const s of chaines(x)) for (const v of variables(s)) assert.ok(ensemble(variables(x.other).map(famille)).includes(famille(v)), `${k} : {${v}} absent de « other »`);
    }
  });

  test(`${l} : la charte est tenue`, () => {
    const vues = lignes.flatMap(([k, x]) => chaines(x).flatMap((s) => fautes(l, s).map((f) => `${k} : ${f}`)));
    assert.deepEqual(vues, []);
  });

  test(`${l} : rien de vide, et les liens mènent quelque part`, () => {
    const cibles = new Set([...Object.keys(LIENS), ...Object.keys(TEXTES[l].seo.adresses), 'robot']);
    for (const [k, x] of lignes) {
      for (const s of chaines(x)) {
        assert.ok(s || k === 'seo.adresses.aujourdhui', `${k} est vide`);
        for (const n of liens(s)) assert.ok(cibles.has(n), `${k} : lien inconnu « ${n} »`);
        assert.equal((s.match(/`/g) ?? []).length % 2, 0, `${k} : code mal fermé`);
        // Ces textes sortent du site (moteurs, image, e-mail) : ni lien ni code dedans.
        if (/(?:^(?:seo|partage)\.)|(?:\.(?:corps|corps_page|objet)$)/.test(k)) assert.doesNotMatch(s, /\]\(|`/, k);
      }
    }
  });

  test(`${l} : les formes de tous les pays`, () => {
    const p = lire(`pays-${l}.json`);
    assert.deepEqual(Object.keys(p).sort(), PAYS.map((x) => x.code).sort());
    const connues = new Set(Object.keys(p.FR));
    for (const f of FORMES) assert.ok(connues.has(f), f);
    for (const { code, noms } of PAYS) {
      assert.deepEqual(Object.keys(p[code]).sort(), [...connues].sort(), code);
      for (const [f, s] of Object.entries(p[code])) assert.ok(s && s === s.trim() && !fautes(l, s).length, `${code}.${f}`);
      assert.equal(p[code].nom, noms[l].replaceAll("'", '’').replaceAll(' - ', '-'), code);
    }
    for (const [k, x] of lignes) {
      for (const v of chaines(x).flatMap(variables)) {
        if (!famille(v).startsWith('pays')) continue;
        const f = (v[0].toLowerCase() + v.slice(1)).replace(/2$/, '');
        assert.ok(connues.has(f), `${k} : aucun pays n'a la forme {${v}}`);
      }
    }
  });

  test(`${l} : titres et descriptions tiennent dans une page de résultats, pour les 220 pays et territoires`, () => {
    const t = parler(l, TEXTES[l]); const trop = [];
    const formes = { vous: TEXTES[l].commun.vous, ...lire(`pays-${l}.json`) }; assert.equal(Object.keys(formes).length, 221);
    for (const [k, x] of Object.entries(TEXTES[l].seo)) {
      if (!x.titre) continue;
      for (const [code, f] of Object.entries(formes)) {
        const v = { ...etendre(f), lus: 187, sujet: 'Inflation' }; const [titre, detail] = [titrer(t, k, v), t(`seo.${k}.detail`, v)];
        if ([...titre].length > 60) trop.push(`${k} ${code} : ${titre}`);
        if ([...detail].length > 165) trop.push(`${k} ${code} : ${detail}`);
      }
    }
    assert.deepEqual(trop, []);
  });

  test(`${l} : une page de territoire ne dit pas « ce pays »`, () => {
    const vues = lignes.filter(([k]) => /^(commun|aujourdhui|sujets|comparer|inapercu|pays|suivre|partage|erreurs|comment\.yeux)\./.test(k)).filter(([, x]) => chaines(x).some((s) => CE_PAYS[l].test(s)));
    assert.deepEqual(vues, []);
  });

  test(`${l} : un pays se trouve par les noms qu’on tape vraiment`, () => {
    const noms = lire(`pays-${l}.json`); const autres = lireTextes().textes[l].commun.autres_noms;
    const liste = PAYS.map((p) => [p.code, preparer([noms[p.code].nom, p.noms.en, ...(autres[p.code] ?? [])])]);
    const trouver = (s) => liste.filter(([, x]) => designe(s, x)).map(([c]) => c);
    assert.equal(trouver('').length, 220);
    for (const [s, ...codes] of [...TAPES.partout, ...TAPES[l]]) for (const c of codes) assert.ok(trouver(s).includes(c), `« ${s} » ne trouve pas ${c}`);
    for (const [c, xs] of Object.entries(autres)) for (const s of xs) assert.ok(trouver(s).includes(c) && trouver(s.toUpperCase()).includes(c), `${c} : ${s}`);
    // Un nom que la page trouve déjà sans lui n'a rien à faire dans le fichier.
    for (const [c, x] of Object.entries(AUTRES)) for (const s of x[l] ?? []) assert.ok(!designe(s, preparer([noms[c].nom, PAYS.find((p) => p.code === c).noms.en, ...(x.partout ?? []), ...x[l].filter((y) => y !== s)])), `${c}.${l} : « ${s} » est de trop`);
  });

  test(`${l} : les nombres de pays sont ceux du référentiel`, () => {
    const n = (s) => String(PAYS.filter((p) => !s || p.statut === s).length);
    const { methode, apropos, seo } = TEXTES[l];
    for (const x of [n(), n('onu'), n('territoire')]) assert.ok(methode.definitions.p2.includes(x), `méthode : ${x}`);
    assert.ok(methode.examens.p2.includes(n()) && seo.donnees.detail.includes(n()));
    assert.ok(apropos.p4.includes(n('onu')) && apropos.p4.includes(n('territoire')));
  });
}

test('les autres noms des pays : un fichier trié, propre, avec des codes connus', () => {
  const codes = Object.keys(AUTRES); assert.deepEqual(codes, [...codes].sort());
  for (const [c, x] of Object.entries(AUTRES)) {
    assert.ok(PAYS.some((p) => p.code === c), c);
    assert.deepEqual(Object.keys(x), ['partout', ...LANGUES].filter((l) => x[l]), `${c} : l'ordre des langues`);
    for (const [l, xs] of Object.entries(x)) {
      assert.deepEqual(xs, [...new Set(xs)].sort(new Intl.Collator(l === 'partout' ? 'en' : l).compare), `${c}.${l}`);
      for (const s of xs) assert.ok(s === s.trim() && simple(s) && !fautes(l === 'partout' ? 'en' : l, s).length, `${c}.${l} : ${s}`);
    }
  }
});

test('arabe : la ponctuation, les chiffres et les signes d’un texte arabe', () => {
  for (const f of ['ar.json', 'pays-ar.json']) {
    for (const [k, x] of plat(lire(f))) {
      for (const s of chaines(x)) {
        // Une virgule latine n'a sa place que dans une adresse postale écrite en lettres latines.
        assert.doesNotMatch(s, /[;?]|(?<![A-Za-z0-9.]),|,(?! [A-Za-z0-9])/, `${f} ${k} : ponctuation latine`);
        assert.doesNotMatch(s, /[٠-٩۰-۹]/, `${f} ${k} : chiffre oriental`);
        assert.doesNotMatch(s, /ـ/, `${f} ${k} : lettre étirée`);
        assert.doesNotMatch(s, /إعلام مقروءة/, `${f} ${k}`);
      }
    }
  }
  for (const f of fs.readdirSync(DOSSIER)) assert.doesNotMatch(fs.readFileSync(new URL(f, DOSSIER), 'utf8'), /[\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/, `${f} : signe invisible`);
});

test('arabe : le nom et l’adresse sont isolés dans chaque phrase, et une adresse entière reste intacte', () => {
  let vus = 0;
  for (const [k, x] of plat(TEXTES.ar)) {
    for (const s of chaines(x)) {
      const isole = entourer(s, 'ar'); if (isole !== s) vus++;
      assert.doesNotMatch(isole.replace(/\u2066[^\u2066\u2069]*\u2069/g, ''), /195 ?-?eyes/i, k);
      assert.equal(entourer(isole, 'ar'), isole, k);
    }
  }
  assert.ok(vus > 20);
  assert.equal(entourer('https://195-eyes.com/ar', 'ar'), 'https://195-eyes.com/ar');
  assert.equal(entourer('195 Eyes', 'fr'), '195 Eyes');
  const t = parler('ar', TEXTES.ar);
  assert.match(t('suivre.flux.pays_titre', lire('pays-ar.json').FR), /^\u2066195 Eyes\u2069: /);
  assert.match(t('donnees.telecharger.citation', { date: '', adresse: 'https://195-eyes.com/ar/data' }), /\. https:\/\/195-eyes\.com\/ar\/data\. /);
  assert.equal(`${isoler(t('seo.apropos.titre'))}`, 'عن موقع <bdi dir="ltr">195 Eyes</bdi>');
  assert.equal(isoler('À propos de 195 Eyes'), 'À propos de 195 Eyes');
});

test('allemand : « über », les guillemets, et « Uhr » après l’heure', () => {
  for (const [code, p] of Object.entries({ vous: TEXTES.de.commun.vous, ...lire('pays-de.json') })) { assert.match(p.du_pays, /^über \S/, code); assert.match(p.dans_presse, /^in der /, code); }
  for (const [k, x] of plat(TEXTES.de)) for (const s of chaines(x)) assert.doesNotMatch(s.replace(/„[^„“”"]*“/g, ''), /[„“”"«»]/, `${k} : guillemets`);
  // En portugais, « a imprensa » porte déjà son article : « a {presse} » dirait « a a imprensa ».
  for (const s of chaines(TEXTES.pt)) assert.ok(!/(^|\s)(a|à|de|em|por) \{presse/.test(s), s);
  assert.ok(chaines(TEXTES.de.sujets.depuis).every((s) => s.includes('{dans_presse2}')));
  const h = '2027-01-02T15:05Z';
  assert.deepEqual([dater('de').heure(h, 'UTC'), dater('de').heure(h, 'Europe/Paris'), dater('de').moment(h, 'Europe/Paris'), dater('es').heure(h, 'UTC'), dater('fr').heure(h, 'UTC')], ['15:05 Uhr UTC', '16:05 Uhr', '2. Januar um 16:05 Uhr', '15:05 h UTC', '15:05 UTC']);
  // Le mot vient avec l'heure : écrit aussi dans un texte, il se lirait deux fois.
  for (const l of ['de', 'es']) for (const [k, x] of plat(TEXTES[l])) for (const s of chaines(x)) assert.doesNotMatch(s, /\{heure\} (Uhr|h)\b/, `${l} ${k}`);
});

test('français : article, « de » et « la presse » s’accordent', () => {
  for (const [code, p] of Object.entries(lire('pays-fr.json'))) {
    const attendu = p.pays.startsWith('les ') ? `des ${p.pays.slice(4)}`
      : p.pays.startsWith('le ') ? `du ${p.pays.slice(3)}`
        : /^(la |l’)/.test(p.pays) ? `de ${p.pays}`
          : /^([AEIOUÉÎ]|Haïti)/.test(p.pays) ? `d’${p.pays}` : `de ${p.pays}`;
    assert.equal(p.du_pays, attendu, code);
    assert.match(p.presse, /^la presse \S/, code);
    if (/^la presse (de |du |des |d’)/.test(p.presse)) assert.equal(p.presse, `la presse ${p.du_pays}`, code);
    const court = p.pays.replace(/^(les? |la |l’)/, '');
    assert.ok(p.en_pays.endsWith(court) && /^(en|au|aux|à|à la|à l’)$/.test(p.en_pays.slice(0, -court.length).trim()), code);
    if (p.pays.startsWith('les ')) assert.match(p.en_pays, /^aux /, code);
  }
});

test('anglais : article, « of » et « the press » s’accordent', () => {
  for (const [code, p] of Object.entries(lire('pays-en.json'))) {
    assert.ok(p.pays === p.nom || p.pays === `the ${p.nom}`, code);
    assert.equal(p.du_pays, `of ${p.pays}`, code);
    assert.match(p.en_pays, new RegExp(`^(in|on) ${RegExp.escape(p.pays)}$`), code);
    assert.ok(/^the \S.* press$/.test(p.presse) || p.presse === `the press ${p.du_pays}`, code);
  }
});

test('deux pays n’ont jamais la même presse', () => {
  for (const l of LANGUES) {
    const vus = new Map();
    for (const [code, p] of Object.entries(lire(`pays-${l}.json`))) {
      assert.ok(!vus.has(p.presse), `${l} : ${code} et ${vus.get(p.presse)}`);
      vus.set(p.presse, code);
    }
  }
});

test('le guide explique chaque variable et chaque lien', () => {
  const guide = fs.readFileSync(new URL('LISEZ-MOI.md', DOSSIER), 'utf8');
  for (const l of LANGUES) {
    for (const v of ensemble(plat(TEXTES[l]).flatMap(([, x]) => chaines(x)).flatMap(variables))) {
      const nu = famille(v).startsWith('pays') ? (v[0].toLowerCase() + v.slice(1)).replace(/2$/, '') : v;
      assert.ok(guide.includes(`{${nu}}`), `{${v}} n'est pas dans LISEZ-MOI.md`);
    }
  }
  for (const n of Object.keys(LIENS)) assert.ok(guide.includes(`\`${n}\``), `le lien ${n} n'est pas dans LISEZ-MOI.md`);
});

// Chaque règle de la charte prouve ici qu'elle sait refuser.
const REFUS = [
  ['fr', 'Le monde — vu d’ailleurs', 'tiret décoratif'],
  ['fr', 'Le monde - vu d’ailleurs', 'tiret décoratif'],
  ['en', 'Read more!', 'point d’exclamation'],
  ['fr', 'Bonjour \u{1F440}', 'emoji'],
  ['en', 'Today · Topics', 'signe décoratif'],
  ['fr', 'Un instant…', 'points de suspension'],
  ['en', `Visit 195${'eyes'}.com`, 'adresse sans son tiret'],
  ['fr', 'Bienvenue sur 195-Eyes', 'nom du site mal écrit'],
  ['fr', 'Deux  espaces', 'espace en trop'],
  ['fr', 'Un <b>mot</b>', 'balise'],
  ['fr', 'Découvrez le monde', 'réclame'],
  ['fr', 'Cliquez ici', 'jargon'],
  ['fr', 'Sans compte ni frais', 'ce que le site n’a pas'],
  ['fr', 'Fait avec l’IA', 'mention de l’IA'],
  ['fr', '{Pays2} raconte', 'un pays seul auteur d’un récit'],
  ['fr', 'Ces pays ne parlent pas de vous', 'un œil fermé ne dit pas cela'],
  ['fr', 'Pourquoi ?', 'espace ordinaire devant ou après un signe double'],
  ['fr', "Aujourd'hui", 'apostrophe droite'],
  ['en', 'The best headlines', 'réclame'],
  ['en', 'Loading', 'jargon'],
  ['en', 'Sign up', 'ce que le site n’a pas'],
  ['en', 'Powered by AI', 'mention de l’IA'],
  ['en', '{nom2} says', 'un pays seul auteur d’un récit'],
  ['en', 'It is not talking about you', 'un œil fermé ne dit pas cela'],
  ['en', "Today's news", 'apostrophe ou guillemet droit'],
];
for (const [l, phrase, raison] of REFUS) test(`refuse en ${l} : ${raison}`, () => assert.ok(fautes(l, phrase).includes(raison)));
test('la charte laisse passer une phrase juste', () => {
  assert.deepEqual(fautes('fr', '{Presse2} parle {du_pays}\u00a0: deux médias, sur 195-eyes.com et `User-agent: *`.'), []);
  assert.deepEqual(fautes('en', '{Presse2} is talking about {pays}. 195 Eyes, 195-eyes.com, 195EyesBot.'), []);
});
