#!/usr/bin/env bash
# =============================================================================
#  lib-tunnel.sh — Le tunnel d'un nœud : pourra-t-il démarrer, et le démarrer
#  (module à sourcer, #4468)
#
#  Le 01/01/2027, la bascule a coupé l'actif, puis le tunnel du pair a dépassé
#  la limite de démarrage de son unité : 15 s (`TimeoutStartSec`), quand chaque
#  recherche de nom en coûtait 5. Quatre fois de suite, puis il a démarré en
#  moins d'une seconde. Trois leçons, une fonction chacune :
#
#    • cela se MESURE avant de couper : `noms_du_tunnel_sh`, puis
#      `verdict_noms_du_tunnel` ;
#    • un échec à la limite n'est PAS définitif : `demarrer_tunnel_sh` insiste,
#      pendant un temps borné, et ne dit « démarré » que sur un état lu ;
#    • l'alerte doit dire la CAUSE, pas l'arrêt : `cause_du_tunnel`.
#
#  Les deux gestes sont des chaînes, exécutées telles quelles ici (`bash -c`) ou
#  chez le pair par SSH : AUCUNE apostrophe dedans.
#
#  Autotest : bash lib-tunnel.sh --selftest   (aucun effet de bord)
# =============================================================================

#  Ce que cloudflared cherche au démarrage, lu dans son journal.
NOMS_DU_TUNNEL="region1.v2.argotunnel.com region2.v2.argotunnel.com"
#  Combien de recherches il enchaîne avant sa première connexion. Mesuré le
#  01/01/2027 : 35 s de démarrage (02:00:58 → 02:01:33) à 5 s la recherche.
RECHERCHES_AU_DEMARRAGE=7
#  La limite de l'unité livrée (`unite_modele`, lib-jeton-tunnel.sh), quand celle
#  du nœud ne se lit pas.
LIMITE_DEMARRAGE_S=15

# ── Mesurer : la plus lente des recherches, et la limite de l'unité ──────────
#  Écrit « noms <ok|echec> <la plus lente, en ms> <limite, telle que systemd
#  l'écrit> ». Par `getent`, donc par la liste de serveurs de noms du nœud,
#  dans l'ordre, comme cloudflared : un premier serveur muet coûte 5 s.
noms_du_tunnel_sh() {
    printf '%s\n' \
        'pire=0; issue=ok' \
        "for nom in $NOMS_DU_TUNNEL; do" \
        '  debut=$(date +%s%3N)' \
        '  timeout 12 getent ahosts "$nom" >/dev/null 2>&1 || issue=echec' \
        '  duree=$(( $(date +%s%3N) - debut ))' \
        '  [ "$duree" -gt "$pire" ] && pire=$duree' \
        'done' \
        'echo "noms $issue $pire $(systemctl show cloudflared -p TimeoutStartUSec --value 2>/dev/null)"'
}

#  PURE : une durée de systemd (« 15s », « 1min 30s ») → secondes, ou rien.
duree_systemd_s() {
    local mot total=0
    [ -n "${1:-}" ] || return 0
    for mot in $1; do
        case "$mot" in
            *[!0-9a-z]*|[!0-9]*) return 0 ;;
            *min) mot=${mot%min}; case "$mot" in *[!0-9]*) return 0 ;; esac; total=$((total + mot * 60)) ;;
            *ms)  return 0 ;;
            *s)   mot=${mot%s};   case "$mot" in *[!0-9]*) return 0 ;; esac; total=$((total + mot)) ;;
            *)    return 0 ;;
        esac
    done
    echo "$total"
}

