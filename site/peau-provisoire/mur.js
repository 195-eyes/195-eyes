// La vie des yeux de la peau provisoire : un regard vers votre pays, un clignement de temps en temps, jamais plus d'un œil sur douze.
// `vivre` est appelé par la base avec le mur et deux questions : « est-ce arrêté ? » et « le visiteur est-il calme ? ».
export function vivre(mur, { arrete, calme }) {
  const yeux = [...mur.querySelectorAll('.oeil')]; const moi = yeux.indexOf(mur.querySelector('[data-etat="moi"] .oeil'));
  const ouverts = yeux.filter((o) => /\bo[1-4]\b/.test(o.getAttribute('class')));
  // Le regard se calcule d'après la place dans la grille (cinq rangs, comme dans peau.css), sans mesurer la page : la mesurer ici ferait
  // attendre le premier affichage.
  if (moi >= 0) {
    const sens = document.documentElement.dir === 'rtl' ? -1 : 1; const place = (i) => [Math.floor(i / 5) * 120 * sens, (i % 5) * 90]; const [a, b] = place(moi);
    for (const o of ouverts) { const [c, r] = place(yeux.indexOf(o)); const x = a - c; const y = b - r; const d = Math.hypot(x, y) || 1; o.style.setProperty('--x', `${(x / d * 4.5).toFixed(1)}px`); o.style.setProperty('--y', `${(y / d * 2.4).toFixed(1)}px`); }
  }
  let vu = true;
  new IntersectionObserver(([e]) => { vu = e.isIntersecting; }).observe(mur);
  const immobile = matchMedia('(prefers-reduced-motion: reduce)');
  const cligner = () => {
    if (vu && !document.hidden && !immobile.matches && !arrete() && ouverts.length) {
      const o = ouverts[Math.floor(Math.random() * ouverts.length)];
      o.classList.add('cligne'); setTimeout(() => o.classList.remove('cligne'), 420);
    }
    setTimeout(cligner, (900 + Math.random() * 1800) * (calme() ? 2 : 1));
  };
  setTimeout(cligner, 1500);
}
