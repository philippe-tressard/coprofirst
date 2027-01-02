#!/bin/bash
# =============================================================================
#  lib-ssh-noeuds.sh — La connexion SSH d'un nœud à l'autre (module à sourcer)
#
#  POURQUOI ce module existe (#1598, audit du 02/10/2026) :
#    La commande `ssh -i /root/.ssh/id_ed25519_bascule … StrictHostKeyChecking=no`
#    était recopiée dans CINQ scripts : bascule.sh, boot-role-guard.sh,
#    check-reliability.sh, health-watch.sh et noyau-standby.sh. Et l'option
#    recopiée était la mauvaise : la clé dédiée authentifie le CLIENT, jamais le
#    serveur. Avec `no`, un hôte qui prend l'IP du pair sur le réseau local
#    reçoit la connexion à chaque fois — et, pour `bascule.sh`, les octets de la
#    base répliquée et l'ordre de démarrer la production.
#
#  LA DÉCISION : `StrictHostKeyChecking=yes` + un `known_hosts` DÉDIÉ.
#    - `no`         accepte un hôte usurpé à CHAQUE connexion ;
#    - `accept-new` ne l'accepte qu'au premier contact — mais ce premier contact
#                   a lieu quand le fichier est vide, c'est-à-dire après une
#                   réinstallation, la nuit, pendant une bascule que personne ne
#                   regarde : la confiance se donne alors à qui répond ;
#    - `yes`        n'accepte que la clé épinglée. Deux hôtes fixes : épingler
#                   coûte UNE commande par nœud, une fois (`ssh_noeud_diagnostic`
#                   la donne), et un fichier absent ÉCHOUE au lieu de faire
#                   confiance. C'est le seul des trois qui échoue en se fermant.
#
#  POURQUOI le fichier vit dans /root/.ssh et pas dans le dépôt :
#    /opt/5hostachy appartient au compte de déploiement et `auto-deploy.sh` le
#    réécrit toutes les 5 minutes. Une ancre de confiance que ce compte peut
#    réécrire lui donnerait la main sur ce que root croit parler
#    (`standards/03` §8 bis). Le fichier est à root, à côté de la clé qu'il
#    complète, et `GlobalKnownHostsFile=/dev/null` en fait la SEULE référence.
#
#  Usage :
#    source /opt/5hostachy/scripts/lib/lib-ssh-noeuds.sh
#    SSH_CMD=$(ssh_noeud_cmd 10)            # délai de connexion, en secondes
#    $SSH_CMD ptressard@"$PEER_IP" "…" || log "… $(ssh_noeud_diagnostic "$PEER_IP")"
#
#  Test : bash lib-ssh-noeuds.sh --selftest   (aucun effet de bord hors mktemp)
# =============================================================================

#  Les deux chemins de la relation de confiance. La clé est celle de
#  `~/.claude/CLAUDE.md` §4 — ne pas la remplacer.
SSH_NOEUDS_CLE=/root/.ssh/id_ed25519_bascule
SSH_NOEUDS_KNOWN_HOSTS=/root/.ssh/known_hosts_bascule
#  Le compte d'exploitation, sur les deux nœuds — celui que C38 sonde (#1941).
SSH_NOEUDS_COMPTE=ptressard

# ── La commande, écrite UNE fois ─────────────────────────────────────────────
#  Rendue sous forme de chaîne : les appelants l'emploient nue (`$SSH_CMD hôte
#  cmd`) ou la passent à `rsync -e` (lib-volumes.sh). Aucun espace ni guillemet
#  dans les chemins : le découpage en mots du shell reste sûr.
#
#  Un pair muet est coupé (code 255) après SSH_NOEUDS_SIGNAUX signaux de vie sans réponse,
#  vers 75 s ; sous BatchMode, Debian coupe d'office, mais vers 20 minutes (#4468). Un pair
#  vivant répond à ces signaux, aussi longue que soit sa commande : il n'est jamais coupé.
SSH_NOEUDS_SIGNAL_S=15
SSH_NOEUDS_SIGNAUX=4
ssh_noeud_cmd() { # [délai de connexion, défaut 10] [known_hosts, défaut SSH_NOEUDS_KNOWN_HOSTS]
  echo "$(ssh_noeud_cmd_avant_promotion "$@")" \
       "-o ServerAliveInterval=$SSH_NOEUDS_SIGNAL_S -o ServerAliveCountMax=$SSH_NOEUDS_SIGNAUX"
}
#  L'EXCEPTION : la même, sans cette coupure, pour qui peut ensuite promouvoir la base d'ici
#  hors de la bascule (`health-watch`, `boot-role-guard`). Un ancien actif gelé pendant qu'on
#  l'écarte se lirait « injoignable » plus tôt, et son réveil ferait deux primaires : un
#  site qui attend se rattrape, deux bases qui divergent, non. 🔒 `test_ssh_cmd_pose.py`.
ssh_noeud_cmd_avant_promotion() { # mêmes arguments
  echo "ssh -i $SSH_NOEUDS_CLE -o BatchMode=yes -o ConnectTimeout=${1:-10}" \
       "-o StrictHostKeyChecking=yes -o UserKnownHostsFile=${2:-$SSH_NOEUDS_KNOWN_HOSTS}" \
       "-o GlobalKnownHostsFile=/dev/null"
}

