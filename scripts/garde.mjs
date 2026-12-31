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
const FICHIERS_INTERDITS = /(^|\/)(\.env(?!\.example$)[^/]*|\.dev\.vars[^/]*|[^/]+\.(?:pem|key|p12)|CLAUDE\.md)$|(^|\/)\.claude\//;
const CHEMIN_WINDOWS = /\b[A-Z]:\\+Users\\+(?!<)[^\\\s"'<>]+/i;
// L'adresse sans tiret appartient à quelqu'un d'autre. Elle est composée ici pour ne pas y être écrite.
const ADRESSE_D_UN_AUTRE = new RegExp(`(?<![a-z0-9-])195${'eyes'}\\.com`, 'i');

function liste() {
  const brut = process.env.MOTS_INTERDITS || (process.env.MOTS_INTERDITS_FICHIER && fs.readFileSync(process.env.MOTS_INTERDITS_FICHIER, 'utf8'));
  if (!brut) throw new Error('liste des mots interdits absente');
  const mots = JSON.parse(brut);
  if (!Array.isArray(mots) || mots.length === 0) throw new Error('liste des mots interdits vide');
  return mots;
}

const lettre = '[\\p{L}\\p{N}]';
const echapper = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const motifs = liste().map((m) => new RegExp(`(?<!${lettre})${echapper(m)}(?!${lettre})`, 'iu'));

const fautes = [];
const signaler = (ou, quoi) => fautes.push(`${ou} : ${quoi}`);

function controlerTexte(ou, texte) {
  const t = texte.normalize('NFC');
  if (motifs.some((m) => m.test(t))) signaler(ou, 'mot interdit');
  if (CHEMIN_WINDOWS.test(t)) signaler(ou, 'chemin complet de Windows');
  if (ADRESSE_D_UN_AUTRE.test(t)) signaler(ou, 'adresse sans tiret');
  for (const [m, nom] of SECRETS) if (m.test(t)) signaler(ou, nom);
}

function controlerFichier(nom, contenu) {
  const n = nom.replaceAll('\\', '/');
  if (FICHIERS_INTERDITS.test(n)) signaler(n, 'fichier qui ne doit pas être publié');
  // latin1 garde chaque octet : un mot en ASCII se voit aussi dans une image ou une archive.
  controlerTexte(n, contenu.includes(0) ? contenu.toString('latin1') : contenu.toString('utf8'));
}

const git = (...a) => execFileSync('git', a, { maxBuffer: 1 << 30 });
const lignes = (b) => b.toString('utf8').split('\0').filter(Boolean);

function controlerCommits(plage) {
  const format = ['%H', '%an <%ae>', '%cn <%ce>', '%ad', '%cd', '%B'].join('%x1f') + '%x1e';
  const sortie = git('log', `--format=${format}`, '--date=format:%z', ...plage).toString('utf8');
  for (const bloc of sortie.split('\x1e').map((b) => b.trim()).filter(Boolean)) {
    const [h, auteur, validateur, da, dc, message] = bloc.split('\x1f');
    const ou = `commit ${h.slice(0, 8)}`;
    if (!ROBOT.test(auteur) && !AUTRES_ROBOTS.test(auteur)) signaler(ou, "l'auteur n'est pas le robot");
    if (!ROBOT.test(validateur) && !AUTRES_ROBOTS.test(validateur) && !GITHUB.test(validateur)) signaler(ou, "le validateur n'est pas le robot");
    if (da !== '+0000' || dc !== '+0000') signaler(ou, "la date n'est pas en UTC");
    controlerTexte(`${ou}, message`, message);
    for (const f of lignes(git('diff-tree', '--root', '--no-commit-id', '-r', '-z', '--name-only', '--diff-filter=ACMRT', h))) {
      controlerFichier(`${f} (${h.slice(0, 8)})`.replace(/ \([0-9a-f]{8}\)$/, ''), git('show', `${h}:${f}`));
    }
  }
}

function controlerDossier(racine) {
  let n = 0;
  for (const e of fs.readdirSync(racine, { recursive: true, withFileTypes: true })) {
    if (!e.isFile()) continue;
    const p = path.join(e.parentPath, e.name);
    controlerFichier(path.relative(racine, p), fs.readFileSync(p));
    n++;
  }
  if (n === 0) signaler(racine, 'dossier vide');
}

const [mode, ...reste] = process.argv.slice(2);
if (mode === 'index') for (const f of lignes(git('diff', '--cached', '--name-only', '-z', '--diff-filter=ACMRT'))) controlerFichier(f, git('show', `:${f}`));
else if (mode === 'message') controlerTexte('message du commit', fs.readFileSync(reste[0], 'utf8'));
else if (mode === 'commits') controlerCommits(reste);
else if (mode === 'dossier') controlerDossier(reste[0]);
else throw new Error('usage : garde.mjs index | message <fichier> | commits <plage> | dossier <chemin>');

if (fautes.length) {
  console.error(`Garde-fou : ${fautes.length} problème(s).\n${[...new Set(fautes)].map((f) => `  - ${f}`).join('\n')}`);
  process.exit(1);
}
console.log('Garde-fou : rien à signaler.');
