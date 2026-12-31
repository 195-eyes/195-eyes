// Garde-fou avant tout envoi et toute publication : secrets, mots interdits, identité du robot.
// Un contrôle qui échoue nomme le fichier et la raison, jamais le mot ni la valeur trouvés.
//
//   node scripts/garde.mjs index              ce qui est prêt à être commité
//   node scripts/garde.mjs message <fichier>  un message de commit
//   node scripts/garde.mjs commits <plage>    auteurs, dates, messages et contenus d'une plage
//   node scripts/garde.mjs dossier <chemin>   un dossier construit, une archive dépliée
//
// La liste des mots interdits vient de MOTS_INTERDITS (tableau JSON) ou du fichier désigné par
// MOTS_INTERDITS_FICHIER. Sans liste, le contrôle échoue : il ne passe jamais en silence.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

const ROBOT = /^195-eyes-robot\[bot\] <\d+\+195-eyes-robot\[bot\]@users\.noreply\.github\.com>$/;
const AUTRES_ROBOTS = /^(dependabot\[bot\]|github-actions\[bot\]) <[^>]+@users\.noreply\.github\.com>$/;
const GITHUB = /^GitHub <noreply@github\.com>$/;

const SECRETS = [
  [/-----BEGIN [A-Z ]*PRIVATE KEY-----/, 'clé privée'],
  [/\bgh[pousr]_[A-Za-z0-9]{30,}/, 'jeton GitHub'],
  [/\bgithub_pat_[A-Za-z0-9_]{30,}/, 'jeton GitHub'],
  [/\bcf(?:ut|at|k)_[A-Za-z0-9]{30,}/, 'jeton Cloudflare'],
  [/\bxkeysib-[a-f0-9]{40,}/, 'clé Brevo'],
  [/\beyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}/, 'jeton signé'],
  [/\b(?:api[_-]?key|secret|token|password)\b["']?\s*[:=]\s*["'][A-Za-z0-9+/_-]{32,}["']/i, 'secret écrit en dur'],
];
const FICHIERS_INTERDITS = /(^|\/)(\.env(?!\.example$)[^/]*|\.dev\.vars[^/]*|[^/]+\.(?:pem|key|p12)|CLAUDE\.md)$|(^|\/)\.claude\//i;
const CHEMIN_WINDOWS = /\b[A-Z]:\\+Users\\+(?!<)[^\\\s"'<>]+/i;
// L'adresse sans tiret appartient à quelqu'un d'autre. Elle est composée ici pour ne pas y être écrite.
const ADRESSE_D_UN_AUTRE = new RegExp(`(?<![a-z0-9-])195${'eyes'}\\.com`, 'i');

function liste() {
  const brut = process.env.MOTS_INTERDITS || (process.env.MOTS_INTERDITS_FICHIER && fs.readFileSync(process.env.MOTS_INTERDITS_FICHIER, 'utf8'));
  if (!brut) throw new Error('liste des mots interdits absente');
  let mots;
  // L'erreur de JSON.parse cite le texte lu : elle ne doit pas arriver dans un journal public.
  try { mots = JSON.parse(brut); } catch { throw new Error('liste des mots interdits illisible'); }
  if (!Array.isArray(mots) || mots.length === 0) throw new Error('liste des mots interdits vide');
  if (!mots.every((m) => typeof m === 'string' && m.trim())) throw new Error('liste des mots interdits illisible');
  return mots;
}

const lettre = '[\\p{L}\\p{N}]';
const echapper = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const motifs = liste().map((m) => new RegExp(`(?<!${lettre})${echapper(m)}(?!${lettre})`, 'iu'));

const fautes = [];
const signaler = (ou, quoi) => fautes.push(`${ou} : ${quoi}`);

function raisons(texte) {
  const t = texte.normalize('NFC');
  const r = [];
  if (motifs.some((m) => m.test(t))) r.push('mot interdit');
  if (CHEMIN_WINDOWS.test(t)) r.push('chemin complet de Windows');
  if (ADRESSE_D_UN_AUTRE.test(t)) r.push('adresse sans tiret');
  for (const [m, nom] of SECRETS) if (m.test(t)) r.push(nom);
  return r;
}
const controlerTexte = (ou, texte) => { for (const r of raisons(texte)) signaler(ou, r); };

// Un même octet se lit de plusieurs façons : un contenu avec des zéros peut être une image, une
// archive ou un texte en UTF-16. On cherche dans toutes les lectures possibles.
function lectures(o) {
  const utf16 = o.includes(0) || (o[0] === 0xff && o[1] === 0xfe) || (o[0] === 0xfe && o[1] === 0xff);
  if (!utf16) return [o.toString('utf8'), new TextDecoder('windows-1252').decode(o)];
  const pair = (b) => b.subarray(0, b.length - (b.length % 2));
  const inverse = (b) => Buffer.from(pair(b)).swap16();
  return [o.toString('latin1'), o.toString('utf8'), ...[o, o.subarray(1)].flatMap((b) => [pair(b).toString('utf16le'), inverse(b).toString('utf16le')])];
}

// Un nom de fichier peut lui-même contenir un mot interdit : dans ce cas, il n'est pas écrit.
function etiquette(nom) {
  const r = raisons(nom);
  const ou = r.length ? `fichier au nom caché ${createHash('sha256').update(nom).digest('hex').slice(0, 8)}` : nom;
  for (const x of r) signaler(ou, `${x} dans le nom`);
  return ou;
}

function controlerFichier(nom, contenu) {
  const n = nom.replaceAll('\\', '/');
  const ou = etiquette(n);
  if (FICHIERS_INTERDITS.test(n)) signaler(ou, 'fichier qui ne doit pas être publié');
  for (const t of lectures(contenu)) controlerTexte(ou, t);
}

const git = (...a) => execFileSync('git', a, { maxBuffer: 1 << 30 });
const lignes = (b) => b.toString('utf8').split('\0').filter(Boolean);

function controlerCommits(plage) {
  for (const h of git('rev-list', ...plage).toString('utf8').split('\n').filter(Boolean)) {
    // Git interdit le caractère nul dans un message : il ne peut pas servir à en cacher la fin.
    const [auteur, validateur, da, dc, ...message] = git('show', '-s', '--date=format:%z', '--format=%an <%ae>%x00%cn <%ce>%x00%ad%x00%cd%x00%B', h).toString('utf8').split('\0');
    const ou = `commit ${h.slice(0, 8)}`;
    if (!ROBOT.test(auteur) && !AUTRES_ROBOTS.test(auteur)) signaler(ou, "l'auteur n'est pas le robot");
    if (!ROBOT.test(validateur) && !AUTRES_ROBOTS.test(validateur) && !GITHUB.test(validateur)) signaler(ou, "le validateur n'est pas le robot");
    if (da !== '+0000' || dc !== '+0000') signaler(ou, "la date n'est pas en UTC");
    controlerTexte(`${ou}, message`, message.join('\n'));
    // -m compare une fusion avec chacun de ses parents : sans lui, son contenu propre passerait.
    const fichiers = new Set(lignes(git('diff-tree', '-m', '--root', '--no-commit-id', '-r', '-z', '--name-only', '--diff-filter=ACMRT', h)));
    for (const f of fichiers) controlerFichier(f, contenuGit(`${h}:${f}`));
  }
}

// Un sous-module n'a pas de contenu lisible : il n'a rien à faire ici.
function contenuGit(objet) {
  if (git('cat-file', '-t', objet).toString().trim() !== 'blob') throw new Error('objet Git inattendu');
  return git('cat-file', 'blob', objet);
}

function controlerDossier(racine) {
  let n = 0;
  for (const e of fs.readdirSync(racine, { recursive: true, withFileTypes: true })) {
    if (e.isDirectory()) continue;
    const p = path.join(e.parentPath, e.name);
    const nom = path.relative(racine, p);
    n++;
    if (e.isFile()) controlerFichier(nom, fs.readFileSync(p));
    else signaler(etiquette(nom.replaceAll('\\', '/')), "ni un fichier ni un dossier ordinaire");
  }
  if (n === 0) signaler('dossier', 'dossier vide');
}

const [mode, ...reste] = process.argv.slice(2);
if (mode === 'index') for (const f of lignes(git('diff', '--cached', '--name-only', '-z', '--diff-filter=ACMRT'))) controlerFichier(f, contenuGit(`:${f}`));
else if (mode === 'message') controlerTexte('message du commit', fs.readFileSync(reste[0], 'utf8'));
else if (mode === 'commits') controlerCommits(reste);
else if (mode === 'dossier') controlerDossier(reste[0]);
else throw new Error('usage : garde.mjs index | message <fichier> | commits <plage> | dossier <chemin>');

if (fautes.length) {
  console.error(`Garde-fou : ${fautes.length} problème(s).\n${[...new Set(fautes)].map((f) => `  - ${f}`).join('\n')}`);
  process.exit(1);
}
console.log('Garde-fou : rien à signaler.');
