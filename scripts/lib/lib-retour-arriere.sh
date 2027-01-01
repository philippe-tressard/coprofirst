#!/usr/bin/env bash
# =============================================================================
#  lib-retour-arriere.sh — La bascule de nuit : décider AVANT de couper, et
#  défaire quand elle échoue (module à sourcer par `bascule.sh`, #4468)
#
#  🔴 L'INCIDENT DU 01/01/2027. La phase 6 a échoué dans `run()`, et le retour
#  arrière ne s'est pas joué : douze minutes de coupure. Il était posé par
#  `trap 'rollback …' ERR`, qu'une fonction n'hérite pas sans `errtrace`. Ce
#  piège ne voit pas non plus une variable absente (`set -u`) ni un `exit`.
#
#  D'où la règle : le retour arrière se décide à la SORTIE du script, sur un
#  état — « une phase est ouverte, et rien ne l'a refermée ». Une
#  commande en échec, une variable absente, un signal : le piège EXIT les voit,
#  une seule fois, et jamais depuis un sous-shell. Il ne voit PAS un arrêt forcé
#  (`kill -9`), une coupure de courant, ni un SSH figé. 🔒 `scripts/ci/banc_bascule.py` joue le vrai script sur
#  deux nœuds simulés, une panne à la fois, et refuse un piège ERR qui décide.
#
#  L'appelant fournit `log`, `DRY_RUN`, `REPO`, `SELF`, `SELF_IP`, `PEER`,
#  `PEER_IP`, `SSH_CMD`, et charge lib-applicatifs, lib-promotion, lib-parite,
#  lib-sonde, lib-tunnel, lib-ssh-noeuds, lib-verrou et lib-alert.
# =============================================================================

#  PostgreSQL (DI-7b) : vrai dès que la réplique du pair est PROMUE. Une promotion
#  ne se défait pas ; le retour arrière doit alors ISOLER ce nouveau primaire
#  avant de relancer le primaire local — sinon, deux primaires.
PROMU=false
PHASE="0-pre-flight"
#  Que faire si le script sort maintenant ?
#    rien     rien n'a été coupé : on rend le verrou, et on le dit
#    defaire  le site est coupé : retour arrière
#    faite    le pair sert : on ne défait plus, mais la fin manque et cela se dit
#    finie    tout est fait ; seul reste le noyau, qui peut redémarrer ce nœud
SI_ON_SORT=rien

ouvrir_phase() { PHASE=$1; SI_ON_SORT=${2:-defaire}; }

#  À armer APRÈS `verrou_poser`, qui pose son propre piège EXIT : il n'y en a
#  qu'un par script, et celui-ci rend aussi le verrou. Un signal passe par lui.
surveiller_la_sortie() {
    trap 'sortie_de_bascule $?' EXIT
    trap 'exit 129' HUP
    trap 'exit 130' INT
    trap 'exit 143' TERM
}

sortie_de_bascule() {  # $1 = code de sortie du script
    trap - EXIT
    trap '' HUP INT TERM   # un retour arrière commencé va à son terme
    set +e
    case "$SI_ON_SORT" in
        defaire)
            if $DRY_RUN; then log "[DRY-RUN] échec en phase $PHASE — le retour arrière se jouerait ici."
            else retour_arriere "$PHASE"; fi
            verrou_liberer
            exit 1 ;;
        faite)
            if [ "$1" -ne 0 ]; then
                log "⚠️  ÉCHEC en phase $PHASE (code $1) : $PEER sert, mais la fin de la bascule manque."
                if ! $DRY_RUN; then
                    #  Ce nœud ne sert plus : qu'il ne se croie pas actif, son
                    #  auto-deploy relancerait l'ancien primaire.
                    echo "$PEER" > "$REPO/.active"
                    alerter_fin_manquante
                fi
            fi ;;
        finie) ;;
        *)  [ "$1" -eq 0 ] || log "Bascule arrêtée en phase $PHASE (code $1) — rien n'a été coupé, $SELF sert toujours." ;;
    esac
    verrou_liberer
}

