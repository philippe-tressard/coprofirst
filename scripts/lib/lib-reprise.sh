#!/bin/bash
# =============================================================================
#  lib-reprise.sh — le compte rendu d'un failover, une fois le rôle pris (#4468)
#
#  POURQUOI. Le 01/01/2027, la reprise est restée dans le journal : le dernier
#  courriel reçu disait « site HS », et personne ne savait qu'une réplique était à
#  reconstruire. L'annonce porte ce geste : elle est DUE dès que le rôle est pris,
#  gardée sur disque (`retenir_annonce`, lib-alert.sh), et dite au premier 200 —
#  dans ce passage ou dans un autre —, que l'alerte soit récente ou non.
#
#  SOURCÉ (mode 100644) par `health-watch.sh`, après `lib-failover.sh`
#  (`conseil_apres_failover`). Emploie `log`, `http_code` et `lib-alert.sh` de l'appelant.
#  Autotest : bash scripts/lib/lib-reprise.sh --selftest
# =============================================================================

#  Lit ACTIVE, SELF, ISOLEMENT (comme `prendre_la_main`), `log` et `lib-alert.sh`.
#  La reprise est DUE dès que le rôle est pris : elle porte le geste qui reste, et se
#  dit au premier 200, ce passage-ci ou un autre, quel que soit le silence (#4468).
retenir_la_reprise() {
    retenir_annonce "[5Hostachy] ✅ Site rétabli par failover : $ACTIVE HS → $SELF actif" \
        "Le RPi actif ($ACTIVE) ne répondait plus.
Failover automatique effectué vers $SELF le $(date '+%d/%m/%Y à %H:%M').

Le site répond à nouveau (HTTP 200).
$(conseil_apres_failover "$ACTIVE" "$ISOLEMENT")"
}

#  Au premier 200 d'un autre passage. $1 ce nœud · $2 le nœud que nomme `.active` :
#  un rôle reperdu entre-temps rend l'annonce fausse, elle s'oublie ; un rôle illisible
#  ne dit rien, elle attend.
dire_la_reprise_due() {
    case "$2" in "$1") dire_annonce_due ;; "") ;; *) rm -f "${ANNONCE_DUE:-}" ;; esac
}

#  $1 l'adresse publique → son code, relu deux minutes : une API qui démarre n'est pas
#  un failover échoué.
attendre_le_site() {
    local code=000
    for _ in 1 2 3 4 5 6; do
        sleep "${REPRISE_PAUSE_S:-20}"; code=$(http_code "$1"); [ "$code" != 200 ] || break
    done
    echo "$code"
}

#  $1 le code du site public, relu.
rendre_compte_du_failover() {
    if [ "$1" = "200" ]; then
        log "  ✅ Failover réussi — $SELF est maintenant actif (HTTP 200)."
        dire_annonce_due
    else
        log "  ❌ Failover échoué — site toujours HS (HTTP $1)."
        alert_if_not_in_cooldown "[5Hostachy] ❌ Site HS — failover échoué ($ACTIVE et $SELF inopérants)" \
            "Le site ne répond plus (HTTP $1).
Le RPi actif ($ACTIVE) est HS et la tentative de failover vers $SELF a aussi échoué.

Intervention manuelle requise sur les deux machines.
$(conseil_apres_failover "$ACTIVE" "$ISOLEMENT")

Date : $(date '+%d/%m/%Y à %H:%M')"
    fi
}

