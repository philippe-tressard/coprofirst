#!/usr/bin/env bash
# =============================================================================
#  lib-mep-attente.sh — l'ATTENTE des checks d'une PR par le conducteur de MEP
#
#  POURQUOI. Le 07/12/2026 (v3.134.4), GitHub n'a lancé aucun workflow
#  `pull_request` sur la PR `dev → main` #3289 : zéro check, aucun run pour sa
#  tête. Le conducteur ne savait pas distinguer « les checks vont arriver » de
#  « l'événement est perdu » : il a attendu 90 minutes, puis s'est arrêté sur le
#  délai. Fermer puis rouvrir la PR à la main (événement `reopened`) a lancé les
#  trois workflows en moins de 45 s (#3290). D'ordinaire, le premier run part 3 à
#  6 s après la création de la PR (sept PR vers `main` relues le 08/12).
#
#  Ce module porte la décision de fusion (`verdict_fusion`) et la boucle d'attente,
#  dont les LECTEURS et le GESTE sont injectés : le conducteur lit GitHub et agit,
#  l'autotest rejoue des suites d'observations. Aucun appel réseau ici.
#
#  Lancer : bash scripts/lib/lib-mep-attente.sh --selftest
# =============================================================================

# verdict_fusion nb_checks en_cours rouges etat_github → FUSIONNER | ATTENDRE | STOP
#  🔴 `UNKNOWN` n'est pas un état : c'est GitHub qui calcule encore. Le conducteur du
#  10/11 fusionnait sur la seule fin des checks ; la fusion ne se décide plus que sur
#  `CLEAN`. Une mesure vide fait attendre — le délai de l'appelant tranche.
verdict_fusion() {
  local nb="${1:-}" cours="${2:-}" rouges="${3:-}" etat="${4:-}"
  case "$nb$cours$rouges" in ""|*[!0-9]*) echo ATTENDRE; return ;; esac
  [ "$rouges" -gt 0 ] && { echo STOP; return; }
  { [ "$nb" -eq 0 ] || [ "$cours" -gt 0 ]; } && { echo ATTENDRE; return; }
  case "$etat" in
    CLEAN)                   echo FUSIONNER ;;
    UNKNOWN|"")              echo ATTENDRE ;;
    *)                       echo STOP ;;   # BLOCKED, DIRTY, BEHIND, UNSTABLE, DRAFT…
  esac
}

# verdict_etat_pr état_de_la_PR(OPEN|MERGED|CLOSED|'') → ATTENDRE | FUSIONNEE | FERMEE
#  🔴 Une PR fusionnée garde `mergeStateStatus = UNKNOWN` pour toujours : `verdict_fusion`
#  la lit « GitHub calcule encore ». Le 16/12 à 01:10, #3611 a été fusionnée par un autre
#  geste deux secondes après l'entrée dans l'attente : 90 min, puis STOP sur le délai
#  (#3615). L'état se juge donc AVANT les checks. 🔒 Un état illisible n'est jamais
#  « fusionnée » : il fait attendre, le délai tranche.
verdict_etat_pr() {
  case "${1:-}" in
    MERGED) echo FUSIONNEE ;;
    CLOSED) echo FERMEE ;;
    *)      echo ATTENDRE ;;
  esac
}

# geste_fusion état_de_la_PR → FUSIONNER | DEJA | STOP
#  Le fait avant le geste : une PR fusionnée ne se refusionne pas (`gh pr merge` y
#  échoue), une PR fermée ne se fusionne pas. Un état illisible tente la fusion, dont
#  le conducteur relit ensuite le fait (MERGED).
geste_fusion() {
  case "${1:-}" in
    MERGED) echo DEJA ;;
    CLOSED) echo STOP ;;
    *)      echo FUSIONNER ;;
  esac
}

# verdict_sans_run runs_de_la_tete deja_relancee(oui|non) → ATTENDRE | ROUVRIR | STOP
#  Interrogé quand la PR est restée sans AUCUN check au-delà du seuil. `runs` : le
#  nombre de runs `pull_request` pour la tête de la PR. 🔒 Seul un entier lu vaut
#  mesure : une lecture en échec (sortie vide) n'est jamais « zéro run » — rouvrir
#  sur elle relancerait une CI en cours, et des checks annulés bloquent (#2225).
verdict_sans_run() {
  case "${1:-}" in ""|*[!0-9]*) echo ATTENDRE; return ;; esac
  [ "$1" -gt 0 ] && { echo ATTENDRE; return; }
  [ "${2:-}" = oui ] && echo STOP || echo ROUVRIR
}

