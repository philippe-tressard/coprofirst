#!/bin/sh
# =============================================================================
#  lib-depot.sh — où vivent les traces du poste : le répertoire git DU clone
#
#  Le pré-check, le rejeu de la CI et le hook `pre-push` déposent leurs traces
#  (`precheck-mep.ok`, `rejeu-ci.ok`, `pr-brief.md`, `erreur-corrigee`,
#  `reecriture-dev`) dans le répertoire git, hors de l'arbre versionné.
#
#  🔴 Ils l'écrivaient `.git/…`, en dur (#1226, 24/09/2026). Dans un worktree
#  (`git worktree add`), `.git` est un FICHIER qui pointe ailleurs : le rejeu
#  complet finissait sur « .git/rejeu-ci.ok: Not a directory », la trace n'était
#  jamais écrite, et le point 16 restait INCONNU. Deux sessions travaillant en
#  parallèle sur le même clone, c'est pourtant le worktree qui les sépare
#  (`standards/13-outillage-claude-code.md` §10).
#
#  `--absolute-git-dir` rend le répertoire PROPRE au worktree : une trace y
#  porte le commit de ce worktree-là, et ne peut pas être prise pour celle du
#  clone principal.
#
#  POSIX : sourcé aussi par `.githooks/pre-push`, qui tourne sous `sh`.
#  Self-test : bash scripts/lib/lib-depot.selftest.sh
# =============================================================================

# dossier_git [répertoire] — chemin absolu du répertoire git, vide et code ≠ 0
# hors d'un dépôt (l'appelant décide : un chemin vide n'est pas « .git »).
dossier_git() {
    git -C "${1:-.}" rev-parse --absolute-git-dir 2>/dev/null
}

# dossier_git_commun [répertoire] — le répertoire git PARTAGÉ par le clone et tous ses
# worktrees, absolu ; vide et code ≠ 0 hors d'un dépôt. Ce qui vaut pour le poste
# entier s'y range — la déclaration d'une exception du pré-check, l'état du
# conducteur de MEP (#2631) —, ce qui vaut pour un lot va dans `dossier_git`.
dossier_git_commun() {
    git -C "${1:-.}" rev-parse --path-format=absolute --git-common-dir 2>/dev/null
}

# Les checks que `ci.yml` rend sur TOUTE PR, au nom près. GitHub n'inscrit un check qu'au
#  départ de son job : tant que l'exécution attend, la PR ne montre que les autres. Le
#  25/12/2026 (#4079, #4064), trois checks CodeQL verts et « CLEAN » — `dev` n'est pas
#  protégée — se lisaient comme une CI verte. Un check attendu et absent compte donc comme
#  en cours. 🔒 `test_ci_arbre_deja_vert.py` confronte la liste à `ci.yml`.
CHECKS_ATTENDUS='["Lint Python (Ruff)", "Tests Python (pytest)", "Scripts d'"'"'infra (syntaxe + self-tests)", "Build SvelteKit", "Tests de navigateur (Playwright)"]'

# Les trois comptes des checks d'une PR, en filtre jq sur `statusCheckRollup` :
# tous, en cours (non terminés, ou attendus et absents), rouges (terminés autrement que
# SUCCESS, SKIPPED ou NEUTRAL). Lus par le point 16 du pré-check ET par le conducteur de
# MEP : écrits une fois, ils ne peuvent pas compter deux choses différentes.
COMPTES_CHECKS_JQ="(.statusCheckRollup | length), (([.statusCheckRollup[] | select(.status != \"COMPLETED\")] | length) + (($CHECKS_ATTENDUS - [.statusCheckRollup[].name]) | length)), ([.statusCheckRollup[] | select(.status == \"COMPLETED\" and .conclusion != \"SUCCESS\" and .conclusion != \"SKIPPED\" and .conclusion != \"NEUTRAL\")] | length)"