#  PURE : la sortie de la mesure → OK | LENT:<raison> | ECHEC:<raison> | INCONNU
#  Le tunnel doit enchaîner ses recherches DANS la limite de son unité. Rien lu
#  (SSH muet, réponse inattendue) n'est jamais un OK.
verdict_noms_du_tunnel() {
    local _n issue pire reste limite
    read -r _n issue pire reste <<< "$(printf '%s\n' "${1:-}" | grep '^noms ' | tail -n 1)"
    [ "$_n" = noms ] || { echo INCONNU; return; }
    case "$pire" in ''|*[!0-9]*) echo INCONNU; return ;; esac
    case "$issue" in
        ok) ;;
        echec) echo "ECHEC:les noms du tunnel ne se résolvent pas"; return ;;
        *) echo INCONNU; return ;;
    esac
    limite=$(duree_systemd_s "$reste"); limite=${limite:-$LIMITE_DEMARRAGE_S}
    if [ $((pire * RECHERCHES_AU_DEMARRAGE)) -lt $((limite * 1000)) ]; then
        echo OK
    else
        echo "LENT:une recherche de nom prend $pire ms, le tunnel en enchaîne $RECHERCHES_AU_DEMARRAGE et son unité ne lui laisse que $limite s"
    fi
}

# ── Pourquoi il ne démarre pas : ce que dit son journal ──────────────────────
#  PURE. Le journal de l'unité (`journalctl -o cat`) sur l'entrée → trois lignes
#  au plus, ou rien.
#    • Ce que cloudflared écrit APRÈS le signal d'arrêt décrit l'arrêt, jamais sa
#      cause : ses recherches annulées y deviennent des erreurs, et son tableau de
#      contrôle des échecs. Le 01/01/2027, l'alerte n'a cité que ces lignes-là.
#      On ne le croit donc que dans une tentative dont on a vu le début
#      (« Starting ») et pas encore l'arrêt : le 01/01, la surveillance est arrivée
#      treize secondes APRÈS le signal de la tentative en cours.
#    • Une limite dépassée, c'est systemd qui l'écrit, pas cloudflared.
#    • Une ligne INF raconte le démarrage ; l'absence de règle d'entrée est normale
#      (elles viennent du tableau de bord).
cause_du_tunnel() {
    awk '
        /^Starting /                                  { ecoute = 1; next }
        /Initiating graceful shutdown due to signal/  { ecoute = 0; next }
        /^cloudflared\.service: start operation timed out/ {
            print "limite de démarrage dépassée (systemd) : cloudflared tournait sans être prêt, le plus souvent faute de noms résolus à temps"; next }
        /^cloudflared\.service: (Scheduled restart job|Failed with result|Main process exited|Deactivated|Consumed)/ { next }
        /^(Stopping|Stopped|Started|Failed to start) / { next }
        /^cloudflared\.service: /                     { print; next }
        !ecoute || / (INF|DBG) / || /No ingress rules were defined/ || /^[[:space:]]*$/ { next }
        { print }
    ' | awk '$0 != avant { print; avant = $0 }' | tail -n 3
}

#  La même, lue au journal de ce nœud : « rien » est un constat, un journal qui ne se
#  lit pas n'en est pas un. `masquer_jeton` est celui de l'appelant.
cause_relevee() {
    local j c
    j=$(journalctl -u cloudflared --since '-4 min' --no-pager -o cat 2>/dev/null) \
        || { echo "INCONNUE — le journal de cloudflared ne se lit pas"; return; }
    case "$j" in ""|"-- No entries --") echo "(journal de cloudflared vide sur 4 minutes)"; return ;; esac
    c=$(cause_du_tunnel <<< "$j" | masquer_jeton)
    echo "${c:-(rien avant son arrêt)}"
}

# ── Démarrer, en insistant ───────────────────────────────────────────────────
#  $1 combien de temps insister (s). Rend 0 si l'unité est `active`, 1 sinon.
#  Aucun `stop` à la fin : sur un échec, systemd la relance encore seul
#  (`Restart=on-failure`), et c'est voulu — l'appelant, lui, sait qu'elle ne
#  sert pas ENCORE. `sudo -n systemctl start`, le geste exact de `lib-sudoers.sh`.
demarrer_tunnel_sh() {
    printf '%s\n' \
        "fin=\$(( \$(date +%s) + ${1:-60} ))" \
        'while :; do' \
        '  sudo -n systemctl start cloudflared' \
        '  [ "$(systemctl is-active cloudflared 2>/dev/null)" = active ] && exit 0' \
        '  [ "$(date +%s)" -ge "$fin" ] && exit 1' \
        '  sleep 3' \
        'done'
}

