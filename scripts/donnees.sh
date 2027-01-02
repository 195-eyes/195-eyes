#!/usr/bin/env bash
# La branche « donnees » : des comptages et des dates, jamais un titre. Un seul commit, remplacé à chaque fois.
#   scripts/donnees.sh prendre            la branche arrive dans ./donnees (vide la première fois)
#   scripts/donnees.sh poser              ce que la veille a appris (flux morts, listes officielles, journaux qui disent non, sites qui répondent en https) va dans referentiel/
#   JETON=… scripts/donnees.sh ranger "message"
set -euo pipefail
ici="$GITHUB_SERVER_URL/$GITHUB_REPOSITORY"
case "$1" in
  prendre)
    git init -q donnees
    if git ls-remote --exit-code "$ici" refs/heads/donnees > /dev/null; then
      git -C donnees fetch -q --depth 1 "$ici" donnees
      git -C donnees checkout -q FETCH_HEAD
    else
      echo "première fois : aucun comptage"
    fi
    mkdir -p donnees/comptages donnees/veille
    ;;
  poser)
    for f in donnees/veille/flux-sante.json donnees/veille/listes.json travail/refus.json travail/https.json; do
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
