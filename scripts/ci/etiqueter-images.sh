#!/bin/bash
# =============================================================================
#  etiqueter-images.sh — Réunir les deux architectures d'une image sous ses
#  étiquettes, en attendant le registre s'il tarde (#4449)
#
#  Le 31/12/2026 (v4.91.0), ghcr.io ne retrouvait pas des manifestes tout juste poussés :
#  « sha256:… : not found », une empreinte différente à chaque essai, pendant une dizaine de
#  minutes. Une seule reprise après 30 s ne suffisait pas : trois relances à la main.
#
#  Un essai, c'est poser les étiquettes PUIS relire l'empreinte de `sha-<commit>` : le
#  registre a aussi manqué cette relecture, étiquette posée. Un essai raté se rejoue en
#  entier (reposer les mêmes étiquettes ne change rien), après les délais de
#  ETIQUETER_DELAIS : un peu plus de neuf minutes en tout. Au bout, l'échec est rouge et
#  nomme l'empreinte et le nombre d'essais : une empreinte vraiment absente échoue toujours.
#
#  Le nombre d'empreintes se juge d'abord, sans reprise : il ne dépend pas du registre.
#
#  Entrées (environnement) : IMAGE, COMMIT, VERSION, VERSIONNER (`true` : pose aussi
#  l'étiquette de version). Sortie : `digest`, dans GITHUB_OUTPUT.
#  Usage : bash scripts/ci/etiqueter-images.sh <dossier des empreintes>
#  Test  : bash scripts/ci/etiqueter-images.sh --selftest
# =============================================================================
set -euo pipefail

ETIQUETER_DELAIS="${ETIQUETER_DELAIS:-15 30 60 90 120 120 120}"
#  Un appel au registre prend quelques secondes ; suspendu, il est tué et se reprend. Avec les
#  délais, le tout tient sous le `timeout-minutes` du job : un job coupé n'alerte personne.
ETIQUETER_APPEL_S="${ETIQUETER_APPEL_S:-30}"

registre() {
    if command -v timeout >/dev/null 2>&1; then
        timeout --kill-after=5 "$ETIQUETER_APPEL_S" docker buildx imagetools "$@"
    else docker buildx imagetools "$@"; fi
}

#  UN essai. Rend l'empreinte sur la sortie ; ce que dit le registre va dans $1.
#  $1 journal · $2 étiquette relue · $3… arguments de `create`
essayer() {
    local journal="$1" relue="$2" lu digest; shift 2
    registre create "$@" >"$journal" 2>&1 || return 1
    lu=$(registre inspect "$relue" --format '{{json .Manifest}}' 2>>"$journal") || return 1
    digest=$(jq -r '.digest // empty' <<<"$lu" 2>>"$journal") || return 1
    if ! grep -qE '^sha256:[0-9a-f]{64}$' <<<"$digest"; then
        echo "empreinte illisible à la relecture de $relue : « $digest »" >>"$journal"
        return 1
    fi
    echo "$digest"
}

#  La dernière empreinte que le registre a nommée dans son refus, ou « aucune ».
empreinte_nommee() {
    local vues
    vues=$(grep -oE 'sha256:[0-9a-f]{64}' "$1" || true)
    if [ -n "$vues" ]; then tail -n 1 <<<"$vues"; else echo aucune; fi
}

