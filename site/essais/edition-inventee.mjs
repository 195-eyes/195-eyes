// Une édition entièrement inventée, au format de chaine/edition/FORMAT.md : aucun vrai titre, aucun vrai média, aucun vrai chiffre.
// Elle sert aux essais et à regarder les pages. Elle contient exprès tout ce qui peut casser une page.
//
//   node site/essais/edition-inventee.mjs <dossier> [--leger]
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { LANGUES } from '../adresses.mjs';
import { RACINE } from '../lire.mjs';

export const HEURE = '2026-12-31T09:00Z';
const pays = JSON.parse(fs.readFileSync(path.join(RACINE, 'referentiel/pays.json'), 'utf8')).pays;
const noms = Object.fromEntries(pays.map((p) => [p.code, p.noms]));

// Les cas limites, et le pays où les regarder.
export const CAS = {
  hostile: 'FR', attente: ['KP', 'TM', 'ER', 'NR'], vide: ['TV', 'NU', 'PN', 'WF'], sansJournal: ['VA', 'TV', 'PN', 'NU', 'TK', 'EH', 'FK', 'SH', 'WF', 'PM', 'BL', 'AS', 'MP', 'KI', 'NF', 'CK', 'MS'],
  echec: ['PW'], sansTraduction: ['MN', 'IT'], peuDeMedias: ['AD', 'SM', 'LI', 'MC'], silence: 'FR', silencePlusTard: 'BR',
};
export const TITRE_HOSTILE = '<img src=x onerror=alert(1)>"\'&amp;</script><!-- \u202Eetnatropmi\u202C \u0000]]> ${alert(1)} {n}';
export const TITRE_TU = 'Titre inventé que le silence électoral cache';
export const TITRE_TETE_TARD = 'Titre inventé qui représente un événement et se taira plus tard';
export const TITRE_PLUS_TARD = 'Titre inventé que le silence cachera plus tard';

