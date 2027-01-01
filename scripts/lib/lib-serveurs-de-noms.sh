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
#  L'EFFET, à côté : le tunnel démarrerait-il ici ? C'est la mesure ET la règle du
#  contrôle d'avant coupure de la bascule (`noms_du_tunnel_sh`, puis
#  `verdict_noms_du_tunnel`, `lib-tunnel.sh`) : les deux ne peuvent pas se contredire
#  sur un même relevé. Les serveurs un par un ne font que NOMMER le coupable.
#
#  LE VERDICT juge l'effet, pas le nombre :
#    • un tunnel n'y démarrerait pas dans sa limite → FAIL, même pour UN serveur :
#      aucune bascule n'est possible, ni failover vers ce nœud ;
#    • aucun des serveurs consultés ne répond, ni les noms du tunnel → FAIL aussi ;
#    • l'un comme l'autre se CONFIRME : les serveurs annoncés par la box ont des ratés
#      d'une minute plusieurs fois par jour (relevé du 20/10/2026). Le premier passage
#      qui le voit dit WARN, le suivant FAIL (`confirmer_le_blocage`) ;
#    • l'un d'eux est muet, refuse ou traîne, mais un tunnel démarrerait → WARN ;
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
#: Au-delà, un serveur qui répond est dit lent.
NOMS_LENT_MS=1000
#: Le blocage vu au passage précédent, un fichier par nœud : « <premier> <dernier> ».
NOMS_BLOQUES_ETAT=${NOMS_BLOQUES_ETAT:-/var/lib/hostachy/noms-bloques}
#: Il est confirmé s'il dure depuis assez longtemps pour ne pas être un raté, et
#: oublié si le dernier est trop vieux pour être le passage précédent (ils sont
#: espacés d'un quart d'heure).
NOMS_BLOQUES_MIN_S=600
NOMS_BLOQUES_MAX_S=2700

# ── La collecte, exécutée sur CHAQUE nœud (reprise par COLLECT) ──────────────
#  Fragment entre guillemets SIMPLES : AUCUNE apostrophe. Deux champs :
#    dns_serveurs  « <adresse>,<ok|muet|injoignable|refus-N|vide|illisible>,<ms> » par serveur, dans
#                  l'ordre du fichier, séparés par des espaces ; « aucun » si le
#                  fichier n'en porte pas ; VIDE si rien n'a pu être mesuré
#    dns_tunnel    ce que rend `noms_du_tunnel_sh`, la mesure de la bascule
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
    try:
        famille, genre, _p, _c, ou = socket.getaddrinfo(
            adresse, port, type=socket.SOCK_DGRAM, flags=socket.AI_NUMERICHOST)[0]
    except (OSError, UnicodeError):  # pas une adresse : la glibc et Go sautent la ligne
        return "illisible", 0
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
    except (TimeoutError, socket.timeout):  # deux classes avant Python 3.10
        return "muet", duree()
    except OSError:  # port fermé, aucune route : connu aussitôt, sans attente
        return "injoignable", duree()
    code = r[3] & 15
    if code:
        return "refus-%d" % code, duree()
    return ("ok" if r[6:8] != b"\0\0" else "vide"), duree()
def juger(adresse):
    issue, ms = demander(adresse)
    if issue not in ("ok", "illisible"):
        time.sleep(1)
        issue, ms = demander(adresse)
    return "%s,%s,%d" % (adresse.replace(",", ";"), issue, ms)
with ThreadPoolExecutor(8) as file:
    print(" ".join(file.map(juger, serveurs)) or "aucun")
FIN_PYTHON
)"
echo "dns_tunnel=$(
'
    noms_du_tunnel_sh
    printf '%s' ')"
'
}

