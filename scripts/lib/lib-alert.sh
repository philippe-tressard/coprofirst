#!/bin/bash
# =============================================================================
#  lib-alert.sh — Envoi d'alertes e-mail avec cooldown (module à sourcer)
#
#  POURQUOI ce module existe (incident du 26/07/2026) :
#    `check-reliability.sh` (cron */15) a détecté l'incohérence de `.active`
#    NEUF FOIS d'affilée — `[FAIL] .active divergent — rpi2='rpi2' vs rpi1='rpi1'`
#    de 06:53 à 09:28 — pendant que le failover était neutralisé et le site HS
#    ~50 min. Personne ne l'a su : le cron redirige toute la sortie vers
#    /var/log/hostachy-reliability.log, donc `MAILTO` ne reçoit rien, et le script
#    n'avait aucun canal d'alerte propre. La détection marchait ; c'est la
#    NOTIFICATION qui manquait.
#
#  Le mécanisme SMTP était écrit en dur dans health-watch.sh. Il est factorisé ici
#  pour que tout script d'infra puisse alerter sans le recopier (règle de
#  non-duplication du projet).
#
#  🔴 UN CINQUIÈME APPELANT MANQUAIT, ET C'ÉTAIT LE PLUS EXPOSÉ (30/08/2026).
#  `bascule.sh` a gardé son propre `smtplib` jusqu'à cette date — trente lignes
#  écrites une seconde fois, alors que ce module dit depuis sa création qu'il
#  existe pour cela. Il était le seul des cinq à ne pas l'employer.
#
#  ⚠️ Ce n'était pas qu'une duplication, et c'est ce qui a décidé de la
#  corriger : son envoi passait par `docker exec hostachy_api python3`, donc par
#  un conteneur que la bascule VENAIT D'ARRÊTER en phase 2. Le rollback le
#  relance avant d'alerter — mais si cette relance échoue, c'est-à-dire dans le
#  seul cas où l'alerte compte vraiment, elle ne partait pas : le script se
#  contentait d'un `(email non envoyé — conteneur API indisponible)` dans un
#  journal que personne ne lit à 02:00.
#
#  Un canal qui emprunte ce qui est en panne ne peut pas signaler cette panne
#  (`standards/07` §2) — c'est la limite déjà nommée ci-dessous pour le réseau,
#  et elle valait ici pour le conteneur. Ce module, lui, envoie depuis l'HÔTE en
#  lisant `.env` : il ne dépend d'aucun conteneur.
#
#  Usage :
#    source /opt/5hostachy/scripts/lib/lib-alert.sh
#    ALERT_COOLDOWN_FILE=/tmp/mon-script-cooldown   # défaut : par nom de script
#    ALERT_COOLDOWN_SECONDS=3600                    # défaut : 1800 (30 min)
#    alert_if_not_in_cooldown "sujet" "corps"
#    cloturer_alerte "sujet" "corps"                # la panne est finie : toujours envoyé
#
#  Le cooldown évite le spam quand une panne dure (à */15, un FAIL persistant
#  produirait 96 e-mails par jour).
#
#  ⚠ Limite connue : canal UNIQUE (SMTP). Il tombe avec le réseau, donc
#  précisément quand on en a besoin — le 26/07, health-watch a loggué
#  « Email KO: [Errno 101] Network is unreachable ». Un second canal
#  (WhatsApp via le bridge, ou heartbeat sortant) reste à ajouter.
# =============================================================================

ALERT_EMAIL="${ALERT_EMAIL:-ptressard@icloud.com}"
ALERT_REPO="${ALERT_REPO:-/opt/5hostachy}"
ALERT_COOLDOWN_SECONDS="${ALERT_COOLDOWN_SECONDS:-1800}"
ALERT_COOLDOWN_FILE="${ALERT_COOLDOWN_FILE:-/tmp/alert-cooldown-$(basename "${0%.sh}")}"
#  L'envoi ENTIER, au plus. Le délai de `smtplib` vaut par échange, et ne couvre pas la
#  résolution des noms. 90 s : une recherche à 5 s, deux ou trois fois, n'empêche pas l'envoi.
ALERT_DELAI_S="${ALERT_DELAI_S:-90}"

# Journalisation : réutilise le log() du script appelant s'il en définit un.
if ! declare -f log >/dev/null 2>&1; then
    log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }
fi

alert_send_email() {
    local subject="$1" body="$2"

    local server port username password from
    server=$(grep -E '^MAIL_SERVER='   "$ALERT_REPO/.env" | cut -d= -f2- | tr -d '"')
    port=$(grep -E '^MAIL_PORT='       "$ALERT_REPO/.env" | cut -d= -f2- | tr -d '"')
    username=$(grep -E '^MAIL_USERNAME=' "$ALERT_REPO/.env" | cut -d= -f2- | tr -d '"')
    password=$(grep -E '^MAIL_PASSWORD=' "$ALERT_REPO/.env" | cut -d= -f2- | tr -d '"')
    from=$(grep -E '^MAIL_FROM='       "$ALERT_REPO/.env" | cut -d= -f2- | tr -d '"')

    if [ -z "$server" ] || [ -z "$username" ]; then
        log "  ⚠ Alerte non envoyée : SMTP non configuré dans $ALERT_REPO/.env."
        return 1
    fi

    timeout "$ALERT_DELAI_S" python3 - "$subject" "$body" "$server" "$port" "$username" "$password" "$from" "$ALERT_EMAIL" <<'PYEOF'
import sys, smtplib
from email.mime.text import MIMEText
subject, body, server, port, user, password, from_addr, to_addr = sys.argv[1:]
msg = MIMEText(body)
msg['Subject'] = subject
msg['From'] = from_addr
msg['To'] = to_addr
try:
    # Par échange ; la borne de l'envoi entier est celle de l'appel (ALERT_DELAI_S).
    s = smtplib.SMTP(server, int(port), timeout=30)
    s.starttls()
    s.login(user, password)
    s.sendmail(from_addr, [to_addr], msg.as_string())
    s.quit()
    print("Email envoyé.")
except Exception as e:
    print(f"Email KO: {e}")
    raise SystemExit(1)
PYEOF
}

