#!/usr/bin/env bash
# Prend les images de partage, rangées dans une version de ce dépôt (GitHub, « Releases ») et non dans son histoire, qu'elles alourdiraient pour toujours.
# L'archive doit avoir l'empreinte écrite dans marque/partage.sha256. Sinon, rien n'est gardé : chaque page montre l'image générale.
set -euo pipefail
ici="$(cd "$(dirname "$0")/.." && pwd)"
sortie="${1:?le dossier où ranger les images}"
archive="$(cut -d' ' -f3 "$ici/marque/partage.sha256")"
tampon="$(mktemp -d)"
trap 'rm -rf "$tampon"' EXIT
if curl --proto '=https' --fail --silent --show-error --location --retry 3 --retry-max-time 150 --max-time 90 -o "$tampon/$archive" "https://github.com/195-eyes/195-eyes/releases/download/images-${archive//[^0-9]/}/$archive" \
  && (cd "$tampon" && sha256sum --check --quiet "$ici/marque/partage.sha256"); then
  mkdir -p "$sortie"
  tar --extract --file "$tampon/$archive" --directory "$sortie" --no-same-owner --no-same-permissions
  echo "images de partage : $(find "$sortie" -name '*.jpg' | wc -l)"
else
  echo "::warning::images de partage absentes : chaque page montre l'image générale"
fi