# ── Joindre le pair sans pouvoir y rester (#4468) ────────────────────────────
#  `ConnectTimeout` ne borne que la connexion, et les signaux de vie ne voient qu'un pair
#  MUET : une commande qui se fige chez un pair vivant retient l'appelant sans fin, et le
#  courriel qui devait le dire ne part jamais.
#    • L'échéance ne dit RIEN du pair, où la commande continue peut-être : le code
#      n'est jamais 0, et l'appelant dit « non lu » ou « non confirmé ».
#    • `-k 5` : ce qui ignore l'arrêt poli est tué.
#    • `</dev/null` : `timeout` met la commande en arrière-plan, où lire le
#      terminal la suspendrait. Rien ne se transmet donc par l'entrée.
#  L'appelant a posé `SSH_CMD` et `PEER_IP`.
PAIR_LECTURE_S=30
PAIR_ROLE_S=90     # le rôle de sa base après l'arrêt : non lu, le site reste coupé ; un pair lent doit pouvoir répondre
PAIR_ARRET_S=120   # un arrêt légitime dépasse 30 s : délais de grâce du tunnel et des services
ssh_pair_borne() { # limite (s) · commande
  timeout -k 5 "$1" $SSH_CMD "$SSH_NOEUDS_COMPTE@$PEER_IP" "$2" </dev/null
}
#  Ce que le pair répond, ou RIEN et un code non nul : une réponse interrompue
#  n'est pas une réponse.
lire_du_pair() { # commande
  local lu
  lu=$(ssh_pair_borne "$PAIR_LECTURE_S" "$1" 2>/dev/null) || return
  printf '%s\n' "$lu"
}

# ── Remplacer un fichier chez le pair : entier, ou pas du tout (#4468) ───────
#  Une connexion qui tombe ferme l'entrée de la commande distante : `cat` y lit une fin
#  normale, et un fichier vide ou tronqué prendrait la place du bon. La dernière ligne
#  envoyée est donc un témoin, exigé avant l'installation, puis retiré. Sans lui : rien
#  d'installé, le temporaire effacé, un code non nul. Rien du contenu ne s'affiche.
TEMOIN_DE_FIN="# fin du fichier transmis"
envoyer_entier() { printf '%s\n' "$1" "$TEMOIN_DE_FIN"; } # texte → à donner à l'entrée du SSH
recevoir_entier_sh() { # temporaire · commande qui l'installe → la commande du pair
  echo "umask 077; cat > $1 && [ \"\$(tail -n 1 $1)\" = '$TEMOIN_DE_FIN' ] && sed -i '\$d' $1 && { $2; } || { rm -f $1; exit 1; }"
}

# ── La sonde d'authentification : quelles méthodes le nœud OFFRE-t-il ? ──────
#  C38 (#1941). La méthode `none` est demandée, et elle seule : le serveur la
#  refuse en listant ce qu'il accepte (« Permission denied (publickey) »). Aucune
#  clé n'est présentée, aucun mot de passe n'est tenté — `BatchMode` interdit
#  toute invite, `NumberOfPasswordPrompts=0` le redit. Rien de secret ne part :
#  un hôte usurpé n'apprendrait rien, mais pourrait MENTIR (« publickey ») — d'où
#  la même clé d'hôte épinglée que le reste. ssh retient la PREMIÈRE valeur de
#  chaque option : celles-ci s'ajoutent, elles n'en remplacent aucune.
ssh_noeud_sonde_auth_cmd() { # [délai] [known_hosts]
  echo "$(ssh_noeud_cmd "${1:-10}" "${2:-}") -o PubkeyAuthentication=no" \
       "-o PreferredAuthentications=none -o NumberOfPasswordPrompts=0"
}

