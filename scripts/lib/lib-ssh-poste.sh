# shellcheck shell=bash
# =============================================================================
#  lib-ssh-poste.sh — la commande SSH du POSTE vers un nœud, écrite une fois.
#
#  `sur <compte@adresse> <commande>` : la sortie de la commande, rien sinon.
#  Un SSH qui échoue (nœud muet, clé refusée, délai dépassé) rend une chaîne
#  VIDE, que les fonctions de décision des appelants traduisent en INCONNU —
#  jamais en OK (`standards/04` §1). Les deux bornes de temps sont celles du
#  correctif du 30/07/2026 : 8 s pour se connecter, 25 s en tout.
#
#  🔴 Trois copies vivaient dans conduire-mep.sh, precheck-mep.sh et
#  verifier-points-entree.sh, et celle du pré-check avait DIVERGÉ : ni garde sur
#  la sortie vide, ni délai par défaut — le point 1 pouvait afficher un code vide,
#  que rien ne distinguait d'un OK. Corrigées une à une (audit du 13/12/2026,
#  #3466). La quatrième copie est refusée par scripts-ci-ssh-noeuds.sh (règle 4).
#
#  Le SSH ENTRE les nœuds (clé dédiée, hôte épinglé) est une autre commande :
#  scripts/lib/lib-ssh-noeuds.sh. Les adresses viennent de lib-role.sh
#  (`noeud_ssh rpi1`), jamais recopiées.
# =============================================================================

sur() { timeout 25 ssh -o BatchMode=yes -o ConnectTimeout=8 "$1" "$2" 2>/dev/null; }