const SUJETS = {
  Q35865: ['Inflation', 'Inflation', 'Inflación', 'Inflação', 'التضخم', 'Inflation', ['hausse des prix', 'cost of living', 'تضخم', 'carestía']], Q7942: ['Réchauffement climatique', 'Global warming', 'Calentamiento global', 'Aquecimento global', 'الاحترار العالمي', 'Globale Erwärmung', ['climat', 'climate change']],
  Q11660: ['Intelligence artificielle', 'Artificial intelligence', 'Inteligencia artificial', 'Inteligência artificial', 'الذكاء الاصطناعي', 'Künstliche Intelligenz', ['IA', 'AI', 'KI']], Q8068: ['Inondation', 'Flood', 'Inundación', 'Inundação', 'فيضان', 'Überschwemmung', ['crue']],
  Q7944: ['Séisme', 'Earthquake', 'Terremoto', 'Terremoto', 'زلزال', 'Erdbeben', ['tremblement de terre']], Q40231: ['Élection', 'Election', 'Elecciones', 'Eleição', 'انتخابات', 'Wahl', ['scrutin']], Q12183: ['Électricité', 'Electricity', 'Electricidad', 'Eletricidade', 'كهرباء', 'Elektrizität', []],
  Q7892: ['Eau potable', 'Drinking water', 'Agua potable', 'Água potável', 'مياه الشرب', 'Trinkwasser', []], Q7590: ['Transport', 'Transport', 'Transporte', 'Transporte', 'نقل', 'Verkehr', []], Q11451: ['Agriculture', 'Agriculture', 'Agricultura', 'Agricultura', 'زراعة', 'Landwirtschaft', ['récoltes']],
  Q8434: ['Éducation', 'Education', 'Educación', 'Educação', 'تعليم', 'Bildung', ['école']], Q12147: ['Santé', 'Health', 'Salud', 'Saúde', 'صحة', 'Gesundheit', ['hôpital']],
};
// Un sujet, ses phrases inventées, dans les six langues du site. {p} : le pays.
const PHRASES = {
  Q35865: ['Les prix ralentissent, dit une étude inventée sur ce pays : {p}', 'Prices are slowing in an invented study of {p}', 'Los precios frenan en un estudio inventado sobre {p}', 'Os preços desaceleram em um estudo inventado sobre {p}', 'الأسعار تتباطأ في دراسة خيالية عن {p}', 'Die Preise steigen langsamer, sagt eine erfundene Studie: {p}'],
  Q8068: ['Une crue imaginaire ferme douze ponts. Pays : {p}', 'An imaginary flood closes twelve bridges in {p}', 'Una crecida imaginaria cierra doce puentes: {p}', 'Uma cheia imaginária fecha doze pontes: {p}', 'فيضان خيالي يغلق اثني عشر جسرًا في {p}', 'Ein erfundenes Hochwasser schließt zwölf Brücken: {p}'],
  Q12183: ['Un barrage de papier doit éclairer dix mille maisons. Pays : {p}', 'A paper dam will light ten thousand homes in {p}', 'Una presa de papel iluminará diez mil casas: {p}', 'Uma barragem de papel iluminará dez mil casas: {p}', 'سد من ورق يضيء عشرة آلاف منزل في {p}', 'Ein Staudamm aus Papier soll zehntausend Häuser beleuchten: {p}'],
  Q7590: ['Le train de nuit inventé repart après sept ans. Pays : {p}', 'The invented night train returns after seven years in {p}', 'El tren nocturno inventado vuelve tras siete años: {p}', 'O trem noturno inventado volta após sete anos: {p}', 'قطار الليل الخيالي يعود بعد سبع سنوات في {p}', 'Der erfundene Nachtzug fährt nach sieben Jahren wieder: {p}'],
  Q11451: ['Une récolte de fiction dépasse toutes les prévisions. Pays : {p}', 'A fictional harvest beats every forecast in {p}', 'Una cosecha ficticia supera las previsiones: {p}', 'Uma safra fictícia supera as previsões: {p}', 'محصول خيالي يتجاوز كل التوقعات في {p}', 'Eine erfundene Ernte übertrifft alle Prognosen: {p}'],
  Q11660: ['Une école qui n’existe pas interdit les machines à penser. Pays : {p}', 'A school that does not exist bans thinking machines in {p}', 'Una escuela que no existe prohíbe las máquinas de pensar: {p}', 'Uma escola que não existe proíbe as máquinas de pensar: {p}', 'مدرسة غير موجودة تحظر الآلات المفكرة في {p}', 'Eine Schule, die es nicht gibt, verbietet denkende Maschinen: {p}'],
  Q7892: ['L’eau de la ville inventée redevient potable. Pays : {p}', 'Water in the invented city is safe again in {p}', 'El agua de la ciudad inventada vuelve a ser potable: {p}', 'A água da cidade inventada volta a ser potável: {p}', 'مياه المدينة الخيالية صالحة للشرب من جديد في {p}', 'Das Wasser der erfundenen Stadt ist wieder trinkbar: {p}'],
  Q12147: ['Un hôpital imaginaire ouvre avec un an d’avance. Pays : {p}', 'An imaginary hospital opens a year early in {p}', 'Un hospital imaginario abre con un año de adelanto: {p}', 'Um hospital imaginário abre com um ano de antecedência: {p}', 'مستشفى خيالي يفتح قبل موعده بعام في {p}', 'Ein erfundenes Krankenhaus öffnet ein Jahr früher: {p}'],
};
// D'autres écritures, pour les titres d'origine. Elles ne nomment pas le pays : leur sens est dans la traduction.
const AILLEURS = {
  ja: '架空の橋が十二年ぶりに開通した', zh: '虚构的桥梁时隔十二年重新开放', ko: '가상의 다리가 12년 만에 다시 열렸다', ru: 'Вымышленный мост снова открыт через двенадцать лет', uk: 'Вигаданий міст знову відкрили через дванадцять років', hi: 'काल्पनिक पुल बारह साल बाद फिर खुला', th: 'สะพานสมมติเปิดอีกครั้งหลังสิบสองปี',
  he: 'גשר דמיוני נפתח שוב אחרי שתים עשרה שנה', fa: 'پل خیالی پس از دوازده سال باز می‌شود', ur: 'خیالی پل بارہ سال بعد دوبارہ کھل گیا', el: 'Φανταστική γέφυρα ανοίγει ξανά μετά από δώδεκα χρόνια', tr: 'Hayali köprü on iki yıl sonra yeniden açıldı', vi: 'Cây cầu tưởng tượng mở lại sau mười hai năm', pl: 'Zmyślony most otwarty ponownie po dwunastu latach', ka: 'გამოგონილი ხიდი თორმეტი წლის შემდეგ გაიხსნა', am: 'ምናባዊ ድልድይ ከአሥራ ሁለት ዓመት በኋላ ተከፈተ', ta: 'கற்பனைப் பாலம் பன்னிரண்டு ஆண்டுகளுக்குப் பிறகு திறப்பு', id: 'Jembatan khayalan dibuka lagi setelah dua belas tahun',
};
const PARLE = { FR: 'fr', BE: 'fr', SN: 'fr', CI: 'fr', CM: 'fr', ML: 'fr', US: 'en', GB: 'en', IE: 'en', AU: 'en', NZ: 'en', NG: 'en', KE: 'en', GH: 'en', ZA: 'en', IN: 'hi', ES: 'es', MX: 'es', AR: 'es', CO: 'es', CL: 'es', PE: 'es', PT: 'pt', BR: 'pt', AO: 'pt', MZ: 'pt', EG: 'ar', MA: 'ar', SA: 'ar', DZ: 'ar', IQ: 'ar', JO: 'ar', DE: 'de', AT: 'de', CH: 'de', JP: 'ja', CN: 'zh', TW: 'zh', KR: 'ko', RU: 'ru', UA: 'uk', TH: 'th', IL: 'he', IR: 'fa', PK: 'ur', GR: 'el', CY: 'el', TR: 'tr', VN: 'vi', PL: 'pl', GE: 'ka', ET: 'am', LK: 'ta', ID: 'id', MN: 'mn' };

