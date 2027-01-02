{
  // Un visiteur qui a choisi son pays retrouve sa page sans passer par celle-ci. Sans choix, l'accueil reste : personne n'est envoyé ailleurs.
  let p; try { p = JSON.parse(document.getElementById('depart').textContent).a[localStorage.getItem('195.pays')]; } catch {}
  if (p && !location.hash) location.replace(location.pathname + encodeURIComponent(p));
}
