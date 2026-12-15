# shellcheck shell=bash
# =============================================================================
#  lib-autotest.sh — l'aide d'assertion des autotests shell, écrite une fois.
#
#  `autotest_egal <libellé> <attendu> <obtenu>` écrit « PASS  libellé », ou
#  « FAIL  libellé  attendu=[…] obtenu=[…] » et rend 1. Le compteur d'échecs
#  reste celui de l'appelant : `autotest_egal … || st=1`.
#
#  Pourquoi (audit du 13/12/2026, #3468) : la même ligne était recopiée dans
#  35 scripts, sous DEUX conventions d'arguments — 8 fois « attendu puis
#  obtenu », 7 fois l'inverse —, si bien qu'un « attendu » affiché pouvait être
#  l'obtenu. Ici, un ordre : l'attendu d'abord. Un script qui appelle
#  « obtenu d'abord » le dit dans un relais d'une ligne, sans corps recopié :
#      t() { autotest_egal "$1" "$3" "$2" || st=1; }   # ses appels : obtenu, attendu
#
#  Les autotests s'y rangent au fil de l'eau ; une NOUVELLE définition d'aide
#  « PASS … FAIL » hors d'ici est refusée par
#  api/tests/test_aides_autotest.py (liste des existantes figée, qui ne
#  peut que décroître).
#
#  Se source par rapport au fichier, jamais au répertoire courant (une lib se
#  lance seule, et par SSH sur un nœud) :
#      . "$(dirname "${BASH_SOURCE[0]}")/lib-autotest.sh"
# =============================================================================

autotest_egal() {
  if [ "$2" = "$3" ]; then echo "PASS  $1"; return 0; fi
  echo "FAIL  $1  attendu=[$2] obtenu=[$3]"
  return 1
}