# ── Décision PURE ────────────────────────────────────────────────────────────
#  $1 dns_serveurs → une ligne :
#    OK:<les serveurs et leur temps> | DEFAUT:<ce qui ne va pas> |
#    AUCUN:<idem, et aucun ne résout> | INCONNU:<raison>
etat_des_serveurs() {
    local mot adresse issue ms n=0 repond=non bons="" maux="" ignores=0
    case "${1:-}" in
        "")    echo "INCONNU:rien n'a pu être mesuré"; return ;;
        aucun) echo "INCONNU:aucun serveur de noms dans /etc/resolv.conf"; return ;;
    esac
    for mot in $1; do
        IFS=, read -r adresse issue ms <<< "$mot"
        #  Elle ne prend pas la place d'un des trois : personne ne la lit. Après eux,
        #  elle est ignorée comme le reste.
        [ "$issue" != illisible ] || [ "$n" -ge "$NOMS_SERVEURS_LUS" ] || { maux+="${maux:+ ; }« $adresse » n'est pas une adresse, personne ne la lit"; continue; }
        n=$((n + 1)); [ "$n" -le "$NOMS_SERVEURS_LUS" ] || { ignores=$((ignores + 1)); continue; }
        case "$adresse" in 127.*|::1) echo "INCONNU:résolveur local ($adresse), les vrais serveurs ne se voient pas d'ici"; return ;; esac
        case "$ms" in ''|*[!0-9]*) echo "INCONNU:mesure illisible ($mot)"; return ;; esac
        case "$issue" in
            ok) repond=oui; bons+="${bons:+, }$adresse en $ms ms"
                [ "$ms" -lt "$NOMS_LENT_MS" ] || maux+="${maux:+ ; }le n° $n ($adresse) met $ms ms à répondre" ;;
            muet)         maux+="${maux:+ ; }le n° $n ($adresse) ne répond pas" ;;
            injoignable)  maux+="${maux:+ ; }le n° $n ($adresse) est injoignable" ;;
            refus-*|vide) maux+="${maux:+ ; }le n° $n ($adresse) répond sans résoudre ($issue)" ;;
            *) echo "INCONNU:mesure illisible ($mot)"; return ;;
        esac
    done
    [ "$ignores" -gt 0 ] && ignores=" ($ignores de plus dans la liste, que rien ne lit)" || ignores=""
    if [ "$repond" != oui ]; then echo "AUCUN:$maux$ignores"
    elif [ -n "$maux" ]; then echo "DEFAUT:$maux$ignores"
    else echo "OK:$bons$ignores"; fi
}

#  PURE. $1 dns_serveurs · $2 dns_tunnel → OK:… | DEFAUT:… | AUCUN:… | BLOQUE:… | INCONNU:…
#  L'effet l'emporte : un tunnel qui ne démarrerait pas bloque, quoi que disent les
#  serveurs ; un tunnel qui démarrerait dément « aucun ne répond » (un raté passé).
#  « AUCUN » ne se dit que si les noms du tunnel échouent AUSSI : muets pour la sonde
#  de 3 s, des serveurs peuvent répondre en 5.
verdict_serveurs_de_noms() {
    local serveurs effet
    serveurs=$(etat_des_serveurs "${1:-}")
    effet=$(verdict_noms_du_tunnel "${2:-}")
    case "$effet:$serveurs" in
        OK:AUCUN:*)        echo "DEFAUT:${serveurs#AUCUN:}" ;;
        ECHEC:*:AUCUN:*)   echo "$serveurs" ;;
        LENT:*|ECHEC:*)    echo "BLOQUE:${effet#*:} — ${serveurs#*:}" ;;
        INCONNU:INCONNU:*) echo "$serveurs" ;;
        INCONNU:*)         echo "INCONNU:la résolution des noms du tunnel n'a pas pu être mesurée — ${serveurs#*:}" ;;
        *)                 echo "$serveurs" ;;
    esac
}

#  PURE. $1 « <premier> <dernier> », ou rien · $2 maintenant → « CONFIRME|NOUVEAU <premier> »
blocage_confirme() {
    local premier dernier
    read -r premier dernier <<< "${1:-}"
    case "$premier$dernier" in ''|*[!0-9]*) echo "NOUVEAU $2"; return ;; esac
    [ -n "$dernier" ] && [ $(($2 - dernier)) -le "$NOMS_BLOQUES_MAX_S" ] || { echo "NOUVEAU $2"; return; }
    if [ $(($2 - premier)) -ge "$NOMS_BLOQUES_MIN_S" ]; then echo "CONFIRME $premier"; else echo "NOUVEAU $premier"; fi
}

#  $1 le nœud → rend 0 si son blocage était déjà là au passage précédent, et le note.
#  Qui ne peut pas s'écrire ne se confirmerait jamais : il vaut alors confirmé.
confirmer_le_blocage() {
    local etat premier t
    t=$(date +%s)
    read -r etat premier <<< "$(blocage_confirme "$(cat "$NOMS_BLOQUES_ETAT-$1" 2>/dev/null)" "$t")"
    { mkdir -p "${NOMS_BLOQUES_ETAT%/*}" && echo "$premier $t" > "$NOMS_BLOQUES_ETAT-$1"; } 2>/dev/null || return 0
    [ "$etat" = CONFIRME ]
}

