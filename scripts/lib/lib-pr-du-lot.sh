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
#  LE TRAIN (#4064) — la tête de `dev` n'a de PR ouverte qu'une fois `dev → main` ouverte,
#  et le conducteur ne l'ouvre qu'après un pré-check vert : deux INCONNU, donc un refus. Sa
#  preuve est la PR FUSIONNÉE dont `dev` est le commit de fusion, si sa tête a le MÊME ARBRE :
#  ses checks ont jugé ce code. Un autre arbre ne prouve rien : le geste se dit.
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

# choisir_pr_du_train « numéro tête branche »|vide|ILLISIBLE arbre_de_dev arbre_de_la_tête
#   → « TRAIN numéro tête branche » | ABSENTE | ILLISIBLE   — PURE (#4064)
choisir_pr_du_train() {
  case "${1:-}" in "") echo ABSENTE; return ;; ILLISIBLE) echo ILLISIBLE; return ;; esac
  [ -n "${2:-}" ] && [ -n "${3:-}" ] || { echo ILLISIBLE; return; }
  [ "$2" = "$3" ] && echo "TRAIN $1" || echo ABSENTE
}

# branche_ci_du_lot pr_du_lot → la branche dont lire la CI, ou vide. PURE.
#  Vide = INCONNU. Sans PR, rien ne se lit par le nom : une branche homonyme d'une ancienne
#  donnerait les exécutions d'un autre lot, et `dev` celles du train PRÉCÉDENT (#4064).
branche_ci_du_lot() {
  case "${1:-}" in "NOM "*|"SHA "*|"TRAIN "*) echo "${1##* }" ;; esac
  return 0
}

# dire_pr_du_lot pr_du_lot branche_locale [TRAIN|LOT] → ce que l'on sait de la PR, et le geste. PURE.
dire_pr_du_lot() {
  local voie n tete branche
  read -r voie n tete branche <<< "${1:-}"
  case "$voie" in
    NOM)       echo "PR #$n" ;;
    SHA)       echo "PR #$n (branche $branche, retrouvée par son commit de tête)" ;;
    TRAIN)     echo "PR #$n, fusionnée dans dev au même arbre" ;;
    ABSENTE)
      if [ "${3:-}" = TRAIN ]; then
        echo "aucune PR n'a jugé l'arbre de dev : ouvrir d'abord la PR dev → main (\`gh pr create --base main --head dev\`), attendre ses checks, relancer"
      else echo "aucune PR ouverte pour ${2:-?} ni pour ce commit : pousser et ouvrir la PR"; fi ;;
    AMBIGUE)   echo "plusieurs PR ouvertes ont ce commit pour tête — laquelle part ne se devine pas" ;;
    *)         echo "PR non mesurable : GitHub n'a pas répondu (réseau, jeton, gh absent)" ;;
  esac
}

# pr_du_train sha — la PR fusionnée dont `sha` est le commit de fusion, et les deux arbres.
#  L'arbre de sa tête se lit chez GitHub : sa branche, supprimée, n'est plus dans le clone.
pr_du_train() {
  local sha="${1:-}" pr tete arbre=""
  pr=$(gh pr list --base dev --state merged --limit 30 --json number,headRefOid,headRefName,mergeCommit \
         --jq ".[] | select(.mergeCommit.oid == \"$sha\") | \"\(.number) \(.headRefOid) \(.headRefName)\"" 2>/dev/null) || pr=ILLISIBLE
  read -r _ tete _ <<< "$pr"
  [ -n "$tete" ] && arbre=$(gh api "repos/{owner}/{repo}/git/commits/$tete" --jq .tree.sha 2>/dev/null)
  choisir_pr_du_train "$pr" "$(git rev-parse "$sha^{tree}" 2>/dev/null)" "$arbre"
}

# pr_du_lot branche sha [TRAIN|LOT] — les deux lectures, puis le choix. Le SHA ne se cherche
# que si le nom n'a pas suffi ; pour un train sans PR ouverte, celle qui a fait `dev`.
pr_du_lot() {
  local nom sha="${2:-}" par_sha="" choix
  nom=$(gh pr list --head "${1:-}" --state open --limit 1 --json number,headRefOid,headRefName \
          --jq '.[] | "\(.number) \(.headRefOid) \(.headRefName)"' 2>/dev/null) || nom=ILLISIBLE
  case "$nom" in
    *" $sha "*) ;;
    *) #  Un commit jamais poussé rend 422 « No commit found » : une réponse, pas un silence.
       par_sha=$(gh api "repos/{owner}/{repo}/commits/$sha/pulls?per_page=100" \
                   --jq '.[] | "\(.number) \(.state) \(.head.sha) \(.head.ref)"' 2>&1) \
         || case "$par_sha" in *"No commit found"*) par_sha="" ;; *) par_sha=ILLISIBLE ;; esac ;;
  esac
  choix=$(choisir_pr_du_lot "$sha" "$nom" "$par_sha")
  [ "$choix" = ABSENTE ] && [ "${3:-}" = TRAIN ] && choix=$(pr_du_train "$sha")
  echo "$choix"
}