# ── La trace du rejeu de la CI (`rejeu-ci.ok`) : UN format, écrit et lu ici ────
#  `rejouer-ci.sh` l'écrit, le point 16 du pré-check la lit : deux copies du format
#  divergeaient au premier champ ajouté (SAUTS en #1734, RELANCES en #1809, TREE en
#  #2245). Elle porte le sha du commit rejoué ET l'arbre git (`HEAD^{tree}`) : le
#  rejeu mesure le code, pas l'historique — un reword ou un squash change le premier
#  et laisse le second (#2245). Depuis #2571, elle porte aussi son MODE : le rejeu
#  ordinaire s'arrête à la phase rapide et CONFIE les étapes lentes (pytest, e2e) à la
#  CI de la PR — `rapide`, avec leur nombre ; `--complet` les joue ici — `complet`.

# trace_rejeu_ecrire fichier sha epoch ok fail inconnu sauts relances arbre [mode confiées]
trace_rejeu_ecrire() {
    printf '%s %s OK=%d FAIL=%d INCONNU=%d SAUTS=%d RELANCES=%d TREE=%s MODE=%s CONFIEES=%d\n' \
        "$2" "$3" "$4" "$5" "$6" "$7" "$8" "$9" "${10:-complet}" "${11:-0}" > "$1"
}

# trace_rejeu_lire fichier — pose R_SHA R_OK R_FAIL R_INC R_SAUTS R_REL R_TREE R_MODE R_CONF.
#  Une trace d'avant #2571 n'a pas de mode : elle était complète par construction.
#  Trace absente : tout vide, R_OK="?". Une trace d'avant un champ le laisse vide
#  (le verdict lit alors la trace pour son seul sha) ; `read` le fait seul, mais la
#  suite de noms doit rester COMPLÈTE : sans le dernier, R_REL avalerait le reste.
trace_rejeu_lire() {
    R_SHA=""; R_OK="?"; R_FAIL=""; R_INC=""; R_SAUTS=""; R_REL=""; R_TREE=""; R_MODE=""; R_CONF=""
    [ -f "$1" ] || return 0
    read -r R_SHA _ R_OK R_FAIL R_INC R_SAUTS R_REL R_TREE R_MODE R_CONF _ < "$1"
    R_FAIL=${R_FAIL#FAIL=}; R_INC=${R_INC#INCONNU=}; R_OK=${R_OK#OK=}
    R_SAUTS=${R_SAUTS#SAUTS=}; R_REL=${R_REL#RELANCES=}; R_TREE=${R_TREE#TREE=}
    R_MODE=${R_MODE#MODE=}; R_CONF=${R_CONF#CONFIEES=}
    R_MODE=${R_MODE:-complet}; R_CONF=${R_CONF:-0}
}

# ── Ce qu'une trace RAPIDE vaut : rien sans la CI de la PR (#2571) — PURES ─────
#  La phase rapide ne joue ni pytest ni les tests de navigateur : la suite complète
#  est jugée par la CI de la PR, sur le MÊME arbre. Une trace rapide sans CI verte
#  rend INCONNU, jamais OK — et une CI illisible ne se lit pas comme verte.

# etat_checks_pr checks en_cours rouges → VERT | ROUGE | EN_COURS | ABSENT
etat_checks_pr() {
    [ -n "${1:-}" ] && [ -n "${2:-}" ] && [ -n "${3:-}" ] || { echo ABSENT; return; }
    case "$1$2$3" in *[!0-9]*) echo ABSENT; return ;; esac
    [ "$1" -eq 0 ] && { echo ABSENT; return; }
    [ "$3" -gt 0 ] && { echo ROUGE; return; }
    [ "$2" -gt 0 ] && { echo EN_COURS; return; }
    echo VERT
}

# verdict_suite_complete verdict_de_la_trace mode etat_de_la_ci → OK | FAIL | INCONNU
verdict_suite_complete() {
    case "${1:-}" in OK) ;; FAIL) echo FAIL; return ;; *) echo INCONNU; return ;; esac
    case "${2:-}" in
        complet) echo OK ;;
        rapide)  case "${3:-}" in VERT) echo OK ;; ROUGE) echo FAIL ;; *) echo INCONNU ;; esac ;;
        *)       echo INCONNU ;;
    esac
}

