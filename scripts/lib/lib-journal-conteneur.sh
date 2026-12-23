#!/bin/bash
# =============================================================================
#  lib-journal-conteneur.sh — Le journal de l'API GARDÉ d'une recréation du
#  conteneur à l'autre, sans le journal de sécurité (module à sourcer ; #3945)
#
#  🔴 LE CONSTAT DU 23/12/2026. Docker efface le journal d'un conteneur avec lui
#  (`docker logs`, pilote `json-file`), et chaque MEP recrée l'API : sur rpi2, le
#  conteneur qui a servi de 02:00 (bascule) à 08:48 (MEP de la v4.23.0) est parti
#  avec six heures et demie de production — #3900 attendait justement une ligne
#  « Requête lente » de ce journal-là. Celui de Caddy survit (`caddy_journal`,
#  #1588), mais il ne voit que l'entrée et le code rendu : les lignes de l'API
#  (démarrage, erreurs, requêtes lentes, boucle figée) ne vivent que dans
#  `docker logs`. D'où une copie, prise AVANT chaque `up`, à la porte unique du
#  démarrage (`demarrer_conteneurs`, lib-parite.sh) : tout ce qui recrée un
#  conteneur — MEP, bascule, failover, garde au démarrage, reprise en main — y passe.
#
#  ## Ce que la copie n'a jamais : le journal de sécurité
#  La politique de confidentialité servie dit que le journal de sécurité, qui
#  porte l'identifiant des comptes, vit dans des journaux techniques « qui se
#  renouvellent par taille et à chaque mise à jour de l'application »
#  (`JOURNAL_SECURITE`, contenus_legaux.py). Le garder au-delà d'une mise à jour
#  ferait mentir le texte servi : changer ce texte est une décision de Philippe
#  (arbitré par la coordination, 23/12/2026). La copie l'exclut donc PAR SON
#  LOGGER, jamais par un motif de texte : `journal_securite` écrit par le logger
#  `securite`, et le format de `main.py` (« date heure NIVEAU logger — message »)
#  en fait un CHAMP de chaque ligne. Une ligne qui ne porte pas d'en-tête (la suite
#  d'une trace) suit le sort de l'enregistrement qu'elle continue : on en retire
#  plutôt trop que pas assez. 🔒 api/tests/test_journal_conteneur_garde.py produit
#  les lignes par le vrai logger et le vrai format, et refuse toute fuite.
#
#  ## Ce qu'elle coûte, au plus
#  Compressée, lisible du seul propriétaire (umask 077 : elle porte encore des
#  identifiants techniques), une par conteneur — réécrite à chaque `up` tant que le
#  conteneur est le même, la plus récente contenant les précédentes. Effacée après
#  `JOURNAUX_GARDES_JOURS` jours, et les plus anciennes d'abord au-delà de
#  `JOURNAUX_GARDES_PLAFOND_KO` par nœud — la carte SD de rpi2 ne se remplit pas.
#  La maintenance quotidienne purge aussi : un nœud que rien ne redémarre garde
#  sa borne de 30 jours.
#
#  ## Deux comptes écrivent
#  `auto-deploy.sh` tourne sous le compte des nœuds, la bascule, le failover et la garde au
#  démarrage en root. Le dossier et chaque copie prennent le propriétaire du
#  dépôt : une copie posée par root reste remplaçable par l'auto-deploy.
#
#  ⚠️ Chemin de PRODUCTION critique : rien ici ne bloque ni ne fait échouer le
#  démarrage. Une copie impossible est perdue, le site revient.
#
#  Lire : zcat /opt/5hostachy/journaux/hostachy_api-*.log.gz | grep -A25 hostachy.requetes
#  Test : bash lib-journal-conteneur.sh --selftest   (aucun effet de bord)
# =============================================================================

_LIB_JOURNAL_CONTENEUR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
#  Le dossier des copies, dans le dépôt (ignoré de git) : le seul lieu que les
#  deux comptes partagent sans geste root préalable.
JOURNAUX_GARDES_DIR=${JOURNAUX_GARDES_DIR:-$(cd "$_LIB_JOURNAL_CONTENEUR/../.." && pwd)/journaux}
JOURNAUX_GARDES_JOURS=${JOURNAUX_GARDES_JOURS:-30}
JOURNAUX_GARDES_PLAFOND_KO=${JOURNAUX_GARDES_PLAFOND_KO:-51200}
#  Les conteneurs dont le journal se garde.
JOURNAUX_GARDES_CONTENEURS=${JOURNAUX_GARDES_CONTENEURS:-hostachy_api}
#  Les loggers qui n'entrent jamais dans une copie (et leurs enfants `nom.*`).
JOURNAUX_LOGGERS_EXCLUS=${JOURNAUX_LOGGERS_EXCLUS:-securite}
#  Ce qu'on attend, au plus, de `docker logs` (s) : la porte ne pend jamais.
JOURNAUX_GARDES_DELAI_S=${JOURNAUX_GARDES_DELAI_S:-60}

