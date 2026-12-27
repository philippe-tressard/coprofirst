#!/bin/bash
# =============================================================================
#  lib-depot.selftest.sh — éprouve `dossier_git` sur un VRAI worktree (#1226)
#
#  Un test qui ne créerait qu'un clone ne dirait rien : `.git` y est un
#  répertoire, et l'écriture en dur y marchait déjà. Le cas qui a échoué est le
#  worktree, où `.git` est un fichier — il est donc construit ici, dans un
#  dossier temporaire, puis effacé.
#
#  Lancer : bash scripts/lib/lib-depot.selftest.sh   (job CI `test-scripts`)
# =============================================================================
set -u
. "$(dirname "$0")/lib-depot.sh"

fail=0
check() { # description condition(0/1)
    if [ "$2" = 0 ]; then echo "PASS  $1"; else echo "FAIL  $1"; fail=1; fi
}

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
git init -q "$TMP/clone"
git -C "$TMP/clone" -c user.name=t -c user.email=t@t commit -q --allow-empty -m init
git -C "$TMP/clone" worktree add -q "$TMP/wt" -b essai 2>/dev/null

echo "== self-test lib-depot.dossier_git =="
D_CLONE=$(dossier_git "$TMP/clone")
D_WT=$(dossier_git "$TMP/wt")
[ -d "$D_CLONE" ]; check "clone : un répertoire" $?
[ -f "$TMP/wt/.git" ]; check "worktree : .git y est bien un FICHIER (le cas qui échouait)" $?
[ -d "$D_WT" ]; check "worktree : dossier_git rend un répertoire" $?
[ "$D_WT" != "$D_CLONE" ]; check "worktree : son propre répertoire, pas celui du clone" $?
( : > "$D_WT/rejeu-ci.ok" ) 2>/dev/null; check "worktree : une trace s'y écrit" $?
D_HORS=$(dossier_git "$TMP"); r=$?
[ -z "$D_HORS" ] && [ "$r" != 0 ]; check "hors dépôt : chemin vide et code d'échec, jamais « .git »" $?

#  ── La trace du rejeu, liée à l'arbre (#2245) — sur un VRAI historique réécrit ──
echo "== self-test trace du rejeu : le sha change, l'arbre non =="
. "$(dirname "$0")/lib-verdicts-mep.sh"
G="git -C $TMP/clone -c user.name=t -c user.email=t@t"
echo un > "$TMP/clone/f.txt"; $G add f.txt; $G commit -q -m "wip: brouillon"
SHA_AVANT=$($G rev-parse HEAD); ARBRE_AVANT=$($G rev-parse 'HEAD^{tree}')
trace_rejeu_ecrire "$TMP/trace" "$SHA_AVANT" 1700000000 185 0 0 2 1 "$ARBRE_AVANT"
trace_rejeu_lire "$TMP/trace"
[ "$R_SHA" = "$SHA_AVANT" ] && [ "$R_OK" = 185 ] && [ "$R_FAIL" = 0 ] && [ "$R_INC" = 0 ] \
    && [ "$R_SAUTS" = 2 ] && [ "$R_REL" = 1 ] && [ "$R_TREE" = "$ARBRE_AVANT" ]
check "trace : ce qui est écrit se relit, champ par champ" $?
[ "$R_MODE" = complet ] && [ "$R_CONF" = 0 ]; check "trace sans mode donné : complète, rien de confié" $?
v() {  # verdict du point 16 pour la trace lue, devant le HEAD courant
    verdict_rejeu_ci "$R_SHA" "$($G rev-parse HEAD)" "$R_FAIL" "$R_INC" "$R_TREE" "$($G rev-parse 'HEAD^{tree}')"
}
[ "$(v)" = OK ]; check "même commit → OK" $?
#  Le cas du 25/10/2026 : un commit « wip: » réécrit en « feat: », contenu inchangé.
$G commit -q --amend -m "feat: livré"
[ "$($G rev-parse HEAD)" != "$SHA_AVANT" ]; check "reword : le sha a bien changé" $?
[ "$(v)" = OK ]; check "reword à arbre identique → OK, pas de rejeu perdu" $?
SHA_REWORD=$($G rev-parse HEAD)
#  Tout changement de contenu invalide la trace, comme avant.
echo deux >> "$TMP/clone/f.txt"; $G commit -q -a -m "fix: autre contenu"
[ "$(v)" = INCONNU ]; check "contenu modifié → INCONNU" $?
#  Une trace d'avant #2245 (sans TREE) ne vaut que pour son sha.
printf '%s 1700000000 OK=185 FAIL=0 INCONNU=0 SAUTS=2 RELANCES=1\n' "$SHA_AVANT" > "$TMP/ancienne"
trace_rejeu_lire "$TMP/ancienne"
[ -z "$R_TREE" ] && [ "$R_REL" = 1 ]; check "ancienne trace : arbre vide, le reste se relit" $?
#  On revient au commit reword : même arbre que la trace, autre sha — mais la trace n'a pas d'arbre à comparer.
$G checkout -q --detach "$SHA_REWORD"
[ "$(v)" = INCONNU ]; check "ancienne trace, autre sha → INCONNU (jamais OK sans arbre)" $?
[ "$R_MODE" = complet ]; check "ancienne trace (sans mode) : complète par construction" $?
trace_rejeu_lire "$TMP/absente"
[ -z "$R_SHA" ] && [ "$R_OK" = "?" ]; check "trace absente : vide, jamais un sha inventé" $?

