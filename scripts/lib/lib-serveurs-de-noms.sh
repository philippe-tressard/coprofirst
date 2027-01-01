#!/bin/bash
# =============================================================================
#  lib-serveurs-de-noms.sh — C41 : chaque serveur de noms configuré répond-il, et
#  en combien de temps ? (module à sourcer, #4468)
#
#  Le 01/01/2027, le premier serveur de noms des nœuds s'est tu : chaque recherche
#  attendait 5 s avant de passer au suivant, et le tunnel du secours dépassait la
#  limite de démarrage de son unité. Ni la bascule ni le failover n'aboutissaient.
#  Rien ne l'avait dit : le site répondait, et la sonde de health-watch écrivait le
#  temps de résolution dans un journal que personne ne lit.
#
#  LA MESURE, SUR CHAQUE NŒUD : une question DNS posée à CHAQUE adresse de
#  `/etc/resolv.conf`, une par une — `getent` ne dirait que la somme. « Répond »
#  veut dire une réponse UTILISABLE : un serveur qui refuse (REFUSED) répond vite
#  et ne sert à rien ; l'après-midi du même jour, le premier faisait cela. En
#  parallèle, 3 s par essai, deux essais : 8 s au pire, quel que soit le nombre.
#  Par `python3`, que l'envoi des alertes exige déjà (`lib-alert.sh`) ; `dig` n'est
#  pas installé d'office. Le nom demandé est le premier du tunnel.
#
#  LE VERDICT :
#    • aucun des serveurs consultés ne répond → FAIL : plus rien ne se résout ;
#    • l'un d'eux est muet, refuse ou traîne → WARN, et le constat dit si un tunnel
#      démarrerait encore ici (`verdict_noms_du_tunnel`, la règle que la bascule
#      applique avant de couper). WARN et non FAIL : ces serveurs, annoncés par la
#      box, ont des ratés d'une minute plusieurs fois par jour (relevé du 20/10/2026) ;
#      un FAIL écrirait un courriel par raté. La bascule, elle, refuse de couper ;
#    • la glibc et cloudflared ne lisent que les TROIS premiers : le reste est
#      compté comme ignoré, jamais jugé ;
#    • rien de mesuré, aucun serveur écrit, ou un résolveur local qui cache les
#      vrais (127.…) → INCONNU, en WARN, jamais OK.
#
#  SOURCÉ (mode 100644) par `lib-collecte.sh` (`collecte_serveurs_de_noms`, repris
#  dans COLLECT) ; `serveurs_de_noms_verdicts` est appelé par `lib-conformite.sh`.
#  ⚠️ Il emploie `ok`, `warn`, `fail`, `$SELF`, `$PEER`, `$PEER_OK` et les champs
#  S_*/P_* de son appelant.
#  Autotest : bash scripts/lib/lib-serveurs-de-noms.sh --selftest
# =============================================================================

# shellcheck source=lib-tunnel.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib-tunnel.sh"   # NOMS_DU_TUNNEL, verdict_noms_du_tunnel

#: Ce que la glibc et le résolveur de Go lisent de la liste.
NOMS_SERVEURS_LUS=3
#: Ce qu'un serveur muet coûte à chaque recherche avant le suivant (glibc et Go, sans
#: `options timeout:`), et au-delà de quoi un serveur qui répond est dit lent.
NOMS_ATTENTE_MS=5000
NOMS_LENT_MS=1000