# ── C41, par nœud ────────────────────────────────────────────────────────────
serveurs_de_noms_verdicts() {
    local n p v s l box="Liste annoncée par la box (réglage DHCP), pas par le dépôt : cat /etc/resolv.conf"
    for n in "$SELF" "$PEER"; do
        if [ "$n" = "$SELF" ]; then p=S; else [ "$PEER_OK" -eq 0 ] || continue; p=P; fi
        eval "s=\${${p}_dns_serveurs:-} l=\${${p}_dns_tunnel:-}"
        v=$(verdict_serveurs_de_noms "$s" "$l")
        case "$v" in OK:*|DEFAUT:*) rm -f "$NOMS_BLOQUES_ETAT-$n" 2>/dev/null ;; esac
        case "$v" in
            OK:*)     ok   "Serveurs de noms de $n : ${v#OK:}" ;;
            DEFAUT:*) warn "Serveurs de noms de $n : ${v#DEFAUT:} — un tunnel y démarrerait encore. $box" ;;
            AUCUN:*|BLOQUE:*)
                case "$v" in
                    AUCUN:*) v="AUCUN ne résout, ni le tunnel ni le courriel ne peuvent y démarrer ou partir — ${v#AUCUN:}" ;;
                    *)       v="un tunnel n'y démarrerait PAS, donc aucune bascule, ni failover vers lui — ${v#BLOQUE:}" ;;
                esac
                if confirmer_le_blocage "$n"; then fail "Serveurs de noms de $n : $v. $box"
                else warn "Serveurs de noms de $n : $v. À confirmer au prochain passage"; fi ;;
            *)        warn "Serveurs de noms de $n INCONNUS : ${v#INCONNU:} — ni vert ni rouge" ;;
        esac
    done
}