#  Le nœud se sonde aussi LUI-MÊME (son pair peut être éteint). Sa propre clé
#  d'hôte n'est pas dans `known_hosts_bascule`, qui n'épingle que le pair : on la
#  lit dans le fichier local, que seul root écrit — l'ancre de confiance reste à
#  root, et `StrictHostKeyChecking=yes` reste vrai. Vide si la clé est illisible :
#  l'appelant ne sonde pas, et dit INCONNU.
ssh_noeud_epingle_local() { # ip [clé publique d'hôte, défaut ed25519]
  local pub=${2:-/etc/ssh/ssh_host_ed25519_key.pub} type cle
  [ -r "$pub" ] || return 0
  read -r type cle _ < "$pub" || true
  [ -n "${type:-}" ] && [ -n "${cle:-}" ] && printf '%s %s %s\n' "$1" "$type" "$cle"
  return 0
}

# ── Un outil lancé À LA MAIN qui parle au pair : root, ou rien ───────────────
#  La clé ci-dessus n'est lisible que par root. Les points d'entrée (cron root,
#  unité systemd) le sont d'office ; un outil d'exploitation lancé par une
#  personne ne l'est que sous `sudo`. Lancé en ptressard, il ne pouvait pas
#  joindre le pair, lisait sa base « illisible » et refusait — sans dire
#  pourquoi (`reconstruire-replique.sh`, essai du 09/10/2026, #1781). Il le dit
#  désormais, AVANT le moindre geste. 🔒 `test_ssh_cmd_pose.py`.
ssh_noeud_exiger_root() { # $1 = le script appelant ($0)
  [ "$(id -u)" -eq 0 ] && return 0
  echo "La clé inter-nœuds ($SSH_NOEUDS_CLE) n'est lisible que par root — à lancer avec sudo : sudo bash $1" >&2
  exit 1
}

# ── La clé d'hôte de cette IP est-elle épinglée ? ────────────────────────────
#  → ok | absent (fichier manquant ou vide) | non-epingle | inconnu
#  `ssh-keygen -F` et non un grep : il lit les entrées HACHÉES (HashKnownHosts,
#  le défaut de Debian) et ne confond pas 192.168.1.22 avec 192.168.1.222.
#  Sans ssh-keygen, on ne sait pas : INCONNU, jamais ok (`standards/04` §1).
ssh_noeud_confiance() { # fichier ip
  [ -s "$1" ] || { echo absent; return 0; }
  command -v ssh-keygen >/dev/null 2>&1 || { echo inconnu; return 0; }
  if ssh-keygen -F "$2" -f "$1" >/dev/null 2>&1; then echo ok; else echo non-epingle; fi
}

# ── Ce que dit un appelant quand la connexion échoue ─────────────────────────
#  Vide si la clé est épinglée (la panne est ailleurs : réseau, nœud figé).
#  Sinon, la commande exacte à lancer une fois — un échec qui ne dit pas comment
#  en sortir finit contourné par `StrictHostKeyChecking=no`.
ssh_noeud_diagnostic() { # ip [fichier, défaut SSH_NOEUDS_KNOWN_HOSTS]
  local ip="$1" f="${2:-$SSH_NOEUDS_KNOWN_HOSTS}" v
  v=$(ssh_noeud_confiance "$f" "$ip")
  case "$v" in
    ok) return 0 ;;
    inconnu) echo "(confiance INCONNUE : ssh-keygen introuvable pour lire $f)" ;;
    *) echo "(clé d'hôte de $ip non épinglée — $f ${v/non-epingle/sans $ip}." \
            "Une fois, en root sur CE nœud : ssh-keyscan -t ed25519 $ip > $f ;" \
            "puis comparer ssh-keygen -lf $f à l'empreinte lue SUR $ip" \
            "(ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub) — docs/restauration-complete.md, étape 7)" ;;
  esac
}

