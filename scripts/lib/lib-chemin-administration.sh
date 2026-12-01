#!/bin/bash
# =============================================================================
#  lib-chemin-administration.sh — le PATH d'un script root lancé par cron (#3167)
#
#  Module SOURCÉ, jamais exécuté (100644). Le sourcer complète le PATH : c'est
#  son seul effet, voulu dès le chargement.
#
#  ── POURQUOI ─────────────────────────────────────────────────────────────────
#
#  Le PATH d'un cron est `/usr/bin:/bin`. `ufw`, `iptables`, `ip6tables` et
#  `sshd` vivent dans `/usr/sbin` : sous cron, `command -v ufw` échoue, la
#  lecture rend vide, et un jugement honnête rend INCONNU.
#    - 30/10/2026 : le premier audit de sécurité a rendu S5 « NON MESURÉ » sur
#      deux nœuds où il tournait en root — corrigé par un `export PATH` écrit
#      dans `audit-securite.sh` seul ;
#    - 01/12/2026 : la sonde continue de la sortie filtrée (health-watch, #3167)
#      a hérité du même défaut, déployée en v3.133.0 : verdict vide à chaque
#      passage, aucune référence posée, alors que l'audit lisait « en refus ».
#  La correction locale ne protégeait que son script. Ici, elle tient à la
#  bibliothèque : `lib-durcissement.sh` source ce module, et tout script qui
#  lit l'état d'un nœud par elle l'a en portée.
#
#  Autotest : `durcissement_selftest` (lib-durcissement.sh) l'éprouve sous le
#  PATH d'un cron, dans un shell vierge.
# =============================================================================

#: Les répertoires des outils d'administration, dans l'ordre de Debian.
CHEMIN_ADMINISTRATION="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

#  PURE. $1 = un PATH → ce PATH, complété des outils d'administration s'il lui
#  manque `/usr/sbin`. Un PATH qui l'a déjà est rendu tel quel.
chemin_administration() {
    case ":$1:" in
        *":/usr/sbin:"*) printf '%s' "$1" ;;
        *) printf '%s%s' "$CHEMIN_ADMINISTRATION" "${1:+:$1}" ;;
    esac
}

PATH="$(chemin_administration "${PATH:-}")"
export PATH
