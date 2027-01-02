#!/bin/bash
# =============================================================================
#  lib-redemarrage-api.sh — Une API FIGÉE sur un nœud sain se redémarre sur place,
#  avant de basculer (module à sourcer, `health-watch.sh` ; #3898)
#
#  🔴 L'INCIDENT DU 22/12/2026 (#3897). À 09:27, la boucle d'événements de l'API
#  de rpi2 s'est figée : processus vivant, nœud, Docker et PostgreSQL sains. Les
#  sondes de rpi1 ont dit « API de l'actif en LAN=ko, edge ok, tunnel sain », et
#  `decide_failover` a basculé — c'est ce qu'il doit faire d'un nœud mort. Le
#  remède a coûté plus que la panne : l'ancien actif isolé, sa base arrêtée, la
#  production est restée SANS RÉPLIQUE 3 h 50 (geste root), toute MEP bloquée, et
#  un second gel n'aurait trouvé aucun nœud où basculer. Un redémarrage de l'API
#  sur l'actif suffisait : elle sert de nouveau 9 s après.
#
#  D'où un cran ENTRE le verdict « failover » et le failover, quand l'API de
#  l'actif ne répond pas en LAN :
#    1. `decide_redemarrage_api` (PURE) — faut-il tenter ? Pas si l'API répond en
#       LAN (le failover vient d'ailleurs : tunnel), ni une seconde fois dans la
#       FENÊTRE — un gel qui revient n'est plus un accident, on bascule. Sauf si la
#       base d'ici ne peut pas être prise : alors le redémarrage est le seul remède.
#    2. `redemarrer_api_sh` — la commande, exécutée CHEZ l'actif en UN appel SSH
#       (le compte des nœuds, sans sudo). Elle RELIT tout avant d'agir, parce
#       qu'un `docker compose restart` DÉMARRE un conteneur arrêté : sur un nœud
#       isolé, il relancerait l'application. Elle exige `.active` qui nomme ce
#       nœud, l'API EN MARCHE, la base SAINE, et l'API muette aussi sur place ;
#       prend le verrou de déploiement ; garde le journal de l'API ; redémarre
#       l'API SEULE.
#    3. `bilan_redemarrage` (PURE) — la dernière ligne, avec le code 0, ou rien.
#    4. `tenter_sur_place` — l'ordre, à gestes injectés : tenter, puis SONDER en
#       boucle bornée (le premier 200 vient ~10 s après le redémarrage : une sonde
#       immédiate redémarrerait ET basculerait). Revenue : pas de bascule.
#
#  La tentative vaut preuve de vie : un nœud mort ne répond pas au SSH, et son
#  chemin — le failover — ne coûte que les secondes de l'appel en plus.
#
#  Test : bash lib-redemarrage-api.sh --selftest   (aucun effet de bord)
# =============================================================================

#  Un second gel de l'API du même actif dans cette fenêtre fait basculer (s).
REDEMARRAGE_FENETRE_S=${REDEMARRAGE_FENETRE_S:-3600}
#  Ce qu'on attend, au plus, que l'API redémarrée réponde en LAN (s), et le pas.
REDEMARRAGE_ATTENTE_S=${REDEMARRAGE_ATTENTE_S:-60}
REDEMARRAGE_PAS_S=${REDEMARRAGE_PAS_S:-5}
#  Le délai d'arrêt du conteneur : une boucle figée n'obéit pas à SIGTERM (le
#  22/12, l'API est sortie en 137), inutile d'attendre les 30 s du compose.
REDEMARRAGE_ARRET_S=${REDEMARRAGE_ARRET_S:-10}
#  Le dernier redémarrage, par actif, chez le standby qui l'a fait.
REDEMARRAGE_ETAT=${REDEMARRAGE_ETAT:-/var/lib/hostachy/api-redemarree}

