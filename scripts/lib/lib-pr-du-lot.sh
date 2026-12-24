#!/usr/bin/env bash
# =============================================================================
#  lib-pr-du-lot.sh — quelle PR ouverte porte ce lot ? Points 0c et 16 (#3996)
#
#  Les deux points cherchaient sur GitHub par le nom de la branche LOCALE. Conduit
#  d'une copie dont la branche portait un autre nom (24/12/2026, train n° 17), le
#  pré-check disait « aucune PR ouverte » d'une PR ouverte et verte : 25 minutes
#  perdues, et un geste conseillé — ouvrir la PR — qui était le mauvais.
#
#  La PR se retrouve par le nom, puis par le SHA de tête. GitHub rend, pour un
#  commit, TOUTES les PR qui le contiennent : dans une pile, celles du dessus aussi.
#  Seule compte une PR OUVERTE dont la TÊTE est exactement ce commit.
#
#  Une lecture en échec rend ILLISIBLE, jamais « aucune PR » (`standards/04` §1).
#
#  Sourcée par `precheck-mep.sh`. Test : bash scripts/lib/lib-pr-du-lot.sh --selftest
# =============================================================================

# choisir_pr_du_lot sha par_nom par_sha → « NOM|SHA numéro tête branche »
#                                         | ABSENTE | AMBIGUE | ILLISIBLE   — PURE
#   par_nom : « numéro tête branche » de la PR ouverte de ce nom, vide, ou ILLISIBLE
#   par_sha : une ligne « numéro état tête branche » par PR contenant le commit, ou idem
#  Une PR trouvée par le nom mais à une autre tête reste rendue si rien ne la bat : le
#  point 16 compare les ARBRES (#2245), et sait dire « pousser d'abord ».
choisir_pr_du_lot() {
  local sha="${1:-}" nom="${2:-}" n etat tete branche trouve="" nb=0
  [ -n "$sha" ] || { echo ILLISIBLE; return; }
  if [ -n "$nom" ] && [ "$nom" != ILLISIBLE ]; then
    read -r n tete branche <<< "$nom"
    [ "$tete" = "$sha" ] && { echo "NOM $n $tete $branche"; return; }
  fi
  if [ "${3:-}" != ILLISIBLE ]; then
    while read -r n etat tete branche; do
      [ "$etat" = open ] && [ "$tete" = "$sha" ] || continue
      nb=$((nb + 1)); trouve="SHA $n $tete $branche"
    done <<< "${3:-}"
  fi
  [ "$nb" -gt 1 ] && { echo AMBIGUE; return; }
  [ "$nb" -eq 1 ] && { echo "$trouve"; return; }
  if [ "$nom" = ILLISIBLE ] || [ "${3:-}" = ILLISIBLE ]; then echo ILLISIBLE; return; fi
  [ -n "$nom" ] && { echo "NOM $nom"; return; }
  echo ABSENTE
}

# branche_ci_du_lot pr_du_lot branche_locale TRAIN|LOT → la branche dont lire la CI, ou vide
#  Vide = INCONNU. Sans PR, seul le train (`dev`, avant sa PR vers `main`) se lit par son
#  nom : la CI d'un lot ne tourne que sur une PR, et une branche locale homonyme d'une
#  ancienne ferait lire les exécutions d'un autre. PURE.
branche_ci_du_lot() {
  case "${1:-}" in
    "NOM "*|"SHA "*) echo "${1##* }" ;;
    ABSENTE) [ "${3:-}" = TRAIN ] && echo "${2:-}" ;;
  esac
  return 0
}

# dire_pr_du_lot pr_du_lot branche_locale → ce que l'on sait de la PR, en clair. PURE.
dire_pr_du_lot() {
  local voie n tete branche
  read -r voie n tete branche <<< "${1:-}"
  case "$voie" in
    NOM)       echo "PR #$n" ;;
    SHA)       echo "PR #$n (branche $branche, retrouvée par son commit de tête)" ;;
    ABSENTE)   echo "aucune PR ouverte pour ${2:-?} ni pour ce commit" ;;
    AMBIGUE)   echo "plusieurs PR ouvertes ont ce commit pour tête — laquelle part ne se devine pas" ;;
    *)         echo "PR non mesurable : GitHub n'a pas répondu (réseau, jeton, gh absent)" ;;
  esac
}

# pr_du_lot branche sha — les deux lectures, puis le choix. Le SHA ne se cherche que si
# le nom n'a pas suffi.
pr_du_lot() {
  local nom sha="${2:-}" par_sha=""
  nom=$(gh pr list --head "${1:-}" --state open --limit 1 --json number,headRefOid,headRefName \
          --jq '.[] | "\(.number) \(.headRefOid) \(.headRefName)"' 2>/dev/null) || nom=ILLISIBLE
  case "$nom" in
    *" $sha "*) ;;
    *) #  Un commit jamais poussé rend 422 « No commit found » : une réponse, pas un silence.
       par_sha=$(gh api "repos/{owner}/{repo}/commits/$sha/pulls?per_page=100" \
                   --jq '.[] | "\(.number) \(.state) \(.head.sha) \(.head.ref)"' 2>&1) \
         || case "$par_sha" in *"No commit found"*) par_sha="" ;; *) par_sha=ILLISIBLE ;; esac ;;
  esac
  choisir_pr_du_lot "$sha" "$nom" "$par_sha"
}

