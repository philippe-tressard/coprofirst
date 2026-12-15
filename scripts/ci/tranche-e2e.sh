#!/usr/bin/env bash
# Une tranche de Playwright joue-t-elle dans ce passage ? (#3454, arbitrage du 13/12/2026)
#
# POURQUOI — la suite jouée deux ans plus tard (#3306, deux tranches) coûtait un quart à
# un tiers des minutes de chaque PR de lot. Arbitrage de la coordination : elle reste
# une PORTE avant la production, mais pas à chaque lot —
#   - elle joue sur toute PR vers `main` (la PR `dev → main` de chaque MEP), au push de
#     `main`, à la demande (`workflow_dispatch`) et chaque nuit (`schedule`, où son rouge
#     ouvre un ticket par l'alerte d'échec) ;
#   - elle ne joue pas sur une PR vers `dev`.
# La nuit ne rejoue que cette suite : les autres tranches ont jugé cet arbre au push —
# SAUF celles d'un navigateur qu'aucune tranche avancée ne joue (AMORCES_DE_NUIT, #3454,
# 15/12/2026). Le cache de Playwright n'est relu par une PR que sous sa propre ref ou sous
# `main` ; le push de `main` saute la suite : seule la nuit l'écrit sous `main`, et pour
# les seuls navigateurs qu'elle joue. Sans tranche WebKit la nuit, la clé `webkit`
# n'existait nulle part, et deux PR ont expiré sur un miroir apt lent, cache manqué.
#
# DANS LE DOUTE, ON JOUE : un événement inconnu fait jouer toutes les tranches. Seuls
# deux cas, nommés, sautent les tests.
#
# 🔒 Les étapes de la tranche lisent la sortie `joue` (`api/tests/test_ci_suite_deux_ans.py`),
# et le juge de l'arbre déjà jugé exige que l'étape des tests ait conclu `success` dans
# CHAQUE tranche : une tranche sautée ne prouve rien (`arbre_deja_vert.py`).
#
#   tranche-e2e.sh decider     # E2E_AVANCE_JOURS, GITHUB_EVENT_NAME, GITHUB_BASE_REF,
#                              # E2E_NAVIGATEURS
#   tranche-e2e.sh amorces     # la liste AMORCES_DE_NUIT, que le garde-fou confronte à la matrice
#   tranche-e2e.sh --selftest
set -euo pipefail

# Les navigateurs dont la tranche ordinaire joue la nuit : ceux qu'aucune tranche avancée
# ne joue. 🔒 `test_ci_suite_deux_ans.py` exige que chaque navigateur de la matrice ait une
# tranche la nuit, et qu'une amorce n'ait pas de tranche avancée (elle serait inutile).
AMORCES_DE_NUIT="webkit"

# PURE — « oui » ou « non ». $1 : jours d'avance de l'horloge (vide : l'horloge réelle),
# $2 : l'événement, $3 : la branche visée par une PR, $4 : le navigateur de la tranche.
tranche_joue() {
  local avance="${1:-}" evenement="${2:-}" base="${3:-}" navigateur="${4:-}"
  if [ -n "$avance" ]; then
    #  La suite avancée : pas sur une PR qui ne vise pas `main`.
    if [ "$evenement" = pull_request ] && [ "$base" != main ]; then echo non; return 0; fi
  else
    #  Les tranches ordinaires : pas la nuit, qui ne rejoue que la suite avancée — sauf
    #  l'amorce d'un navigateur qu'elle ne joue pas, pour écrire son cache sous `main`.
    if [ "$evenement" = schedule ]; then
      case " $AMORCES_DE_NUIT " in
        *" $navigateur "*) [ -n "$navigateur" ] && { echo oui; return 0; } ;;
      esac
      echo non; return 0
    fi
  fi
  echo oui
}

if [ "${1:-}" = "--selftest" ]; then
  st=0
  # shellcheck source=../lib/lib-autotest.sh
  . "$(dirname "${BASH_SOURCE[0]}")/../lib/lib-autotest.sh"
  t() { autotest_egal "$1" "$3" "$2" || st=1; }   # ses appels : obtenu, attendu (#3468)
  t "deux ans, PR vers dev : sautée"        "$(tranche_joue 730 pull_request dev)"  non
  t "deux ans, PR vers main : jouée"        "$(tranche_joue 730 pull_request main)" oui
  t "deux ans, la nuit : jouée"             "$(tranche_joue 730 schedule '')"       oui
  t "deux ans, à la demande : jouée"        "$(tranche_joue 730 workflow_dispatch '')" oui
  t "deux ans, push de main : jouée"        "$(tranche_joue 730 push '')"           oui
  t "deux ans, PR sans base lue : sautée"   "$(tranche_joue 730 pull_request '')"   non
  t "ordinaire, PR vers dev : jouée"        "$(tranche_joue '' pull_request dev)"   oui
  t "ordinaire, la nuit : sautée"           "$(tranche_joue '' schedule '' chromium)" non
  t "ordinaire sans navigateur, la nuit"    "$(tranche_joue '' schedule '')"        non
  t "amorce WebKit, la nuit : jouée"        "$(tranche_joue '' schedule '' webkit)" oui
  t "amorce, PR vers dev : jouée"           "$(tranche_joue '' pull_request dev webkit)" oui
  t "amorce en sous-chaîne : sautée"        "$(tranche_joue '' schedule '' kit)"   non
  t "événement inconnu : tout joue"         "$(tranche_joue 730 autre '')"          oui
  t "rien de connu (le poste) : joue"       "$(tranche_joue '' '' '')"              oui
  [ "$st" = 0 ] && echo "== TOUS OK ==" || echo "== DES CAS ÉCHOUENT =="
  exit "$st"
fi

if [ "${1:-}" = "decider" ]; then
  joue=$(tranche_joue "${E2E_AVANCE_JOURS:-}" "${GITHUB_EVENT_NAME:-}" "${GITHUB_BASE_REF:-}" "${E2E_NAVIGATEURS:-}")
  echo "Tranche : joue=$joue (avance=${E2E_AVANCE_JOURS:-aucune}, événement=${GITHUB_EVENT_NAME:-poste}, base=${GITHUB_BASE_REF:-—}, navigateur=${E2E_NAVIGATEURS:-tous})"
  #  Hors d'Actions (le rejeu du poste), aucune sortie à écrire : la suite entière joue.
  if [ -n "${GITHUB_OUTPUT:-}" ]; then echo "joue=$joue" >> "${GITHUB_OUTPUT:-/dev/null}"; fi
  exit 0
fi

if [ "${1:-}" = "amorces" ]; then echo "$AMORCES_DE_NUIT"; exit 0; fi

echo "usage : $0 decider | amorces | --selftest" >&2
exit 2