#  ── La trace RAPIDE (#2571) : elle ne vaut qu'avec la CI de la PR ──────────────
echo "== self-test trace rapide : la suite complète se lit sur la CI de la PR =="
trace_rejeu_ecrire "$TMP/rapide" "$SHA_AVANT" 1700000000 170 0 0 0 0 "$ARBRE_AVANT" rapide 12
trace_rejeu_lire "$TMP/rapide"
[ "$R_MODE" = rapide ] && [ "$R_CONF" = 12 ] && [ "$R_TREE" = "$ARBRE_AVANT" ]
check "trace rapide : mode et étapes confiées se relisent" $?
e() { [ "$(etat_checks_pr "$1" "$2" "$3")" = "$4" ]; check "checks $1/$2/$3 → $4" $?; }
e 8 0 0 VERT; e 8 2 0 EN_COURS; e 8 0 1 ROUGE; e 8 2 1 ROUGE
e 0 0 0 ABSENT; e "" "" "" ABSENT; e 8 "" 0 ABSENT; e x 0 0 ABSENT
#  Le relevé de GitHub, compté puis jugé (#4064). Le 25/12/2026 (#4079), l'exécution « CI »
#  attendait derrière une autre : la PR montrait 3 checks CodeQL verts, « CLEAN », et rien
#  ne disait que la suite n'avait pas commencé.
c() {   # c <checks, un « nom|status|conclusion » par ligne> <état attendu> <libellé>
  local n
  n=$(jq -Rsc 'split("\n") | map(select(. != "") | split("|") | {name: .[0], status: .[1], conclusion: .[2]}) | {statusCheckRollup: .}' <<<"$1" \
        | jq -r "[$COMPTES_CHECKS_JQ] | map(tostring) | join(\" \")")
  # shellcheck disable=SC2086  # trois comptes, trois arguments
  [ "$(etat_checks_pr $n)" = "$2" ]; check "$3 : $n → $2" $?
}
CODEQL="CodeQL avant dev (python)|COMPLETED|SUCCESS"
REQUIS=$(jq -r '.[] | "\(.)|COMPLETED|SUCCESS"' <<<"${CHECKS_ATTENDUS:-[]}")
[ "$(grep -c . <<<"$REQUIS")" -ge 5 ]; check "au moins cinq checks attendus" $?
c "$CODEQL" EN_COURS "🔴 CodeQL vert, CI en file"
c "$CODEQL
$(sed 1d <<<"$REQUIS")" EN_COURS "un check requis pas encore créé"
c "$CODEQL
$REQUIS" VERT "tous présents et verts"
c "$CODEQL
$(sed '1s/SUCCESS/SKIPPED/' <<<"$REQUIS")" VERT "un requis sauté (arbre déjà jugé)"
c "$CODEQL
$(sed '1s/SUCCESS/CANCELLED/' <<<"$REQUIS")" ROUGE "un requis annulé"
c "Autre|COMPLETED|FAILURE" ROUGE "un rouge se dit sans attendre la CI"
c "" ABSENT "aucun check"
s() { [ "$(verdict_suite_complete "$1" "$2" "$3")" = "$4" ]; check "trace $1, $2, CI ${3:-—} → $4" $?; }
s OK complet ABSENT OK
s OK rapide VERT OK
#  Le cas que ce verdict existe pour fermer : une phase rapide verte lue comme un rejeu.
s OK rapide ABSENT INCONNU
s OK rapide EN_COURS INCONNU
s OK rapide "" INCONNU
s OK rapide ROUGE FAIL
s FAIL rapide VERT FAIL
s INCONNU rapide VERT INCONNU
s OK "" VERT INCONNU
s "" complet VERT INCONNU

