#!/bin/bash
# =============================================================================
#  lib-contrat-version.sh — Le CONTRAT D'API d'une version, joint à sa release
#  (#2456) : ce qu'il emporte, et comment il se fabrique (module à sourcer)
#
#  L'app iOS (`philippe-tressard/coprofirst-ios`) génère son client depuis ces
#  fichiers, jamais d'une copie à la main :
#    · openapi.json       — le schéma de l'API, exporté DE L'IMAGE PUBLIÉE de la
#                           version, sans réseau (`docker run --network none`) :
#                           c'est le contrat de ce qui est servi ;
#    · pages.ts ne part PLUS (25/11/2026, #2686) : l'iOS le refuse comme source
#                           (`INTERDITS` de son `scripts/generer.py`) et lit la table
#                           `pages` de tables-clients.json ; l'Android ne recopie que
#                           ses `PIECES` (`scripts/importer-contrat.sh`) ;
#    · socle.css et palette-sombre.css ne partent PLUS (17/11/2026, #2686) : leurs
#                           jetons sont publiés par tables-clients.json (`jetonsCharte`,
#                           `jetonsCharteSombre`, `palettesResolues`), et ni l'iOS (main
#                           et branches) ni l'Android ne lisent la pièce brute ;
#    · tables-clients.json — les tables du site que l'app génère (libellés,
#                           pastilles, ordres), produites par
#                           `front/scripts/tables-clients.mjs` (#2634).
#    · constantes-clients.json — les constantes de l'API que l'app génère (notes,
#                           défauts, longueur d'un mot de passe, schémas de lien),
#                           produites par `api/app/contrat/constantes_clients.py` (#2686).
#    · glossaire.json      — le vocabulaire de copropriété en français et en anglais, un
#                           terme anglais par terme français (`api/app/contrat/glossaire.py`,
#                           #3296) ; servi aussi par `GET /glossaire`.
#    · icones-svg.json     — le catalogue des tracés des pictogrammes (Lucide, le logo
#                           WhatsApp de Simple Icons, `stairs`), que les apps dessinent
#                           au lieu d'équivalents (#2792) ; sa provenance et ses licences
#                           partent avec lui : REUSE.toml (l'annotation du catalogue),
#                           ISC.txt, MIT.txt (la part issue de Feather), CC0-1.0.txt.
#  `/api/openapi.json` reste fermé en production (`ENABLE_API_DOCS=false`) : le
#  schéma part ici, jamais sur le site.
#
#  Lecteur : `publier-version.sh`. Test : bash scripts/ci/lib-contrat-version.sh --selftest
# =============================================================================

# ── Ce que la release emporte, en plus du schéma ──────────────────────────────
#: Joints DÈS qu'ils existent au commit : un commit d'avant leur naissance
#: (rattrapage d'une version) n'en a pas. `npm run lint:tables-clients` exige,
#: lui, que la référence existe et soit à jour à chaque PR.
FICHIERS_CONTRAT_DEPUIS=(
    front/tables-clients.json   # #2634
    api/app/contrat/constantes-clients.json   # #2686
    api/app/contrat/glossaire.json   # #3296
    front/src/lib/icones-svg.json   # #2792 : le catalogue, et de quoi le déclarer
    REUSE.toml
    LICENSES/ISC.txt
    LICENSES/MIT.txt
    LICENSES/CC0-1.0.txt
)

#: La référence du contrat : elle porte la version que le schéma doit annoncer.
REFERENCE_CONTRAT=api/app/contrat/reference.json

#  $1 image · $2 dossier qui porte exporter_openapi.py · $3 dossier de sortie (inscriptible)
#  Le geste qui touche docker — l'autotest le remplace.
exporter_dans_image() {
    docker run --rm --network none --platform linux/amd64 -u app \
        -v "$2:/ci:ro" -v "$3:/sortie" "$1" \
        python /ci/exporter_openapi.py --api /app --sortie /sortie/openapi.json
}

#  $1 commit · $2 image de l'API de ce commit · $3 dossier de sortie
#  → les fichiers du contrat dans $3 ; échoue si l'un manque, ou si le schéma
#  exporté n'annonce pas la version de la référence du commit.
preparer_contrat() {
    local commit="$1" image="$2" sortie="$3" f outils schema attendu
    if ! git cat-file -e "$commit:$REFERENCE_CONTRAT" 2>/dev/null; then
        echo "Contrat d'API : aucun avant #2456 à ce commit — rien à joindre."
        return 0
    fi
    local joints=0
    for f in "${FICHIERS_CONTRAT_DEPUIS[@]}"; do
        git cat-file -e "$commit:$f" 2>/dev/null || continue
        git show "$commit:$f" > "$sortie/$(basename "$f")" || return 1
        joints=$((joints + 1))
    done
    #  L'exportateur DU COMMIT, pas celui du dépôt courant (rattrapage d'une version).
    #  `mktemp -d` naît en 0700 au compte du runner : l'image, qui lit sous `app`,
    #  ne le traverserait pas (#2489, release de v3.58.0 non publiée).
    outils=$(mktemp -d) && chmod 0755 "$outils"
    git show "$commit:scripts/ci/exporter_openapi.py" > "$outils/exporter_openapi.py" \
        || { echo "::error::scripts/ci/exporter_openapi.py absent de $commit" >&2; return 1; }
    chmod 0644 "$outils/exporter_openapi.py"
    schema=$(mktemp -d) && chmod 0777 "$schema"   # l'image écrit sous `app`
    exporter_dans_image "$image" "$outils" "$schema" \
        || { echo "::error::export du schéma depuis $image impossible" >&2; return 1; }
    attendu=$(git show "$commit:$REFERENCE_CONTRAT" | jq -r .version)
    if ! jq -e --arg v "$attendu" \
        '.info.version == $v and .servers[0].url == "/api" and (.paths | length) > 0' \
        "$schema/openapi.json" >/dev/null 2>&1; then
        echo "::error::le schéma exporté n'est pas le contrat $attendu du commit $commit" >&2
        return 1
    fi
    cp "$schema/openapi.json" "$sortie/openapi.json"
    echo "Contrat d'API $attendu : openapi.json et $joints fichiers joints."
}