# ── La collecte, exécutée sur CHAQUE nœud (reprise par COLLECT) ──────────────
#  Fragment entre guillemets SIMPLES : AUCUNE apostrophe. Deux champs :
#    dns_serveurs  « <adresse>,<ok|muet|injoignable|refus-N|vide>,<ms> » par serveur, dans
#                  l'ordre du fichier, séparés par des espaces ; « aucun » si le
#                  fichier n'en porte pas ; VIDE si rien n'a pu être mesuré
#    dns_limite    la limite de démarrage de l'unité du tunnel, selon systemd
#  $1 le fichier à lire (l'autotest en donne un autre) · $2 le port.
collecte_serveurs_de_noms() {
    printf '%s' '
echo "dns_serveurs=$(timeout 20 python3 - "'"${1:-/etc/resolv.conf}"'" '"${2:-53}"' "'"${NOMS_DU_TUNNEL%% *}"'" 2>/dev/null <<"FIN_PYTHON"
import os, socket, sys, time
from concurrent.futures import ThreadPoolExecutor
fichier, port, nom = sys.argv[1], int(sys.argv[2]), sys.argv[3]
lus = [l.split() for l in open(fichier, encoding="utf-8", errors="replace")]
serveurs = [m[1] for m in lus if len(m) > 1 and m[0] == "nameserver"]
def demander(adresse):
    jeton = os.urandom(2)
    question = b"".join(bytes([len(p)]) + p.encode() for p in nom.split(".")) + b"\0\0\1\0\1"
    famille, genre, _p, _c, ou = socket.getaddrinfo(adresse, port, type=socket.SOCK_DGRAM)[0]
    debut = time.monotonic()
    duree = lambda: int((time.monotonic() - debut) * 1000)
    try:
        with socket.socket(famille, genre) as s:
            s.settimeout(3)
            s.connect(ou)
            s.send(jeton + b"\1\0\0\1\0\0\0\0\0\0" + question)
            r = s.recv(4096)
            while r[:2] != jeton:
                r = s.recv(4096)
    except TimeoutError:
        return "muet", duree()
    except OSError:  # port fermé, aucune route : connu aussitôt, sans attente
        return "injoignable", duree()
    code = r[3] & 15
    if code:
        return "refus-%d" % code, duree()
    return ("ok" if r[6:8] != b"\0\0" else "vide"), duree()
def juger(adresse):
    issue, ms = demander(adresse)
    if issue != "ok":
        time.sleep(1)
        issue, ms = demander(adresse)
    return "%s,%s,%d" % (adresse, issue, ms)
with ThreadPoolExecutor(8) as file:
    print(" ".join(file.map(juger, serveurs)) or "aucun")
FIN_PYTHON
)"
echo "dns_limite=$(systemctl show cloudflared -p TimeoutStartUSec --value 2>/dev/null)"
'
}

# ── Décision PURE ────────────────────────────────────────────────────────────
#  $1 dns_serveurs · $2 dns_limite → une ligne :
#    OK:<les serveurs et leur temps> | DEGRADE:<ce qui ne va pas>|<oui|non> — un
#    tunnel démarrerait-il ? | AUCUN:<idem> | INCONNU:<raison>
verdict_serveurs_de_noms() {
    local mot adresse issue ms n=0 cout=0 repond=non bons="" maux="" ignores="" demarre=oui
    case "${1:-}" in
        "")    echo "INCONNU:rien n'a pu être mesuré"; return ;;
        aucun) echo "INCONNU:aucun serveur de noms dans /etc/resolv.conf"; return ;;
    esac
    for mot in $1; do
        n=$((n + 1)); [ "$n" -le "$NOMS_SERVEURS_LUS" ] || break
        IFS=, read -r adresse issue ms <<< "$mot"
        case "$adresse" in 127.*|::1) echo "INCONNU:résolveur local ($adresse), les vrais serveurs ne se voient pas d'ici"; return ;; esac
        case "$ms" in ''|*[!0-9]*) echo "INCONNU:mesure illisible ($mot)"; return ;; esac
        case "$issue" in
            ok) [ "$repond" = oui ] || cout=$((cout + ms)); repond=oui
                bons+="${bons:+, }$adresse en $ms ms"
                [ "$ms" -lt "$NOMS_LENT_MS" ] || maux+="${maux:+ ; }le n° $n ($adresse) met $ms ms à répondre" ;;
            muet) [ "$repond" = oui ] || cout=$((cout + NOMS_ATTENTE_MS))
                maux+="${maux:+ ; }le n° $n ($adresse) ne répond pas" ;;
            injoignable) [ "$repond" = oui ] || cout=$((cout + ms))
                maux+="${maux:+ ; }le n° $n ($adresse) est injoignable" ;;
            refus-*|vide) [ "$repond" = oui ] || cout=$((cout + ms))
                maux+="${maux:+ ; }le n° $n ($adresse) répond sans résoudre ($issue)" ;;
            *) echo "INCONNU:mesure illisible ($mot)"; return ;;
        esac
    done
    n=$(wc -w <<< "$1")
    [ "$n" -le "$NOMS_SERVEURS_LUS" ] || ignores=" ($((n - NOMS_SERVEURS_LUS)) de plus dans la liste, que rien ne lit)"
    [ "$repond" = oui ] || { echo "AUCUN:$maux$ignores"; return; }
    [ -n "$maux" ] || { echo "OK:$bons$ignores"; return; }
    [ "$(verdict_noms_du_tunnel "noms ok $cout ${2:-}")" = OK ] || demarre=non
    echo "DEGRADE:$maux$ignores|$demarre"
}

