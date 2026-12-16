#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Philippe Tressard
# SPDX-License-Identifier: AGPL-3.0-or-later
# =============================================================================
#  miroir-docker-hub.sh — Le démon Docker du runner tire Docker Hub par son miroir
#  public (#3649, 16/12/2026)
#
#  POURQUOI. Docker Hub refuse les téléchargements anonymes des runners de GitHub
#  (`toomanyrequests: too many failed login attempts`). Ce que le DÉMON tire — un
#  `docker build` classique et ses `FROM`, un `docker run` d'une image absente, un
#  `docker compose pull|up` — passe par lui : on lui donne `mirror.gcr.io` pour
#  miroir de Docker Hub (`registry-mirrors`), aux mêmes empreintes, sans secret. Les
#  deux autres chemins ne passent pas par lui et se règlent à part : un service de
#  job nomme le miroir dans son `image:`, buildx passe par l'action
#  `.github/actions/buildx-miroir`.
#
#  ⚠️ Le démon redémarre : à appeler en tête de job, jamais dans un job qui a des
#  `services:` ou un builder buildx déjà posé (leurs conteneurs s'arrêteraient).
#
#  ## La décision (fonction PURE, testée par --selftest)
#
#  `avec_miroir` : le `daemon.json` lu sur l'entrée, rendu avec le miroir en tête
#  de `registry-mirrors` — les autres clés et miroirs gardés, sans doublon ; un
#  fichier absent ou vide vaut `{}`. Un JSON illisible : code 2, rien n'est écrit.
#  Après le redémarrage, `docker info` doit NOMMER le miroir : sinon échec, jamais
#  « posé » sur une lecture vide.
#
#  Appelé par l'action `.github/actions/miroir-demon`, jamais en `run:` recopié.
#  🔒 `api/tests/test_ci_sans_docker_hub.py` : ce qui fait tirer le démon dans un
#  workflow vient après cette action, et le miroir est le même que celui du test.
#
#  Usage : bash scripts/ci/miroir-docker-hub.sh             (runner, sudo)
#          bash scripts/ci/miroir-docker-hub.sh --selftest
# =============================================================================
set -euo pipefail

MIROIR="mirror.gcr.io"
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
    local echecs=0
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
    [[ $echecs -eq 0 ]] || { echo "✗ miroir-docker-hub --selftest — $echecs échec(s)"; exit 1; }
    echo "✓ miroir-docker-hub --selftest"
}

if [[ "${1:-}" == "--selftest" ]]; then
    selftest
    exit 0
fi

actuel=$(sudo cat "$DAEMON_JSON" 2>/dev/null || true)
nouveau=$(printf '%s' "$actuel" | avec_miroir) || {
    echo "::error::$DAEMON_JSON illisible : le miroir n'est pas posé" >&2
    exit 2
}
printf '%s\n' "$nouveau" | sudo tee "$DAEMON_JSON" >/dev/null
sudo systemctl restart docker
miroirs=$(docker info --format '{{json .RegistryConfig.Mirrors}}' 2>/dev/null || true)
[[ "$miroirs" == *"$MIROIR"* ]] || {
    echo "::error::le démon ne nomme pas $MIROIR après redémarrage (lu : « $miroirs »)" >&2
    exit 1
}
echo "✓ Docker Hub par $MIROIR pour le démon — $miroirs"