# ── Le filtre (PURE : stdin → stdout) ────────────────────────────────────────
#  Une ligne de `docker logs --timestamps` : $1 l'horodatage de docker, puis le
#  format de `main.py` — $2 date, $3 heure,millièmes, $4 niveau, $5 logger, $6 « — ».
#  Une ligne d'uvicorn (« INFO:     … ») est un en-tête d'un autre logger. Toute
#  autre ligne continue l'enregistrement d'avant et en suit le sort.
#  Sans intervalle `{n}` dans les motifs : l'awk des nœuds est mawk.
filtrer_journal() {
    awk -v exclus="$JOURNAUX_LOGGERS_EXCLUS" '
        BEGIN {
            n = split(exclus, e, " "); for (i = 1; i <= n; i++) ex[e[i]] = 1
            split("DEBUG INFO WARNING ERROR CRITICAL", l, " "); for (i in l) niv[l[i]] = 1
            retire = 0
        }
        $2 ~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$/ \
          && $3 ~ /^[0-9][0-9]:[0-9][0-9]:[0-9][0-9],[0-9][0-9][0-9]$/ \
          && ($4 in niv) && $6 == "—" {
            racine = $5; sub(/\..*$/, "", racine)
            retire = (($5 in ex) || (racine in ex))
            if (!retire) print
            next
        }
        $2 ~ /^(DEBUG|INFO|WARNING|ERROR|CRITICAL):$/ { retire = 0; print; next }
        !retire { print }
    '
}

# ── Le plafond (PURE) ────────────────────────────────────────────────────────
#  stdin : « octets chemin », du plus RÉCENT au plus ancien · $1 plafond (octets)
#  → les chemins à effacer : ceux qui font passer le cumul au-dessus du plafond.
au_dela_du_plafond() {
    awk -v plafond="${1:-0}" '{ cumul += $1; if (cumul > plafond) { $1 = ""; sub(/^ /, ""); print } }'
}

#  Le nom d'une copie : le conteneur, sa création (UTC) et son identifiant —
#  un fichier par conteneur, trié dans l'ordre du temps.
#  $1 nom · $2 identifiant · $3 date de création (RFC 3339, `docker inspect`)
nom_copie() {
    local cree
    cree=$(printf '%s' "${3:-}" | cut -c1-19 | tr -d ':-' | tr 'T' '-')
    printf '%s-%sZ-%s.log.gz\n' "${1:-}" "${cree:-inconnue}" "$(printf '%s' "${2:-}" | cut -c1-12)"
}

#  Root rend ce qu'il crée au propriétaire du dépôt (le dossier parent du dossier
#  des copies). Injectable par JOURNAUX_UID pour l'autotest.
_donner_au_depot() {
    [ "${JOURNAUX_UID:-$(id -u)}" = 0 ] || return 0
    chown --reference="$(dirname "$JOURNAUX_GARDES_DIR")" "$@" 2>/dev/null || true
}

_borner_docker_logs() {
    if command -v timeout >/dev/null 2>&1; then
        timeout "$JOURNAUX_GARDES_DELAI_S" docker logs --timestamps "$1"
    else
        docker logs --timestamps "$1"
    fi
}

