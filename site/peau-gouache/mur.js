// La vie des yeux commence avant la base : ils n'attendent rien d'elle.
import { commencer } from './yeux.js';

commencer();
// Un mur qui n'est toujours pas peint après six secondes se montre en liste.
export function vivre(mur) { setTimeout(() => { if (mur.clientWidth && !mur.classList.contains('peint')) document.documentElement.classList.add('sans-yeux'); }, 6000); }