# reprise_relance etat_pr relance_demandee(oui|non) rouverte(oui|non) → ROUVRIR | RIEN
#  Un conducteur tué ENTRE la fermeture et la réouverture laisse une PR fermée par lui :
#  la reprise la rouvre. Une PR fermée sans relance consignée ne se touche jamais
#  (fermée à la main, #2688), ni celle déjà rouverte puis refermée par quelqu'un.
reprise_relance() {
  [ "${1:-}" = CLOSED ] && [ "${2:-}" = oui ] && [ "${3:-}" != oui ] && { echo ROUVRIR; return; }
  echo RIEN
}

# attendre_checks lecteur_checks lecteur_runs relancer journal essais pause seuil deja
#   → FUSIONNER | FUSIONNEE | STOP <raison> | DELAI
#  `lecteur_checks` rend « nb en_cours rouges état état_pr » (`COMPTES_CHECKS_JQ`,
#  lib-depot.sh, puis `mergeStateStatus` et `state`) : l'état de la PR se juge d'abord
#  (`verdict_etat_pr`) — fusionnée par un autre geste, elle n'est plus à attendre ni à
#  relancer, même sous un check annulé ; fermée sans fusion, STOP (#3615).
#  `lecteur_runs` le nombre de runs `pull_request` de la tête (vide si illisible),
#  `relancer` ferme puis rouvre la PR (0 si elle est relue ouverte), `journal` reçoit
#  chaque changement. Après `seuil` lectures consécutives à ZÉRO check, les runs se
#  lisent : aucun → une relance, une seule (`deja=oui` si l'état du conducteur en
#  consigne une) ; encore aucun `seuil` lectures après elle → STOP qui le dit.
#  Des runs qui existent sans qu'aucun check ne paraisse (exécuteurs en panne, run en
#  `startup_failure`) ne se relancent pas : rouvrir n'y changerait rien, le délai tranche.
attendre_checks() {
  local lc=$1 lr=$2 relancer=$3 journal=$4 essais=$5 pause=$6 seuil=$7 deja=${8:-non}
  local i mesure nb cours rouges etat pr v precedent="" zero=0 runs
  case "$seuil" in ""|*[!0-9]*|0) seuil=1 ;; esac   # jamais sur une lecture qui n'est pas « 0 check »
  for ((i = 1; i <= essais; i++)); do
    mesure=$("$lc"); read -r nb cours rouges etat pr _ <<<"$mesure"
    case "$(verdict_etat_pr "${pr:-}")" in
      FUSIONNEE) "$journal" "PR fusionnée pendant l'attente (état MERGED) : plus rien à attendre (#3615)"
                 echo FUSIONNEE; return ;;
      FERMEE)    echo "STOP fermée sans fusion pendant l'attente"; return ;;
    esac
    v=$(verdict_fusion "${nb:-}" "${cours:-}" "${rouges:-}" "${etat:-}")
    [ "$v $mesure" != "$precedent" ] && "$journal" "${nb:-?} check(s), ${cours:-?} en cours ou attendu(s), ${rouges:-?} rouge(s), état ${etat:-?} → $v"
    precedent="$v $mesure"
    case "$v" in
      FUSIONNER) echo FUSIONNER; return ;;
      STOP)      echo "STOP ${rouges:-?} rouge(s), état ${etat:-?}"; return ;;
    esac
    case "${nb:-}" in 0) zero=$((zero + 1)) ;; ""|*[!0-9]*) ;; *) zero=0 ;; esac
    if [ "${nb:-}" = 0 ] && [ "$zero" -ge "$seuil" ]; then
      runs=$("$lr")
      case "$(verdict_sans_run "$runs" "$deja")" in
        ROUVRIR) "$journal" "aucun check ni aucun run pull_request pour la tête après $zero lecture(s) : événement perdu — fermeture puis réouverture, une seule fois (#3290)"
                 "$relancer" || { echo "STOP relance impossible : la PR n'est pas relue ouverte après sa fermeture"; return; }
                 deja=oui; zero=0 ;;
        STOP)    echo "STOP aucun run pull_request pour la tête, même après la fermeture et la réouverture de la PR"; return ;;
      esac
    fi
    [ "$i" -lt "$essais" ] && sleep "$pause"
  done
  echo DELAI
}

