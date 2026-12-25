#!/usr/bin/env bash
# =============================================================================
#  lib-plage-train.sh — les commits d'un train qui ne sont PAS déjà livrés (#4064)
#
#  POURQUOI. Une MEP dépose le train sur `main` en UN commit (squash), puis `dev` repart
#  de lui. Une branche partie du train d'avant et réunie par un commit de FUSION ramène
#  les commits d'origine dans l'ascendance de `dev` : ils sont livrés, sous un autre SHA, et
#  `origin/main..origin/dev` les rend. Le 26/12/2026, 0d a refusé le train n° 34 (« bump à
#  moitié posé ») pour `bump v4.43.1`, servie depuis la veille.
#
#  LE FAIT LU. Le bump est le dernier commit d'un train : son ARBRE est celui du commit que
#  la MEP a déposé sur `main`. Un bump dont l'arbre est déjà dans `main` est livré, et tout
#  ce dont il descend l'est avec lui. Ni son âge, ni son numéro n'y suffisent : un bump à
#  l'arbre inconnu de `main` reste compté.
#
#  Sourcée par `lib-mep-conduite.sh` (conducteur, points 0d et 0g) et `lib-mep-sans-noeud.sh`
#  (le robot part-il seul ?).
#  Test : bash scripts/lib/lib-plage-train.sh --selftest
# =============================================================================

# plage_du_train base tete → les révisions à passer à `git log`, SANS guillemets :
#  « base..tete ^<bump livré> … ». Illisible : rien, et un code d'échec — jamais une plage
#  vide, que `git log` lirait comme tout l'historique.
plage_du_train() {
  local bumps arbres sha arbre exclus=""
  bumps=$(git log "$1..$2" --grep='^chore(version)' --format='%H %T' 2>/dev/null) || return 1
  if [ -n "$bumps" ]; then
    arbres=$(git log "$1" --format='%T' 2>/dev/null) && [ -n "$arbres" ] || return 1
    while read -r sha arbre; do
      case $'\n'"$arbres"$'\n' in *$'\n'"$arbre"$'\n'*) exclus="$exclus ^$sha" ;; esac
    done <<< "$bumps"
  fi
  echo "$1..$2$exclus"
}

# compter_bumps plage → le nombre de commits de version, vide si la plage est illisible
compter_bumps() {
  local l
  [ -n "${1:-}" ] || return 0
  # shellcheck disable=SC2086  # plusieurs révisions, voulu
  l=$(git log $1 --grep='^chore(version)' --format='%H' 2>/dev/null) || return 0
  [ -n "$l" ] && printf '%s\n' "$l" | wc -l | tr -d ' ' || echo 0
}

if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  st=0
  ICI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  # shellcheck source=lib-autotest.sh
  . "$ICI/lib-autotest.sh"
  # shellcheck source=lib-mep-conduite.sh
  . "$ICI/lib-mep-conduite.sh"
  v() { autotest_egal "$@" || st=1; }
  JETABLE=$(mktemp -d); trap 'rm -rf "$JETABLE"' EXIT
  unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
  cd "$JETABLE" || exit 1
  g() { git -c user.name=essai -c user.email=essai@exemple.test -c commit.gpgsign=false -c core.hooksPath=/dev/null "$@" >/dev/null 2>&1; }
  pose() { echo "$2" > "$1"; g add -A; g commit -m "$3"; }
  echo "== self-test lib-plage-train =="
  g init -b main
  pose version 1.0.0 "feat: v1.0.0 — départ"
  #  Le train 1.1.0 : deux lots, son bump, puis son squash sur main.
  g checkout -b dev; pose lot-a a "feat: lot livré"; pose version 1.1.0 "chore(version): bump v1.1.0"
  g branch parti-du-bump
  g checkout main; g merge --squash dev; g commit -m "feat: v1.1.0 — le train"
  #  `dev` recréée depuis main ; un lot parti du bump y entre par un commit de FUSION.
  g branch -f dev main; g checkout parti-du-bump; pose lot-b b "fix: lot à livrer"
  g checkout dev; g merge --no-ff parti-du-bump -m "fix: lot à livrer (#2)"
  v "le défaut : main..dev rend le bump déjà livré" 1 "$(compter_bumps main..dev)"
  P=$(plage_du_train main dev)
  v "train n° 34 : le bump livré ne compte plus" 0 "$(compter_bumps "$P")"
  v "… et 0d le dit sans bump : à poser" A_POSER "$(verdict_bumps "$(compter_bumps "$P")" 1.1.0 1.1.0 1.1.0)"
  v "0g, conducteur : le feat déjà livré n'élève plus le rang" patch "$(rang_attendu "$(declarations_train "$P")")"
  v "le lot à livrer reste déclaré" "fix: lot à livrer" "$(declarations_train "$P" | sort -u | head -1)"
  g checkout -b un-bump; pose version 1.1.1 "chore(version): bump v1.1.1"
  P=$(plage_du_train main un-bump)
  v "un bump livré, un à livrer : un seul compte" 1 "$(compter_bumps "$P")"
  pose version 1.2.0 "chore(version): bump v1.2.0"
  P=$(plage_du_train main un-bump)
  v "🔒 deux bumps jamais livrés : deux" 2 "$(compter_bumps "$P")"
  v "🔒 … et 0d les refuse" FAIL "$(verdict_bumps "$(compter_bumps "$P")" 1.1.0 1.2.0 1.2.0)"
  #  Le même numéro, mais un arbre que main n'a pas : rien ne prouve qu'il est livré.
  g checkout -b meme-numero main; pose version 1.0.9 "fix: détour"; pose lot-c c "fix: en plus"
  pose version 1.1.0 "chore(version): bump v1.1.0"
  v "🔒 même numéro, autre arbre : toujours compté" 1 "$(compter_bumps "$(plage_du_train main meme-numero)")"
  v "main = dev : une plage, zéro bump" 0 "$(compter_bumps "$(plage_du_train main main)")"
  v "🔒 base illisible : plage vide" "" "$(plage_du_train absente dev)"
  v "🔒 … aucun compte, donc INCONNU" INCONNU "$(verdict_bumps "$(compter_bumps "")" 1.1.0 1.1.0 1.1.0)"
  v "🔒 … et aucun rang : jamais tout l'historique" inconnu "$(rang_attendu "$(declarations_train "")")"
  #  Câblage : une plage nue relue ailleurs referait le défaut.
  v "🔒 plus de plage nue : 0d, 0g, conducteur, robot" "" \
    "$(grep -nE 'origin/main\.\.(HEAD|origin/dev)' "$ICI/lib-precheck-lot.sh" "$ICI/lib-mep-sans-noeud.sh" "$ICI/../poste/conduire-mep.sh" | grep -vE ':[0-9]+: *#')"
  [ "$st" -eq 0 ] && echo "lib-plage-train : tous les cas passent."
  exit "$st"
fi