# ── Décider avant de couper ──────────────────────────────────────────────────
#  Écrit « OUI », ou une raison de ne PAS couper. Ne fait que LIRE : jouée aussi en
#  `--dry-run`. Ce qui ne se lit pas est une raison, jamais un feu vert — et le
#  VIDE non plus : un sous-shell tué n'écrit rien. Seul « OUI » laisse couper.
raison_de_ne_pas_couper() {
    local role n v
    role=$(role_base_pair)
    [ "$role" = replique_ok ] \
        || { echo "la base de $PEER n'est pas une réplique qui reçoit le journal ($role)"; return 0; }
    #  Le site écrit encore : on attend la position lue maintenant, pas la dernière.
    attendre_rattrapage_pair 30 \
        || { echo "la réplique de $PEER ne rejoue pas le journal du primaire"; return 0; }
    #  Le pair, pour prendre la main ; CE nœud, pour que le retour arrière ait un tunnel.
    for n in "$PEER" "$SELF"; do
        if [ "$n" = "$PEER" ]; then v=$($SSH_CMD "$SSH_NOEUDS_COMPTE@$PEER_IP" "$(noms_du_tunnel_sh)" 2>/dev/null)
        else v=$(bash -c "$(noms_du_tunnel_sh)" 2>/dev/null); fi
        v=$(verdict_noms_du_tunnel "$v")
        case "$v" in
            OK) ;;
            INCONNU) echo "la résolution de noms de $n n'a pas pu être mesurée"; return 0 ;;
            *) echo "le tunnel de $n ne démarrerait pas : ${v#*:}"; return 0 ;;
        esac
    done
    echo OUI
}

#  Rend 0 si l'on peut couper. Une raison se relit une fois, 20 s plus tard : un
#  hoquet ne doit pas coûter une nuit de bascule, et attendre ne coupe rien.
peut_on_couper() {
    local raison
    raison=$(raison_de_ne_pas_couper)
    if [ "$raison" != OUI ]; then
        log "  ⚠ ${raison:-vérification sans réponse} — relu dans 20 s."
        sleep 20
        raison=$(raison_de_ne_pas_couper)
    fi
    raison=${raison:-vérification sans réponse}
    [ "$raison" != OUI ] || { log "  → $PEER peut prendre la main : réplique à jour, noms du tunnel résolus à temps sur les deux nœuds."; return 0; }
    log "⛔ Bascule annulée AVANT la coupure : $raison. Le site n'a pas été touché."
    $DRY_RUN || alert_if_not_in_cooldown \
        "[5Hostachy] ⚠️ Bascule annulée avant la coupure — $SELF reste actif" \
        "La bascule du $(date '+%d/%m/%Y à %H:%M') n'a pas eu lieu, et le site n'a pas été coupé.

Raison : $raison.

$SELF ($SELF_IP) sert toujours ; la bascule suivante se représentera demain.
Si la réplique de $PEER est en cause, sur $PEER :
  sudo bash /opt/5hostachy/scripts/exploitation/reconstruire-replique.sh        (simulation)
  sudo bash /opt/5hostachy/scripts/exploitation/reconstruire-replique.sh --oui
Si ce sont les noms, sur le nœud nommé :
  cat /etc/resolv.conf ; time getent ahosts ${NOMS_DU_TUNNEL%% *}"
    return 1
}