# ── Auto-test (job CI `test-scripts`) ─────────────────────────────────────────
if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
    # shellcheck source=lib-autotest.sh
    . "$(dirname "${BASH_SOURCE[0]}")/lib-autotest.sh"
    st=0
    t() { autotest_egal "$1" "$2" "$3" || st=1; }
    VITE="noms ok 20 15s" LENT="noms ok 5012 15s"
    v() { verdict_serveurs_de_noms "$1" "${2-$VITE}"; }
    LENTEUR="une recherche de nom prend 5012 ms, le tunnel en enchaîne 7 et son unité ne lui laisse que 15 s"
    echo "== la décision =="
    t "trois serveurs qui répondent" "OK:192.0.2.1 en 12 ms, 192.0.2.2 en 9 ms, 192.0.2.3 en 1 ms" "$(v "192.0.2.1,ok,12 192.0.2.2,ok,9 192.0.2.3,ok,1")"
    t "01/01/2027 : UN serveur, le premier, se tait et bloque le tunnel" \
        "BLOQUE:$LENTEUR — le n° 1 (192.0.2.1) ne répond pas" "$(v "192.0.2.1,muet,3001 192.0.2.2,ok,9" "$LENT")"
    t "le même serveur, mais l'unité laisse 90 s : un défaut, sans effet" \
        "DEFAUT:le n° 1 (192.0.2.1) ne répond pas" "$(v "192.0.2.1,muet,3001 192.0.2.2,ok,9" "noms ok 5012 1min 30s")"
    t "l'après-midi du même jour : le premier refuse, vite — jamais un vert" \
        "DEFAUT:le n° 1 (192.0.2.1) répond sans résoudre (refus-5)" "$(v "192.0.2.1,refus-5,4 192.0.2.2,ok,9")"
    t "le deuxième se tait, le premier répond : sans effet" \
        "DEFAUT:le n° 2 (192.0.2.2) ne répond pas" "$(v "192.0.2.1,ok,12 192.0.2.2,muet,3001")"
    t "le premier est injoignable, su aussitôt" "DEFAUT:le n° 1 (192.0.2.1) est injoignable" "$(v "192.0.2.1,injoignable,0 192.0.2.2,ok,9")"
    t "un serveur qui traîne" "DEFAUT:le n° 1 (192.0.2.1) met 1000 ms à répondre" "$(v "192.0.2.1,ok,1000")"
    t "tous répondent, mais les noms du tunnel restent introuvables : bloqué" BLOQUE "$(v "192.0.2.1,ok,9" "noms echec 20 15s" | cut -d: -f1)"
    t "aucun ne répond" "AUCUN:le n° 1 (192.0.2.1) ne répond pas ; le n° 2 (192.0.2.2) répond sans résoudre (vide)" "$(v "192.0.2.1,muet,3001 192.0.2.2,vide,8" "noms echec 12000 15s")"
    t "muets pour la sonde, mais les noms du tunnel se résolvent, trop lentement : bloqué, pas « aucun »" BLOQUE "$(v "192.0.2.1,muet,3001 192.0.2.2,muet,3001" "$LENT" | cut -d: -f1)"
    t "muets, et l'effet non mesuré : INCONNU" INCONNU "$(v "192.0.2.1,muet,3001" "" | cut -d: -f1)"
    t "une ligne mal écrite : nommée, et les autres jugées" \
        "DEFAUT:« 192.0.2.300 » n'est pas une adresse, personne ne la lit" "$(v "192.0.2.300,illisible,0 192.0.2.2,ok,9")"
    t "… elle ne prend pas la place d'un des trois" "DEFAUT:« x » n'est pas une adresse, personne ne la lit ; le n° 3 (192.0.2.3) ne répond pas" \
        "$(v "x,illisible,0 192.0.2.1,ok,1 192.0.2.2,ok,1 192.0.2.3,muet,1")"
    t "… après les trois, elle est ignorée comme les autres" "OK:192.0.2.1 en 1 ms, 192.0.2.2 en 1 ms, 192.0.2.3 en 1 ms (2 de plus dans la liste, que rien ne lit)" \
        "$(v "192.0.2.1,ok,1 192.0.2.2,ok,1 192.0.2.3,ok,1 x,illisible,0 192.0.2.5,ok,1")"
    t "… démenti par les noms du tunnel, résolus juste après : un raté" DEFAUT "$(v "192.0.2.1,muet,3001" | cut -d: -f1)"
    t "le quatrième n'est lu par personne" AUCUN \
        "$(v "192.0.2.1,muet,1 192.0.2.2,muet,1 192.0.2.3,muet,1 192.0.2.4,ok,1" "noms echec 12000 15s" | cut -d: -f1)"
    t "… et il est compté" "OK:192.0.2.1 en 1 ms, 192.0.2.2 en 1 ms, 192.0.2.3 en 1 ms (1 de plus dans la liste, que rien ne lit)" \
        "$(v "192.0.2.1,ok,1 192.0.2.2,ok,1 192.0.2.3,ok,1 192.0.2.4,ok,1")"
    t "serveurs verts, mais l'effet non mesuré : INCONNU, jamais OK" INCONNU "$(v "192.0.2.1,ok,1" "" | cut -d: -f1)"
    t "serveurs non mesurés, mais le tunnel bloqué : bloqué" BLOQUE "$(v "" "$LENT" | cut -d: -f1)"
    t "rien de mesuré"           INCONNU "$(v "" "" | cut -d: -f1)"
    t "serveurs non mesurés, tunnel possible : INCONNU" INCONNU "$(v "" | cut -d: -f1)"
    t "fichier sans serveur"     INCONNU "$(v aucun | cut -d: -f1)"
    t "résolveur local"          INCONNU "$(v "127.0.0.53,ok,1" | cut -d: -f1)"
    t "issue inattendue"         INCONNU "$(v "192.0.2.1,?,1" | cut -d: -f1)"
    t "durée illisible"          INCONNU "$(v "192.0.2.1,ok," | cut -d: -f1)"

    echo "== le blocage se confirme d'un passage à l'autre =="
    t "jamais vu"                              "NOUVEAU 10000"  "$(blocage_confirme "" 10000)"
    t "vu au passage précédent, il y a 900 s"  "CONFIRME 9100"  "$(blocage_confirme "9100 9100" 10000)"
    t "relancé à la main une minute après"     "NOUVEAU 9940"   "$(blocage_confirme "9940 9940" 10000)"
    t "il dure depuis trois passages"          "CONFIRME 7300"  "$(blocage_confirme "7300 9100" 10000)"
    t "le dernier date d'hier : un autre"      "NOUVEAU 100000" "$(blocage_confirme "9100 9100" 100000)"
    t "fichier abîmé"                          "NOUVEAU 10000"  "$(blocage_confirme "x 9" 10000)"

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
    timeout() { shift; "$@"; }; systemctl() { echo 15s; }; getent() { [ "$2" != region2.v2.argotunnel.com ] || sleep 0.2; }
    date() { python3 -c "import time; print(int(time.time() * 1000))"; }   # celui de macOS ignore %3N
    export -f timeout systemctl getent date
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
    printf 'nameserver 192.0.2.300\nnameserver a,b\nnameserver 127.0.0.1\n' > "$d/mal"
    t "une adresse mal écrite ne vide pas le relevé" "192.0.2.300,illisible a;b,illisible 127.0.0.1,injoignable" \
        "$(bash -c "$(collecte_serveurs_de_noms "$d/mal" 1)" | sed -n 's/^dns_serveurs=//p' | sed -E 's/,[0-9]+( |$)/\1/g')"
    releve=$(bash -c "$(collecte_serveurs_de_noms "$d/absent")" | sed -n 's/^dns_tunnel=//p')
    if [[ $releve =~ ^noms\ ok\ [0-9]{3,4}\ 15s$ ]]; then echo "PASS  la mesure de la bascule, telle quelle, sur une ligne"
    else echo "FAIL  la mesure de la bascule : [$releve]"; st=1; fi
    unset -f timeout systemctl getent date
    rm -rf "$d"
    t "C41 est branché dans la conformité" 1 \
        "$(bash -c '. "$1"; declare -f conformite_verdicts' _ "$(dirname "${BASH_SOURCE[0]}")/lib-conformite.sh" 2>/dev/null | grep -cE '^ *serveurs_de_noms_verdicts;?$')"
    t "aucune apostrophe dans le fragment (il vit entre guillemets simples)" 0 "$(collecte_serveurs_de_noms | grep -c "'")"

    echo "== les constats =="
    ok() { echo "OK $*"; }; warn() { echo "WARN $*"; }; fail() { echo "FAIL $*"; }
    d=$(mktemp -d); NOMS_BLOQUES_ETAT=$d/etat/noms
    SELF=rpi1 PEER=rpi2 PEER_OK=0 S_dns_tunnel=$VITE P_dns_tunnel=$LENT
    compte() { grep -c "$1" <<< "$sortie"; }
    passage() { serveurs_de_noms_verdicts > "$d/s"; sortie=$(cat "$d/s"); }
    S_dns_serveurs="192.0.2.1,ok,12" P_dns_serveurs="192.0.2.1,muet,3001 192.0.2.2,ok,9"
    passage
    t "premier passage : ce nœud vert, le pair bloqué en WARN « à confirmer »" "1|1|0" \
        "$(compte '^OK Serveurs de noms de rpi1 ')|$(compte '^WARN Serveurs de noms de rpi2 .*À confirmer')|$(compte '^FAIL')"
    t0=$(( $(date +%s) - 900 )); echo "$t0 $t0" > "$NOMS_BLOQUES_ETAT-rpi2"
    passage
    t "un quart d'heure après, toujours bloqué → FAIL, pour UN serveur" 1 "$(compte '^FAIL Serveurs de noms de rpi2 .*aucune bascule, ni failover vers lui.*le n° 1 ')"
    P_dns_tunnel=$VITE
    passage
    t "le tunnel démarrerait de nouveau → WARN, et le blocage est oublié" "1|non" \
        "$(compte '^WARN Serveurs de noms de rpi2 .*démarrerait encore')|$([ -e "$NOMS_BLOQUES_ETAT-rpi2" ] && echo oui || echo non)"
    P_dns_tunnel=$LENT NOMS_BLOQUES_ETAT=$d/s/impossible/noms
    passage
    t "un passage qui ne peut pas se noter → FAIL tout de suite, jamais un WARN sans fin" 1 "$(compte '^FAIL Serveurs de noms de rpi2')"
    NOMS_BLOQUES_ETAT=$d/etat/noms S_dns_serveurs="192.0.2.1,muet,3001" S_dns_tunnel="noms echec 12000 15s" P_dns_serveurs="" P_dns_tunnel=""
    passage
    t "aucun ne résout, une minute : WARN ; rien de mesuré chez le pair → WARN, jamais OK" "1|1|0|0" \
        "$(compte '^WARN Serveurs de noms de rpi1 : AUCUN.*À confirmer')|$(compte '^WARN Serveurs de noms de rpi2 INCONNUS')|$(compte '^OK')|$(compte '^FAIL')"
    echo "$t0 $t0" > "$NOMS_BLOQUES_ETAT-rpi1"
    passage
    t "… encore là un quart d'heure après → FAIL" 1 "$(compte '^FAIL Serveurs de noms de rpi1 : AUCUN')"
    echo "$t0 $t0" > "$NOMS_BLOQUES_ETAT-rpi1"; S_dns_tunnel=$LENT
    passage
    t "AUCUN puis bloqué : la même panne, toujours FAIL" 1 "$(compte '^FAIL Serveurs de noms de rpi1 : un tunnel')"
    PEER_OK=1
    passage
    t "pair injoignable → rien dit sur lui" 0 "$(compte rpi2)"
    rm -rf "$d"
    unset -f ok warn fail

    [ "$st" -eq 0 ] && echo "lib-serveurs-de-noms : tous les cas passent."
    exit "$st"
fi