if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
    set -euo pipefail
    fail=0
    DEPOT=$(mktemp -d)
    (
        cd "$DEPOT" && git init -q && git config user.name t && git config user.email t@example.org
        git commit -q --allow-empty -m avant
        mkdir -p front/src/lib front/src/styles api/app/contrat scripts/ci
        echo '{"version": "1.2.0"}' > "$REFERENCE_CONTRAT"
        echo 'exportateur' > scripts/ci/exporter_openapi.py
        git add -A && git commit -q -m contrat
        echo '{"tables": {}}' > front/tables-clients.json
        echo '{"constantes": {}}' > api/app/contrat/constantes-clients.json
        echo '{"termes": {}}' > api/app/contrat/glossaire.json
        mkdir -p LICENSES && echo '{}' > front/src/lib/icones-svg.json && echo 'version = 1' > REUSE.toml
        for l in ISC MIT CC0-1.0; do echo "$l" > "LICENSES/$l.txt"; done
        git add -A && git commit -q -m tables
        git rm -q scripts/ci/exporter_openapi.py && git commit -q -m incomplet
    )
    commit() { (cd "$DEPOT" && git rev-parse "HEAD~$1"); }
    #  L'image simulée : elle écrit le schéma qu'on lui demande d'écrire.
    SCHEMA_SIMULE='{"info": {"version": "1.2.0"}, "servers": [{"url": "/api"}], "paths": {"/x": {}}}'
    exporter_dans_image() { echo "$SCHEMA_SIMULE" > "$3/openapi.json"; }
    essai() {  # $1 libellé · $2 attendu (ok|refus) · $3 commit
        local s; s=$(mktemp -d)
        if (cd "$DEPOT" && preparer_contrat "$3" image "$s") >/dev/null 2>&1; then r=ok; else r=refus; fi
        n=$(find "$s" -type f | wc -l | tr -d ' ')
        if [ "$r" = "$2" ]; then echo "PASS  $1 ($n fichier(s))"; else echo "FAIL  $1 — $r"; fail=1; fi
        rm -rf "$s"
    }
    echo "== self-test : le contrat d'API joint à une version =="
    essai "contrat complet : neuf fichiers"                  ok    "$(commit 1)"
    essai "d'avant les tables et constantes : le schéma seul" ok    "$(commit 2)"
    essai "l'exportateur manque au commit : refusé"         refus "$(commit 0)"
    essai "commit d'avant le contrat : rien à joindre"        ok    "$(commit 3)"
    SCHEMA_SIMULE='{"info": {"version": "1.1.0"}, "servers": [{"url": "/api"}], "paths": {"/x": {}}}'
    essai "schéma d'une autre version que la référence : refusé" refus "$(commit 1)"
    SCHEMA_SIMULE='{"info": {"version": "1.2.0"}, "paths": {"/x": {}}}'
    essai "schéma sans le préfixe servi : refusé"             refus "$(commit 1)"
    #  L'image lit les outils sous `app`, qui n'est pas le compte du runner (#2489) :
    #  le dossier monté doit se traverser, et le script se lire, par « les autres ».
    SCHEMA_SIMULE='{"info": {"version": "1.2.0"}, "servers": [{"url": "/api"}], "paths": {"/x": {}}}'
    exporter_dans_image() {
        [ -n "$(find "$2" -maxdepth 0 -perm -005)" ] \
            && [ -n "$(find "$2/exporter_openapi.py" -perm -004)" ] \
            && echo "$SCHEMA_SIMULE" > "$3/openapi.json"
    }
    essai "les outils se lisent par le compte de l'image"     ok    "$(commit 1)"
    exporter_dans_image() { return 1; }
    essai "l'image ne s'exécute pas : refusé"                 refus "$(commit 1)"
    s=$(mktemp -d); exporter_dans_image() { echo "$SCHEMA_SIMULE" > "$3/openapi.json"; }
    SCHEMA_SIMULE='{"info": {"version": "1.2.0"}, "servers": [{"url": "/api"}], "paths": {"/x": {}}}'
    (cd "$DEPOT" && preparer_contrat "$(commit 1)" image "$s") >/dev/null
    #  #2686 : ni les feuilles brutes de la charte ni pages.ts ne partent (tables-clients.json
    #  les publie) — un retour de l'un d'eux dans la liste fait échouer cette ligne.
    if [ "$(cd "$s" && ls | LC_ALL=C sort | tr '\n' ' ')" = "CC0-1.0.txt ISC.txt MIT.txt REUSE.toml constantes-clients.json glossaire.json icones-svg.json openapi.json tables-clients.json " ]; then
        echo "PASS  les noms joints : $(cd "$s" && ls | tr '\n' ' ')"
    else echo "FAIL  noms joints : $(ls "$s")"; fail=1; fi
    rm -rf "$DEPOT" "$s"
    exit "$fail"
fi