# ── C41, par nœud ────────────────────────────────────────────────────────────
serveurs_de_noms_verdicts() {
    local n p v s l suite
    for n in "$SELF" "$PEER"; do
        if [ "$n" = "$SELF" ]; then p=S; else [ "$PEER_OK" -eq 0 ] || continue; p=P; fi
        eval "s=\${${p}_dns_serveurs:-} l=\${${p}_dns_limite:-}"
        v=$(verdict_serveurs_de_noms "$s" "$l")
        case "$v" in
            OK:*)      ok   "Serveurs de noms de $n : ${v#OK:}" ;;
            AUCUN:*)   fail "Serveurs de noms de $n : AUCUN ne résout — ${v#AUCUN:}. Ni le tunnel ni le courriel ne peuvent y démarrer ou partir : liste annoncée par la box, lire cat /etc/resolv.conf" ;;
            DEGRADE:*) v=${v#DEGRADE:}
                       suite="une bascule reste possible"
                       [ "${v##*|}" = oui ] || suite="un tunnel n'y démarrerait PAS dans la limite de son unité : ni bascule ni failover vers ce nœud tant que cela dure"
                       warn "Serveurs de noms de $n : ${v%|*} — $suite. Liste annoncée par la box (réglage DHCP), pas par le dépôt : cat /etc/resolv.conf" ;;
            *)         warn "Serveurs de noms de $n INCONNUS : ${v#INCONNU:} — ni vert ni rouge" ;;
        esac
    done
}