etiqueter() {
    local dossier="$1" n=0 f e digest journal delai essai=0
    local -a refs=() etiquettes=(-t "$IMAGE:sha-$COMMIT")
    for f in "$dossier"/*; do
        [ -f "$f" ] || continue
        e=$(tr -d '[:space:]' <"$f")
        if ! grep -qE '^sha256:[0-9a-f]{64}$' <<<"$e"; then
            echo "::error::empreinte illisible dans $f : « $e »"
            return 1
        fi
        refs+=("$IMAGE@$e"); n=$((n + 1))
    done
    if [ "$n" -ne 2 ]; then
        echo "::error::$n empreinte(s) pour $IMAGE, il en faut 2 (amd64, arm64)"
        return 1
    fi
    if [ "$VERSIONNER" = true ]; then etiquettes+=(-t "$IMAGE:$VERSION"); fi

    journal=$(mktemp)
    for delai in $ETIQUETER_DELAIS fin; do
        essai=$((essai + 1))
        if digest=$(essayer "$journal" "$IMAGE:sha-$COMMIT" "${etiquettes[@]}" "${refs[@]}"); then
            rm -f "$journal"
            echo "digest=$digest" >>"${GITHUB_OUTPUT:-/dev/null}"
            echo "Publié : $IMAGE:sha-$COMMIT (version $VERSION étiquetée : $VERSIONNER) — $digest, essai $essai"
            return 0
        fi
        cat "$journal"
        [ "$delai" != fin ] || break
        echo "::warning::essai $essai : le registre refuse (empreinte : $(empreinte_nommee "$journal")), reprise dans $delai s (#4449)"
        sleep "$delai"
    done
    echo "::error::$IMAGE:sha-$COMMIT non étiquetée après $essai essais — dernière empreinte nommée par le registre : $(empreinte_nommee "$journal")"
    rm -f "$journal"
    return 1
}

# ── Autotest : un registre simulé, aucun réseau, aucune attente ──────────────
autotest() {
    local ko=0 t; t=$(mktemp -d)
    # shellcheck source=../lib/lib-autotest.sh
    . "$(dirname "${BASH_SOURCE[0]}")/../lib/lib-autotest.sh"
    export IMAGE=ghcr.io/x/api COMMIT=abc VERSION=1.2.3 VERSIONNER=true GITHUB_OUTPUT="$t/sortie"
    AMD="sha256:$(printf 'a%.0s' {1..64})"; ARM="sha256:$(printf 'b%.0s' {1..64})"
    INDEX="sha256:$(printf 'c%.0s' {1..64})"; TRACE="$t/appels"; ATTENTES="$t/attentes"

    #  `rates` : combien d'appels de chaque sorte échouent avant de réussir.
    registre() {
        echo "$*" >>"$TRACE"
        local deja; deja=$(grep -c "^$1 " "$TRACE")
        case "$1" in
            create) [ "$deja" -gt "$RATES_CREATE" ] || { echo "ERROR: $IMAGE@$ARM: not found" >&2; return 1; } ;;
            inspect) [ "$deja" -gt "$RATES_RELECTURE" ] || { echo "ERROR: httpReadSeeker: manifests/$INDEX" >&2; return 1; }
                echo "$MANIFESTE" ;;
        esac
    }
    sleep() { echo "$1" >>"$ATTENTES"; }
    jouer() {  # $1 échecs de create · $2 échecs de relecture · $3 manifeste relu
        RATES_CREATE="$1"; RATES_RELECTURE="$2"; MANIFESTE="${3-{\"digest\":\"$INDEX\"\}}"
        : >"$TRACE"; : >"$ATTENTES"; : >"$GITHUB_OUTPUT"
        set +e; DIT=$(etiqueter "$t/empreintes" 2>&1); CODE=$?; set -e
    }
    v() { autotest_egal "$1" "$3" "$2" || ko=1; }   # ses appels : obtenu, attendu
    contient() { case "$2" in *"$3"*) v "$1" "$3" "$3" ;; *) v "$1" "$2" "$3" ;; esac; }
    lignes() { grep -c "$1" "$2" || true; }

    echo "== self-test : étiqueter les deux architectures =="
    mkdir "$t/empreintes"; echo "$AMD" >"$t/empreintes/api-amd64"; echo "$ARM" >"$t/empreintes/api-arm64"

    jouer 0 0
    v "registre sain : vert au premier essai" "$CODE $(lignes . "$ATTENTES")" "0 0"
    v "l'empreinte relue part dans la sortie" "$(cat "$GITHUB_OUTPUT")" "digest=$INDEX"
    v "les deux étiquettes, les deux architectures" "$(head -1 "$TRACE")" \
        "create -t $IMAGE:sha-abc -t $IMAGE:1.2.3 $IMAGE@$AMD $IMAGE@$ARM"
    VERSIONNER=false jouer 0 0
    v "sans version neuve, l'étiquette du commit seule" "$(head -1 "$TRACE")" \
        "create -t $IMAGE:sha-abc $IMAGE@$AMD $IMAGE@$ARM"

    jouer 3 0
    v "un manifeste introuvable trois fois, puis retrouvé" "$CODE $(tr '\n' ' ' <"$ATTENTES")" "0 15 30 60 "
    contient "chaque reprise nomme l'empreinte" "$DIT" "essai 1 : le registre refuse (empreinte : $ARM)"
    jouer 0 2
    v "la relecture manquée se reprend aussi" "$CODE $(cat "$GITHUB_OUTPUT")" "0 digest=$INDEX"
    jouer 0 0 '{}'
    v "une relecture sans empreinte n'est pas un succès" "$CODE $(cat "$GITHUB_OUTPUT")" "1 "

    jouer 99 0
    v "une empreinte vraiment absente reste rouge" "$CODE $(lignes '^create' "$TRACE") $(cat "$GITHUB_OUTPUT")" "1 8 "
    contient "l'échec nomme l'empreinte et le nombre d'essais" "$DIT" "après 8 essais — dernière empreinte nommée par le registre : $ARM"
    #  ≈ 9 min d'attente : assez pour la panne du 31/12, et sous le plafond du job.
    v "les attentes couvrent au moins neuf minutes" "$(awk '{s+=$1} END {print (s>=540 && s<=600)}' "$ATTENTES")" 1

    rm "$t/empreintes/api-arm64"; jouer 0 0
    v "une architecture manquante : rouge, sans appeler le registre" "$CODE $(lignes . "$TRACE")" "1 0"
    contient "et le dit" "$DIT" "1 empreinte(s) pour $IMAGE, il en faut 2"
    echo >"$t/empreintes/api-arm64"; jouer 0 0
    v "une empreinte vide : rouge, sans appeler le registre" "$CODE $(lignes . "$TRACE")" "1 0"
    rm -rf "$t"
    return "$ko"
}

case "${1:-}" in
    --selftest) autotest ;;
    "") echo "Usage : $0 <dossier des empreintes> | --selftest" >&2; exit 2 ;;
    *) etiqueter "$1" ;;
esac