# ── Garder le journal d'UN conteneur ─────────────────────────────────────────
#  Absent : rien à garder (rend 0). Rend 1 si la copie a échoué — aucune copie
#  partielle ne reste.
garder_journal_conteneur() {
    local info id cree f
    info=$(docker inspect -f '{{.Id}} {{.Created}}' "${1:-}" 2>/dev/null) || return 0
    [ -n "$info" ] || return 0
    id=${info%% *}; cree=${info#* }
    f="$JOURNAUX_GARDES_DIR/$(nom_copie "$1" "$id" "$cree")"
    ( umask 077 && mkdir -p "$JOURNAUX_GARDES_DIR" ) || return 1
    _donner_au_depot "$JOURNAUX_GARDES_DIR"
    if ! ( set -o pipefail; umask 077
           _borner_docker_logs "$1" 2>&1 | filtrer_journal | gzip -c > "$f.part" ); then
        rm -f "$f.part"; return 1
    fi
    mv -f "$f.part" "$f" && _donner_au_depot "$f"
}

# ── Les bornes : l'âge, puis le plafond ──────────────────────────────────────
#  Rend toujours 0 : la maintenance l'appelle sous `set -euo pipefail`, et un
#  dossier vide (`ls` sans correspondance) ne doit pas l'arrêter.
purger_journaux_gardes() {
    [ -d "$JOURNAUX_GARDES_DIR" ] || return 0
    find "$JOURNAUX_GARDES_DIR" -maxdepth 1 -name '*.log.gz' -mtime +"$JOURNAUX_GARDES_JOURS" \
        -exec rm -f {} + 2>/dev/null || true
    local f
    # shellcheck disable=SC2012  # des noms sans espace, écrits par nom_copie
    ls -1t "$JOURNAUX_GARDES_DIR"/*.log.gz 2>/dev/null \
        | while read -r f; do printf '%s %s\n' "$(wc -c < "$f" | tr -d ' ')" "$f"; done \
        | au_dela_du_plafond $(( JOURNAUX_GARDES_PLAFOND_KO * 1024 )) \
        | while read -r f; do rm -f "$f"; done || true
    return 0
}

# ── La porte : appelée par `demarrer_conteneurs` avant chaque `up` ──────────
#  Ne rend jamais d'échec : le démarrage passe toujours. Seulement sur un NŒUD —
#  un dépôt qui porte `.active` : sur le poste et en CI, les autotests qui simulent
#  docker passent par la même porte, et n'écrivent rien dans le dépôt.
garder_journaux_avant_up() {
    local c
    [ -f "$(dirname "$JOURNAUX_GARDES_DIR")/.active" ] || return 0
    for c in $JOURNAUX_GARDES_CONTENEURS; do
        garder_journal_conteneur "$c" >/dev/null 2>&1 || true
    done
    purger_journaux_gardes >/dev/null 2>&1 || true
    return 0
}

# ── Autotest (job CI `test-scripts`) — docker simulé, dossier jetable ───────
if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
    fail=0
    # shellcheck source=lib-autotest.sh
    . "$_LIB_JOURNAL_CONTENEUR/lib-autotest.sh"
    ok() { autotest_egal "$@" || fail=1; }   # attendu, puis obtenu
    D='2026-12-23T07:48:58.680072164Z'
    ENTREE="$D 2026-12-23 08:49:12,345 INFO hostachy.api — démarrage
$D 2026-12-23 08:49:13,001 WARNING securite — securite connexion_refusee acteur=- cible=42
$D Traceback (most recent call last):
$D   File \"x.py\", line 1
$D ValueError: suite d'un enregistrement de sécurité
$D INFO:     Application startup complete.
$D 2026-12-23 08:50:00,000 WARNING hostachy.requetes — Requête lente GET /tickets/{ticket_id} 200 3.4 s
$D 2026-12-23 08:50:01,000 WARNING securite.audit — enfant du logger exclu
$D 2026-12-23 08:50:02,000 INFO securites — un autre logger
$D 2026-12-23 08:50:03,000 ERROR hostachy.api — erreur
$D Traceback (most recent call last):
$D ValueError: suite d'une erreur ordinaire"
    SORTIE=$(printf '%s\n' "$ENTREE" | filtrer_journal)
    ok "le logger securite et ses enfants sont retirés, la suite d'une trace avec eux" 0 \
       "$(printf '%s\n' "$SORTIE" | grep -c 'securite \(—\|connexion\)\|securite\.audit\|suite d.un enregistrement')"
    ok "les autres loggers, uvicorn et la suite d'une erreur ordinaire restent" 7 \
       "$(printf '%s\n' "$SORTIE" | grep -c .)"
    ok "« securites » n'est pas « securite »" 1 "$(printf '%s\n' "$SORTIE" | grep -c 'INFO securites')"

    ok "plafond : on efface les plus anciennes, au-delà du cumul" "c b" \
       "$(printf '40 a\n40 b\n40 c\n' | au_dela_du_plafond 50 | sort -r | paste -sd' ' -)"
    ok "plafond : sous la borne, rien" "" "$(printf '10 a\n10 b\n' | au_dela_du_plafond 50)"
    ok "nom : création en UTC, identifiant court" "hostachy_api-20261223-074833Z-721d4c0e55c5.log.gz" \
       "$(nom_copie hostachy_api 721d4c0e55c5755ae95a 2026-12-23T07:48:33.123456789Z)"

    #  La porte de démarrage, jouée avec docker simulé : la copie AVANT le `up`,
    #  et un `up` même quand la copie échoue.
    porte() {  # $1 docker logs réussit (oui|non) → trace
        local d r; d=$(mktemp -d)
        r=$(cd "$d" && git init -q . 2>/dev/null; [ -n "${SANS_ACTIVE:-}" ] || echo rpi2 > .active; TR="$d/trace" JOURNAUX_GARDES_DIR="$d/journaux" \
            LOGS_OK="$1" bash -c "
              source '$_LIB_JOURNAL_CONTENEUR/lib-parite.sh'
              docker() { case \"\$1\" in
                  inspect) echo 'abcdef0123456789 2026-12-23T07:48:33Z' ;;
                  logs) echo logs >> \"\$TR\"; [ \"\$LOGS_OK\" = oui ] || return 1
                        echo '$D 2026-12-23 08:49:12,345 INFO hostachy.api — x'
                        echo '$D 2026-12-23 08:49:13,001 WARNING securite — securite y' ;;
                  compose) echo \"UP \$4\" >> \"\$TR\" ;;
                esac; }
              _borner_docker_logs() { docker logs --timestamps \"\$1\"; }
              demarrer_conteneurs api; echo \"rendu \$?\" >> \"\$TR\"
              ls journaux 2>/dev/null | sed 's/^/copie /' >> \"\$TR\"
              [ -n \"\$(ls journaux/*.gz 2>/dev/null)\" ] && echo \"modes \$(stat -c %a journaux/*.gz 2>/dev/null || stat -f %Lp journaux/*.gz)\" >> \"\$TR\"
              f=\$(ls journaux/*.gz 2>/dev/null); [ -n \"\$f\" ] && echo \"securite \$(gzip -dc \$f | grep -c 'securite —')\" >> \"\$TR\"
              paste -sd'>' \"\$TR\"")
        rm -rf "$d"; echo "$r"
    }
    ok "porte : la copie avant le up, filtrée, lisible du seul propriétaire" \
       "logs>UP api>rendu 0>copie hostachy_api-20261223-074833Z-abcdef012345.log.gz>modes 600>securite 0" "$(porte oui)"
    ok "porte : une copie impossible n'empêche pas le up, et ne laisse rien" \
       "logs>UP api>rendu 0" "$(porte non)"
    ok "porte : hors d'un nœud (aucun .active), rien n'est écrit" \
       "UP api>rendu 0" "$(SANS_ACTIVE=1 porte oui)"

    #  L'âge : une copie de plus de JOURNAUX_GARDES_JOURS jours part à la purge.
    d=$(mktemp -d); touch "$d/neuve.log.gz"; touch -t 202601010000 "$d/vieille.log.gz"
    JOURNAUX_GARDES_DIR="$d" purger_journaux_gardes
    ok "âge : la copie de plus de 30 jours est effacée, la neuve reste" "neuve.log.gz" "$(ls "$d" | paste -sd' ' -)"
    rm -rf "$d"

    #  🔴 Sous `set -euo pipefail` (auto-deploy, maintenance) : dossier vide, docker
    #  en échec — rien ne doit faire sortir l'appelant.
    d=$(mktemp -d); echo rpi2 > "$d/.active"
    ok "sous set -euo pipefail : la porte et la purge ne font jamais sortir" "survecu" \
       "$(JOURNAUX_GARDES_DIR="$d/journaux" bash -euo pipefail -c "source '$_LIB_JOURNAL_CONTENEUR/lib-journal-conteneur.sh'
            docker() { return 1; }
            garder_journaux_avant_up; purger_journaux_gardes; mkdir -p \"\$JOURNAUX_GARDES_DIR\"
            purger_journaux_gardes; echo survecu" 2>/dev/null)"
    rm -rf "$d"

    [ "$fail" = 0 ] && echo "lib-journal-conteneur : tout passe" || echo "lib-journal-conteneur : ÉCHEC"
    exit "$fail"
fi
