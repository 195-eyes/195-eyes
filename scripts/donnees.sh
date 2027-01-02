#!/usr/bin/env bash
# La branche « donnees » : des comptages et des dates, jamais un titre. Un seul commit, remplacé à chaque fois.
#   scripts/donnees.sh prendre            la branche arrive dans ./donnees (vide la première fois)
#   scripts/donnees.sh poser              ce que la veille a appris (flux morts, listes officielles, dirigeants qui changent, journaux qui disent non, sites qui répondent en https) va dans referentiel/
#   JETON=… scripts/donnees.sh ranger "message"
set -euo pipefail
ici="$GITHUB_SERVER_URL/$GITHUB_REPOSITORY"
case "$1" in
  prendre)
    git init -q donnees
    # Seul le code 2 veut dire « cette branche n'existe pas ». Une panne n'est pas une première fois : ranger effacerait tout l'historique.
    for n in 1 2 3 4 5; do
      code=0
      git ls-remote --exit-code "$ici" refs/heads/donnees > /dev/null || code=$?
      if [ "$code" = 2 ]; then
        echo "première fois : aucun comptage"
        break
      fi
      if [ "$code" = 0 ] && git -C donnees fetch -q --depth 1 "$ici" donnees && git -C donnees checkout -q FETCH_HEAD; then
        break
      fi
      if [ "$n" = 5 ]; then
        echo "::error::la branche des données ne répond pas"
        exit 1
      fi
      sleep "${ATTENTE:-$((n * 5))}"
    done
    mkdir -p donnees/comptages donnees/veille
    ;;
  poser)
    for f in donnees/veille/{flux-sante,listes,noms-neufs,refus,https,controle,seuils}.json travail/{refus,https}.json; do
      if [ -f "$f" ]; then cp "$f" referentiel/; fi
    done
    ;;
  ranger)
    cd donnees
    git checkout -q --orphan "neuve-$RANDOM"
    git add comptages veille
    git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' commit -q -m "$2"
    git -c "http.extraheader=AUTHORIZATION: basic $(printf 'x-access-token:%s' "$JETON" | base64 -w0)" push -q --force "$ici" HEAD:refs/heads/donnees
    ;;
esac
