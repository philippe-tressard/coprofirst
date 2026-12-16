#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Philippe Tressard
# SPDX-License-Identifier: AGPL-3.0-or-later
# =============================================================================
#  miroir-docker-hub.sh — Les images de Docker Hub, tirées par le repli des registres :
#  pour le démon du runner et pour buildkit (#3649, #3652 — 16/12/2026)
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
#    4. chaque image de base des fichiers nommés, tirée par le REPLI (`tirer`) —
#       `mirror.gcr.io`, puis `public.ecr.aws/docker/library` pour une image
#       officielle, puis Docker Hub —, à l'empreinte que Docker Hub annonce, et posée
#       sous son nom d'origine. Le quota de `mirror.gcr.io` (`toomanyrequests: Quota
#       exceeded`) a mis le run Images de la v3.154.9 au rouge : un miroir seul ne
#       suffit pas. Les images se lisent par `images_de_base` (`scripts/lib/lib-images-base.sh`,
#       celle du re-tirage du dimanche) : étapes, `scratch` et étiquettes calculées
#       écartées ; une image d'un autre registre est tirée de lui.
#
#  Le magasin containerd n'y est pour rien : le runner est en overlay2, un
#  `hosts.toml` ne change rien (essayé). Les deux autres chemins ne passent pas par le
#  démon : un service de job nomme le miroir dans son `image:`, buildx passe par
#  l'action `.github/actions/buildx-miroir`.
#
#  `--buildkit <image>` : la même chaîne, pour l'image de buildkit de l'action
#  `buildx-miroir`, qui écrit la référence tirée dans `GITHUB_OUTPUT` (buildx retire
#  toujours l'image qu'on lui nomme : une image seulement locale échoue, essayé).
#
#  ## Les décisions (fonctions PURES, testées par --selftest)
#
#  `candidats` : l'ordre du repli, ci-dessus.
#  `avec_miroir` : le `daemon.json` lu sur l'entrée, rendu avec le miroir en tête de
#  `registry-mirrors` — les autres clés et miroirs gardés, sans doublon ; un fichier
#  absent ou vide vaut `{}`. Un JSON illisible : code 2, rien n'est écrit.
#
#  Appelé par les actions `.github/actions/miroir-demon` et `buildx-miroir`, jamais en
#  `run:` recopié.
#  🔒 `api/tests/test_ci_sans_docker_hub.py` : ce qui fait tirer le démon dans un
#  workflow vient après cette action, et le miroir est le même que celui du test.
#
#  Usage : bash scripts/ci/miroir-docker-hub.sh <Dockerfile|compose.yml>…  (runner, sudo)
#          bash scripts/ci/miroir-docker-hub.sh --buildkit <image>
#          bash scripts/ci/miroir-docker-hub.sh --selftest
# =============================================================================
set -euo pipefail

MIROIR="mirror.gcr.io"
MIROIR_AWS="public.ecr.aws/docker/library"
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