# ── 1. Faut-il tenter ? (PURE) ───────────────────────────────────────────────
#  $1 l'API de l'actif en LAN (ok|autre) · $2 époque du dernier redémarrage de
#  CET actif (vide : jamais) · $3 maintenant · $4 la base d'ici peut-elle être
#  prise (oui|non) · $5 fenêtre (s)
#  → tenter | passer:<raison>
decide_redemarrage_api() {
    local lan="${1:-}" dernier="${2:-}" maintenant="${3:-0}" prenable="${4:-oui}"
    local fenetre="${5:-$REDEMARRAGE_FENETRE_S}"
    if [ "$lan" = ok ]; then
        echo "passer:l'API de l'actif répond en LAN"; return
    fi
    case "$dernier" in ''|*[!0-9]*) echo tenter; return ;; esac
    if [ $((maintenant - dernier)) -lt "$fenetre" ] && [ "$prenable" = oui ]; then
        echo "passer:déjà redémarrée il y a $((maintenant - dernier)) s — le gel revient"; return
    fi
    echo tenter
}

# ── 2. La commande, CHEZ l'actif ─────────────────────────────────────────────
#  $1 le nom de l'actif (que son `.active` doit porter) · $2 attente du verrou (s)
#  · $3 délai d'arrêt (s). Dernière ligne : `redemarree <journal>`,
#  `refus:<raison>` ou `echec:<raison> <journal>`.
#  Le journal gardé est lisible du seul compte des nœuds (umask 077), et il passe
#  par `filtrer_journal` (lib-journal-conteneur.sh, #3945) : le journal de sécurité
#  n'y entre pas — il survivrait à une mise à jour, ce que la politique servie exclut.
#  Module illisible : le journal reste vide plutôt que d'entrer sans filtre.
redemarrer_api_sh() {
    printf '%s\n' \
        "umask 077; cd /opt/5hostachy || { echo refus:dépôt absent; exit 0; }" \
        "a=\$(tr -d '[:space:]' < .active 2>/dev/null)" \
        "[ \"\$a\" = '$1' ] || { echo \"refus:.active nomme \${a:-personne}\"; exit 0; }" \
        "e=\$(docker inspect -f '{{.State.Status}}' hostachy_api 2>/dev/null)" \
        "[ \"\$e\" = running ] || { echo \"refus:API \${e:-absente}\"; exit 0; }" \
        "b=\$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' hostachy_postgres 2>/dev/null)" \
        "[ \"\$b\" = healthy ] || { echo \"refus:base \${b:-absente}\"; exit 0; }" \
        "l=\$(curl -s -o /dev/null -m 5 -w '%{http_code}' http://127.0.0.1/api/health 2>/dev/null)" \
        "[ \"\$l\" = 200 ] && { echo 'refus:API qui répond sur place'; exit 0; }" \
        "exec 8>>.auto-deploy.lock" \
        "command -v flock >/dev/null 2>&1 && ! flock -w ${2:-20} 8 && { echo 'refus:déploiement en cours'; exit 0; }" \
        "j=/tmp/hostachy-api-figee-\$(date +%Y%m%d-%H%M%S).log" \
        "docker logs --timestamps --tail 400 hostachy_api 2>&1 | { . scripts/lib/lib-journal-conteneur.sh 2>/dev/null && filtrer_journal || cat >/dev/null; } > \"\$j\"" \
        "docker compose restart -t ${3:-$REDEMARRAGE_ARRET_S} api >/dev/null 2>&1 || { echo \"echec:redémarrage refusé \$j\"; exit 0; }" \
        "echo \"redemarree \$j\""
}

# ── 3. Le bilan de l'appel (PURE) ────────────────────────────────────────────
#  $1 sortie · $2 code de sortie de ssh → redemarree <journal> | refus:… | echec:… | injoignable
#  Seule la dernière ligne compte, et seulement avec un code 0.
bilan_redemarrage() {
    local der
    der=$(printf '%s\n' "${1:-}" | tail -n 1)
    if [ "${2:-1}" != 0 ]; then echo injoignable; return; fi
    case "$der" in
        "redemarree "*|refus:*|echec:*) echo "$der" ;;
        *) echo injoignable ;;
    esac
}