if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  st=0; H=aaaa1111; X=bbbb2222; Y=cccc3333
  # shellcheck source=lib-autotest.sh
  . "$(dirname "${BASH_SOURCE[0]}")/lib-autotest.sh"
  v() { autotest_egal "$1" "$3" "$2" || st=1; }   # ses appels : obtenu, attendu

  #  `gh` est simulé : ce sont les deux LECTURES, leurs échecs compris, qui sont éprouvées.
  GH_NOM=""; GH_NOM_CODE=0; GH_SHA=""; GH_SHA_CODE=0
  gh() {
    case "$1" in
      pr)  [ -n "$GH_NOM" ] && printf '%s\n' "$GH_NOM"; return "$GH_NOM_CODE" ;;
      api) [ -n "$GH_SHA" ] && printf '%s\n' "$GH_SHA"; return "$GH_SHA_CODE" ;;
    esac
  }
  cas() { # description nom code_nom sha code_sha attendu
    GH_NOM=$2; GH_NOM_CODE=$3; GH_SHA=$4; GH_SHA_CODE=$5
    v "$1" "$(pr_du_lot lot/ici "$H")" "$6"
  }
  echo "== self-test lib-pr-du-lot =="
  cas "même nom, même tête : par le nom" "7 $H lot/ici" 0 "" 1 "NOM 7 $H lot/ici"
  cas "nom différent, même SHA (train n° 17)" "" 0 "7 open $H lot/la-pr" 0 "SHA 7 $H lot/la-pr"
  PILE="7 open $H lot/bas
8 open $X lot/milieu
9 open $Y lot/haut"
  cas "pile : seule la PR dont c'est la TÊTE" "" 0 "$PILE" 0 "SHA 7 $H lot/bas"
  cas "pile vue d'un commit qui n'est la tête d'aucune" "" 0 "8 open $X lot/milieu
9 open $Y lot/haut" 0 ABSENTE
  cas "PR fusionnée ou fermée à cette tête : ne compte pas" "" 0 "7 closed $H lot/vieille" 0 ABSENTE
  cas "deux PR ouvertes à cette même tête : on ne choisit pas" "" 0 "7 open $H lot/a
8 open $H lot/b" 0 AMBIGUE
  cas "aucune PR" "" 0 "" 0 ABSENTE
  cas "commit jamais poussé (422) : aucune PR" "" 0 '{"message":"No commit found for SHA: x","status":"422"}' 1 ABSENTE
  cas "GitHub muet aux deux lectures" "" 1 "gh: Bad credentials (HTTP 401)" 1 ILLISIBLE
  cas "nom sans résultat, SHA en échec : illisible, pas « aucune »" "" 0 "error connecting" 1 ILLISIBLE
  cas "nom en échec, SHA sans résultat : illisible" "" 1 "" 0 ILLISIBLE
  cas "nom en échec, SHA trouvé : la PR est prouvée" "" 1 "7 open $H lot/la-pr" 0 "SHA 7 $H lot/la-pr"
  cas "nom pris par une AUTRE PR : le SHA l'emporte" "5 $X lot/ici" 0 "7 open $H lot/la-pr" 0 "SHA 7 $H lot/la-pr"
  cas "commit local pas encore poussé sur sa PR" "5 $X lot/ici" 0 "No commit found" 1 "NOM 5 $X lot/ici"
  cas "nom à une autre tête, SHA en échec : illisible" "5 $X lot/ici" 0 "timeout" 1 ILLISIBLE
  v "sans SHA : illisible" "$(choisir_pr_du_lot "" "7 $H lot/ici" "")" ILLISIBLE

  v "0c lit la branche de la PR, pas la locale" "$(branche_ci_du_lot "SHA 7 $H lot/la-pr" lot/ici LOT)" lot/la-pr
  v "0c d'un lot sans PR : INCONNU" "$(branche_ci_du_lot ABSENTE lot/ici LOT)" ""
  v "0c du train avant sa PR : par son nom" "$(branche_ci_du_lot ABSENTE dev TRAIN)" dev
  v "0c, GitHub muet : INCONNU, même pour le train" "$(branche_ci_du_lot ILLISIBLE dev TRAIN)" ""
  v "0c, plusieurs PR : INCONNU" "$(branche_ci_du_lot AMBIGUE lot/ici LOT)" ""
  case "$(dire_pr_du_lot ILLISIBLE lot/ici)" in *"aucune PR"*) d=confondu ;; *) d=distinct ;; esac
  v "un silence de GitHub ne se dit pas « aucune PR »" "$d" distinct
  #  Câblage : une recherche de PR recopiée dans un point la referait par le seul nom.
  POINTS="$(dirname "$0")/lib-precheck-lot.sh"
  v "0c et 16 : une seule recherche, partagée" \
    "$(grep -c '^PR_LOT=$(pr_du_lot ' "$POINTS")/$(grep -cE 'gh pr list|--branch "\$BRANCHE"' "$POINTS")" 1/0
  [ "$st" -eq 0 ] && echo "lib-pr-du-lot : tous les cas passent."
  exit "$st"
fi