# ── Self-test ────────────────────────────────────────────────────────────────
#  Garde `BASH_SOURCE` : sourcé par un script appelé avec `--selftest`, ce bloc
#  ne doit pas sortir à sa place (cf. lib-role.sh).
if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  st=0
  t() { # description attendu obtenu
    if [ "$3" = "$2" ]; then echo "PASS  $1"; else echo "FAIL  $1  attendu=[$2] obtenu=[$3]"; st=1; fi
  }
  contient() { case "$3" in *"$2"*) echo "PASS  $1" ;; *) echo "FAIL  $1  [$2] absent de [$3]"; st=1 ;; esac; }
  echo "== self-test lib-ssh-noeuds =="
  cmd=$(ssh_noeud_cmd 8)
  contient "la clé dédiée, inchangée"         "-i /root/.ssh/id_ed25519_bascule" "$cmd"
  contient "BatchMode : jamais d'invite"       "-o BatchMode=yes" "$cmd"
  contient "le délai demandé"                  "-o ConnectTimeout=8" "$cmd"
  contient "délai par défaut : 10 s"           "-o ConnectTimeout=10" "$(ssh_noeud_cmd)"
  contient "confiance explicite"               "-o StrictHostKeyChecking=yes" "$cmd"
  contient "known_hosts dédié"                 "-o UserKnownHostsFile=/root/.ssh/known_hosts_bascule" "$cmd"
  contient "seule référence"                   "-o GlobalKnownHostsFile=/dev/null" "$cmd"
  case "$cmd" in *"=no"*|*accept-new*) echo "FAIL  la commande ne fait confiance à personne d'office"; st=1 ;;
                 *) echo "PASS  la commande ne fait confiance à personne d'office" ;; esac
  contient "un pair muet est coupé (#4468)"    "-o ServerAliveInterval=15 -o ServerAliveCountMax=4" "$cmd"
  t "avant une promotion : la même, sans la coupure" \
    "${cmd/ -o ServerAliveInterval=15 -o ServerAliveCountMax=4/}" "$(ssh_noeud_cmd_avant_promotion 8)"
  case "$(ssh_noeud_cmd_avant_promotion 8)" in
    "ssh "*ServerAlive*|"") echo "FAIL  avant une promotion : aucun signal de vie demandé"; st=1 ;;
    *) echo "PASS  avant une promotion : aucun signal de vie demandé" ;; esac
  #  Le vrai client, sans se connecter : il comprend les options, et chacune est posée une fois.
  if command -v ssh >/dev/null 2>&1; then
    lu=$(${cmd/ssh /ssh -F /dev/null -G } 10.0.0.2 2>/dev/null)
    t "le client lit les deux valeurs"         "15 4" "$(awk '$1=="serveraliveinterval"{i=$2} $1=="serveralivecountmax"{n=$2} END{print i, n}' <<< "$lu")"
  fi
  contient "known_hosts choisi par l'appelant" "-o UserKnownHostsFile=/tmp/kh" "$(ssh_noeud_cmd 8 /tmp/kh)"

  sonde=$(ssh_noeud_sonde_auth_cmd 5)
  contient "sonde : la méthode none, seule"    "-o PreferredAuthentications=none" "$sonde"
  contient "sonde : aucune clé présentée"      "-o PubkeyAuthentication=no" "$sonde"
  contient "sonde : aucune invite de mot de passe" "-o NumberOfPasswordPrompts=0" "$sonde"
  contient "sonde : clé d'hôte toujours épinglée" "-o StrictHostKeyChecking=yes -o UserKnownHostsFile=/root/.ssh/known_hosts_bascule" "$sonde"
  contient "sonde : jamais d'invite"           "-o BatchMode=yes" "$sonde"
  contient "sonde : un pair muet est coupé"    "-o ServerAliveInterval=15" "$sonde"
  #  ssh retient la PREMIÈRE valeur d'une option : posée deux fois, la seconde ne sert à rien.
  t "aucune option posée deux fois"            "" "$(grep -oE '[A-Za-z]+=' <<< "$sonde" | sort | uniq -d)"
  t "sonde : aucune autre méthode tentée"      "PreferredAuthentications=none" \
    "$(grep -o 'PreferredAuthentications=[^ ]*' <<< "$sonde" | paste -sd' ' -)"

  tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
  t "fichier absent → absent"                  absent "$(ssh_noeud_confiance "$tmp/rien" 10.0.0.2)"
  : > "$tmp/vide"
  t "fichier vide → absent (cas zéro)"         absent "$(ssh_noeud_confiance "$tmp/vide" 10.0.0.2)"
  if command -v ssh-keygen >/dev/null 2>&1; then
    ssh-keygen -q -t ed25519 -N '' -C test -f "$tmp/k" >/dev/null
    echo "10.0.0.2 $(cut -d' ' -f1,2 "$tmp/k.pub")" > "$tmp/kh"
    t "IP épinglée → ok"                       ok "$(ssh_noeud_confiance "$tmp/kh" 10.0.0.2)"
    t "autre IP → non-epingle"                 non-epingle "$(ssh_noeud_confiance "$tmp/kh" 10.0.0.3)"
    t "préfixe d'IP → non-epingle"             non-epingle "$(ssh_noeud_confiance "$tmp/kh" 10.0.0.)"
    cp "$tmp/kh" "$tmp/hache"; ssh-keygen -q -H -f "$tmp/hache" >/dev/null 2>&1
    t "entrée hachée (défaut Debian) → ok"     ok "$(ssh_noeud_confiance "$tmp/hache" 10.0.0.2)"
    t "épinglée : diagnostic muet"             "" "$(ssh_noeud_diagnostic 10.0.0.2 "$tmp/kh")"
    contient "non épinglée : la commande"      "ssh-keyscan -t ed25519 10.0.0.3 > $tmp/kh" "$(ssh_noeud_diagnostic 10.0.0.3 "$tmp/kh")"
    contient "non épinglée : la cause"         "$tmp/kh sans 10.0.0.3" "$(ssh_noeud_diagnostic 10.0.0.3 "$tmp/kh")"
    ssh_noeud_epingle_local 10.0.0.9 "$tmp/k.pub" > "$tmp/local"
    t "épinglage local : la clé du nœud, sous son IP" ok "$(ssh_noeud_confiance "$tmp/local" 10.0.0.9)"
    t "épinglage local : ni le commentaire ni autre chose" 3 "$(awk '{print NF}' "$tmp/local")"
  else
    echo "INCONNU  ssh-keygen absent : les cas d'épinglage ne sont pas joués"; st=2
  fi
  contient "absent : la cause"                 "$tmp/rien absent" "$(ssh_noeud_diagnostic 10.0.0.2 "$tmp/rien")"
  contient "absent : la vérification"          "/etc/ssh/ssh_host_ed25519_key.pub" "$(ssh_noeud_diagnostic 10.0.0.2 "$tmp/rien")"
  t "épinglage local : clé illisible → rien (cas zéro)" "" "$(ssh_noeud_epingle_local 10.0.0.9 "$tmp/rien")"
  t "épinglage local : clé vide → rien"        "" "$(ssh_noeud_epingle_local 10.0.0.9 "$tmp/vide")"

  #  Un fichier reçu entier mais refusé (visudo) ; la connexion coupée : lib-env-base.sh.
  t "fichier refusé à l'installation : un échec, rien ne reste" "1 non" \
    "$(envoyer_entier x | bash -c "$(recevoir_entier_sh "$tmp/recu" false)"; echo "$? $([ -e "$tmp/recu" ] && echo oui || echo non)")"

  #  Un pair qui répond, puis se fige : un faux `ssh` joue la commande ici (#4468).
  printf '%s\n' '#!/bin/bash' 'eval "${@: -1}"' > "$tmp/ssh"; chmod +x "$tmp/ssh"
  SSH_CMD="$tmp/ssh -o Faux=oui"; PEER_IP=10.0.0.2; PAIR_LECTURE_S=1
  lu() { local r; r=$(lire_du_pair "$1") && echo "lu:$r" || echo "non lu:$r"; }
  t "lecture entière : la réponse"             "lu:absente" "$(lu 'echo absente')"
  t "lecture figée : rien, même après « absente »" "non lu:" "$(lu 'echo absente; sleep 30')"
  t "lecture rompue : rien, même après « absente »" "non lu:" "$(lu 'echo absente; exit 255')"
  t "borne : l'entrée du script n'est pas lue" "" "$(echo saisie | ssh_pair_borne 1 cat)"
  contient "borne : la limite, puis l'arrêt forcé" "-k 5 7 $SSH_CMD" "$(timeout() { echo "$*"; }; ssh_pair_borne 7 x)"
  [ $st -eq 0 ] && echo "== TOUS OK ==" || echo "== ÉCHECS (code $st) =="
  exit $st
fi
