#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Philippe Tressard
# SPDX-License-Identifier: AGPL-3.0-or-later
# =============================================================================
#  tirer-par-miroir.sh — Poser les images de base d'un Dockerfile depuis le miroir
#  public de Docker Hub, avant un `docker build` classique (#3649, 16/12/2026)
#
#  POURQUOI. Docker Hub refuse les téléchargements anonymes des runners de GitHub
#  (`toomanyrequests: too many failed login attempts`). Un `docker build` sans buildx
#  passe par le démon, qui tire chaque `FROM` de Docker Hub. Ce script tire chaque
#  image de base du miroir et la RÉÉTIQUETTE sous son nom d'origine : le démon la
#  trouve alors chez lui et ne la demande plus à Docker Hub. Buildx, lui, se
#  redirige par l'action `.github/actions/buildx-miroir`.
#
#  ## La décision (fonction PURE, testée par --selftest)
#
#  `ref_miroir <image>` : la même image, servie par le miroir — `node:26-alpine` →
#  `mirror.gcr.io/library/node:26-alpine`, `moby/buildkit:1` →
#  `mirror.gcr.io/moby/buildkit:1`. Une image d'un autre registre (`ghcr.io/…`) ou
#  une étiquette calculée (`${…}`) : rien — elle ne vient pas de Docker Hub, ou
#  elle ne se lit pas ici. Le nom d'une étape (`FROM builder`) est écarté par
#  `images_de_base`.
#
#  🔒 `api/tests/test_ci_sans_docker_hub.py` : un `docker build` de workflow est
#  précédé de ce script, et le miroir est le même que celui du test.
#
#  Usage : bash scripts/ci/tirer-par-miroir.sh <Dockerfile>…
#          bash scripts/ci/tirer-par-miroir.sh --selftest
# =============================================================================
set -euo pipefail

MIROIR="mirror.gcr.io"

ref_miroir() {
    local image=$1 premier=${1%%/*}
    case "$image" in *'$'*) return 0 ;; esac
    if [[ "$image" == */* ]] && [[ "$premier" == *.* || "$premier" == *:* || "$premier" == localhost ]]; then
        case "$premier" in
            docker.io | index.docker.io | registry-1.docker.io) image=${image#*/} ;;
            *) return 0 ;;
        esac
    fi
    [[ "$image" == */* ]] || image="library/$image"
    printf '%s/%s\n' "$MIROIR" "$image"
}

# Les images de base des Dockerfile donnés, sans les noms d'étapes, une par ligne.
images_de_base() {
    awk '
        toupper($1) == "FROM" {
            i = 2
            while ($i ~ /^--/) i++
            image = $i
            if (!(tolower(image) in etapes)) print image
            if (toupper($(i + 1)) == "AS") etapes[tolower($(i + 2))] = 1
        }' "$@" | sort -u
}

selftest() {
    local echecs=0 obtenu
    verifier() {
        if [[ "$2" == "$3" ]]; then echo "PASS  $1"; else
            echo "FAIL  $1 — attendu « $2 », obtenu « $3 »"
            echecs=$((echecs + 1))
        fi
    }
    verifier "image officielle" "$MIROIR/library/node:26-alpine" "$(ref_miroir node:26-alpine)"
    verifier "image d'un compte" "$MIROIR/moby/buildkit:buildx-stable-1" "$(ref_miroir moby/buildkit:buildx-stable-1)"
    verifier "Docker Hub nommé" "$MIROIR/library/postgres:17.12" "$(ref_miroir docker.io/library/postgres:17.12)"
    verifier "un autre registre" "" "$(ref_miroir ghcr.io/x/y:1)"
    verifier "un registre à port" "" "$(ref_miroir localhost:5000/x:1)"
    verifier "une étiquette calculée" "" "$(ref_miroir 'python:${VERSION}')"
    local d
    d=$(mktemp -d)
    printf 'FROM --platform=$BUILDPLATFORM golang:1.27-alpine AS construction\nFROM caddy:2.11\nCOPY --from=construction /x /x\nFROM construction\n' >"$d/Dockerfile"
    obtenu=$(images_de_base "$d/Dockerfile")
    # `--platform=…` est sauté : la ligne lue est l'image, pas l'option.
    verifier "images de base, étapes écartées" $'caddy:2.11\ngolang:1.27-alpine' "$obtenu"
    rm -rf "$d"
    [[ $echecs -eq 0 ]] || { echo "✗ tirer-par-miroir --selftest — $echecs échec(s)"; exit 1; }
    echo "✓ tirer-par-miroir --selftest"
}

if [[ "${1:-}" == "--selftest" ]]; then
    selftest
    exit 0
fi
[[ $# -gt 0 ]] || { echo "usage : $0 <Dockerfile>…" >&2; exit 2; }

images=$(images_de_base "$@")
[[ -n "$images" ]] || { echo "::error::aucune image de base lue dans $* : rien ne serait tiré" >&2; exit 2; }
while IFS= read -r image; do
    miroir=$(ref_miroir "$image")
    [[ -n "$miroir" ]] || { echo "· $image : hors de Docker Hub, laissée au démon"; continue; }
    for essai in 1 2 3; do
        docker pull --quiet "$miroir" && break
        [[ $essai == 3 ]] && { echo "::error::$miroir : le miroir n'a pas répondu après trois essais" >&2; exit 1; }
        sleep $((essai * 10))
    done
    docker tag "$miroir" "$image"
    echo "✓ $image ← $miroir"
done <<<"$images"
