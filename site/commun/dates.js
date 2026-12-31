// Les trois façons d'écrire une heure : la date, l'heure, le moment (jour et heure). La même écriture à la construction, dans la base et
// dans le petit script du haut de page. Les chiffres sont occidentaux partout, même en arabe. L'allemand dit « 15:00 Uhr » et l'espagnol
// « 15:00 h » : le mot vient avec l'heure, jamais dans les textes, car le fuseau se place après lui (« 15:00 Uhr UTC »).
export const locale = (l) => ({ ar: 'ar-u-nu-latn', pt: 'pt-BR', en: 'en-GB' }[l] ?? l);

// `fuseau` absent : l'heure de l'appareil. À la construction, toujours le temps universel, et c'est écrit.
export function dater(l) {
  const J = { day: 'numeric', month: 'long' }; const H = { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }; const faits = {}; const mot = { de: ' Uhr', es: ' h' }[l] ?? '';
  const dire = (nom, o) => (h, fuseau) => {
    const s = (faits[nom + fuseau] ??= new Intl.DateTimeFormat(locale(l), { ...o, timeZone: fuseau })).format(new Date(h));
    return (l === 'fr' ? s.replace(/^1 /, '1er ') : s) + (nom === 'date' ? '' : mot + (fuseau === 'UTC' ? ' UTC' : ''));
  };
  return { date: dire('date', { ...J, year: 'numeric' }), heure: dire('heure', H), moment: dire('moment', { ...J, ...H }) };
}