# ── Le retour arrière ────────────────────────────────────────────────────────
#  🔴 Le PAIR d'abord : son tunnel, son application, puis sa base si elle a été
#  promue. Le primaire local ne reprend qu'une fois le pair RELU sans primaire
#  (#2318) — jamais deux primaires. Un SSH qui hoquette se reprend : conclure
#  « illisible » sur un essai laisserait le site coupé pour rien.
#
#  « réplique » après l'arrêt d'une base promue veut dire que l'arrêt n'a PAS pris,
#  et qu'une promotion en retard peut encore aboutir. On insiste trois fois ; puis
#  on relance quand même ici, et `retirer_le_pair` relit : s'abstenir couperait le
#  site pour une simple réplique, quand la promotion a échoué net.
#
#  Ce qu'il dit, il l'a lu : « sert de nouveau » ne s'écrit que si ce nœud répond ET
#  que le pair, relu APRÈS la relance, n'a plus ni tunnel, ni application, ni primaire.
retour_arriere() {  # $1 = la phase en échec
    local phase=$1 base_locale role essai tunnel=non api=non
    log "⚠️  ÉCHEC en phase $phase — retour arrière en cours..."
    verrou_dater   # il dure jusqu'à huit minutes : le verrou, posé à la coupure, expirerait sous lui
    for essai in 1 2 3; do
        isoler_application_du_pair
        isoler_base_pair_si_promue   # `lib-promotion.sh` — jamais deux primaires
        role=$("$PROMU" && role_base_pair)
        base_locale=$(decider_base_au_rollback "$PROMU" "$role")
        if [ "$base_locale" = DEMARRER ]; then
            { ! "$PROMU" || [ "$role" = absente ]; } && break
            log "  ⚠ la base de $PEER tourne encore ($role) : son arrêt n'a pas pris (essai $essai sur 3)."
        else
            log "  ⚠ ${base_locale#ABSTENIR:} (essai $essai sur 3)."
        fi
        [ "$essai" -lt 3 ] && sleep 5
    done

    if [ "$base_locale" != DEMARRER ]; then
        #  Le primaire est chez le pair, ou on n'en sait rien. Ce nœud ne sert plus :
        #  il ne doit donc plus se croire actif — son auto-deploy relancerait la base
        #  derrière nous. Et son tunnel reste arrêté : il n'aurait rien à servir, et
        #  prendrait la moitié des visites si le pair, lui, sert.
        echo "$PEER" > "$REPO/.active"
        log "  ⛔ Base locale NON relancée : ${base_locale#ABSTENIR:}. SITE COUPÉ tant que $PEER ne sert pas ; .active de ce nœud → $PEER."
        alerter_site_coupe "$phase" "${base_locale#ABSTENIR:}" ""
        return
    fi

    cd "$REPO"
    #  La base, sans la recréer (c'est le primaire), PUIS l'application.
    # shellcheck disable=SC2086  # une liste de services, découpée exprès
    if demarrer_conteneurs --no-recreate "$SERVICE_BASE" && demarrer_conteneurs $SERVICES_APPLICATIFS; then
        log "  → Conteneurs locaux relancés (base, puis application)."
    else
        log "  ⚠ ÉCHEC relance conteneurs locaux — vérifier manuellement : cd /opt/5hostachy && docker compose up -d --no-recreate $SERVICE_BASE && docker compose up -d $SERVICES_APPLICATIFS"
    fi
    if bash -c "$(demarrer_tunnel_sh 120)" 2>/dev/null; then
        tunnel=oui; log "  → Tunnel de $SELF démarré."
    else
        log "  ⚠ Le tunnel de $SELF n'a pas démarré en 120 s — systemd le relance encore (systemctl status cloudflared)."
    fi
    retirer_le_pair 0   # tôt : une commande rompue a pu finir chez lui après l'isolement
    if attendre_200 "${ATTENTE_API_RETOUR:-90}" 2 http_code http://localhost/api/health 3 >/dev/null; then
        api=oui; log "  → L'API locale répond."
    else
        log "  ⚠ L'API locale ne répond pas — docker logs hostachy_api --tail 50."
    fi

    #  Le nœud répond : on SURVEILLE le pair avant de l'écrire, plus longtemps que la
    #  boucle de la phase 6 (90 s), qui peut survivre à son SSH. Il ne répond pas :
    #  le courriel d'abord, la surveillance ensuite. Le verrou couvre les deux.
    verrou_dater
    if [ "$tunnel" = oui ] && [ "$api" = oui ]; then retirer_le_pair 120; else retirer_le_pair 0; fi

    if [ "$tunnel" = oui ] && [ "$api" = oui ] && [ "$RESTE_CHEZ_LE_PAIR" = RIEN ]; then
        log "⚠️  BASCULE ANNULÉE (phase $phase) — $SELF reste actif."
        alert_if_not_in_cooldown \
            "[5Hostachy] ⚠️ Bascule ANNULÉE — phase $phase — $SELF reste actif" \
            "La bascule du $(date '+%d/%m/%Y à %H:%M') a échoué en phase : $phase
Le retour arrière s'est joué : $SELF sert de nouveau, et $PEER est relu à l'arrêt.
$(conseil_apres_retour)
Journal : ssh $SSH_NOEUDS_COMPTE@$SELF_IP 'tail -100 /var/log/hostachy-bascule.log'"
    elif [ "$tunnel" = oui ] && [ "$api" = oui ]; then
        log "⚠️  BASCULE ANNULÉE (phase $phase) — $SELF répond, mais $PEER n'est pas constaté à l'arrêt : $RESTE_CHEZ_LE_PAIR."
        alerter_pair_non_retire "$phase"
    else
        log "⚠️  BASCULE ANNULÉE (phase $phase) — $SELF reste l'actif, mais il ne sert PAS encore (tunnel démarré : $tunnel, API : $api)."
        alerter_site_coupe "$phase" "$SELF a repris la base, mais ne sert pas encore (tunnel démarré : $tunnel, API : $api) ; chez $PEER : $RESTE_CHEZ_LE_PAIR" "$(conseil_apres_retour)"
        retirer_le_pair 120
        [ "$RESTE_CHEZ_LE_PAIR" = RIEN ] || log "  ⚠ $PEER n'est pas constaté à l'arrêt : $RESTE_CHEZ_LE_PAIR."
    fi
}