alert_if_not_in_cooldown() {
    local subject="$1" body="$2"
    local now last elapsed
    now=$(date +%s)

    if [ -f "$ALERT_COOLDOWN_FILE" ]; then
        last=$(cat "$ALERT_COOLDOWN_FILE" 2>/dev/null || echo 0)
        elapsed=$(( now - ${last:-0} ))
        if [ "$elapsed" -lt "$ALERT_COOLDOWN_SECONDS" ]; then
            log "  Alerte en cooldown (envoyée il y a ${elapsed}s / ${ALERT_COOLDOWN_SECONDS}s) — non renvoyée."
            return 0
        fi
    fi

    if alert_send_email "$subject" "$body"; then
        echo "$now" > "$ALERT_COOLDOWN_FILE"
        log "  Alerte envoyée à $ALERT_EMAIL."
    else
        # Pas de mise à jour du cooldown : on retentera au prochain passage.
        log "  ⚠ Échec d'envoi de l'alerte — nouvelle tentative au prochain cycle."
    fi
}

#  CLORE une alerte : la panne est finie, et il reste peut-être un geste. Le délai
#  de silence tait les répétitions d'une panne qui dure ; sa fin n'en est pas une.
#  Le 01/01/2027, la reprise, dix minutes après l'alerte, est restée dans le journal :
#  le dernier courriel reçu disait « site HS », et personne ne savait qu'une base
#  était à reconstruire.
#    • Trois essais, `CLOTURE_PAUSE_S` entre deux : rien ici ne la redira. Une annonce
#      gardée sur disque (`dire_annonce_due`), si : `CLOTURE_ESSAIS=1` lui suffit.
#    • Partie, elle efface la marque de silence : la panne SUIVANTE est une autre
#      panne. Pas partie, la marque reste.
cloturer_alerte() {
    local subject="$1" body="$2" essai essais=${CLOTURE_ESSAIS:-3}
    for ((essai = 1; essai <= essais; essai++)); do
        [ "$essai" -eq 1 ] || sleep "${CLOTURE_PAUSE_S:-20}"
        if alert_send_email "$subject" "$body"; then
            rm -f "$ALERT_COOLDOWN_FILE"
            log "  Fin d'alerte envoyée à $ALERT_EMAIL."
            return 0
        fi
    done
    log "  ⚠ Fin d'alerte NON envoyée après $essais essai(s) — son texte est à relire ici :"
    log "$body"
    return 1
}

#  Une annonce DUE survit au passage qui la doit : gardée sur disque, dite quand le fait
#  est constaté, effacée une fois partie. En mémoire aussi : un disque en lecture seule
#  ne doit pas taire la reprise.
#    • Du disque, elle se RETIRE avant l'envoi (`.envoi`) et se remet s'il échoue : ce qui
#      ne peut pas s'effacer repartirait à chaque passage, sans limite. Un `.envoi` qui
#      reste est un envoi interrompu : il se reprend.
#    • De la mémoire, dans le passage qui la doit, elle part toujours.
ANNONCE_DUE=${ANNONCE_DUE:-/var/lib/hostachy/reprise-a-annoncer}
retenir_annonce() {  # sujet · corps
    ANNONCE_SUJET=$1 ANNONCE_CORPS=$2
    { mkdir -p "${ANNONCE_DUE%/*}" && printf '%s\n' "$1" "$2" > "$ANNONCE_DUE.tmp" \
        && mv -f "$ANNONCE_DUE.tmp" "$ANNONCE_DUE"; } 2>/dev/null \
        || log "  ⚠ Annonce non gardée sur disque ($ANNONCE_DUE) : elle ne survivra pas à ce passage."
}
oublier_annonce() { rm -f "$ANNONCE_DUE" "$ANNONCE_DUE.envoi"; }
dire_annonce_due() {
    local envoi="$ANNONCE_DUE.envoi" retiree=oui
    [ -s "$ANNONCE_DUE" ] || [ -s "$envoi" ] || [ -n "${ANNONCE_SUJET:-}" ] || return 0
    [ -s "$ANNONCE_DUE" ] || mv -f "$envoi" "$ANNONCE_DUE" 2>/dev/null
    mv -f "$ANNONCE_DUE" "$envoi" 2>/dev/null || retiree=non
    if [ -z "${ANNONCE_SUJET:-}" ]; then
        [ "$retiree" = oui ] || { log "  ⚠ Annonce due NON envoyée : $ANNONCE_DUE ne peut pas être retirée, elle repartirait à chaque passage."; return 1; }
        ANNONCE_SUJET=$(head -n 1 "$envoi"); ANNONCE_CORPS=$(tail -n +2 "$envoi")
    fi
    if cloturer_alerte "$ANNONCE_SUJET" "$ANNONCE_CORPS"; then oublier_annonce; ANNONCE_SUJET=""
    else mv -f "$envoi" "$ANNONCE_DUE" 2>/dev/null; return 1; fi
}