# ── 4. L'ordre : tenter, puis sonder (gestes injectés) ───────────────────────
#  Gestes fournis par l'appelant : `redemarrer_api_distant` (écrit la sortie de
#  `bilan_redemarrage`), `sonder_api_lan` (rend 0 si l'API répond), `attendre`,
#  `noter_redemarrage`. Pose :
#    SUR_PLACE  non-tente | refus:… | echec:… | injoignable | revenue | muette
#    JOURNAL    le journal gardé chez l'actif (vide sinon)
#  Rend 0 si l'API est revenue (pas de bascule), 1 sinon (on bascule).
tenter_sur_place() {  # $1 la décision (`decide_redemarrage_api`)
    local bilan ecoule=0
    SUR_PLACE=non-tente; JOURNAL=""
    [ "${1:-}" = tenter ] || return 1
    bilan=$(redemarrer_api_distant)
    case "$bilan" in
        "redemarree "*) JOURNAL=${bilan#redemarree } ;;
        echec:*) SUR_PLACE=${bilan% *}; JOURNAL=${bilan##* }; return 1 ;;
        *) SUR_PLACE=$bilan; return 1 ;;
    esac
    noter_redemarrage
    while [ "$ecoule" -lt "$REDEMARRAGE_ATTENTE_S" ]; do
        attendre "$REDEMARRAGE_PAS_S"; ecoule=$((ecoule + REDEMARRAGE_PAS_S))
        if sonder_api_lan; then SUR_PLACE=revenue; return 0; fi
    done
    SUR_PLACE=muette
    return 1
}

#  Le dernier redémarrage noté pour un actif (époque, vide si jamais).
dernier_redemarrage() {  # $1 actif
    local v
    v=$(cat "$REDEMARRAGE_ETAT-${1:-}" 2>/dev/null)
    case "$v" in ''|*[!0-9]*) echo "" ;; *) echo "$v" ;; esac
}