# ── Auto-test (job CI `test-scripts`) ─────────────────────────────────────────
if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
    _ici=$(dirname "${BASH_SOURCE[0]}")
    # shellcheck source=lib-autotest.sh
    . "$_ici/lib-autotest.sh"
    # shellcheck source=lib-failover.sh
    . "$_ici/lib-failover.sh"
    fail=0
    ok_ko() { autotest_egal "$@" || fail=1; }
    echo "== rendre_compte_du_failover : la reprise clôt l'alerte, silence ou pas (#4468) =="
    #  L'envoi et la marque de silence sont ceux de lib-alert ; seul le SMTP est simulé.
    ALERT_COOLDOWN_FILE=$(mktemp) ALERT_REPO=/nulle-part CLOTURE_PAUSE_S=0 ANNONCE_DUE=$(mktemp)
    # shellcheck source=lib-alert.sh
    source "$_ici/lib-alert.sh"
    alert_send_email() { N_ENVOIS=$((N_ENVOIS + 1)); SUJET=$1 CORPS=$2; [ "$N_ENVOIS" -gt "$REFUS_SMTP" ]; }
    compte() {  # $1 code du site · $2 l'alerte date de (s) · $3 combien d'envois le SMTP refuse
        N_ENVOIS=0 SUJET="" CORPS="" REFUS_SMTP=${3:-0} ACTIVE=rpi2 SELF=rpi1 ISOLEMENT=isole
        echo $(( $(date +%s) - $2 )) > "$ALERT_COOLDOWN_FILE"
        retenir_la_reprise; rendre_compte_du_failover "$1" >/dev/null || true
    }
    compte 200 600
    ok_ko "01/01/2027 : alerte de 600 s, la reprise part quand même" 1 "$N_ENVOIS"
    case "$SUJET" in *"Site rétabli"*) echo "PASS  son sujet dit le site rétabli" ;; *) echo "FAIL  sujet : $SUJET"; fail=1 ;; esac
    case "$CORPS" in *"SUR rpi2"*reconstruire-replique.sh*--oui*) echo "PASS  il porte le geste qui reste, et où" ;; *) echo "FAIL  corps : $CORPS"; fail=1 ;; esac
    ok_ko "l'alerte est close : la panne suivante ne sera pas tue" non "$([ -f "$ALERT_COOLDOWN_FILE" ] && echo oui || echo non)"
    compte 200 600 2
    ok_ko "SMTP qui refuse deux fois : le troisième essai part"     3 "$N_ENVOIS"
    compte 200 600 9
    ok_ko "SMTP muet : trois essais, pas davantage"                 3 "$N_ENVOIS"
    ok_ko "… et l'alerte n'est pas close"                           oui "$([ -f "$ALERT_COOLDOWN_FILE" ] && echo oui || echo non)"
    compte 503 600
    ok_ko "failover échoué : le délai de silence vaut toujours"     0 "$N_ENVOIS"
    ok_ko "… et la reprise reste due"                             oui "$([ -s "$ANNONCE_DUE" ] && echo oui || echo non)"
    N_ENVOIS=0 REFUS_SMTP=0 ANNONCE_SUJET="" ANNONCE_CORPS=""; dire_la_reprise_due rpi1 rpi1 >/dev/null   # un autre passage
    ok_ko "premier 200, plus tard : elle part, silence ou pas"      1 "$N_ENVOIS"
    case "$SUJET|$CORPS" in *"Site rétabli"*"SUR rpi2"*--oui*) echo "PASS  … avec le geste qui reste" ;; *) echo "FAIL  $SUJET|$CORPS"; fail=1 ;; esac
    dire_la_reprise_due rpi1 rpi1 >/dev/null
    ok_ko "… une seule fois"                                        1 "$N_ENVOIS"
    compte 503 600; N_ENVOIS=0 ANNONCE_SUJET=""; dire_la_reprise_due rpi1 "" >/dev/null
    ok_ko "rôle illisible : rien ne part, et elle reste due"        "0|oui" "$N_ENVOIS|$([ -s "$ANNONCE_DUE" ] && echo oui || echo non)"
    dire_la_reprise_due rpi1 rpi2 >/dev/null
    ok_ko "ce nœud n'est plus l'actif : rien à annoncer, et oublié" "0|non" "$N_ENVOIS|$([ -s "$ANNONCE_DUE" ] && echo oui || echo non)"
    http_code() { echo x >> "$ANNONCE_DUE.n"; [ "$(wc -l < "$ANNONCE_DUE.n")" -ge 4 ] && echo 200 || echo 503; }
    ok_ko "une API qui met 80 s à revenir n'est pas un échec"       200 "$(REPRISE_PAUSE_S=0 attendre_le_site https://exemple.test)"
    http_code() { echo 503; }
    ok_ko "un site qui ne revient pas : son dernier code"           503 "$(REPRISE_PAUSE_S=0 attendre_le_site https://exemple.test)"
    rm -f "$ALERT_COOLDOWN_FILE" "$ANNONCE_DUE" "$ANNONCE_DUE.n"

    [ "$fail" -eq 0 ] && echo "lib-reprise : tous les cas passent."
    exit "$fail"
fi