#  Le rejeu mesure le CODE, pas l'historique (#2245) : un reword ou un squash change le sha, pas
#  l'arbre. La trace vaut si le sha OU l'arbre (`$5` trace, `$6` HEAD) est le même ; arbre absent :
#  INCONNU. Deux lecteurs : le point 16 du pré-check, et le hook `pre-push` (#4214). — PURE
verdict_rejeu_ci() {       # $1 = sha trace, $2 = HEAD, $3 = nb FAIL, $4 = nb INCONNU, $5 = arbre trace, $6 = arbre HEAD
    [ -z "$1" ] || [ -z "$2" ] && { echo INCONNU; return; }
    [ "$1" != "$2" ] && { [ -n "${5:-}" ] && [ "${5:-}" = "${6:-}" ] || { echo INCONNU; return; }; }
    case "$3$4" in (*[!0-9]*|"") echo INCONNU; return ;; esac
    [ "$3" -gt 0 ] && { echo FAIL; return; }
    [ "$4" -gt 0 ] && { echo INCONNU; return; }
    echo OK
}

# rejeu_du_poste sha arbre [répertoire] → OK | FAIL | INCONNU (#4214)
#  Un rejeu de CE code, d'où qu'il ait été lancé : la trace d'une autre copie du même
#  clone vaut autant, puisqu'elle juge l'arbre et non le dossier.
rejeu_du_poste() {
    _rp_vu=INCONNU
    _rp_commun=$(dossier_git_commun "${3:-.}") || { echo INCONNU; return; }
    for _rp_trace in "$_rp_commun/rejeu-ci.ok" "$_rp_commun"/worktrees/*/rejeu-ci.ok; do
        [ -f "$_rp_trace" ] || continue
        trace_rejeu_lire "$_rp_trace"
        case "$(verdict_rejeu_ci "$R_SHA" "$1" "$R_FAIL" "$R_INC" "$R_TREE" "$2")" in
            OK) echo OK; return ;;
            FAIL) _rp_vu=FAIL ;;
        esac
    done
    echo "$_rp_vu"
}

# ── Le pré-check couvre-t-il ce qui part ? (#2908) — PURE ─────────────────────
#  `precheck-mep.sh` écrit `precheck-mep.ok` = « <sha couvert> <epoch> » quand il
#  autorise. Deux lecteurs, une règle : le hook `pre-push` (vers `dev`/`main`) et
#  `conduire-mep.sh`, qui fusionnait un lot sans jamais lire cette trace — le
#  pré-check, « seul filtre entre un lot et la production », n'y tenait que par la
#  consigne.
#  Au-delà de 2 h, l'état des RPi a pu changer. Un autre commit n'est couvert que si
#  son ARBRE est celui du commit vérifié (un merge qui ne change rien, #2245) —
#  mesuré par l'appelant : « oui », « non », ou vide quand il n'a pas pu le mesurer.
AGE_MAX_PRECHECK_S=7200

# verdict_trace_precheck contenu_de_la_trace sha_qui_part maintenant arbres_egaux
#   → « OK » | « REFUS: <raison> »
verdict_trace_precheck() {
    _vt_sha=""; _vt_quand=""
    [ -n "${2:-}" ] || { echo "REFUS: commit qui part illisible"; return; }
    [ -n "${1:-}" ] || { echo "REFUS: aucun pré-check enregistré"; return; }
    read -r _vt_sha _vt_quand _ <<EOT
$1
EOT
    case "$_vt_quand" in ''|*[!0-9]*) echo "REFUS: trace de pré-check illisible"; return ;; esac
    _vt_age=$(( ${3:-0} - _vt_quand ))
    [ "$_vt_age" -gt "$AGE_MAX_PRECHECK_S" ] && {
        echo "REFUS: pré-check trop ancien ($(( _vt_age / 60 )) min) — l'état des RPi a pu changer"; return; }
    [ "$_vt_sha" = "$2" ] && { echo OK; return; }
    [ "${4:-}" = oui ] && { echo OK; return; }
    echo "REFUS: pré-check passé sur $(printf '%s' "$_vt_sha" | cut -c1-7)…, or c'est $(printf '%s' "$2" | cut -c1-7)… qui part"
}