# ── Auto-test (job CI `test-scripts`) ─────────────────────────────────────────
if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
    # shellcheck source=lib-autotest.sh
    . "$(dirname "${BASH_SOURCE[0]}")/lib-autotest.sh"
    st=0
    t() { autotest_egal "$1" "$2" "$3" || st=1; }
    v() { verdict_serveurs_de_noms "$1" "${2:-15s}"; }
    echo "== la décision =="
    t "trois serveurs qui répondent" "OK:192.0.2.1 en 12 ms, 192.0.2.2 en 9 ms, 192.0.2.3 en 1 ms" "$(v "192.0.2.1,ok,12 192.0.2.2,ok,9 192.0.2.3,ok,1")"
    t "01/01/2027 : le premier se tait, un tunnel ne démarrerait pas" \
        "DEGRADE:le n° 1 (192.0.2.1) ne répond pas|non" "$(v "192.0.2.1,muet,3001 192.0.2.2,ok,9")"
    t "… mais il démarrerait si son unité laissait 90 s" \
        "DEGRADE:le n° 1 (192.0.2.1) ne répond pas|oui" "$(v "192.0.2.1,muet,3001 192.0.2.2,ok,9" "1min 30s")"
    t "l'après-midi du même jour : le premier refuse, vite — jamais un vert" \
        "DEGRADE:le n° 1 (192.0.2.1) répond sans résoudre (refus-5)|oui" "$(v "192.0.2.1,refus-5,4 192.0.2.2,ok,9")"
    t "le deuxième se tait : il ne ralentit rien tant que le premier répond" \
        "DEGRADE:le n° 2 (192.0.2.2) ne répond pas|oui" "$(v "192.0.2.1,ok,12 192.0.2.2,muet,3001")"
    t "le premier est injoignable, su aussitôt : aucune attente, un tunnel démarrerait" \
        "DEGRADE:le n° 1 (192.0.2.1) est injoignable|oui" "$(v "192.0.2.1,injoignable,0 192.0.2.2,ok,9")"
    t "un serveur qui traîne" "DEGRADE:le n° 1 (192.0.2.1) met 2500 ms à répondre|non" "$(v "192.0.2.1,ok,2500")"
    t "réponse vide : pas résolu" "AUCUN:le n° 1 (192.0.2.1) répond sans résoudre (vide)" "$(v "192.0.2.1,vide,8")"
    t "aucun ne répond" "AUCUN:le n° 1 (192.0.2.1) ne répond pas ; le n° 2 (192.0.2.2) ne répond pas" "$(v "192.0.2.1,muet,3001 192.0.2.2,muet,3001")"
    t "le quatrième n'est lu par personne : ni vert, ni rouge" "AUCUN" \
        "$(v "192.0.2.1,muet,1 192.0.2.2,muet,1 192.0.2.3,muet,1 192.0.2.4,ok,1" | cut -d: -f1)"
    t "… et il est compté" "OK:192.0.2.1 en 1 ms, 192.0.2.2 en 1 ms, 192.0.2.3 en 1 ms (1 de plus dans la liste, que rien ne lit)" \
        "$(v "192.0.2.1,ok,1 192.0.2.2,ok,1 192.0.2.3,ok,1 192.0.2.4,ok,1")"
    t "rien de mesuré"           INCONNU "$(v "" | cut -d: -f1)"
    t "fichier sans serveur"     INCONNU "$(v aucun | cut -d: -f1)"
    t "résolveur local"          INCONNU "$(v "127.0.0.53,ok,1" | cut -d: -f1)"
    t "issue inattendue"         INCONNU "$(v "192.0.2.1,?,1" | cut -d: -f1)"
    t "durée illisible"          INCONNU "$(v "192.0.2.1,ok," | cut -d: -f1)"

    echo "== la collecte : le VRAI fragment, sur des serveurs de ce poste =="
    d=$(mktemp -d)
    #  Un serveur par adresse de boucle locale, même port : il répond, refuse, rend une
    #  réponse vide, ou se tait selon son rang dans la liste.
    cat > "$d/serveur.py" <<'PY'
import socket, sys, threading
PORT = 0
def servir(s, mode):
    while True:
        q, ou = s.recvfrom(512)
        if mode == "muet":
            continue
        code = 5 if mode == "refus" else 0
        n = 1 if mode == "ok" else 0
        s.sendto(q[:2] + bytes([0x81, 0x80 | code]) + b"\0\1" + bytes([0, n]) + b"\0\0\0\0" + q[12:], ou)
prises = []
for famille, adresse, mode in ((socket.AF_INET, "127.0.0.1", sys.argv[1]), (socket.AF_INET6, "::1", sys.argv[2])):
    s = socket.socket(famille, socket.SOCK_DGRAM)
    s.bind((adresse, PORT))
    PORT = s.getsockname()[1]
    prises.append((s, mode))
for p in prises:
    threading.Thread(target=servir, args=p, daemon=True).start()
