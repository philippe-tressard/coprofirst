#!/bin/bash
# =============================================================================
#  lib-porteurs.sh — QUI porte la production, d'après le compte des conteneurs
#
#  Module SOURCÉ (`check-reliability.sh`, C2 et C4), et exécutable pour son
#  autotest : bash scripts/lib/lib-porteurs.sh --selftest, que joue celui de
#  `check-reliability.sh` (job test-scripts).
#
#  POURQUOI (#3479). Depuis #3463, `COMPTER_APPLICATIFS` (lib-applicatifs.sh) ne
#  rend RIEN quand `docker ps` échoue, au lieu de `0`. `check-reliability` lisait
#  pourtant ce vide comme zéro (`${S_containers:-0}`) : C2 concluait « pas de
#  split-brain » ou « aucun nœud ne sert », C4 « flag erroné », sur un compte qui
#  n'avait rien lu. Un compte non lu ne vaut jamais « ce nœud ne sert pas ».
# =============================================================================

# porteurs_prod nœud1 compte1 nœud2 compte2 → « COMPTES <nœuds qui portent> »
#                                           | « NON_COMPTES <nœuds non comptés> »
#  Un compte vide ou non numérique (docker illisible, nœud injoignable) n'est pas
#  compté : NON_COMPTES le nomme, et rien n'est conclu sur les porteurs.
porteurs_prod() {
  local porteurs="" non_comptes="" n c
  while [ $# -ge 2 ]; do
    n=$1; c=$2; shift 2
    case "$c" in
      ""|*[!0-9]*) non_comptes="$non_comptes $n" ;;
      *)           [ "$c" -gt 0 ] && porteurs="$porteurs $n" ;;
    esac
  done
  if [ -n "$non_comptes" ]; then echo "NON_COMPTES$non_comptes"; else echo "COMPTES$porteurs"; fi
}

if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  echecs=0
  t() { local libelle="$1" att="$2" obtenu; shift 2; obtenu=$("$@" 2>/dev/null)
        if [ "$obtenu" = "$att" ]; then echo "PASS  $libelle → $obtenu"
        else echo "FAIL  $libelle — attendu « $att », obtenu « $obtenu »"; echecs=$((echecs + 1)); fi; }
  t "un seul porteur"                        "COMPTES rpi2"      porteurs_prod rpi1 0 rpi2 5
  t "deux porteurs : split-brain"            "COMPTES rpi1 rpi2" porteurs_prod rpi1 5 rpi2 5
  t "aucun porteur"                          "COMPTES"           porteurs_prod rpi1 0 rpi2 0
  t "🔴 compte vide du pair : non compté"     "NON_COMPTES rpi2"  porteurs_prod rpi1 5 rpi2 ""
  t "🔴 compte vide du nœud : non compté"     "NON_COMPTES rpi1"  porteurs_prod rpi1 "" rpi2 5
  t "compte non numérique : non compté"      "NON_COMPTES rpi2"  porteurs_prod rpi1 0 rpi2 erreur
  t "les deux non comptés"                   "NON_COMPTES rpi1 rpi2" porteurs_prod rpi1 "" rpi2 ""
  if [ "$echecs" -eq 0 ]; then echo "✓ porteurs de la production : un compte non lu n'est jamais zéro."; exit 0; fi
  echo "✗ $echecs décision(s) des porteurs en défaut."; exit 1
fi
