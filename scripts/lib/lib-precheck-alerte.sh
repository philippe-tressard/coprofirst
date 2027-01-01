#!/usr/bin/env bash
# =============================================================================
#  lib-precheck-alerte.sh — point 13 du pré-check : un échec de check-reliability
#  a-t-il été suivi d'une alerte ? (#4470)
#
#  POURQUOI. Le point datait le dernier échec par la TÊTE des lignes `[FAIL]`, que
#  `fail()` n'a jamais datées : aucun échec n'était donc vu, et le point restait vert
#  tant que le contrôleur tournait. Constaté le 01/01/2027 : quatorze lignes `[FAIL]`
#  au journal, aucune datée.
#
#  CE QUI EST LU. Le journal par PASSAGE, de son en-tête daté (`entete_passage`,
#  `lib-horodatage.sh`) au suivant. L'alerte d'un échec s'écrit dans le passage qui
#  l'a vu : plus rien à dater ligne à ligne, et un journal déjà écrit se lit aussi.
#
#  QUI DEVAIT ALERTER. Chaque nœud contrôle les deux, et n'annonce que sa part : un
#  échec qui ne nomme que le pair est dit par le pair. La règle est celle qui envoie
#  (`constats_retenus`, `lib-notification.sh`) : la redire ici ferait un rouge à tort.
#  Le rôle du nœud PENDANT le passage est celui que C14 y écrit.
#
#  LE VERDICT :
#    • l'échec le plus récent que ce nœud devait annoncer n'a pas eu d'alerte, et rien
#      n'est parti depuis → FAIL ; une alerte partie plus tard prouve que le canal vit ;
#    • le même nombre d'échecs ne se retrouve pas d'une ligne à l'autre (`Résumé :`),
#      ou aucun passage n'est reconnu → INCONNU : le format a changé, jamais un vert ;
#    • aucun échec sans alerte, et le contrôleur tourne → OK ; il ne tourne plus → INCONNU ;
#    • le dernier passage n'a pas fini d'écrire : il ne se juge pas encore.
#  Un FAIL dit ce qui le lève. Un incident clos se déclare, daté, dans
#  `exceptions-precheck` (`lib-precheck-exception.sh`), comme aux points 5 et 9.
#
#  SOURCÉ (mode 100644) par `precheck-mep.sh`. ⚠️ `precheck_point_alerte` emploie
#  `sur`, `rapporter`, `juger_exception`, `$EXCEPTIONS_PRECHECK` et `$ACTIF` de son appelant.
#  Autotest : bash scripts/lib/lib-precheck-alerte.sh --selftest
# =============================================================================

_alerte_ici=$(dirname "${BASH_SOURCE[0]}")
# shellcheck source=lib-horodatage.sh
. "$_alerte_ici/lib-horodatage.sh"
# shellcheck source=lib-role.sh
. "$_alerte_ici/lib-role.sh"
# shellcheck source=lib-notification.sh
. "$_alerte_ici/lib-notification.sh"

#: L'alerte part en fin de passage, après le résumé : au-delà, elle ne viendra plus.
PASSAGE_DUREE_MAX_MIN=6

#  Ce que le nœud rend du journal $1 : les seules lignes que le verdict lit, puis
#  l'âge du dernier passage en deux epochs (même horloge).
collecte_alerte_sh() {
    printf 'grep -aE "%s|^\\[FAIL\\]|^Résumé : |Alerte |Peer .* injoignable|Battement auto-deploy" %s 2>/dev/null; %s' \
        "$PASSAGE_MOTIF" "$1" "$(dernier_passage_sh "$1" 'd=')"'; [ -n "$d" ] && echo "epochs=$(date -d "$d" +%s) $(date +%s)"'
}

#  PURE. $1 le nœud · $2 son rôle au passage · $3 le pair est-il muet (oui|non) ·
#  $4 les lignes [FAIL] → celles que CE nœud devait annoncer.
echecs_a_annoncer() {
    local pair porte
    pair=$(role_peer "$1")
    porte=$(porte_communs "$1" "$([ "$2" = actif ] && echo "$1" || echo "$pair")" "$([ "$3" = oui ] && echo 1 || echo 0)")
    constats_retenus "$1" "$pair" "$porte" "$3" "$4" | sed 's/^[PC]://'
}

