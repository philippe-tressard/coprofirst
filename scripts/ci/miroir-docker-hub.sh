#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Philippe Tressard
# SPDX-License-Identifier: AGPL-3.0-or-later
# =============================================================================
#  miroir-docker-hub.sh — Les images de base d'un job, posées depuis le miroir public
#  de Docker Hub sous leur nom d'origine (#3649, 16/12/2026)
#
#  POURQUOI. Docker Hub refuse les téléchargements anonymes des runners de GitHub
#  (`toomanyrequests: too many failed login attempts`). Ce que le DÉMON tire — un
#  `docker run` d'une image absente (caddy_variantes.py), un `docker compose up`, un
#  `docker build` classique — irait chez lui. On tire donc chaque image de base du
#  miroir (`mirror.gcr.io`, mêmes empreintes) et on la RÉÉTIQUETTE sous son nom
#  d'origine : le démon la trouve chez lui et ne la demande plus.
#
#  ⚠️ Pas `registry-mirrors` dans `daemon.json` : essayé le 16/12 (#3651), le démon
#  du runner le DÉCLARAIT (`docker info`) et tirait quand même de registry-1 — le
#  magasin d'images containerd ne le lit pas. Le contrôle juge donc l'image présente,
#  pas la configuration.
#  ⚠️ `docker compose pull` interroge toujours le registre : ce script ne le couvre pas.
#
#  ## La décision (fonction PURE, testée par --selftest)
#
#  `ref_miroir <image>` : la même image, servie par le miroir — `caddy:2.11` →
#  `mirror.gcr.io/library/caddy:2.11`, `moby/buildkit:1` →
#  `mirror.gcr.io/moby/buildkit:1`, `docker.io/…` compris. Une image d'un autre
#  registre (`ghcr.io/…`) : rien, elle ne vient pas de Docker Hub. Les images se
#  lisent par `images_de_base` (`scripts/lib/lib-images-base.sh`, celle du re-tirage
#  du dimanche) : étapes, `scratch` et étiquettes calculées y sont écartées.
#
#  Appelé par l'action `.github/actions/miroir-demon`, jamais en `run:` recopié.
#  🔒 `api/tests/test_ci_sans_docker_hub.py` : ce qui fait tirer le démon dans un
#  workflow vient après cette action, et le miroir est le même que celui du test.
#
#  Usage : bash scripts/ci/miroir-docker-hub.sh <Dockerfile|compose.yml>…
#          bash scripts/ci/miroir-docker-hub.sh --selftest
# =============================================================================
set -euo pipefail

MIROIR="mirror.gcr.io"
ICI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=../lib/lib-images-base.sh
source "$ICI/../lib/lib-images-base.sh"   # images_de_base

ref_miroir() {
    local image=$1 premier=${1%%/*}
    if [[ "$image" == */* ]] && [[ "$premier" == *.* || "$premier" == *:* || "$premier" == localhost ]]; then
        case "$premier" in
            docker.io | index.docker.io | registry-1.docker.io) image=${image#*/} ;;
            *) return 0 ;;
        esac
    fi
    [[ "$image" == */* ]] || image="library/$image"
    printf '%s/%s\n' "$MIROIR" "$image"
}

selftest() {
    local echecs=0 d
    verifier() {
        if [[ "$2" == "$3" ]]; then echo "PASS  $1"; else
            echo "FAIL  $1 — attendu « $2 », obtenu « $3 »"
            echecs=$((echecs + 1))
        fi
    }
    verifier "image officielle" "$MIROIR/library/caddy:2.11" "$(ref_miroir caddy:2.11)"
    verifier "image d'un compte" "$MIROIR/moby/buildkit:buildx-stable-1" "$(ref_miroir moby/buildkit:buildx-stable-1)"
    verifier "Docker Hub nommé" "$MIROIR/library/postgres:17.12" "$(ref_miroir docker.io/library/postgres:17.12)"
    verifier "un autre registre" "" "$(ref_miroir ghcr.io/x/y:1)"
    verifier "un registre à port" "" "$(ref_miroir localhost:5000/x:1)"
    d=$(mktemp -d)
    printf 'FROM golang:1.27-alpine AS construction\nFROM caddy:2.11\nCOPY --from=construction /x /x\n' >"$d/Dockerfile"
    printf 'services:\n  base:\n    image: postgres:17.12\n  api:\n    build: .\n    image: ghcr.io/x/api:1\n' >"$d/compose.yml"
    verifier "images de base lues (Dockerfile et compose)" $'caddy:2.11\ngolang:1.27-alpine\npostgres:17.12' \
        "$(images_de_base "$d/Dockerfile" "$d/compose.yml")"
    rm -rf "$d"
    [[ $echecs -eq 0 ]] || { echo "✗ miroir-docker-hub --selftest — $echecs échec(s)"; exit 1; }
    echo "✓ miroir-docker-hub --selftest"
}

if [[ "${1:-}" == "--selftest" ]]; then
    selftest
    exit 0
fi
[[ $# -gt 0 ]] || { echo "usage : $0 <Dockerfile|compose.yml>…" >&2; exit 2; }

images=$(images_de_base "$@")
[[ -n "$images" ]] || { echo "::error::aucune image lue dans $* : rien ne serait posé" >&2; exit 2; }
while IFS= read -r image; do
    miroir=$(ref_miroir "$image")
    [[ -n "$miroir" ]] || { echo "· $image : hors de Docker Hub, laissée au démon"; continue; }
    for essai in 1 2 3; do
        docker pull --quiet "$miroir" >/dev/null && break
        [[ $essai == 3 ]] && { echo "::error::$miroir : le miroir n'a pas répondu après trois essais" >&2; exit 1; }
        sleep $((essai * 10))
    done
    docker tag "$miroir" "$image"
    docker image inspect "$image" >/dev/null || { echo "::error::$image absente après l'étiquetage" >&2; exit 1; }
    echo "✓ $image ← $miroir"
done <<<"$images"
