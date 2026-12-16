#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Philippe Tressard
# SPDX-License-Identifier: AGPL-3.0-or-later
# =============================================================================
#  miroir-docker-hub.sh — Le démon Docker du runner tire Docker Hub par son miroir
#  public, et le prouve sur les images de base d'un job (#3649, #3652 — 16/12/2026)
#
#  POURQUOI. Docker Hub refuse les runners de GitHub (`toomanyrequests: too many
#  failed login attempts`). Ce que le DÉMON tire — un `docker run` d'une image absente
#  (caddy_variantes.py), un `docker compose pull|up`, un `docker build` classique —
#  irait chez lui. Mesuré sur le runner, Docker Hub coupé et le démon en debug
#  (#3652) : le client du runner porte des identifiants pour `index.docker.io`, et le
#  démon les présente au miroir, qui répond `unauthorized: authentication failed` ;
#  il retombe alors sur Docker Hub. Identifiants retirés, le miroir répond : `pull`,
#  `compose pull` (qui interroge le registre de chaque image, même présente) et `run`.
#
#  Le geste, dans cet ordre (🔒 `GESTES_DU_DEMON` du test) :
#    1. `docker logout` de Docker Hub — les identifiants du runner, pas les nôtres :
#       aucun secret n'entre ;
#    2. `mirror.gcr.io` en tête de `registry-mirrors` (`/etc/docker/daemon.json`) ;
#    3. le démon redémarré — d'où : en tête de job, jamais dans un job qui a des
#       `services:` (leurs conteneurs s'arrêteraient) ;
#    4. chaque image de base des fichiers nommés, tirée par son nom de Docker Hub :
#       la PREUVE du chemin, jamais `docker info`, qui nommait le miroir sans qu'il
#       serve. Les images se lisent par `images_de_base` (`scripts/lib/lib-images-base.sh`,
#       celle du re-tirage du dimanche) : étapes, `scratch` et étiquettes calculées
#       écartées ; une image d'un autre registre est tirée de lui.
#
#  Le magasin containerd n'y est pour rien : le runner est en overlay2, un
#  `hosts.toml` ne change rien (essayé). Les deux autres chemins ne passent pas par le
#  démon : un service de job nomme le miroir dans son `image:`, buildx passe par
#  l'action `.github/actions/buildx-miroir`.
#
#  ## La décision (fonction PURE, testée par --selftest)
#
#  `avec_miroir` : le `daemon.json` lu sur l'entrée, rendu avec le miroir en tête de
#  `registry-mirrors` — les autres clés et miroirs gardés, sans doublon ; un fichier
#  absent ou vide vaut `{}`. Un JSON illisible : code 2, rien n'est écrit.
#
#  Appelé par l'action `.github/actions/miroir-demon`, jamais en `run:` recopié.
#  🔒 `api/tests/test_ci_sans_docker_hub.py` : ce qui fait tirer le démon dans un
#  workflow vient après cette action, et le miroir est le même que celui du test.
#
#  Usage : bash scripts/ci/miroir-docker-hub.sh <Dockerfile|compose.yml>…  (runner, sudo)
#          bash scripts/ci/miroir-docker-hub.sh --selftest
# =============================================================================
set -euo pipefail

MIROIR="mirror.gcr.io"
ICI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=../lib/lib-images-base.sh
source "$ICI/../lib/lib-images-base.sh"   # images_de_base

DAEMON_JSON=/etc/docker/daemon.json

avec_miroir() {
    python3 -c '
import json, sys
texte = sys.stdin.read().strip()
try:
    conf = json.loads(texte) if texte else {}
except ValueError:
    sys.exit(2)
if not isinstance(conf, dict):
    sys.exit(2)
miroir = "https://" + sys.argv[1]
autres = [m for m in conf.get("registry-mirrors", []) if m != miroir]
conf["registry-mirrors"] = [miroir] + autres
print(json.dumps(conf, indent=2, sort_keys=True))
' "$MIROIR"
}

selftest() {
    local echecs=0 d
    verifier() {
        if [[ "$2" == "$3" ]]; then echo "PASS  $1"; else
            echo "FAIL  $1 — attendu « $2 », obtenu « $3 »"
            echecs=$((echecs + 1))
        fi
    }
    miroirs() { python3 -c 'import json,sys; d=json.load(sys.stdin); print(" ".join(d["registry-mirrors"]), d.get("exec-opts", ""))'; }
    verifier "fichier vide" "https://$MIROIR " "$(printf '' | avec_miroir | miroirs)"
    verifier "clés gardées" "https://$MIROIR ['native.cgroupdriver=cgroupfs']" \
        "$(printf '{"exec-opts":["native.cgroupdriver=cgroupfs"]}' | avec_miroir | miroirs)"
    verifier "autre miroir gardé, le nôtre en tête" "https://$MIROIR https://m.example.com " \
        "$(printf '{"registry-mirrors":["https://m.example.com"]}' | avec_miroir | miroirs)"
    verifier "déjà posé : sans doublon" "https://$MIROIR " \
        "$(printf '{"registry-mirrors":["https://%s"]}' "$MIROIR" | avec_miroir | miroirs)"
    local code=0
    printf '{ illisible' | avec_miroir >/dev/null 2>&1 || code=$?
    verifier "JSON illisible : code 2" "2" "$code"
    code=0
    printf '[1]' | avec_miroir >/dev/null 2>&1 || code=$?
    verifier "JSON qui n'est pas un objet : code 2" "2" "$code"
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
[[ -n "$images" ]] || { echo "::error::aucune image lue dans $* : rien ne serait prouvé" >&2; exit 2; }

docker logout >/dev/null 2>&1 || true   # sans argument : Docker Hub
config="${DOCKER_CONFIG:-$HOME/.docker}/config.json"
if [[ -f "$config" ]] && ! jq -e '[(.auths // {}) | keys[] | select(test("docker\\.io"))] | length == 0' "$config" >/dev/null; then
    echo "::error::$config garde des identifiants Docker Hub : le démon les présenterait au miroir" >&2
    exit 1
fi
actuel=$(sudo cat "$DAEMON_JSON" 2>/dev/null || true)
nouveau=$(printf '%s' "$actuel" | avec_miroir) || {
    echo "::error::$DAEMON_JSON illisible : le miroir n'est pas donné au démon" >&2
    exit 2
}
printf '%s\n' "$nouveau" | sudo tee "$DAEMON_JSON" >/dev/null
sudo systemctl restart docker

while IFS= read -r image; do
    for essai in 1 2 3; do
        docker pull --quiet "$image" >/dev/null && break
        [[ $essai == 3 ]] && { echo "::error::$image : ni le miroir ni Docker Hub n'ont répondu après trois essais" >&2; exit 1; }
        sleep $((essai * 10))
    done
    docker image inspect "$image" >/dev/null || { echo "::error::$image absente après le tirage" >&2; exit 1; }
    echo "✓ $image, tirée par le démon"
done <<<"$images"