# ── Autotest (job CI `test-scripts`) ──────────────────────────────────────────
if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
    # shellcheck source=lib-autotest.sh
    . "$(dirname "${BASH_SOURCE[0]}")/lib-autotest.sh"
    st=0
    t() { autotest_egal "$1" "$2" "${3%%:*}" || st=1; }
    echo "== la durée, telle que systemd l'écrit =="
    t "15s"                      15 "$(duree_systemd_s 15s)"
    t "1min 30s"                 90 "$(duree_systemd_s "1min 30s")"
    t "infinity : illisible"     "" "$(duree_systemd_s infinity)"
    t "500ms : illisible"        "" "$(duree_systemd_s 500ms)"
    t "rien"                     "" "$(duree_systemd_s "")"
    echo "== le tunnel démarrera-t-il ? =="
    t "20 ms la recherche"                       OK      "$(verdict_noms_du_tunnel "noms ok 20 15s")"
    t "01/01/2027 : 5 s la recherche, 15 s"      LENT    "$(verdict_noms_du_tunnel "noms ok 5012 15s")"
    t "juste sous la limite"                     OK      "$(verdict_noms_du_tunnel "noms ok 2142 15s")"
    t "juste au-dessus"                          LENT    "$(verdict_noms_du_tunnel "noms ok 2143 15s")"
    t "5 s, mais l'unité en laisse 90"           OK      "$(verdict_noms_du_tunnel "noms ok 5012 1min 30s")"
    t "limite illisible : celle de l'unité livrée" LENT  "$(verdict_noms_du_tunnel "noms ok 5012")"
    t "noms introuvables"                        ECHEC   "$(verdict_noms_du_tunnel "noms echec 12000 15s")"
    t "rien lu (SSH muet)"                       INCONNU "$(verdict_noms_du_tunnel "")"
    t "réponse inattendue"                       INCONNU "$(verdict_noms_du_tunnel "Permission denied")"
    t "durée illisible"                          INCONNU "$(verdict_noms_du_tunnel "noms ok ? 15s")"
    echo "== pourquoi il ne démarre pas =="
    H=$(date -u +%FT%TZ)   # la forme de `journalctl -o cat` : ni date ni hôte devant
    DEBUT="Starting cloudflared.service - cloudflared...
$H INF Starting tunnel tunnelID=x
$H WRN No ingress rules were defined in provided config (if any) nor from the cli
$H INF Initial protocol quic"
    APRES_SIGNAL="$H INF Initiating graceful shutdown due to signal terminated ...
$H INF |  DNS Resolution    region1.exemple.test  FAIL    lookup region1.exemple.test.: i/o timeout  |
$H INF precheck component=\"DNS Resolution\" status=fail target=region1.exemple.test
$H INF Tunnel server stopped
$H ERR Failed to initialize DNS local resolver error=\"lookup region1.exemple.test: operation was canceled\"
$H INF Metrics server stopped"
    LIMITE="cloudflared.service: start operation timed out. Terminating."
    FIN="cloudflared.service: Failed with result 'timeout'.