if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  st=0; H=aaaa1111; X=bbbb2222; Y=cccc3333
  # shellcheck source=lib-autotest.sh
  . "$(dirname "${BASH_SOURCE[0]}")/lib-autotest.sh"
  v() { autotest_egal "$1" "$3" "$2" || st=1; }   # ses appels : obtenu, attendu

  #  `gh` est simulé : ce sont les deux LECTURES, leurs échecs compris, qui sont éprouvées.
  GH_NOM=""; GH_NOM_CODE=0; GH_SHA=""; GH_SHA_CODE=0; GH_TRAIN=""; GH_TRAIN_CODE=0; GH_ARBRE=""
  git() { echo arbre-dev; }   # l'arbre du commit jugé
  gh() {
    case "$*" in
      *"--state merged"*) [ -n "$GH_TRAIN" ] && printf '%s\n' "$GH_TRAIN"; return "$GH_TRAIN_CODE" ;;
      *git/commits/*)     [ -n "$GH_ARBRE" ] && printf '%s\n' "$GH_ARBRE"; return 0 ;;
    esac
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

  v "0c lit la branche de la PR, pas la locale" "$(branche_ci_du_lot "SHA 7 $H lot/la-pr")" lot/la-pr
  v "0c d'un lot sans PR : INCONNU" "$(branche_ci_du_lot ABSENTE)" ""
  v "0c, GitHub muet : INCONNU" "$(branche_ci_du_lot ILLISIBLE)" ""
  v "0c, plusieurs PR : INCONNU" "$(branche_ci_du_lot AMBIGUE)" ""

  #  #4064 : la tête de `dev`, avant sa PR vers `main`.
  train() { # description liste code arbre_de_la_tête attendu
    GH_NOM=""; GH_NOM_CODE=0; GH_SHA=""; GH_SHA_CODE=0; GH_TRAIN=$2; GH_TRAIN_CODE=$3; GH_ARBRE=$4
    v "$1" "$(pr_du_lot dev "$H" TRAIN)" "$5"
  }
  train "train : la PR qui a fait dev, au même arbre" "7 $X lot/dernier" 0 arbre-dev "TRAIN 7 $X lot/dernier"
  train "train : dev avait bougé, autre arbre — rien de prouvé" "7 $X lot/dernier" 0 autre ABSENTE
  train "train : arbre de la tête illisible" "7 $X lot/dernier" 0 "" ILLISIBLE
  train "train : dev n'est la fusion d'aucune PR" "" 0 "" ABSENTE
  train "train : GitHub muet" "" 1 "" ILLISIBLE
  GH_TRAIN="7 $X lot/dernier"; GH_TRAIN_CODE=0; GH_ARBRE=arbre-dev
  v "un LOT ne prend jamais la preuve du train" "$(pr_du_lot lot/ici "$H" LOT)" ABSENTE
  v "0c du train : la branche de cette PR" "$(branche_ci_du_lot "TRAIN 7 $X lot/dernier")" lot/dernier
  case "$(dire_pr_du_lot ABSENTE dev TRAIN)" in *"--base main --head dev"*) d=dit ;; *) d=tu ;; esac
  v "train sans preuve : le geste est dit" "$d" dit
  case "$(dire_pr_du_lot ILLISIBLE lot/ici)" in *"aucune PR"*) d=confondu ;; *) d=distinct ;; esac
  v "un silence de GitHub ne se dit pas « aucune PR »" "$d" distinct
  #  Câblage : une recherche de PR recopiée dans un point la referait par le seul nom.
  POINTS="$(dirname "$0")/lib-precheck-lot.sh"
  v "0c et 16 : une seule recherche, partagée" \
    "$(grep -c '^PR_LOT=$(pr_du_lot ' "$POINTS")/$(grep -cE 'gh pr list|--branch "\$BRANCHE"' "$POINTS")" 1/0
  [ "$st" -eq 0 ] && echo "lib-pr-du-lot : tous les cas passent."
  exit "$st"
fi