print(PORT, flush=True)
threading.Event().wait()
PY
    printf 'search exemple.test\n# nameserver 192.0.2.9\nnameserver 127.0.0.1\nnameserver ::1\noptions edns0\n' > "$d/resolv"
    timeout() { shift; "$@"; }; systemctl() { echo 15s; }; export -f timeout systemctl
    releve() {  # $1 et $2 : ce que font le premier et le second serveur
        local port pid r
        python3 "$d/serveur.py" "$1" "$2" > "$d/port" & pid=$!
        for _ in $(seq 50); do [ -s "$d/port" ] && break; sleep 0.1; done
        port=$(cat "$d/port")
        r=$(bash -c "$(collecte_serveurs_de_noms "$d/resolv" "$port")" | sed -nE 's/^dns_serveurs=//p' | sed -E 's/,[0-9]+( |$)/\1/g')
        kill "$pid"; wait "$pid" 2>/dev/null; rm -f "$d/port"
        printf '%s' "$r"
    }
    t "l'un répond, l'autre refuse"       "127.0.0.1,ok ::1,refus-5" "$(releve ok refus)"
    t "l'un se tait, l'autre répond vide" "127.0.0.1,muet ::1,vide"  "$(releve muet vide)"
    printf 'nameserver 127.0.0.1\n' > "$d/resolv"
    t "port fermé : injoignable, jamais muet" "127.0.0.1,injoignable" \
        "$(bash -c "$(collecte_serveurs_de_noms "$d/resolv" 1)" | sed -nE 's/^dns_serveurs=(.*),[0-9]+$/\1/p')"
    echo "nameserver" > "$d/resolv"
    t "aucun serveur écrit"  "aucun" "$(bash -c "$(collecte_serveurs_de_noms "$d/resolv")" | sed -n 's/^dns_serveurs=//p')"
    t "fichier absent : champ VIDE, jamais « aucun »" "" "$(bash -c "$(collecte_serveurs_de_noms "$d/absent")" | sed -n 's/^dns_serveurs=//p')"
    t "la limite de l'unité" "15s" "$(bash -c "$(collecte_serveurs_de_noms "$d/absent")" | sed -n 's/^dns_limite=//p')"
    unset -f timeout systemctl
    rm -rf "$d"
    t "aucune apostrophe dans le fragment (il vit entre guillemets simples)" 0 "$(collecte_serveurs_de_noms | grep -c "'")"

    echo "== les constats =="
    ok() { echo "OK $*"; }; warn() { echo "WARN $*"; }; fail() { echo "FAIL $*"; }
    SELF=rpi1 PEER=rpi2 PEER_OK=0 S_dns_limite=15s P_dns_limite=15s
    compte() { grep -c "$1" <<< "$sortie"; }
    S_dns_serveurs="192.0.2.1,ok,12" P_dns_serveurs="192.0.2.1,muet,3001 192.0.2.2,ok,9"
    sortie=$(serveurs_de_noms_verdicts)
    t "ce nœud vert, le pair en WARN qui dit « ni bascule ni failover »" "1|1" \
        "$(compte '^OK Serveurs de noms de rpi1 ')|$(compte '^WARN Serveurs de noms de rpi2 .*ni bascule ni failover')"
    S_dns_serveurs="192.0.2.1,muet,3001" P_dns_serveurs=""
    sortie=$(serveurs_de_noms_verdicts)
    t "aucun ne résout → FAIL ; rien de mesuré chez le pair → WARN, jamais OK" "1|1|0" \
        "$(compte '^FAIL Serveurs de noms de rpi1 : AUCUN')|$(compte '^WARN Serveurs de noms de rpi2 INCONNUS')|$(compte '^OK')"
    PEER_OK=1
    sortie=$(serveurs_de_noms_verdicts)
    t "pair injoignable → rien dit sur lui" 0 "$(compte rpi2)"
    unset -f ok warn fail

    [ "$st" -eq 0 ] && echo "lib-serveurs-de-noms : tous les cas passent."
    exit "$st"
fi
