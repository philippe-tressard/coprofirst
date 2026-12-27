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
# La nuit ne rejoue que cette suite : les autres tranches ont jugé cet arbre au push.
#
# L'AMORCE DE NUIT (#3454, 15/12/2026) : le cache de Playwright (paquets apt, navigateurs)
# n'est relu par une PR que sous sa propre ref ou sous `main`, et le push de `main` saute
# la suite — seule la nuit peut l'écrire sous `main`, pour les navigateurs qu'elle
# installe. Sans tranche WebKit la nuit, la clé `webkit` n'existait nulle part : deux PR
# ont expiré sur un miroir apt lent, cache manqué. La tranche ordinaire d'un navigateur
# d'AMORCES_DE_NUIT s'INSTALLE donc la nuit (son cache s'enregistre), sans jouer ses tests.
# Deux sorties : `joue` (la tranche s'installe), `teste` (ses tests jouent).
#
# LES TRANCHES ORDINAIRES D'UNE MEP (#4215) : quand le lot les a déjà jouées sur cet arbre, à
# la version près (`arbre_du_lot.py`, `E2E_ORDINAIRE_PROUVEE=oui`), elles ne rejouent pas sur
# la PR `dev → main` ni au push de `main`. La suite avancée, elle, y joue : tout le bureau,
# avec la vraie version.
#
# DANS LE DOUTE, ON JOUE : un événement inconnu fait jouer toutes les tranches. Seuls
# trois cas, nommés, sautent les tests.
#
# 🔒 Les étapes de la tranche lisent la sortie `joue` (`api/tests/test_ci_suite_deux_ans.py`),
# et le juge de l'arbre déjà jugé exige que l'étape des tests ait conclu `success` dans
# CHAQUE tranche : une tranche sautée ne prouve rien (`arbre_deja_vert.py`).
#
#   tranche-e2e.sh decider     # E2E_AVANCE_JOURS, GITHUB_EVENT_NAME, GITHUB_BASE_REF,
#                              # E2E_NAVIGATEURS
#   tranche-e2e.sh amorces     # AMORCES_DE_NUIT, que le garde-fou confronte à la matrice
#   tranche-e2e.sh --selftest
set -euo pipefail

# Les navigateurs qu'aucune tranche avancée n'installe la nuit. 🔒 `test_ci_suite_deux_ans.py` :
# chaque navigateur de la matrice s'installe la nuit, et une amorce sert.
AMORCES_DE_NUIT="webkit"

# PURE — « oui » ou « non ». $1 : jours d'avance de l'horloge (vide : l'horloge réelle),
# $2 : l'événement, $3 : la branche visée par une PR, $4 : « oui » si le lot l'a déjà jouée.
tranche_joue() {
  local avance="${1:-}" evenement="${2:-}" base="${3:-}" prouvee="${4:-}"
  if [ -n "$avance" ]; then
    #  La suite avancée : pas sur une PR qui ne vise pas `main`.
    if [ "$evenement" = pull_request ] && [ "$base" != main ]; then echo non; return 0; fi
  else
    #  Les tranches ordinaires : pas la nuit, qui ne rejoue que la suite avancée.
    if [ "$evenement" = schedule ]; then echo non; return 0; fi
    if [ "$prouvee" = oui ]; then
      case "$evenement:$base" in pull_request:main|push:) echo non; return 0 ;; esac
    fi
  fi
  echo oui
}

# PURE — la tranche s'installe-t-elle (et enregistre-t-elle son cache) ? Partout où ses
# tests jouent, et la nuit pour l'amorce de son navigateur. $4 : le navigateur, $5 : prouvée.
tranche_installe() {
  local evenement="${2:-}" navigateur="${4:-}"
  if [ "$(tranche_joue "$1" "$2" "$3" "${5:-}")" = oui ]; then echo oui; return 0; fi
  if [ "$evenement" = schedule ] && [ -z "${1:-}" ] && [ -n "$navigateur" ] \
    && [[ " $AMORCES_DE_NUIT " == *" $navigateur "* ]]; then
    echo oui; return 0
  fi
  echo non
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
  t "ordinaire, la nuit : sautée"           "$(tranche_joue '' schedule '')"        non
  t "événement inconnu : tout joue"         "$(tranche_joue 730 autre '')"          oui
  t "ordinaire prouvée, PR vers main : non" "$(tranche_joue '' pull_request main oui)" non
  t "ordinaire prouvée, push de main : non" "$(tranche_joue '' push '' oui)"          non
  t "ordinaire prouvée, PR vers dev : oui"  "$(tranche_joue '' pull_request dev oui)" oui
  t "ordinaire prouvée, à la demande : oui" "$(tranche_joue '' workflow_dispatch '' oui)" oui
  t "ordinaire NON prouvée, vers main : oui" "$(tranche_joue '' pull_request main non)" oui
  t "preuve illisible, vers main : oui"     "$(tranche_joue '' pull_request main '')" oui
  t "🔴 deux ans, prouvée ou non : jouée"   "$(tranche_joue 730 pull_request main oui)" oui
  t "rien de connu (le poste) : joue"       "$(tranche_joue '' '' '')"              oui
  i() { autotest_egal "$1" "$3" "$2" || st=1; }
  i "amorce WebKit, la nuit : s'installe"   "$(tranche_installe '' schedule '' webkit)"   oui
  i "Chromium ordinaire, la nuit : non"     "$(tranche_installe '' schedule '' chromium)" non
  i "sans navigateur, la nuit : non"        "$(tranche_installe '' schedule '' '')"       non
  i "sous-chaîne d'une amorce : non"        "$(tranche_installe '' schedule '' kit)"      non
  i "ordinaire prouvée : ne s'installe pas" "$(tranche_installe '' pull_request main chromium oui)" non
  i "deux ans, la nuit : s'installe"        "$(tranche_installe 730 schedule '' chromium)" oui
  i "deux ans, PR vers dev : non"           "$(tranche_installe 730 pull_request dev chromium)" non
  i "amorce, PR vers dev : s'installe"      "$(tranche_installe '' pull_request dev webkit)" oui
  [ "$st" = 0 ] && echo "== TOUS OK ==" || echo "== DES CAS ÉCHOUENT =="
  exit "$st"
fi

if [ "${1:-}" = "decider" ]; then
  set -- "${E2E_AVANCE_JOURS:-}" "${GITHUB_EVENT_NAME:-}" "${GITHUB_BASE_REF:-}" "${E2E_NAVIGATEURS:-}" "${E2E_ORDINAIRE_PROUVEE:-}"
  joue=$(tranche_installe "$@")
  teste=$(tranche_joue "$1" "$2" "$3" "$5")
  echo "Tranche : joue=$joue teste=$teste (déjà jouée par le lot=${5:-non}, avance=${1:-aucune}, événement=${2:-poste}, base=${3:-—}, navigateur=${4:-tous})"
  #  Hors d'Actions (le rejeu du poste), aucune sortie à écrire : la suite entière joue.
  if [ -n "${GITHUB_OUTPUT:-}" ]; then printf 'joue=%s\nteste=%s\n' "$joue" "$teste" >> "${GITHUB_OUTPUT:-/dev/null}"; fi
  exit 0
fi

if [ "${1:-}" = "amorces" ]; then echo "$AMORCES_DE_NUIT"; exit 0; fi

echo "usage : $0 decider | amorces | --selftest" >&2
exit 2