#  PURE : ce qui tourne encore chez le pair, ou « RIEN ». Le non-lu se dit aussi.
#  $1 état de l'unité du tunnel · $2 conteneurs de l'application · $3 rôle de sa
#  base · $4 PROMU — sans promotion, sa réplique est à sa place.
reste_chez_le_pair() {
    local r=""
    case "${1:-}" in
        inactive|failed) ;;
        '') r="$r, tunnel non lu" ;;
        *)  r="$r, tunnel encore « $1 »" ;;
    esac
    case "${2:-}" in
        0) ;;
        ''|*[!0-9]*) r="$r, conteneurs non comptés" ;;
        *) r="$r, $2 conteneur(s) de l'application en marche" ;;
    esac
    case "${3:-}" in
        absente) ;;
        replique_ok|replique_ko)
            [ "${4:-false}" = true ] && r="$r, base encore en marche (réplique dont la promotion peut aboutir)" ;;
        primaire) r="$r, base PRIMAIRE en marche" ;;
        *) r="$r, base non lue" ;;
    esac
    r=${r#, }
    echo "${r:-RIEN}"
}

#  Relire le pair et arrêter ce qui y tourne, PENDANT $1 secondes : « RIEN » doit
#  tenir jusqu'à l'échéance, et c'est la DERNIÈRE lecture qui conclut. Un SSH rompu
#  laisse sa commande finir chez le pair, donc parfois après une lecture à vide.
#  0 : une lecture, et une reprise si elle trouve quelque chose.
#  Pose RESTE_CHEZ_LE_PAIR : « RIEN », ou ce qui reste.
RESTE_CHEZ_LE_PAIR="non relu"
retirer_le_pair() {
    local fin lu reprises=0
    fin=$(( $(date +%s) + $1 ))
    while :; do
        lu=$($SSH_CMD "$SSH_NOEUDS_COMPTE@$PEER_IP" "echo \"tunnel \$(systemctl is-active cloudflared 2>/dev/null)\"; $COMPTER_APPLICATIFS" 2>/dev/null)
        RESTE_CHEZ_LE_PAIR=$(reste_chez_le_pair \
            "$(sed -n 's/^tunnel //p' <<< "$lu")" "$(grep -v '^tunnel' <<< "$lu")" "$(role_base_pair)" "$PROMU")
        RESTE_CHEZ_LE_PAIR=${RESTE_CHEZ_LE_PAIR:-"non relu"}
        if [ "$RESTE_CHEZ_LE_PAIR" = RIEN ]; then
            [ "$(date +%s)" -ge "$fin" ] && return 0
        else
            [ "$reprises" -gt 0 ] && [ "$(date +%s)" -ge "$fin" ] && return 1
            log "  ⚠ $PEER, relu : $RESTE_CHEZ_LE_PAIR — nouvel arrêt."
            isoler_application_du_pair
            isoler_base_pair_si_promue
            reprises=$((reprises + 1))
        fi
        sleep 10
    done
}

#  L'application et le tunnel du pair, puis son `.env` s'il avait pris le rôle
#  actif (phase 5) : un standby resté sur l'origine publique est un écart de rôle.
isoler_application_du_pair() {
    #  Chaque geste compte : par `;`, seul le code du dernier était rendu.
    local sh="cd /opt/5hostachy || exit 1; rc=0; sudo -n systemctl stop cloudflared 2>/dev/null || rc=1; docker compose stop $SERVICES_APPLICATIFS 2>/dev/null || rc=1"
    "$PROMU" && sh="$sh; { . scripts/lib/lib-env-role.sh && env_role_appliquer .env standby $PEER_IP; } || rc=1"
    sh="$sh; exit \$rc"
    if $SSH_CMD "$SSH_NOEUDS_COMPTE@$PEER_IP" "$sh" 2>/dev/null; then
        log "  → $PEER : tunnel et application arrêtés."
    else
        log "  ⚠ $PEER : arrêt du tunnel et de l'application NON confirmé."
    fi
}