export function fabriquer(dossier, { leger = false, heure = HEURE, sources = { gdelt: 'ok', flux: 'ok' }, change = null } = {}) {
  let g = 195; const hasard = () => { g = (Math.imul(g, 1664525) + 1013904223) >>> 0; return g / 2 ** 32; }; const entre = (a, b) => a + Math.floor(hasard() * (b - a + 1));
  const H = Date.parse(heure); const h = (minutes) => `${new Date(H - minutes * 60_000).toISOString().slice(0, 16)}Z`;
  const codes = pays.map((p) => p.code); const reste = Object.keys(AILLEURS); const langue = (c) => PARLE[c] ?? (hasardDe(c) < 0.45 ? 'en' : reste[Math.floor(hasardDe(`${c}l`) * reste.length)]);
  const hasardDe = (s) => { let x = 7; for (const k of s) x = Math.imul(x ^ k.codePointAt(0), 16777619) >>> 0; return x / 2 ** 32; };
  const sujets = Object.keys(PHRASES);

  const lus = {};
  for (const c of codes) if (!CAS.sansJournal.includes(c) && !CAS.echec.includes(c)) { const m = CAS.peuDeMedias.includes(c) ? entre(1, 3) : entre(6, 400); lus[c] = { medias: m, reconnus: Math.ceil(m / 3), articles: m * entre(8, 40) }; }
  const titres = []; const parTitre = new Map();
  const media = (c, n) => ({ s: `journal-${n}.${c.toLowerCase()}.example`, m: n === 1 ? `Journal inventé ${noms[c].fr}` : `Média inventé ${n}, ${noms[c].en}` });
  const ajouter = (de, vers, q, n, plus = {}) => {
    const l = langue(de); const i = titres.length; const m = media(de, (n % 9) + 1); const p = PHRASES[q].map((s, k) => s.replace('{p}', noms[vers][LANGUES[k]]));
    const o = plus.o ?? (LANGUES.includes(l) ? p[LANGUES.indexOf(l)] : AILLEURS[l] ?? `Зохиомол гүүр арван хоёр жилийн дараа нээгдэв ${i}`);
    const x = { id: i.toString(16).padStart(18, '0'), u: `https://www.${m.s}/article-invente-${i}`, ...m, de, h: h(entre(5, 1430)), l, o, t: CAS.sansTraduction.includes(vers) && !LANGUES.includes(l) && hasardDe(`${de}n`) < 0.5 ? {} : Object.fromEntries(LANGUES.filter((k) => k !== l).map((k) => [k, p[LANGUES.indexOf(k)]])) };
    if (n % 7 === 3) x.reprises = entre(2, 60); if (n % 11 === 5) x.etat = de;
    titres.push(Object.assign(x, plus)); parTitre.set(i, q); return i;
  };

  const vues = {}; const preuves = {}; const regards = {}; const parSujet = {};
  const connus = ['US', 'CN', 'FR', 'RU', 'DE', 'GB', 'IL', 'IN', 'JP', 'BR', 'UA', 'IR', 'EG', 'ES', 'IT', 'TR'];
  for (const c of codes) {
    if (CAS.attente.includes(c)) { vues[c] = { attente: true }; continue; }
    const rang = connus.indexOf(c); const envie = CAS.vide.includes(c) ? 0 : rang >= 0 ? 0.85 - rang * 0.04 : hasard() ** 3 * 0.4;
    const parlent = {}; preuves[c] = {}; regards[c] = {};
    for (const de of codes) {
      if (de === c || !lus[de] || hasard() > envie) continue;
      const articles = Math.min(lus[de].articles, entre(1, 4 + Math.floor(lus[de].articles / 40))); const medias = Math.min(lus[de].medias, articles, entre(1, 30)); const q0 = entre(0, sujets.length - 1);
      const n = Math.min(leger ? 2 : 6, articles); const t = Array.from({ length: n }, (_, i) => ajouter(de, c, sujets[(q0 + i) % sujets.length], i + entre(0, 20)));
      parlent[de] = { t, articles, medias, reconnus: Math.min(medias, n), part: Number((articles / lus[de].articles).toFixed(5)) };
      const autres = articles - Math.min(articles, n * 2);
      preuves[c][de] = { liste: [...t, ...t].slice(0, articles).map((i, k) => [titres[i].o, titres[i].m, k < n ? titres[i].u : `${titres[i].u}-bis`, titres[i].h, titres[i].l]), autres: { articles: autres, medias: Math.min(autres, medias) } };
      regards[c][de] = [articles, medias, entre(0, 5)];
      for (const i of t) { const s = ((parSujet[parTitre.get(i)] ??= {})[de] ??= { n: 0, t: [], h: titres[i].h }); s.n++; s.t.push(i); if (titres[i].h < s.h) s.h = titres[i].h; }
    }
    const tous = Object.values(parlent); const premiers = tous.map((x) => x.t[0]);
    vues[c] = {
      n: tous.length, parlent, cinq: premiers.slice(0, 15), apart: tous.length ? { n: entre(1, 40), t: premiers.slice(0, 4).map((i) => ajouter(titres[i].de, c, 'Q7590', i % 20)) } : undefined,
      change: tous.length > 4 ? Object.keys(parlent).slice(0, 3).map((de, i) => ({ de, fois: [4.2, 3, 2.6][i], sens: i === 2 ? 'moins' : 'plus', ...(i < 2 && { sujet: sujets[i] }), articles: parlent[de].articles, medias: parlent[de].medias })) : [],
    };
  }

  // Les pièges, posés en premier dans les listes de la France pour être sûrs de se montrer.
  const f = vues.FR; const des = Object.keys(f.parlent); const pieges = [
    ajouter(des[0], 'FR', 'Q35865', 1, { o: TITRE_HOSTILE, l: 'fr', m: '"><script>alert(2)</script>\u202E média', t: Object.fromEntries(LANGUES.map((l) => [l, TITRE_HOSTILE])) }),
    ajouter(des[1], 'FR', 'Q35865', 1, { u: 'javascript:alert(3)' }),
    ajouter(des[2], 'FR', 'Q35865', 1, { u: 'https://journal-1.example.mechant.example/' }),
    ajouter(des[3], 'FR', 'Q40231' in PHRASES ? 'Q40231' : 'Q35865', 1, { o: TITRE_TU, l: 'fr', t: Object.fromEntries(LANGUES.map((l) => [l, `${TITRE_TU} (${l})`])), silence: [[h(600), h(-600)]] }),
    ajouter(des[4], 'FR', 'Q35865', 1, { o: 'Unmotinventébeaucouptroplongpourtenirdansunecolonneétroitedetéléphonesansêtrecoupé'.repeat(4), l: 'fr' }),
  ];
  pieges.forEach((i, k) => f.parlent[des[k]].t.unshift(i)); f.cinq.unshift(pieges[0], pieges[3]);
  preuves.FR[des[3]].liste.unshift([TITRE_TU, 'Média inventé', titres[pieges[3]].u, h(30), 'fr']); preuves.FR[des[0]].liste.unshift([TITRE_HOSTILE, TITRE_HOSTILE, `https://www.${media(des[0], 2).s}/x?a=1&b="><b>`, h(20), 'fr'], ['Lien refusé', 'x', 'javascript:alert(4)', h(20), 'fr']);
  const b = vues.BR; const de0 = Object.keys(b.parlent)[0]; const tard = ajouter(de0, 'BR', 'Q35865', 1, { o: TITRE_PLUS_TARD, l: 'fr', t: Object.fromEntries(LANGUES.map((l) => [l, `${TITRE_PLUS_TARD} (${l})`])), silence: [[h(-60 * 24 * 2), h(-60 * 24 * 4)]] });
  b.parlent[de0].t.unshift(tard); b.cinq.unshift(tard); preuves.BR[de0].liste.unshift([TITRE_PLUS_TARD, 'Média inventé', titres[tard].u, h(30), 'fr']);

  const evenements = {}; const comparer = [];
  const plusTard = [[h(-60 * 24 * 2), h(-60 * 24 * 4)]]; // le même silence que le titre du Brésil
  for (let n = 1; n <= 14; n++) {
    const q = sujets[n % sujets.length]; const sur = connus[n % connus.length]; const qui = codes.filter((c) => lus[c] && c !== sur && hasard() < 0.35).slice(0, 60);
    const t = qui.map((de, i) => ajouter(de, sur, q, i, n === 2 && i === 0 ? { o: TITRE_TETE_TARD, l: 'fr', t: Object.fromEntries(LANGUES.map((l) => [l, `${TITRE_TETE_TARD} (${l})`])), silence: plusTard } : {})); evenements[`e${n}`] = { tete: n === 2 ? t[0] : t.find((i) => LANGUES.includes(titres[i].l)) ?? t[0], sujets: [q], pays: qui, t };
    if (n <= 3) comparer.push({ evenement: `e${n}`, lignes: t.slice(0, 16).map((i) => ({ t: i, mots: { o: [[0, Math.min(5, [...titres[i].o].length)]], ...(titres[i].t.fr && { fr: [[4, 12]] }) } })) });
  }
  for (const [i, c] of codes.entries()) {
    if (vues[c].attente || !lus[c]) continue;
    vues[c].inapercu = CAS.peuDeMedias.includes(c) ? { raison: 'medias' } : Object.entries(evenements).filter(([, e]) => !e.pays.includes(c) && e.pays.length >= 30).slice(0, i % 6).map(([k, e], j) => ({ evenement: k, n: e.pays.length, articles: j, t: e.t.slice(0, 6) }));
  }

  const parPays = Object.fromEntries(codes.filter((c) => lus[c] || vues[c].n).map((c) => {
    const regarde = codes.filter((k) => vues[k].parlent?.[c]).map((k) => [k, vues[k].parlent[c].part]).sort((x, y) => y[1] - x[1]).slice(0, 12); const n = vues[c].n ?? 0;
    return [c, {
      sujets: lus[c] ? sujets.filter((q) => parSujet[q]?.[c]).map((q) => [q, parSujet[q][c].n]) : [], grands: lus[c] ? Array.from({ length: Math.min(8, lus[c].medias) }, (_, i) => { const m = media(c, i + 1); return [m.s, m.m, ...(i === 2 ? [c] : [])]; }) : [],
      regarde, regarde_par: Object.entries(vues[c].parlent ?? {}).map(([k, x]) => [k, x.part]).sort((x, y) => y[1] - x[1]).slice(0, 12), courbe: [...Array.from({ length: 29 }, (_, i) => (i === 11 ? null : Math.max(0, n + entre(-6, 6)))), n],
    }];
  }));
  const edition = {
    format: 1, heure, prochaine: h(-180), sources, lus, echecs: CAS.echec, titres, vues, evenements, comparer, pays: parPays,
    sujets: Object.fromEntries(Object.entries(parSujet).map(([q, x]) => [q, { pays: Object.fromEntries(Object.entries(x).map(([c, y]) => [c, [y.n, Math.min(y.n, 3), y.h]])), t: Object.values(x).map((y) => y.t[0]).slice(0, 40) }])), du_jour: sujets,
  };
  change?.(edition, preuves);

  const ecrire = (nom, x) => { const p = path.join(dossier, nom); fs.mkdirSync(path.dirname(p), { recursive: true }); fs.writeFileSync(p, `${JSON.stringify(x)}\n`); };
  fs.rmSync(dossier, { recursive: true, force: true });
  ecrire('edition.json', edition);
  for (const [c, x] of Object.entries(preuves)) ecrire(`preuves/${c}.json`, x);
  // Un grand dictionnaire : les douze sujets ci-dessus, et beaucoup d'autres dont personne ne parle aujourd'hui.
  const dico = Object.fromEntries(Object.entries(SUJETS).map(([q, x]) => [q, { noms: Object.fromEntries(LANGUES.map((l, i) => [l, x[i]])), mots: { fr: x[6] }, grand: true }]));
  for (let i = 0; i < (leger ? 200 : 8000); i++) dico[`Q${900_000_000 + i}`] = { noms: Object.fromEntries(LANGUES.map((l) => [l, `${syllabes(i, l === 'ar')} ${i}`])), mots: { en: [`${syllabes(i * 7 + 3)} ${i}`] } };
  ecrire('sujets.json', { sujets: dico });
  const compte = { lus: Object.fromEntries(Object.entries(lus).map(([c, x]) => [c, [x.articles, x.medias]])), regards, sujets: Object.fromEntries(Object.entries(parSujet).map(([q, x]) => [q, Object.fromEntries(Object.entries(x).map(([c, y]) => [c, y.n]))])) };
  for (let i = 0; i < (leger ? 2 : 31); i++) ecrire(`comptages/${new Date(H - i * 864e5).toISOString().slice(0, 10)}.json`, compte);
  if (!leger) ecrire('comptages/2025-10.json', compte);
  return edition;
}
function syllabes(i, arabe = false) { const s = arabe ? ['با', 'تو', 'سي', 'دا', 'نو', 'ري', 'كا', 'مو', 'لي', 'فا'] : ['ba', 'to', 'si', 'da', 'nu', 'ri', 'ka', 'mo', 'le', 'fa']; let r = ''; for (let k = i + 1000; k > 0; k = Math.floor(k / 10)) r += s[k % 10]; return r; }

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const a = process.argv.slice(2); const d = a.find((x) => !x.startsWith('--')); if (!d) { console.error('node site/essais/edition-inventee.mjs <dossier> [--leger]'); process.exit(2); }
  const e = fabriquer(d, { leger: a.includes('--leger') }); console.log(`${e.titres.length} titres inventés, ${Object.values(e.vues).reduce((n, v) => n + (v.n ?? 0), 0)} regards`);
}