if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  echecs=0
  premier_deux_mots() { local a b; read -r a b _ <<<"$1"; echo "$a $b"; }
  t() {
    local libelle="$1" att="$2" obtenu; shift 2
    obtenu=$("$@" 2>/dev/null)
    if [ "$obtenu" = "$att" ]; then echo "PASS  $libelle → $obtenu"
    else echo "FAIL  $libelle — attendu « $att », obtenu « $obtenu »"; echecs=$((echecs + 1)); fi
  }
  t "verts et CLEAN : fusionner"               FUSIONNER verdict_fusion 24 0 0 CLEAN
  t "🔴 verts mais UNKNOWN (10/11) : attendre"  ATTENDRE  verdict_fusion 24 0 0 UNKNOWN
  t "🔴 CodeQL vert, CI pas créée (25/12) : attendre" ATTENDRE verdict_fusion 3 5 0 CLEAN
  t "un check en cours"                        ATTENDRE  verdict_fusion 24 1 0 CLEAN
  t "aucun check encore"                       ATTENDRE  verdict_fusion 0 0 0 CLEAN
  t "un rouge : stop"                          STOP      verdict_fusion 24 0 1 UNSTABLE
  t "conflit : stop"                           STOP      verdict_fusion 24 0 0 DIRTY
  t "brouillon : stop"                         STOP      verdict_fusion 24 0 0 DRAFT
  t "mesure vide : attendre, jamais fusionner" ATTENDRE  verdict_fusion "" "" "" ""
  t "aucun run pour la tête : rouvrir"          ROUVRIR  verdict_sans_run 0 non
  t "🔴 aucun run après la relance : stop"       STOP     verdict_sans_run 0 oui
  t "des runs existent : attendre"             ATTENDRE verdict_sans_run 3 non
  t "🔒 lecture des runs illisible : jamais rouvrir" ATTENDRE verdict_sans_run "" non
  t "lecture des runs non numérique"           ATTENDRE verdict_sans_run "erreur" non
  t "fermée par le conducteur, tué avant de rouvrir" ROUVRIR reprise_relance CLOSED oui non
  t "fermée par le conducteur, déjà rouverte"  RIEN     reprise_relance CLOSED oui oui
  t "🔒 fermée sans relance du conducteur : jamais rouverte" RIEN reprise_relance CLOSED non non
  t "ouverte : rien"                           RIEN     reprise_relance OPEN oui non
  #  Les séquences, rejouées par la BOUCLE : chaque lecture des checks consomme une
  #  ligne de `$OBS/checks` ; la relance consigne son passage et, si `$OBS/apres`
  #  existe, remplace la suite par celle d'après la réouverture.
  OBS=$(mktemp -d); trap 'rm -rf "$OBS"' EXIT
  lire_checks_faux() { local k; k=$(cat "$OBS/k" 2>/dev/null || echo 1); echo $((k + 1)) > "$OBS/k"
                       sed -n "${k}p" "$OBS/checks"; }
  lire_runs_faux()   { cat "$OBS/runs"; }
  relancer_faux()    { echo x >> "$OBS/relances"; rm -f "$OBS/k"
                       [ -f "$OBS/apres" ] && { mv "$OBS/apres" "$OBS/checks"; cat "$OBS/runs_apres" > "$OBS/runs"; }
                       return 0; }
  relance_refusee()  { echo x >> "$OBS/relances"; return 1; }
  muet()             { :; }
  scenario() {   # scenario <runs> <checks…> [-- <runs après> <checks après…>]
    rm -f "$OBS"/*; echo "$1" > "$OBS/runs"; shift
    while [ $# -gt 0 ] && [ "$1" != -- ]; do echo "$1" >> "$OBS/checks"; shift; done
    if [ "${1:-}" = -- ]; then shift; echo "$1" > "$OBS/runs_apres"; shift
      while [ $# -gt 0 ]; do echo "$1" >> "$OBS/apres"; shift; done; fi
  }
  relances() { if [ -f "$OBS/relances" ]; then wc -l < "$OBS/relances" | tr -d ' '; else echo 0; fi; }
  Z="0 0 0 BLOCKED"
  #  Le 07/12 : 0 check et 0 run pendant le seuil → une relance → les runs partent → fusion.
  scenario 0 "$Z" "$Z" "$Z" "$Z" -- 3 "$Z" "3 3 0 BLOCKED" "3 0 0 CLEAN"
  t "🔴 PR sans run (07/12) : rouverte, puis fusionnée" FUSIONNER \
    attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 20 0 3 non
  t "…et rouverte une seule fois"              1        relances
  #  Rien ne part après la relance : stop, une seule relance.
  scenario 0 "$Z" "$Z" "$Z" "$Z" -- 0 "$Z" "$Z" "$Z" "$Z" "$Z"
  t "🔴 aucun run après la relance : stop"       "STOP aucun" \
    premier_deux_mots "$(attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 20 0 3 non)"
  t "…sans seconde relance"                    1        relances
  #  Conducteur relancé après une relance déjà faite : pas de seconde réouverture.
  scenario 0 "$Z" "$Z" "$Z" "$Z"
  t "relance déjà faite (reprise) : stop"      "STOP aucun" \
    premier_deux_mots "$(attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 20 0 3 oui)"
  t "…sans relance"                            0        relances
  #  Des runs existent (file d'attente des exécuteurs) : on attend, sans rouvrir.
  scenario 2 "$Z" "$Z" "$Z" "$Z" "$Z" "24 0 0 CLEAN"
  t "runs en file, checks pas encore visibles : attendre puis fusionner" FUSIONNER \
    attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 20 0 3 non
  t "…sans relance"                            0        relances
  #  Lecture des runs en échec : jamais une relance, le délai tranche.
  scenario "" "$Z" "$Z" "$Z" "$Z" "$Z"
  t "🔒 runs illisibles : délai, jamais de relance" DELAI \
    attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 5 0 3 non
  t "…sans relance"                            0        relances
  #  Des checks qui arrivent sous le seuil : aucune lecture des runs, aucune relance.
  scenario 0 "$Z" "$Z" "24 2 0 BLOCKED" "24 0 0 CLEAN"
  t "checks arrivés sous le seuil : fusionner" FUSIONNER \
    attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 20 0 3 non
  t "…sans relance"                            0        relances
  #  La relance échoue (réouverture refusée) : stop qui le dit.
  scenario 0 "$Z" "$Z" "$Z" "$Z"
  t "réouverture refusée : stop"               "STOP relance" \
    premier_deux_mots "$(attendre_checks lire_checks_faux lire_runs_faux relance_refusee muet 20 0 3 non)"
  t "un rouge : stop sans relance"             "STOP 1" \
    premier_deux_mots "$(scenario 0 "3 0 1 UNSTABLE"; attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 20 0 3 non)"
  scenario 0 "" "" "" "" ""
  t "🔒 checks illisibles, seuil à 0 : délai, jamais de relance" DELAI \
    attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 5 0 0 non
  t "…sans relance"                            0        relances
  t "à blanc (une lecture) : délai"            DELAI \
    attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 1 0 3 non
  #  L'ÉTAT de la PR, lu avec ses checks (#3615) : le 16/12 à 01:10, #3611 a été
  #  fusionnée deux secondes après l'entrée dans l'attente — UNKNOWN pour toujours,
  #  90 min d'attente, puis STOP sur le délai.
  t "fusionnée : la PR n'est plus à attendre"  FUSIONNEE verdict_etat_pr MERGED
  t "fermée sans fusion : stop"                FERMEE    verdict_etat_pr CLOSED
  t "ouverte : attendre"                       ATTENDRE  verdict_etat_pr OPEN
  t "🔒 état illisible : attendre, jamais « fusionnée »" ATTENDRE verdict_etat_pr ""
  t "fusionner une PR ouverte"                 FUSIONNER geste_fusion OPEN
  t "🔒 état illisible : la fusion se tente, puis le fait se relit" FUSIONNER geste_fusion ""
  t "🔴 déjà fusionnée : ne pas refusionner"    DEJA      geste_fusion MERGED
  t "fermée : stop"                            STOP      geste_fusion CLOSED
  scenario 3 "22 0 0 UNKNOWN OPEN" "22 0 0 UNKNOWN MERGED" "22 0 0 UNKNOWN MERGED" "22 0 0 UNKNOWN MERGED"
  t "🔴 fusionnée pendant l'attente (16/12) : constatée, pas de délai" FUSIONNEE \
    attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 4 0 3 non
  scenario 3 "38 0 1 UNKNOWN MERGED"
  t "fusionnée avec un check annulé : constatée, pas « non fusionnable »" FUSIONNEE \
    attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 5 0 3 non
  scenario 0 "0 0 0 UNKNOWN MERGED" "0 0 0 UNKNOWN MERGED" "0 0 0 UNKNOWN MERGED" "0 0 0 UNKNOWN MERGED"
  t "fusionnée sans aucun check : constatée" FUSIONNEE \
    attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 5 0 3 non
  t "…sans relance"                            0        relances
  scenario 3 "22 3 0 BLOCKED OPEN" "22 0 0 CLEAN CLOSED"
  t "fermée sans fusion pendant l'attente : stop" "STOP fermée" \
    premier_deux_mots "$(attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 5 0 3 non)"
  scenario 0 "$Z OPEN" "$Z OPEN" "$Z OPEN" "$Z OPEN" -- 3 "$Z OPEN" "3 3 0 BLOCKED OPEN" "3 0 0 CLEAN OPEN"
  t "relance réussie puis relue ouverte : fusionner, aucun stop" FUSIONNER \
    attendre_checks lire_checks_faux lire_runs_faux relancer_faux muet 20 0 3 non
  t "…rouverte une seule fois"                 1        relances
  if [ "$echecs" -eq 0 ]; then
    echo "✓ attente des checks : fusion sur CLEAN seulement, PR sans run rouverte une fois, puis stop ; PR fusionnée pendant l'attente constatée, fermée arrêtée."
    exit 0
  fi
  echo "✗ $echecs décision(s) de l'attente en défaut."
  exit 1
fi