# ── Les gestes réels, pour `health-watch.sh` (l'autotest les remplace) ───────
#  Lisent `ACTIVE` et `ACTIVE_IP` de l'appelant ; `ssh_noeud_cmd` (lib-ssh-noeuds), `noeud_ssh` (lib-role)
#  et `http_code` (lib-sonde) y sont chargés. L'appel SSH est borné : une commande
#  qui ne rend rien vaut `injoignable`, et le failover suit.
redemarrer_api_distant() {
    local sortie code
    sortie=$(timeout 90 $(ssh_noeud_cmd_avant_promotion 8) "$(noeud_ssh "$ACTIVE")" "$(redemarrer_api_sh "$ACTIVE")" 2>/dev/null); code=$?
    bilan_redemarrage "$sortie" "$code"
}
sonder_api_lan()    { [ "$(http_code "http://$ACTIVE_IP/api/health" 5)" = 200 ]; }
attendre()          { sleep "$1"; }
noter_redemarrage() { mkdir -p "${REDEMARRAGE_ETAT%/*}" && date +%s > "$REDEMARRAGE_ETAT-$ACTIVE"; }

#  Le courriel d'un redémarrage réussi. $1 actif · $2 code public · $3 journal gardé
courriel_sur_place() {
    printf '%s\n' \
        "Le site public ne répondait plus (HTTP $2) et l'API de $1 ne répondait pas en LAN, sur un nœud sain." \
        "L'API a été redémarrée sur $1 ; elle répond de nouveau. Aucun failover : la réplique est intacte." \
        "" "Ses 400 dernières lignes d'avant le redémarrage, sur $1 : $3" \
        "Un second gel dans l'heure fera basculer." "" "Date : $(date '+%d/%m/%Y à %H:%M')"
}

# ── Autotest (job CI `test-scripts`) ──────────────────────────────────────────
if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
    fail=0
    # shellcheck source=lib-autotest.sh
    source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib-autotest.sh"
    ok_ko() { autotest_egal "$@" || fail=1; }   # l'aide partagée (#3468), l'attendu d'abord
    #  L'horloge est INJECTÉE : aucun cas ne dépend de la date du jour.
    T0=1797931631

    echo "== decide_redemarrage_api =="
    ok_ko "22/12 : API muette, jamais redémarrée"      tenter "$(decide_redemarrage_api ko "" $T0 oui 3600)"
    ok_ko "sonde LAN indisponible : on tente"          tenter "$(decide_redemarrage_api "" "" $T0 oui 3600)"
    ok_ko "l'API répond en LAN : le failover vient d'ailleurs" "passer:l'API de l'actif répond en LAN" "$(decide_redemarrage_api ok "" $T0 oui 3600)"
    ok_ko "redémarrée il y a 10 min : le gel revient, on bascule" \
        "passer:déjà redémarrée il y a 600 s — le gel revient" "$(decide_redemarrage_api ko $((T0 - 600)) $T0 oui 3600)"
    ok_ko "…sauf si la base d'ici ne peut pas être prise" tenter "$(decide_redemarrage_api ko $((T0 - 600)) $T0 non 3600)"
    ok_ko "redémarrée il y a 2 h : fenêtre passée"     tenter "$(decide_redemarrage_api ko $((T0 - 7200)) $T0 oui 3600)"
    ok_ko "état illisible : vaut jamais"               tenter "$(decide_redemarrage_api ko "abc" $T0 oui 3600)"

    echo "== bilan_redemarrage =="
    ok_ko "redémarrée"            "redemarree /tmp/j.log" "$(bilan_redemarrage "x
redemarree /tmp/j.log" 0)"
    ok_ko "refusée chez l'actif"  "refus:API exited"      "$(bilan_redemarrage "refus:API exited" 0)"
    ok_ko "ssh en échec"          injoignable             "$(bilan_redemarrage "" 255)"
    ok_ko "coupé avant la fin"    injoignable             "$(bilan_redemarrage "redemarree /tmp/j.log" 255)"
    ok_ko "réponse inattendue"    injoignable             "$(bilan_redemarrage "Permission denied" 0)"

    echo "== la commande, EXÉCUTÉE avec docker et curl simulés =="
    #  $1 libellé · $2 attendu (préfixe de la dernière ligne) · $3 .active · $4 état de l'API
    #  · $5 santé de la base · $6 code local de /api/health · $7 trace attendue de docker
    rc() {
        local d sortie trace
        d=$(mktemp -d); mkdir -p "$d/opt/5hostachy"; echo "$3" > "$d/opt/5hostachy/.active"
        sortie=$(D="$d" API="$4" BASE="$5" LOCAL="$6" bash -c "
            docker() {
                case \"\$*\" in
                    *'.State.Status}}'*hostachy_api) echo \"\$API\" ;;
                    *hostachy_postgres) echo \"\$BASE\" ;;
                    logs*) echo 'ligne du journal' ;;
                    *) echo \"docker \$*\" >> \"\$D/trace\" ;;
                esac
            }
            curl() { printf '%s' \"\$LOCAL\"; }
            $(redemarrer_api_sh rpi2 1 10 | sed "s#/opt/5hostachy#$d/opt/5hostachy#; s#/tmp/hostachy-api-figee#$d/journal#")")
        trace=$(paste -sd'|' "$d/trace" 2>/dev/null)
        sortie=$(printf '%s\n' "$sortie" | tail -n 1)
        case "$sortie" in "$2"*) sortie=$2 ;; esac   # le préfixe attendu, sans couper un caractère
        ok_ko "$1" "$2" "$sortie"
        ok_ko "$1 — gestes" "$7" "$trace"
        if [ "${2%% *}" = redemarree ]; then
            ok_ko "$1 — journal gardé, lisible du seul compte" "-rw-------" "$(ls -l "$d"/journal-* 2>/dev/null | cut -c1-10)"
        fi
        rm -rf "$d"
    }
    rc "22/12 rejoué : actif, API en marche et muette, base saine" "redemarree " rpi2 running healthy 000 \
        "docker compose restart -t 10 api"
    #  🔴 Un restart DÉMARRE un conteneur arrêté : sur un nœud isolé, rien ne se relance.
    rc "TÉMOIN : nœud isolé (.active nomme l'autre)" "refus:.active nomme rpi1" rpi1 exited healthy 000 ""
    rc "API arrêtée : on ne la démarre pas"          "refus:API exited"         rpi2 exited healthy 000 ""
    rc "base malade : le nœud ne va pas bien"        "refus:base unhealthy"     rpi2 running unhealthy 000 ""
    rc "l'API répond sur place : c'est le réseau"    "refus:API qui répond sur place" rpi2 running healthy 200 ""

    echo "== tenter_sur_place : tenter, PUIS sonder, sans jamais basculer d'abord =="
    REDEMARRAGE_ATTENTE_S=60; REDEMARRAGE_PAS_S=5
    sp() {  # $1 libellé · $2 trace attendue · $3 rendu · $4 décision · $5 bilan · $6 sondes (r = répond, m = muette)
        local T; T=$(mktemp)
        _BILAN=$5; _SONDES=$6
        redemarrer_api_distant() { echo redemarrer >> "$T"; echo "$_BILAN"; }
        noter_redemarrage()      { echo noter >> "$T"; }
        attendre()               { :; }
        sonder_api_lan()         { local s=${_SONDES:0:1}; _SONDES=${_SONDES:1}; echo sonder >> "$T"; [ "$s" = r ]; }
        local r=0; tenter_sur_place "$4" || r=$?
        ok_ko "$1" "$2" "$(paste -sd'>' "$T")"
        ok_ko "$1 — issue" "$3" "$([ $r -eq 0 ] && echo "revenue" || echo "basculer:$SUR_PLACE")"
        rm -f "$T"
    }
    sp "22/12 rejoué : revenue à la 2e sonde, pas de bascule" "redemarrer>noter>sonder>sonder" revenue \
        tenter "redemarree /tmp/j.log" mr
    sp "toujours muette après 60 s : on bascule" \
        "redemarrer>noter>sonder>sonder>sonder>sonder>sonder>sonder>sonder>sonder>sonder>sonder>sonder>sonder" \
        "basculer:muette" tenter "redemarree /tmp/j.log" mmmmmmmmmmmm
    sp "nœud muet au SSH : failover, sans attendre"  "redemarrer" "basculer:injoignable"        tenter injoignable ""
    sp "nœud isolé : refusé chez lui, failover"      "redemarrer" "basculer:refus:API exited"   tenter "refus:API exited" ""
    sp "redémarrage refusé par docker : failover"    "redemarrer" "basculer:echec:redémarrage"  tenter "echec:redémarrage /tmp/j.log" ""
    sp "décision « passer » : aucun geste"           ""           "basculer:non-tente"          "passer:x" ""
    unset -f redemarrer_api_distant noter_redemarrage attendre sonder_api_lan

    echo "== courriel_sur_place =="
    c=$(courriel_sur_place rpi2 000 /tmp/hostachy-api-figee-x.log)
    case "$c" in *"/tmp/hostachy-api-figee-x.log"*"second gel"*) echo "PASS  le courriel nomme le journal et la règle" ;; *) echo "FAIL  courriel : $c"; fail=1 ;; esac

    echo "== dernier_redemarrage =="
    d=$(mktemp -d); REDEMARRAGE_ETAT="$d/api-redemarree"
    ok_ko "jamais noté"   ""   "$(dernier_redemarrage rpi2)"
    echo $T0 > "$d/api-redemarree-rpi2"
    ok_ko "noté"          $T0  "$(dernier_redemarrage rpi2)"
    ok_ko "autre actif"   ""   "$(dernier_redemarrage rpi1)"
    echo "bruit" > "$d/api-redemarree-rpi1"
    ok_ko "illisible"     ""   "$(dernier_redemarrage rpi1)"
    rm -rf "$d"

    [ $fail -eq 0 ] && echo "== lib-redemarrage-api : TOUS OK ==" || echo "== lib-redemarrage-api : ÉCHECS =="
    exit $fail
fi