Failed to start cloudflared.service - cloudflared.
cloudflared.service: Scheduled restart job, restart counter is at 1."
    cause() { printf '%s\n' "$@" | cause_du_tunnel; }
    t "01/01/2027, la limite dépassée : elle seule, rien d'après le signal" \
        "limite de démarrage dépassée (systemd) " "$(cause "$DEBUT" "$LIMITE" "$APRES_SIGNAL" "$FIN")"
    autotest_egal "… en une ligne" 1 "$(cause "$DEBUT" "$LIMITE" "$APRES_SIGNAL" "$FIN" | wc -l | tr -d ' ')" || st=1
    autotest_egal "deux tentatives de suite : la même cause n'est dite qu'une fois" 1 \
        "$(cause "$DEBUT" "$LIMITE" "$APRES_SIGNAL" "$FIN" "$DEBUT" "$LIMITE" "$APRES_SIGNAL" "$FIN" | wc -l | tr -d ' ')" || st=1
    autotest_egal "lu en cours de route, après un signal qu'on n'a pas vu : rien de ses lignes" "" \
        "$(cause "${APRES_SIGNAL#*$'\n'}" "$FIN")" || st=1
    autotest_egal "arrêté par nous (stop) pendant qu'il démarrait : aucune cause inventée" "" \
        "$(cause "$DEBUT" "Stopping cloudflared.service - cloudflared..." "$APRES_SIGNAL" "Stopped cloudflared.service - cloudflared.")" || st=1
    autotest_egal "jeton refusé : la ligne de cloudflared, comme avant" "Provided Tunnel token is not valid." \
        "$(cause "Starting cloudflared.service - cloudflared..." "Provided Tunnel token is not valid." "cloudflared.service: Main process exited, code=exited, status=255/EXCEPTION" "cloudflared.service: Failed with result 'exit-code'.")" || st=1
    autotest_egal "une erreur d'AVANT le signal reste, celles d'après tombent" "$H ERR connexion refusée" \
        "$(cause "$DEBUT" "$H ERR connexion refusée" "$APRES_SIGNAL")" || st=1
    autotest_egal "systemd renonce à relancer : dit" "cloudflared.service: Start request repeated too quickly." \
        "$(cause "cloudflared.service: Start request repeated too quickly." "$FIN")" || st=1
    autotest_egal "journal vide : rien" "" "$(cause "")" || st=1
    . "$(dirname "${BASH_SOURCE[0]}")/lib-jeton-tunnel.sh"   # masquer_jeton
    relevee() { J=$1 R=$2; journalctl() { printf '%s\n' "$J"; return "$R"; }; cause_relevee; unset -f journalctl; }
    autotest_egal "le journal se lit : la cause" "limite de démarrage dépassée (systemd)" "$(relevee "$DEBUT"$'\n'"$LIMITE" 0 | cut -d: -f1 | sed 's/ $//')" || st=1
    autotest_egal "il se lit, sans rien avant l'arrêt" "(rien avant son arrêt)" "$(relevee "$FIN" 0)" || st=1
    autotest_egal "journalctl échoue : INCONNUE, jamais « rien »" INCONNUE "$(relevee "" 1 | cut -d' ' -f1)" || st=1
    autotest_egal "journal lu, mais vide : dit vide, pas illisible" "(journal de cloudflared vide sur 4 minutes)" "$(relevee "-- No entries --" 0)" || st=1
    autotest_egal "un jeton cité n'en sort jamais" "0|1" "$(relevee "$DEBUT"$'\n'"$H ERR refus du jeton eyJ""exemple" 0 | awk '/exemple/ { j++ } /<jeton masqué>/ { m++ } END { print j + 0 "|" m + 0 }')" || st=1
    echo "== démarrer, avec systemctl et l'horloge simulés =="
    demarre() {  # $1 le nombre d'échecs avant de tenir · $2 combien de temps insister
        N=$1 bash -c 'h=0; n=0; e=activating
            sudo() { shift; "$@"; }
            systemctl() { case $1 in start) n=$((n + 1)); [ "$n" -gt "$N" ] && e=active ;; is-active) echo "$e" ;; esac; }
            sleep() { h=$((h + 15)); }
            date() { echo "$h"; }
            trap '\''echo "$? $n"'\'' EXIT
            '"$(demarrer_tunnel_sh "$2")"
    }
    t "du premier coup"                    "0 1" "$(demarre 0 60)"
    t "au troisième essai"                 "0 3" "$(demarre 2 60)"
    t "jamais : renonce, et le dit"        "1 5" "$(demarre 99 60)"
    case "$(noms_du_tunnel_sh)$(demarrer_tunnel_sh 60)" in
        *\'*) echo "FAIL  une apostrophe dans une chaîne passée à SSH"; st=1 ;;
        *)    echo "PASS  aucune apostrophe dans les chaînes passées à SSH" ;;
    esac
    [ "$st" -eq 0 ] && echo "lib-tunnel : tous les cas passent."
    exit "$st"
fi