#  ── L'envoi d'un lot exige un rejeu vert de CE code (#4214) — de VRAIS `git push` ──
echo "== self-test pre-push : la branche d'un lot =="
RACINE_ICI="$(cd "$(dirname "$0")/../.." && pwd)"
D="$TMP/depot"
git init -q --bare "$TMP/distant.git"
git init -q -b main "$D"
mkdir -p "$D/scripts/lib"; cp "$RACINE_ICI/scripts/lib/lib-depot.sh" "$D/scripts/lib/"
GD="git -C $D -c user.name=t -c user.email=t@t"
$GD add -A; $GD commit -q -m base; $GD remote add origin "$TMP/distant.git"
$GD push -q origin main main:dev 2>/dev/null; $GD fetch -q origin
#  Le seul `pre-push` : les commits de l'essai ne passent pas les contrôles du dépôt.
mkdir "$TMP/hooks"; cp "$RACINE_ICI/.githooks/pre-push" "$TMP/hooks/"; $GD config core.hooksPath "$TMP/hooks"
envoi() {   # envoi <code attendu> <libellé> [VAR=valeur…] — pousse la branche du lot
  local attendu="$1" quoi="$2" r; shift 2
  env -u ENVOI_SANS_REJEU -u SKIP_PRECHECK "$@" git -C "$D" push -q origin "HEAD:refs/heads/lot/essai" > "$TMP/envoi" 2>&1; r=$?
  [ "$r" = "$attendu" ]; check "$quoi" $?
}
$GD checkout -q -b lot/essai
envoi 0 "branche sans rien de neuf : rien à rejouer"
echo un > "$D/f.txt"; $GD add f.txt; $GD commit -q -m "feat: un"
envoi 1 "🔴 un commit jamais rejoué → refusé"
grep -q "rejouer-ci.sh" "$TMP/envoi"; check "le refus nomme la commande" $?
trace_rejeu_ecrire "$D/.git/rejeu-ci.ok" "$($GD rev-parse HEAD)" 1700000000 200 1 0 0 0 "$($GD rev-parse 'HEAD^{tree}')" rapide 4
envoi 1 "🔴 rejeu ROUGE → refusé"
grep -q ROUGE "$TMP/envoi"; check "le refus dit que le rejeu est rouge" $?
trace_rejeu_ecrire "$D/.git/rejeu-ci.ok" "$($GD rev-parse HEAD)" 1700000000 200 0 0 0 0 "$($GD rev-parse 'HEAD^{tree}')" rapide 4
$GD commit -q --amend -m "feat: un, redit"
envoi 0 "rejeu vert du même arbre, message réécrit → passe"
echo deux > "$D/f.txt"; $GD commit -q -a -m "fix: deux"
envoi 1 "🔴 contenu modifié après le rejeu → refusé"
mkdir -p "$D/.git/worktrees/autre"
trace_rejeu_ecrire "$D/.git/worktrees/autre/rejeu-ci.ok" "$($GD rev-parse HEAD)" 1700000000 200 0 0 0 0 "$($GD rev-parse 'HEAD^{tree}')" rapide 4
envoi 0 "rejeu vert lancé d'une autre copie → passe"
echo trois > "$D/f.txt"; $GD commit -q -a -m "fix: trois"
envoi 0 "contournement nommé → passe" ENVOI_SANS_REJEU="travail en cours"
grep -q "travail en cours" "$D/.git/envois-sans-rejeu.log" 2>/dev/null; check "le contournement est journalisé" $?
git -C "$D" push -q origin :refs/heads/lot/essai > /dev/null 2>&1; check "supprimer la branche : rien à rejouer" $?
git -C "$D" push -q origin HEAD:refs/heads/dev > /dev/null 2>&1; [ $? = 1 ]; check "dev garde sa propre règle : le pré-check" $?

[ $fail -eq 0 ] && echo "== TOUS OK ==" || echo "== ÉCHECS =="
exit $fail