#  `candidats <image>` — PURE : où tirer une image de Docker Hub, dans l'ordre du repli.
#  Le miroir de Google, puis, pour une image officielle, celui d'AWS (mêmes empreintes,
#  relevé le 16/12), puis Docker Hub en dernier recours. `moby/buildkit` n'est publié
#  que sur Docker Hub et `mirror.gcr.io` (absent d'ECR, refusé anonymement par ghcr.io
#  et quay.io, relevé le 16/12). Une image d'un autre registre : elle seule.
candidats() {
    local image=$1 premier=${1%%/*}
    if [[ "$image" == */* ]] && [[ "$premier" == *.* || "$premier" == *:* || "$premier" == localhost ]]; then
        case "$premier" in
            docker.io | index.docker.io | registry-1.docker.io) image=${image#*/} ;;
            *) printf '%s\n' "$image"; return 0 ;;
        esac
    fi
    [[ "$image" == */* ]] || image="library/$image"
    printf '%s/%s\n' "$MIROIR" "$image"
    [[ "$image" == library/* ]] && printf '%s/%s\n' "$MIROIR_AWS" "${image#library/}"
    printf 'docker.io/%s\n' "$image"
}

#  L'empreinte que Docker Hub annonce pour `espace/nom:étiquette` — un HEAD, que son
#  quota de tirages ne compte pas —, ou rien s'il ne répond pas.
empreinte_docker_hub() {
    python3 -I - "$1" 2>/dev/null <<'PY' || true
import json, sys, urllib.request
depot, _, etiquette = sys.argv[1].rpartition(":")
jeton = json.load(urllib.request.urlopen(
    f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{depot}:pull",
    timeout=15))["token"]
types = ("application/vnd.oci.image.index.v1+json,application/vnd.docker.distribution.manifest.list.v2+json,"
         "application/vnd.docker.distribution.manifest.v2+json,application/vnd.oci.image.manifest.v1+json")
req = urllib.request.Request(f"https://registry-1.docker.io/v2/{depot}/manifests/{etiquette}",
                             method="HEAD", headers={"Accept": types, "Authorization": f"Bearer {jeton}"})
print(urllib.request.urlopen(req, timeout=15).headers.get("Docker-Content-Digest", ""))
PY
}

#  `verdict_empreinte <attendue> <empreintes tirées>` — PURE : `ok` si l'une des
#  empreintes tirées (`dépôt@sha256:…`, séparées par des espaces) est celle que Docker
#  Hub annonce ; `ecart` sinon ; `inconnu` s'il n'a rien annoncé.
verdict_empreinte() {
    if [[ -z "$1" ]]; then echo inconnu
    elif [[ " $2" == *"@$1 "* || " $2" == *"@$1" ]]; then echo ok
    else echo ecart
    fi
}

#  Les identifiants Docker Hub du runner, retirés : le démon et buildx les présentent
#  au miroir, qui répond `unauthorized` (#3652). Vérifié, jamais supposé.
deconnecter_docker_hub() {
    docker logout >/dev/null 2>&1 || true   # sans argument : Docker Hub
    local config="${DOCKER_CONFIG:-$HOME/.docker}/config.json"
    if [[ -f "$config" ]] && ! jq -e '[(.auths // {}) | keys[] | select(test("docker\\.io"))] | length == 0' "$config" >/dev/null; then
        echo "::error::$config garde des identifiants Docker Hub : ils seraient présentés au miroir" >&2
        exit 1
    fi
}

#  Tire l'image du premier candidat qui répond (deux tours), vérifie que son empreinte
#  est celle que Docker Hub annonce, la pose sous son nom d'origine et écrit la
#  référence tirée. Une empreinte différente (un miroir en retard sur une étiquette
#  mobile) écarte CE candidat, et le suivant est essayé ; Docker Hub muet :
#  avertissement « non recoupée » — INCONNU, jamais un vert silencieux. Éprouvée par
#  `--selftest`, `docker` et Docker Hub simulés.
PAUSE_ENTRE_TOURS=${PAUSE_ENTRE_TOURS:-15}
tirer() {
    local image=$1 hub ref tour attendue presentes
    hub=$(candidats "$image" | tail -1)
    for tour in 1 2; do
        while IFS= read -r ref; do
            docker pull --quiet "$ref" >/dev/null 2>&1 || { echo "· $ref : pas de réponse" >&2; continue; }
            if [[ "$hub" == docker.io/* ]]; then
                attendue=$(empreinte_docker_hub "${hub#docker.io/}")
                presentes=$(docker image inspect --format '{{range .RepoDigests}}{{.}} {{end}}' "$ref") || presentes=""
                case "$(verdict_empreinte "$attendue" "$presentes")" in
                    ok) ;;
                    inconnu) echo "::warning::$ref : Docker Hub muet, empreinte non recoupée (INCONNU)" >&2 ;;
                    *)
                        echo "::warning::$ref : empreinte ${presentes:-absente} ≠ celle de Docker Hub, $attendue — registre suivant" >&2
                        continue
                        ;;
                esac
            fi
            if [[ "$ref" != "$image" ]]; then
                docker tag "$ref" "$image" || { echo "::error::$image : étiquette non posée sur $ref" >&2; return 1; }
            fi
            printf '%s\n' "$ref"
            return 0
        done < <(candidats "$image")
        [[ $tour == 2 ]] || sleep "$PAUSE_ENTRE_TOURS"
    done
    echo "::error::$image : aucun registre n'a servi l'empreinte de Docker Hub — $(candidats "$image" | tr '\n' ' ')" >&2
    return 1
}

#  `tirer`, éprouvée sans réseau : `docker` et Docker Hub simulés. REPOND : les
#  références qui répondent ; SERVIE : « référence=empreinte … », ce qu'elles servent
#  (sha256:hub par défaut) ; HUB : l'empreinte annoncée ; TARDIF_APRES : tout répond
#  passé ce nombre de tirages. Rend « <référence tirée>|
#  <étiquettes posées>|<code> ».
essai_tirer() (
    PAUSE_ENTRE_TOURS=0
    etiquettes="" tirages=0
    docker() {
        local e
        case "$1" in
            pull)
                tirages=$((tirages + 1))
                [[ " $REPOND " == *" $3 "* ]] || [[ $tirages -gt ${TARDIF_APRES:-999} ]]
                ;;
            image)
                for e in $SERVIE; do [[ "${e%%=*}" == "$5" ]] && { echo "x@${e#*=} "; return 0; }; done
                echo "x@sha256:hub "
                ;;
            tag) etiquettes+="$2>$3 " ;;
        esac
    }
    empreinte_docker_hub() { echo "$HUB"; }
    local sortie code=0
    sortie=$(mktemp)
    tirer "$1" >"$sortie" 2>/dev/null || code=$?
    echo "$(cat "$sortie")|${etiquettes% }|$code"
    rm -f "$sortie"
)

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
    verifier "repli d'une image officielle : Google, AWS, Docker Hub" \
        "$MIROIR/library/caddy:2.11 $MIROIR_AWS/caddy:2.11 docker.io/library/caddy:2.11" \
        "$(candidats caddy:2.11 | tr '\n' ' ' | sed 's/ $//')"
    verifier "repli de buildkit : Google, puis Docker Hub" \
        "$MIROIR/moby/buildkit:buildx-stable-1 docker.io/moby/buildkit:buildx-stable-1" \
        "$(candidats moby/buildkit:buildx-stable-1 | tr '\n' ' ' | sed 's/ $//')"
    verifier "Docker Hub nommé : le même repli" \
        "$MIROIR/library/postgres:17.12 $MIROIR_AWS/postgres:17.12 docker.io/library/postgres:17.12" \
        "$(candidats docker.io/library/postgres:17.12 | tr '\n' ' ' | sed 's/ $//')"
    local h=sha256:aaa
    verifier "empreinte : celle de Docker Hub → ok" ok "$(verdict_empreinte "$h" "m.example.com/x@$h ")"
    verifier "empreinte : parmi plusieurs → ok" ok "$(verdict_empreinte "$h" "x@sha256:bbb y@$h")"
    verifier "empreinte : une autre → écart" ecart "$(verdict_empreinte "$h" "x@sha256:bbb ")"
    verifier "empreinte : préfixe seulement → écart" ecart "$(verdict_empreinte "$h" "x@${h}f ")"
    verifier "empreinte : rien de tiré → écart" ecart "$(verdict_empreinte "$h" "")"
    verifier "empreinte : Docker Hub muet → inconnu" inconnu "$(verdict_empreinte "" "x@$h ")"
    local m="$MIROIR/library/caddy:2.11" a="$MIROIR_AWS/caddy:2.11" h="docker.io/library/caddy:2.11"
    HUB=sha256:hub SERVIE="" REPOND="$m $a $h"
    verifier "tirer : le miroir répond, l'image posée sous son nom" "$m|$m>caddy:2.11|0" "$(essai_tirer caddy:2.11)"
    REPOND="$a $h"
    verifier "tirer : miroir muet → AWS" "$a|$a>caddy:2.11|0" "$(essai_tirer caddy:2.11)"
    SERVIE="$m=sha256:vieille" REPOND="$m $a $h"
    verifier "tirer : miroir en retard → AWS" "$a|$a>caddy:2.11|0" "$(essai_tirer caddy:2.11)"
    SERVIE="$m=sha256:vieille $a=sha256:vieille $h=sha256:autre"
    verifier "tirer : aucune empreinte juste → échec" "||1" "$(essai_tirer caddy:2.11)"
    SERVIE="" REPOND=""
    verifier "tirer : aucun registre → échec" "||1" "$(essai_tirer caddy:2.11)"
    REPOND="" TARDIF_APRES=3
    verifier "tirer : rien au premier tour, le second tour tire" "$m|$m>caddy:2.11|0" "$(essai_tirer caddy:2.11)"
    TARDIF_APRES=999 HUB="" REPOND="$m"
    verifier "tirer : Docker Hub muet → tiré, non recoupé" "$m|$m>caddy:2.11|0" "$(essai_tirer caddy:2.11)"
    HUB=sha256:hub REPOND="ghcr.io/x/y:1"
    verifier "tirer : autre registre, sans étiquette" "ghcr.io/x/y:1||0" "$(essai_tirer ghcr.io/x/y:1)"
    verifier "un autre registre : lui seul" "ghcr.io/x/y:1" "$(candidats ghcr.io/x/y:1)"
    verifier "un registre à port : lui seul" "localhost:5000/x:1" "$(candidats localhost:5000/x:1)"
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
if [[ "${1:-}" == "--buildkit" ]]; then   # l'image de buildkit, pour `buildx-miroir`
    [[ -n "${2:-}" ]] || { echo "usage : $0 --buildkit <image>" >&2; exit 2; }
    deconnecter_docker_hub
    ref=$(tirer "$2") || exit 1
    echo "✓ buildkit tiré de $ref"
    sortie=${GITHUB_OUTPUT:-}
    [[ -z "$sortie" ]] || echo "ref=$ref" >>"$sortie"
    exit 0
fi
[[ $# -gt 0 ]] || { echo "usage : $0 <Dockerfile|compose.yml>… | --buildkit <image>" >&2; exit 2; }

images=$(images_de_base "$@")
[[ -n "$images" ]] || { echo "::error::aucune image lue dans $* : rien ne serait prouvé" >&2; exit 2; }

deconnecter_docker_hub
actuel=$(sudo cat "$DAEMON_JSON" 2>/dev/null || true)
nouveau=$(printf '%s' "$actuel" | avec_miroir) || {
    echo "::error::$DAEMON_JSON illisible : le miroir n'est pas donné au démon" >&2
    exit 2
}
printf '%s\n' "$nouveau" | sudo tee "$DAEMON_JSON" >/dev/null
sudo systemctl restart docker

while IFS= read -r image; do
    ref=$(tirer "$image") || exit 1
    echo "✓ $image ← $ref"
done <<<"$images"