#  Une base promue puis isolée ne se relance pas : la redondance manque, et la
#  prochaine bascule s'annulera tant qu'elle manque. Le geste se donne — selon ce
#  qui a été RELU : « arrêtée » ne se dit pas d'une base encore en marche, ou non lue.
conseil_apres_retour() {
    "$PROMU" || return 0
    case "$RESTE_CHEZ_LE_PAIR" in *base*|"non relu")
        printf '%s\n' "" \
            "⚠ La base de $PEER, dont la promotion a été demandée, n'est PAS constatée à l'arrêt." \
            "L'arrêter d'abord, le vérifier par « docker ps » sur $PEER, et SEULEMENT ensuite y refaire la réplique :" \
            "  sudo bash /opt/5hostachy/scripts/exploitation/reconstruire-replique.sh --oui" \
            "Jamais de « docker compose up » sur $PEER : ce serait un second primaire." ""
        return 0 ;;
    esac
    printf '%s\n' "" \
        "⚠ $PEER n'a plus de réplique : sa base, promue puis isolée, est arrêtée. À refaire, sur $PEER :" \
        "  sudo bash /opt/5hostachy/scripts/exploitation/reconstruire-replique.sh --oui" \
        "Jamais de « docker compose up » sur $PEER : ce serait un second primaire." ""
}

alerter_pair_non_retire() {  # $1 = phase
    alert_if_not_in_cooldown \
        "[5Hostachy] ⚠️ Bascule ANNULÉE — phase $1 — $PEER n'est pas constaté à l'arrêt" \
        "La bascule du $(date '+%d/%m/%Y à %H:%M') a échoué en phase : $1
Le retour arrière s'est joué et $SELF ($SELF_IP) répond, mais $PEER ($PEER_IP) n'est pas constaté à l'arrêt : $RESTE_CHEZ_LE_PAIR.

Un tunnel resté actif chez lui prend une partie des visites ; une base primaire y ferait un second primaire. À arrêter sur $PEER :
  sudo systemctl stop cloudflared
  cd /opt/5hostachy && docker compose stop $SERVICES_APPLICATIFS$("$PROMU" && echo " $SERVICE_BASE")
$(conseil_apres_retour)
Journal : ssh $SSH_NOEUDS_COMPTE@$SELF_IP 'tail -100 /var/log/hostachy-bascule.log'"
}

alerter_site_coupe() {  # $1 = phase · $2 = raison · $3 = conseil, ou rien
    alert_if_not_in_cooldown \
        "[5Hostachy] ❌ SITE COUPÉ après une bascule en échec — phase $1" \
        "La bascule du $(date '+%d/%m/%Y à %H:%M') a échoué en phase : $1
SITE COUPÉ au moment de ce message : $2.

Regarder d'abord QUI porte le primaire, sur chaque nœud ($SELF $SELF_IP, $PEER $PEER_IP) :
  docker ps ; cat /opt/5hostachy/.active ; systemctl is-active cloudflared
Si la base de $SELF est arrêtée, ne la relancer QU'APRÈS avoir arrêté celle de $PEER :
  sur $PEER : cd /opt/5hostachy && docker compose stop $SERVICES_APPLICATIFS $SERVICE_BASE
  sur $SELF : cd /opt/5hostachy && echo $SELF > .active && docker compose up -d --no-recreate $SERVICE_BASE && docker compose up -d $SERVICES_APPLICATIFS && sudo systemctl start cloudflared
$3
Journal : ssh $SSH_NOEUDS_COMPTE@$SELF_IP 'tail -100 /var/log/hostachy-bascule.log'"
}

alerter_fin_manquante() {
    alert_if_not_in_cooldown \
        "[5Hostachy] ⚠️ Bascule faite, mais sa fin a échoué — $PEER sert" \
        "La bascule du $(date '+%d/%m/%Y à %H:%M') a mis $PEER en service, puis s'est arrêtée en phase : $PHASE

À vérifier sur les DEUX nœuds : .active doit valoir $PEER.
  sur $PEER : sudo systemctl enable cloudflared
  sur $SELF : sudo systemctl disable cloudflared
  sur $SELF : sudo bash /opt/5hostachy/scripts/exploitation/reconstruire-replique.sh --oui
Journal : ssh $SSH_NOEUDS_COMPTE@$SELF_IP 'tail -100 /var/log/hostachy-bascule.log'"
}