#  PURE. $1 la date du dernier résumé des vigilances lu au journal, ou rien.
#  Le résumé part au premier passage qui suit ses 24 h de silence (`notifier_verdicts`),
#  et seulement s'il reste une vigilance : pas d'heure fixe, et rien de promis sans elle.
ce_qui_le_leve() {
    local e quand="24 h au plus après le précédent"
    e=$(date -d "${1:-illisible}" +%s 2>/dev/null) && quand="à partir du $(date -d "@$((e + 86400))" '+%d/%m à %H:%M')"
    echo "se lève à la prochaine alerte partie de ce nœud, sinon au résumé des vigilances ($quand, s'il en reste une)"
}

#  PURE. $1 les lignes du journal · $2 âge du dernier passage (min) · $3 son maximum
#  → « OK|FAIL|INCONNU », puis la date de l'échec sans alerte (vide hors FAIL), puis le détail,
#  séparés par « | »
verdict_canal_alerte() {
    local l n=0 rien="" date="" sel="" role="" muet=non fails="" nf=0 resume="" alerte=non
    local du="" quand="" texte="" incoherent="" digest=""
    _clore() {
        [ "$n" -gt 0 ] || return 0
        #  Une alerte partie prouve que le canal vit : ce qui la précède est réglé, même mal lu.
        [ "$alerte" != envoyee ] || { quand=""; texte=""; rien=""; incoherent=""; }
        [ -z "$resume" ] || [ "$resume" = "$nf" ] || incoherent="le passage du $date annonce $resume échec(s), $nf ligne(s) lue(s)"
        #  Une alerte sans échec au passage, c'est le résumé des vigilances.
        [ "$alerte$nf" != envoyee0 ] || digest=$date
        [ "$nf" -gt 0 ] && [ "$alerte" = non ] || return 0
        #  Le dernier passage peut être en train d'écrire.
        if [ "${1:-}" = dernier ] && [ "$age" -ge 0 ] && [ "$age" -lt "$PASSAGE_DUREE_MAX_MIN" ]; then return 0; fi
        [ -n "$role" ] || rien="rôle de $sel illisible au passage du $date"
        du=$(echecs_a_annoncer "$sel" "$role" "$muet" "$fails")
        [ -z "$du" ] || { quand=$date; texte=$(head -1 <<< "$du"); }
    }
    local age=${2:-}
    case "$age" in ''|*[!0-9]*) age=-1 ;; esac
    while IFS= read -r l; do
        if [[ $l =~ $PASSAGE_MOTIF ]]; then
            _clore
            n=$((n + 1)); date=${BASH_REMATCH[1]}; sel=${BASH_REMATCH[2]}
            role="" muet=non fails="" nf=0 resume="" alerte=non
            continue
        fi
        case "$l" in
            "[FAIL] "*) nf=$((nf + 1)); fails+="$l"$'\n' ;;
            "Résumé : "*) resume=${l#Résumé : }; resume=${resume%% *} ;;
            "["[0-9]*"Alerte envoyée"*) alerte=envoyee ;;
            "["[0-9]*"Alerte en cooldown"*) [ "$alerte" = envoyee ] || alerte=silence ;;
        esac
        case "$l" in
            *"Battement auto-deploy "*" sur $sel (actif)"*) role=actif ;;
            *"Battement auto-deploy "*" sur $sel (standby)"*) role=standby ;;
        esac
        [[ $l =~ ^\[FAIL\].*Peer\ .*\ injoignable ]] && muet=oui
    done <<< "${1:-}"
    _clore dernier
    unset -f _clore

    if [ "$n" -eq 0 ]; then
        echo "INCONNU||aucun passage de check-reliability reconnu au journal"
    elif [ -n "$incoherent" ]; then
        echo "INCONNU||journal mal lu — $incoherent"
    elif [ -n "$quand" ]; then
        echo "FAIL|$quand|échec du $quand sans alerte, et rien n'est parti depuis : ${texte:0:160} — $(ce_qui_le_leve "$digest")"
    elif [ -n "$rien" ]; then
        echo "INCONNU||$rien"
    elif [ "$age" -lt 0 ] || [ "$age" -gt "${3:-0}" ]; then
        echo "INCONNU||check-reliability muet depuis ${2:-?} min — son silence ne prouve rien"
    else
        echo "OK||aucun échec sans alerte sur $n passage(s), et le contrôle tourne (il y a $age min)"
    fi
}

#  Point 13. CR_MAX_AGE_MIN : `lib-horodatage.sh`, la déclaration que C15 lit aussi (#3469).
precheck_point_alerte() {
    rapporter_alerte "$(sur "$ACTIF" "$(collecte_alerte_sh /var/log/hostachy-reliability.log)")"
}

#  $1 ce que le nœud a rendu de `collecte_alerte_sh`.
rapporter_alerte() {
    local releve=$1 v quand d
    v=$(verdict_canal_alerte "$(grep -av '^epochs=' <<< "$releve")" \
        "$(age_min_releve "$(sed -n 's/^epochs=//p' <<< "$releve")")" "$CR_MAX_AGE_MIN")
    IFS='|' read -r v quand d <<< "$v"
    #  Le journal est à l'heure de Paris, sans le dire ; l'exception compare des instants.
    [ -z "$quand" ] || quand=$(TZ=Europe/Paris date -d "$quand" '+%Y-%m-%d %H:%M:%S %z' 2>/dev/null)
    juger_exception "$EXCEPTIONS_PRECHECK" 13 "$v" "$quand"
    rapporter 13 "$EXC_V" "Canal d'alerte non muet" "$d$EXC_D"
}

# ── Auto-test (job CI `test-scripts`) ────────────────────────────────────────
#  CONTRAT : les vrais producteurs écrivent (`entete_passage`, `fail`, `constats_resume`,
#  `alert_if_not_in_cooldown`), le vrai fragment de collecte filtre, le vrai lecteur juge.
#  Aucun format n'est recopié ici, sauf la ligne de C14, relue dans check-reliability.
if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
    . "$_alerte_ici/lib-poste-gnu.sh"; poste_gnu_poser "$@"; . "$_alerte_ici/lib-precheck-exception.sh"
    st=0 J=$(mktemp) ALERT_COOLDOWN_FILE=$(mktemp -u)
    . "$_alerte_ici/lib-autotest.sh"; t() { autotest_egal "$@" || st=1; }
    #  $1 nœud · $2 rôle · $3 l'envoi : part | echoue | rien | coupe · puis les échecs
    passage() {
        (   SELF=$1 role=$2 envoi=$3; shift 3
            . "$_alerte_ici/lib-constats.sh"; . "$_alerte_ici/lib-alert.sh"
            constats_init; entete_passage "$SELF"
            [ "$role" = illisible ] || ok "Battement auto-deploy présent sur $SELF ($role) : dernier tick il y a 2 min"
            for f in "$@"; do fail "$f"; done
            [ "$envoi" = coupe ] && exit 0
            constats_resume "contrôle(s) critique(s)"
            alert_send_email() { [ "$envoi" = part ]; }
            [ "$envoi" = rien ] || alert_if_not_in_cooldown "sujet" "corps"
        ) >> "$J"
    }
    juger() { verdict_canal_alerte "$(bash -c "$(collecte_alerte_sh "$J")" 2>/dev/null | grep -av '^epochs=')" "${1-10}" 40; }
    v() { local r; r=$(juger "$@"); echo "${r%%|*}"; }
    neuf() { : > "$J"; rm -f "$ALERT_COOLDOWN_FILE"; }

    echo "== un échec que ce nœud devait annoncer =="
    neuf; passage rpi1 actif echoue "Site public KO"
    t "l'envoi a échoué (le cas qu'aucun pré-check ne voyait)" FAIL "$(v)"
    neuf; passage rpi1 actif rien "Certificat de rpi1 expiré"
    t "aucune tentative d'envoi" FAIL "$(v)"
    passage rpi1 actif rien
    t "… et un passage vert ensuite ne l'efface pas" FAIL "$(v)"
    passage rpi1 actif part
    t "… une alerte partie depuis prouve que le canal vit" OK "$(v)"
    neuf; passage rpi1 actif part "Site public KO"
    t "alerte partie" OK "$(v)"
    passage rpi1 actif part "Site public KO"
    t "au passage suivant, délai de silence d'une heure" OK "$(v)"
    neuf; passage rpi1 actif coupe "Site public KO"; passage rpi1 actif rien
    t "passage mort avant d'alerter" FAIL "$(v)"

    echo "== un échec que l'autre nœud annonce =="
    neuf; passage rpi1 actif rien "Base PostgreSQL de rpi2 arrêtée"
    t "il ne nomme que le pair" OK "$(v)"
    neuf; passage rpi1 standby rien "Site public KO"
    t "commun, et ce nœud était au repos" OK "$(v)"
    neuf; passage rpi1 standby rien "Certificat de rpi1 expiré"
    t "propre, même au repos : à lui de le dire" FAIL "$(v)"
    neuf; passage rpi1 standby rien "Peer rpi2 (192.0.2.1) injoignable en SSH — impossible d'auditer les 2 nœuds."
    t "le pair est muet : ce nœud porte tout" FAIL "$(v)"
    neuf; passage rpi1 illisible rien "Site public KO"
    t "rôle illisible : INCONNU, jamais OK" INCONNU "$(v)"

    echo "== ce qui ne se mesure pas =="
    neuf; passage rpi1 actif rien
    t "aucun échec, contrôleur vivant"              OK      "$(v)"
    t "pile au seuil"                               OK      "$(v 40)"
    t "contrôleur mort depuis 135 min (11/08/2026)" INCONNU "$(v 135)"
    t "âge illisible"                               INCONNU "$(v x)"
    t "âge absent"                                  INCONNU "$(v '')"
    neuf; passage rpi1 actif rien "Site public KO"
    t "échec muet malgré un contrôleur mort"        FAIL    "$(v 999)"
    t "passage qui n'a pas fini d'écrire"           OK      "$(v 1)"
    sed -i.bak 's/^\[FAIL\]/[KO]/' "$J"; rm -f "$J.bak"
    t "le format des échecs a changé"               INCONNU "$(v)"
    neuf; passage rpi1 actif rien "Site public KO"; sed -i.bak 1d "$J"; rm -f "$J.bak"
    t "l'en-tête a changé, des échecs sont là"      INCONNU "$(v)"
    neuf; t "journal vide"                          INCONNU "$(v)"

    neuf; passage rpi1 illisible rien "Site public KO"; passage rpi1 actif rien
    t "un vieux passage illisible reste INCONNU tant que rien n'est parti" INCONNU "$(v)"
    passage rpi1 actif part; passage rpi1 actif rien
    t "… une alerte partie depuis le lève"          OK      "$(v)"
    neuf; passage rpi1 actif rien "Site public KO"; sed -i.bak 's/^\[FAIL\]/[KO]/' "$J"; rm -f "$J.bak"
    passage rpi1 actif part; passage rpi1 actif rien
    t "de même pour un vieux passage mal lu"        OK      "$(v)"

    echo "== un rouge se lit sans ouvrir le code, et se déclare =="
    passage rpi1 actif part; sed -i.bak 's/(20[0-9-]* [0-9:]*)/(2027-01-01 06:06:01)/' "$J"; rm -f "$J.bak" "$ALERT_COOLDOWN_FILE"   # le résumé a son propre délai
    passage rpi1 actif echoue "Site public KO"
    t "il dit ce qui le lève, et quand" 1 "$(juger | grep -c "^FAIL|.*Site public KO — se lève à la prochaine alerte partie de ce nœud, sinon au résumé des vigilances (à partir du 02/01 à 06:06")"
    neuf; passage rpi1 actif echoue "Site public KO"
    t "aucun résumé au journal : pas d'heure inventée" 1 "$(juger | grep -c "(24 h au plus après le précédent")"
    sed -i.bak 's/(20[0-9-]* [0-9:]*)/(2027-01-01 02:06:01)/' "$J"; rm -f "$J.bak"
    EXCEPTIONS_PRECHECK=$J.exc MAINTENANT_EPOCH=$(date -d "2027-01-01 12:00 +0100" +%s)
    point() { rapporter_alerte "$(bash -c "$(collecte_alerte_sh "$J")")"; }
    rapporter() { echo "$1|$2"; }
    exception() { echo "13|#4470|$1 +0100|2027-01-02 12:00 +0100|coupure close" > "$EXCEPTIONS_PRECHECK"; point; }
    t "sans exception : rouge"                                "13|FAIL" "$(point)"
    t "incident déclaré, aucun échec après sa borne"          "13|OK"   "$(exception "2027-01-01 02:30")"
    t "un échec après la borne : l'exception ne le couvre pas" "13|FAIL" "$(exception "2027-01-01 02:00")"
    rm -f "$EXCEPTIONS_PRECHECK"

    echo "== ce que check-reliability écrit =="
    cr="$_alerte_ici/../exploitation/check-reliability.sh"
    t "son en-tête vient de la même fonction" 1 "$(grep -c '^entete_passage "\$SELF"$' "$cr")"
    t "C14 dit le rôle dans chacun de ses trois constats" 3 \
        "$(grep -cE '(ok|fail) "Battement auto-deploy [^"$]* sur \$SELF \(\$ROLE\)' "$cr")"
    neuf; passage rpi1 actif rien
    t "le dernier passage, lu comme C15 le lit" "$(date +%Y-%m-%d)" \
        "$(bash -c "$(dernier_passage_sh "$J" 'd=')"'; echo "${d% *}"')"
    rm -f "$J" "$ALERT_COOLDOWN_FILE"
    [ "$st" -eq 0 ] && echo "lib-precheck-alerte : tous les cas passent."
    exit "$st"
fi
