#!/usr/bin/env bash
# =============================================================================
#  conduire-mep.sh — le conducteur de MEP, versionné (#2631)
#
#  Du lot vérifié jusqu'à la production constatée, sans geste de mémoire :
#    1. le lot (PR vers `dev`) : fusionné quand ses checks sont verts ET que
#       GitHub dit `CLEAN` — jamais pendant `UNKNOWN` ;
#    2. la VERSION du train posée sur `dev`, calculée de `main` et des préfixes des
#       commits du train (`feat` → mineure, `!` → majeure, sinon correctif) : un lot
#       n'emporte plus de numéro ;
#    3. une seule PR `dev → main`, titrée de cette version ; ses checks verts et
#       `CLEAN`, hors de la fenêtre de bascule de la nuit ;
#    4. après la fusion : `dev` recréée depuis `main`, les PR qui visaient `dev`
#       ramenées dessus — reciblées, ou ROUVERTES si GitHub les a fermées (#2619) ;
#       une PR fermée à la main reste fermée, et le journal la nomme (#2688) ;
#    5. « Déployé: <sha> » attendu sur le nœud ACTIF, puis `precheck-mep.sh
#       --post-mep`, la veille de sécurité relancée sur `main`, puis le robot du site de
#       l'éditeur, une fois la release publiée (`lib-mep-robot-site.sh`, #3753).
#
#  REPRISE. Chaque étape vérifie son fait avant d'agir, et l'état (PR `dev → main`,
#  PR suivies) est écrit dans le répertoire git commun : un conducteur tué reprend
#  là où il en était en le relançant avec les mêmes arguments. Un verrou empêche
#  deux conducteurs ; celui d'un conducteur mort se reprend seul.
#
#  Les DÉCISIONS sont des fonctions pures de `scripts/lib/lib-mep-conduite.sh` et,
#  pour l'attente des checks (dont la PR sans aucun run, rouverte une fois : #3290),
#  de `scripts/lib/lib-mep-attente.sh` — éprouvées par leur `--selftest` dans le job
#  `test-scripts`. Ce script mesure et agit.
#
#  Usage :
#    bash scripts/poste/conduire-mep.sh --lot <n°|-> --titre "<préfixe>: {version} — …" \
#         --corps <fichier> [--a-blanc]
#    bash scripts/poste/conduire-mep.sh --selftest
#
#  Le pré-check (`precheck-mep.sh`) se passe AVANT, dans la copie d'où l'on conduit :
#  sa trace doit couvrir la tête du lot (ou `dev` pour `--lot -`), depuis moins de
#  2 h — sinon le conducteur s'arrête (#2908).
#
#  `--lot -` : rien à fusionner dans `dev` (le train y est déjà). `{version}` est
#  remplacé par la version calculée. `--a-blanc` : tout est mesuré et décidé, la
#  version est même posée dans une copie jetable, mais rien n'est fusionné, poussé,
#  créé, rouvert ni relancé, et aucun état n'est écrit.
#
#  `--sans-noeud` : d'une machine sans SSH vers les nœuds — le robot des signalements
#  (#3735). Pré-check de ce qui se mesure d'ici (`precheck-sans-noeud.sh`), un train qui
#  part SEUL, la version que le site annonce pour preuve (`lib-mep-sans-noeud.sh`) :
#  `--etat <script>` rend cette annonce. `--garde <script>` : rejoué juste avant
#  chaque fusion ; un code non nul la retient. Code de sortie 3 : reporté, rien d'anormal.
# =============================================================================
set -uo pipefail
# shellcheck source=../lib/lib-poste-gnu.sh
. "$(dirname "$0")/../lib/lib-poste-gnu.sh"
poste_gnu_poser "$@"   # macOS : les outils GNU en tête du PATH, comme Git Bash et la CI (#2419)

RACINE_DEPOT="$(cd "$(dirname "$0")/../.." && pwd)"
if [ "${1:-}" = "--selftest" ]; then
  bash "$RACINE_DEPOT/scripts/lib/lib-mep-attente.sh" --selftest || exit 1
  bash "$RACINE_DEPOT/scripts/lib/lib-mep-sans-noeud.sh" --selftest || exit 1
  bash "$RACINE_DEPOT/scripts/lib/lib-mep-robot-site.sh" --selftest || exit 1
  exec bash "$RACINE_DEPOT/scripts/lib/lib-mep-conduite.sh" --selftest
fi
cd "$RACINE_DEPOT" || exit 1
# shellcheck source=../lib/lib-mep-conduite.sh
. "$RACINE_DEPOT/scripts/lib/lib-mep-conduite.sh"   # décisions ; charge lib-verdicts-mep (rang, parité)
. "$RACINE_DEPOT/scripts/lib/lib-depot.sh"          # répertoire commun, comptes des checks
. "$RACINE_DEPOT/scripts/lib/lib-mep-sans-noeud.sh" # le train seul, la version publiée (#3735)
. "$RACINE_DEPOT/scripts/lib/lib-mep-dev.sh"        # les gestes sur `dev` et les PR qui la visent
. "$RACINE_DEPOT/scripts/lib/lib-mep-robot-site.sh" # la version proposée au site de l'éditeur (#3753)

. "$RACINE_DEPOT/scripts/lib/lib-role.sh"           # les nœuds : une table, jamais recopiée
RPI1="${RPI1:-$(noeud_ssh rpi1)}"
RPI2="${RPI2:-$(noeud_ssh rpi2)}"
DELAI_CHECKS_MIN=${DELAI_CHECKS_MIN:-90}     # la CI d'une PR : ~20 min, « Images » comprise
DELAI_DEPLOYE_MIN=${DELAI_DEPLOYE_MIN:-60}   # images de la CI ~15 min, secours local à 30 min
PAUSE_S=${PAUSE_S:-60}
#  Une PR sans AUCUN check au-delà de ce délai : ses runs se lisent, et aucun → relance
#  (#3290). D'ordinaire le premier run part 3 à 6 s après la création de la PR.
SEUIL_SANS_RUN_MIN=${SEUIL_SANS_RUN_MIN:-5}
ESSAIS_DEV=${ESSAIS_DEV:-24}; PAUSE_DEV_S=${PAUSE_DEV_S:-5}   # suppression asynchrone de dev : 2 min au plus (#2676)
#  Réorientation asynchrone des PR de la `dev` supprimée : ne pas conclure avant 2 min (#3568).
DELAI_REORIENTATION_S=${DELAI_REORIENTATION_S:-120}; PAUSE_PASSES_S=${PAUSE_PASSES_S:-15}; PASSES_MAX=${PASSES_MAX:-16}

unset ETAT_DU_SITE   # l'annonce ne se lit que sur option : au poste, c'est le site qu'on lit
LOT=""; TITRE=""; CORPS=""; A_BLANC=""; SANS_NOEUD=""; GARDE=""; SITE="${SITE:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --lot)     LOT=${2:-}; shift 2 ;;
    --titre)   TITRE=${2:-}; shift 2 ;;
    --corps)   CORPS=${2:-}; shift 2 ;;
    --a-blanc) A_BLANC=1; shift ;;
    --sans-noeud) SANS_NOEUD=1; shift ;;
    --etat)    ETAT_DU_SITE=${2:-}; [ -f "$ETAT_DU_SITE" ] || { echo "état introuvable : ${ETAT_DU_SITE:-?}"; exit 2; }; export ETAT_DU_SITE; shift 2 ;;
    --garde)   GARDE=${2:-}; [ -f "$GARDE" ] || { echo "garde introuvable : ${GARDE:-?}"; exit 2; }; shift 2 ;;
    *) echo "argument inconnu : $1 (voir l'en-tête)"; exit 2 ;;
  esac
done
[ -n "$LOT" ] && [ -n "$TITRE" ] && [ -f "$CORPS" ] || {
  echo "usage : conduire-mep.sh --lot <n°|-> --titre \"…{version}…\" --corps <fichier> [--a-blanc]"; exit 2; }

dire() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
stop() { dire "STOP — $*"; exit 1; }
reporter() { dire "REPORTÉ — $*"; exit 3; }
g()    { timeout -k 5 60 gh "$@" </dev/null; }
# shellcheck source=../lib/lib-ssh-poste.sh
. "$RACINE_DEPOT/scripts/lib/lib-ssh-poste.sh" || { echo "ERREUR : lib-ssh-poste.sh illisible — sans sur(), aucun nœud ne serait lu (#3466)" >&2; exit 2; }   # sur() : le SSH du poste, une fois
#  Un geste qui ÉCRIT (GitHub, dépôt distant, état) passe par ici : à blanc, il se dit.
agir() { local quoi=$1; shift
  if [ -n "$A_BLANC" ]; then dire "À BLANC — $quoi"; return 0; fi
  dire "$quoi"; "$@"; }

# ── Verrou et état, dans le répertoire git commun ────────────────────────────
COMMUN=$(dossier_git_commun) || stop "répertoire git introuvable"
VERROU="$COMMUN/conduite-mep.verrou"; ETAT="$COMMUN/conduite-mep.etat"
etat_lire()   { sed -n "s/^$1=//p" "$ETAT" 2>/dev/null | tail -1; }
etat_ecrire() { [ -n "$A_BLANC" ] && return 0; printf '%s=%s\n' "$1" "$2" >> "$ETAT"; }
if [ -z "$A_BLANC" ]; then
  PID_LU=$(cat "$VERROU" 2>/dev/null); VIVANT=non
  [ -n "$PID_LU" ] && kill -0 "$PID_LU" 2>/dev/null && VIVANT=oui
  case "$(verdict_verrou "$PID_LU" "$VIVANT")" in
    REFUSER)   stop "un conducteur tourne déjà (pid $PID_LU)" ;;
    REPRENDRE) dire "verrou du conducteur $PID_LU, mort : repris" ;;
  esac
  echo $$ > "$VERROU"; trap 'rm -f "$VERROU"' EXIT
fi

# ── Mesures ──────────────────────────────────────────────────────────────────
lire_version() { git show "$1:front/package.json" 2>/dev/null | grep -m1 '"version"' | cut -d'"' -f4; }
etat_pr()      { g pr view "$1" --json state,baseRefName --jq '.state + " " + .baseRefName' 2>/dev/null; }
#  « nb en_cours rouges mergeStateStatus state » : l'état de la PR, lu dans la même
#  requête que ses checks, dit une PR fusionnée ou fermée pendant l'attente (#3615).
checks_pr()    { g pr view "$1" --json statusCheckRollup,mergeStateStatus,state \
                   --jq "[$COMPTES_CHECKS_JQ, .mergeStateStatus, .state] | map(tostring) | join(\" \")" 2>/dev/null; }
synchroniser() { timeout -k 5 60 git fetch -q origin --prune 2>/dev/null || dire "fetch en échec — la suite lit l'état d'avant"; }

# consigne clé n° → oui | non : l'état du conducteur consigne-t-il `clé` pour la PR n° ?
consigne() { local _s; _s=$(sed -n "s/^$1=//p" "$ETAT" 2>/dev/null || true)
             grep -qE "^$2( |\$)" <<<"$_s" && echo oui || echo non; }

#  Les lecteurs et le geste de `attendre_checks` (lib-mep-attente.sh), sur la PR `$CIBLE`.
#  Elle les appelle dans une substitution : tout ce qu'ils disent part sur stderr — pour
#  garder la trace d'une conduite, rediriger les deux (`… > conduite.log 2>&1`).
lire_checks_cible() { checks_pr "$CIBLE"; }
lire_runs_cible() {   # le nombre de runs `pull_request` de la tête ; vide si illisible
  local tete; tete=$(g pr view "$CIBLE" --json headRefOid --jq .headRefOid 2>/dev/null)
  [ -n "$tete" ] && g run list --commit "$tete" --event pull_request --limit 50 \
                      --json databaseId --jq length 2>/dev/null
}
journal_cible() { dire "PR #$CIBLE : $*" >&2; }
#  🔴 Fermer puis rouvrir : l'événement `reopened` relance les workflows (#3290). Consigné
#  AVANT de fermer — une seule relance par PR, même si le conducteur est tué et relancé.
relancer_cible() {
  { local tete; tete=$(g pr view "$CIBLE" --json headRefOid --jq .headRefOid 2>/dev/null)
    etat_ecrire relance "$CIBLE ${tete:-?}"
    agir "PR #$CIBLE fermée : aucun run pull_request pour ${tete:0:8} (#3290)" g pr close "$CIBLE" >/dev/null || return 1
    agir "PR #$CIBLE rouverte : l'événement reopened relance ses workflows" g pr reopen "$CIBLE" >/dev/null || return 1
    [ -n "$A_BLANC" ] && return 0
    [ "$(etat_pr "$CIBLE" | cut -d' ' -f1)" = OPEN ] || return 1
    etat_ecrire rouverte "$CIBLE"; } >&2
}

# reprendre_relance n° etat — un conducteur tué entre la fermeture et la réouverture
#  laisse une PR fermée par lui : elle se rouvre. Toute autre PR fermée reste fermée.
reprendre_relance() {
  local n=$1
  [ "$(reprise_relance "${2:-}" "$(consigne relance "$n")" "$(consigne rouverte "$n")")" = ROUVRIR ] || return 0
  agir "PR #$n fermée par une relance interrompue (#3290) : rouverte" g pr reopen "$n" >/dev/null \
    || stop "PR #$n : réouverture refusée — \`gh pr reopen $n\`, puis relancer le conducteur"
  [ -n "$A_BLANC" ] && return 0
  [ "$(etat_pr "$n" | cut -d' ' -f1)" = OPEN ] || stop "PR #$n non relue ouverte après sa réouverture"
  etat_ecrire rouverte "$n"
}

# attendre_fusionnable n° [une] → 0 quand FUSIONNER, ou quand la PR a été fusionnée
#  pendant l'attente (`fusionner` relit alors le fait et ne refusionne pas, #3615) ;
#  STOP sur un rouge, un état bloquant, une PR fermée sans fusion, une PR dont aucun
#  run ne part même après sa relance, ou le délai
attendre_fusionnable() {
  local n=$1 une=${2:-} essais v
  CIBLE=$n; essais=$((DELAI_CHECKS_MIN * 60 / PAUSE_S)); [ -n "$une" ] && essais=1
  v=$(attendre_checks lire_checks_cible lire_runs_cible relancer_cible journal_cible "$essais" "$PAUSE_S" \
        "$(( (SEUIL_SANS_RUN_MIN * 60 + PAUSE_S - 1) / PAUSE_S ))" "$(consigne relance "$n")")
  case "$v" in
    FUSIONNER)          return 0 ;;
    FUSIONNEE)          dire "PR #$n fusionnée pendant l'attente, par un autre geste : la conduite poursuit (#3615)"; return 0 ;;
    "STOP fermée"*)     stop "PR #$n ${v#STOP } — la rouvrir (\`gh pr reopen $n\`) ou la retirer du train, puis relancer le conducteur" ;;
    "STOP relance"*)    stop "PR #$n : ${v#STOP } — \`gh pr reopen $n\`, puis relancer le conducteur" ;;
    "STOP aucun run"*)  stop "PR #$n : ${v#STOP } — voir la page d'état de GitHub et l'onglet Actions (workflows actifs ?), puis \`gh pr close $n && gh pr reopen $n\` et relancer le conducteur" ;;
    STOP*)              stop "PR #$n non fusionnable (${v#STOP })" ;;
  esac
  [ -n "$une" ] && return 1
  stop "PR #$n : délai de $DELAI_CHECKS_MIN min dépassé"
}

# exiger_seul [sha du lot dans dev] — sans nœud, rien d'autre que le lot ne part. Avant la
#  fusion du lot (pas de sha), une PR prête à partir vers `dev` passe d'abord.
exiger_seul() {
  [ -n "$SANS_NOEUD" ] || return 0
  local v pr_main commits plage pretes=""
  #  Une lecture manquée n'est jamais « dev ne porte rien » : elle reporte.
  timeout -k 5 60 git fetch -q origin --prune || reporter "dépôt distant muet"
  # shellcheck disable=SC2086  # plusieurs révisions, voulu
  plage=$(plage_du_train origin/main origin/dev) && commits=$(git log --format='%H %s' $plage) || reporter "dev ou main illisible"
  pr_main=$(g pr list --base main --head dev --state open --json author --jq '.[0].author.login // ""') || pr_main="?"
  [ -n "${1:-}" ] || pretes=$(g pr list --base dev --state open --limit 100 --json number,isDraft,mergeStateStatus,author \
    --jq "[.[]|select(.number!=$LOT and (.isDraft|not) and (.author.is_bot|not) and (.mergeStateStatus|IN(\"CLEAN\",\"UNKNOWN\")))|.number]|map(tostring)|join(\" \")") || pretes="?"
  v=$(verdict_train_seul "$commits" "${1:-}" "$pr_main" "$AUTEUR_LOT" "$pretes")
  [ "$v" = OK ] || reporter "${v#REPORTER }"
}

# garder n° — le dernier mot avant une fusion : la garde de l'appelant (`--garde`), puis la
#  tête attendue. `TETE_JUGEE` n'est posée que sans nœud : au poste, `gh` ne lie rien. À
#  blanc, la garde est jouée aussi, et son verdict dit : c'est là qu'elle s'éprouve.
garder() {
  exiger_seul "$SHA_LOT"
  if [ -n "$GARDE" ] && ! bash "$GARDE"; then
    [ -n "$A_BLANC" ] || reporter "la garde retient la fusion de #$1"
    dire "À BLANC — la garde retiendrait la fusion de #$1"
  fi
  [ -n "$TETE_JUGEE" ] || return 0
  [ "$(g pr view "$1" --json headRefOid --jq .headRefOid)" = "$TETE_JUGEE" ] \
    || reporter "PR #$1 : sa tête n'est plus ${TETE_JUGEE:0:8}, le commit jugé"
}

# fusionner n° — le fait d'abord (`geste_fusion` : déjà fusionnée, rien à faire ; fermée,
#  STOP), puis squash, puis le FAIT : l'état MERGED relu, pas le code de retour
fusionner() {
  local n=$1 i
  case "$(geste_fusion "$(etat_pr "$n" | cut -d' ' -f1)")" in
    DEJA) dire "PR #$n déjà fusionnée : rien à fusionner"; return 0 ;;
    STOP) stop "PR #$n fermée sans fusion : la rouvrir ou la retirer du train" ;;
  esac
  garder "$n"
  agir "fusion de la PR #$n (squash)" g pr merge "$n" --squash ${TETE_JUGEE:+--match-head-commit "$TETE_JUGEE"} \
    || stop "fusion de #$n refusée"
  [ -n "$A_BLANC" ] && return 0
  for i in 1 2 3 4 5 6 7 8 9 10; do
    [ "$(etat_pr "$n" | cut -d' ' -f1)" = MERGED ] && { dire "PR #$n MERGED"; return 0; }
    sleep 15
  done
  stop "PR #$n : MERGED non constaté après la fusion"
}

# exiger_precheck sha — la trace du pré-check de CETTE copie couvre-t-elle ce qui part ?
#  (#2908) Le conducteur fusionnait sans la lire : le pré-check ne tenait que par la
#  consigne. Un autre commit au même ARBRE est couvert (`update-branch` sans effet) ;
#  à blanc, le refus se dit sans arrêter.
exiger_precheck() {
  local sha=$1 trace couvert arbres="" v
  if [ -n "$SANS_NOEUD" ]; then
    SITE="$SITE" bash "$RACINE_DEPOT/scripts/poste/precheck-sans-noeud.sh" || reporter "le pré-check sans nœud s'y oppose"
    return 0
  fi
  trace=$(cat "$(dossier_git)/precheck-mep.ok" 2>/dev/null)
  couvert=${trace%% *}
  if [ -n "$couvert" ] && [ -n "$sha" ] && git cat-file -e "$couvert^{commit}" 2>/dev/null \
     && git cat-file -e "$sha^{commit}" 2>/dev/null; then
    [ "$(git rev-parse "$couvert^{tree}")" = "$(git rev-parse "$sha^{tree}")" ] && arbres=oui || arbres=non
  fi
  v=$(verdict_trace_precheck "$trace" "$sha" "$(date +%s)" "$arbres")
  [ "$v" = OK ] && { dire "pré-check : il couvre ${sha:0:8}"; return 0; }
  [ -n "$A_BLANC" ] && { dire "À BLANC — le conducteur s'arrêterait : ${v#REFUS: }"; return 0; }
  stop "${v#REFUS: } — passer \`bash scripts/poste/precheck-mep.sh\` sur ce qui part, dans cette copie"
}

# poser_version cible — commit `chore(version)` sur origin/dev, dans une copie JETABLE
#  (jamais la copie de qui coordonne). `npm version` réécrit les deux fichiers et les
#  trois lignes du projet ; le diff le vérifie avant de pousser — le bump au `sed` a
#  menti sur deux dépendances le 15/09/2026.
poser_version() {
  local cible=$1 tmp diff
  tmp=$(mktemp -d)/copie
  git worktree add -q --detach "$tmp" origin/dev || stop "copie jetable impossible"
  #  La copie est DÉTACHÉE : ce qu'on y committe sans le pousser n'atteint aucune
  #  branche, et elle se retire sans `--force` ni remise partagée.
  jeter() { git -C "$tmp" -c commit.gpgsign=false commit -q -am "jetable" >/dev/null 2>&1
            git worktree remove "$tmp" 2>/dev/null || dire "copie jetable laissée en place : $tmp"; }
  (cd "$tmp/front" && npm version "$cible" --no-git-tag-version --ignore-scripts >/dev/null 2>&1) \
    || { jeter; stop "npm version $cible a échoué"; }
  diff=$(git -C "$tmp" diff --numstat | tr '\t' ' ' | tr '\n' ';')
  case "$diff" in
    "2 2 front/package-lock.json;1 1 front/package.json;") ;;   # le projet, en tête et à la racine du lock
    *) jeter; stop "le bump touche autre chose que les lignes de version : $diff" ;;
  esac
  dire "version $cible posée dans la copie jetable : $diff"
  git -C "$tmp" -c commit.gpgsign=false commit -q -am "$SUJET_BUMP$cible

Posée par scripts/poste/conduire-mep.sh depuis les préfixes du train (#2631).

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" || { jeter; stop "commit du bump impossible"; }
  #  Avance rapide seulement : si `dev` a bougé entre-temps, le push est refusé et la
  #  reprise recalcule la version sur le nouveau train.
  agir "push du bump v$cible sur dev" env SKIP_PRECHECK=1 git -C "$tmp" push -q origin HEAD:refs/heads/dev \
    || { jeter; stop "push du bump refusé (dev a bougé ?) — relancer"; }
  jeter
  [ -z "$A_BLANC" ] && synchroniser
  return 0
}

dire "═══ Conduite de MEP$([ -n "$A_BLANC" ] && echo " — À BLANC (rien n’est écrit)") ═══"
synchroniser
PR_MAIN=$(etat_lire pr_main)
ETAT_MEMO=""; [ -n "$PR_MAIN" ] && ETAT_MEMO=$(etat_pr "$PR_MAIN" | cut -d' ' -f1)
if [ "$ETAT_MEMO" = CLOSED ]; then
  reprendre_relance "$PR_MAIN" CLOSED; ETAT_MEMO=$(etat_pr "$PR_MAIN" | cut -d' ' -f1)
fi
ETAPE=$(etape_reprise "$ETAT_MEMO")
TETE_JUGEE=""; AUTEUR_LOT=""; SHA_LOT=""
if [ -n "$SANS_NOEUD" ]; then
  [ "$LOT" != "-" ] && [ -n "$SITE" ] && [ -n "${ETAT_DU_SITE:-}" ] || stop "--sans-noeud exige un lot nommé, SITE (l'adresse du site) et --etat"
  [ "$(depart_permis "$(TZ=Europe/Paris date +%H:%M)")" = oui ] || reporter "trop près de la fenêtre de bascule"
  IFS=$'\t' read -r AUTEUR_LOT TETE_JUGEE SHA_LOT <<<"$(g pr view "$LOT" --json author,headRefOid,mergeCommit \
    --jq '[.author.login, .headRefOid, (.mergeCommit.oid // "")] | @tsv')"
  [ -n "$AUTEUR_LOT" ] && [ -n "$TETE_JUGEE" ] || stop "PR #$LOT illisible"
  exiger_seul "${SHA_LOT:-}"
fi
[ -n "$PR_MAIN" ] && dire "état mémorisé : PR dev → main #$PR_MAIN ${ETAT_MEMO:-?} → reprise : $ETAPE"

if [ "$ETAPE" = TRAIN ]; then
  assurer_dev
  # ── 1. Le lot ──
  TITRE_LOT=""; CORPS_LOT=""
  if [ "$LOT" != "-" ]; then
    read -r ST BASE <<<"$(etat_pr "$LOT")"
    if [ "${ST:-}" = CLOSED ]; then reprendre_relance "$LOT" CLOSED; read -r ST BASE <<<"$(etat_pr "$LOT")"; fi
    [ "${BASE:-}" = dev ] || stop "la PR #$LOT vise « ${BASE:-?} », pas dev"
    case "${ST:-}" in
      MERGED) dire "lot #$LOT déjà fusionné dans dev" ;;
      OPEN)   TITRE_LOT=$(g pr view "$LOT" --json title --jq .title)
              CORPS_LOT=$(g pr view "$LOT" --json body --jq .body)
              exiger_precheck "$(g pr view "$LOT" --json headRefOid --jq .headRefOid)"
              attendre_fusionnable "$LOT"; fusionner "$LOT"; sleep 15; synchroniser ;;
      *)      stop "lot #$LOT dans l'état « ${ST:-illisible} »" ;;
    esac
  else
    #  `--lot -` : le train est déjà dans `dev` — c'est lui qui part.
    exiger_precheck "$(git rev-parse origin/dev 2>/dev/null)"
  fi
  if [ -n "$SANS_NOEUD" ] && [ -z "$A_BLANC" ]; then   # à blanc, rien n'a été fusionné
    SHA_LOT=$(g pr view "$LOT" --json mergeCommit --jq '.mergeCommit.oid // ""'); TETE_JUGEE=""
    [ -n "$SHA_LOT" ] || stop "commit de fusion de #$LOT illisible"
    exiger_seul "$SHA_LOT"
  fi
  # ── 2. La version du train ──
  V_MAIN=$(lire_version origin/main); V_DEV=$(lire_version origin/dev)
  #  À blanc, le lot n'est pas fusionné : le titre et le corps de sa PR deviendront ceux du squash.
  PLAGE=$(plage_du_train origin/main origin/dev) || stop "dev ou main illisible : rang du train non mesurable"
  SUJETS=$(declarations_train "$PLAGE" "${A_BLANC:+$TITRE_LOT}" "${A_BLANC:+$CORPS_LOT}")
  RANG=$(rang_attendu "$SUJETS")
  read -r GESTE CIBLE <<<"$(decision_version "$V_MAIN" "$V_DEV" "$RANG")"
  dire "train : main=${V_MAIN:-?} dev=${V_DEV:-?} rang=$RANG → ${GESTE:-?} ${CIBLE:-}"
  case "$GESTE" in
    POSER|REPOSER) poser_version "$CIBLE" ;;
    DEJA) ;;
    *) stop "version du train incalculable (main=${V_MAIN:-?}, rang=$RANG)" ;;
  esac
  #  Les points 0d et 0g, rejugés sur ce qui part : le rang de la version posée.
  [ "$(verdict_rang_version "$RANG" "$V_MAIN" "$CIBLE")" = OK ] || stop "0g : $V_MAIN → $CIBLE ne correspond pas au rang $RANG"
  # ── 3. Une seule PR dev → main ──
  TITRE_FINAL=$(titre_avec_version "$TITRE" "$CIBLE")
  [ -n "$TITRE_FINAL" ] || stop "le titre doit porter la marque {version}"
  [ "$(verdict_titre_train "$(rang_attendu "$TITRE_FINAL")" "$RANG")" = OK ] \
    || stop "le titre annonce un $(rang_attendu "$TITRE_FINAL"), le train un $RANG — c'est le titre qui devient le commit de main"
  for n in $(g pr list --base main --state open --json number,headRefName --jq '.[]|select(.headRefName!="dev")|.number'); do
    agir "PR #$n vise main : reciblée sur dev (une seule PR vers main, celle de dev)" g pr edit "$n" --base dev >/dev/null
  done
  PR_MAIN=$(g pr list --base main --head dev --state open --json number --jq '.[0].number // empty')
  if [ -z "$PR_MAIN" ]; then
    if [ -n "$A_BLANC" ]; then dire "À BLANC — création de la PR dev → main « $TITRE_FINAL »"
    else PR_MAIN=$(g pr create --base main --head dev --title "$TITRE_FINAL" --body-file "$CORPS" | grep -oE '[0-9]+$')
         [ -n "$PR_MAIN" ] || stop "création de la PR dev → main impossible"; dire "PR dev → main #$PR_MAIN créée"; fi
  else
    agir "PR dev → main #$PR_MAIN : titre « $TITRE_FINAL »" g pr edit "$PR_MAIN" --title "$TITRE_FINAL" --body-file "$CORPS" >/dev/null
  fi
  etat_ecrire pr_main "$PR_MAIN"
  # ── 4. Fusion du train, hors de la fenêtre de bascule ──
  if [ -n "$PR_MAIN" ]; then
    if [ -n "$A_BLANC" ]; then attendre_fusionnable "$PR_MAIN" une || true
    else attendre_fusionnable "$PR_MAIN"; fi
  fi
  [ "$(dans_fenetre "$(TZ=Europe/Paris date +%H:%M)")" = non ] \
    || stop "fenêtre de bascule ($FENETRE_BASCULE_DEBUT-$FENETRE_BASCULE_FIN) : relancer après $FENETRE_BASCULE_FIN, la reprise lit l'état"
  #  Le commit de `dev` qui part : c'est lui que la suppression asynchrone laisse lisible.
  [ -n "$PR_MAIN" ] && DEV_AVANT=$(g pr view "$PR_MAIN" --json headRefOid --jq .headRefOid) && etat_ecrire dev_avant "$DEV_AVANT"
  #  Les PR qui visent `dev` À LA FUSION : celle-ci les recible ou les ferme. Relevées
  #  juste avant elle, jamais avant l'attente des checks, qui dure un quart d'heure :
  #  deux PR ouvertes pendant l'attente n'étaient pas suivies (#3568, v3.151.9).
  SUIVIES=$(g pr list --base dev --state open --limit 100 --json number --jq '[.[].number]|map(tostring)|join(" ")')
  etat_ecrire suivies "$SUIVIES"
  dire "PR suivies (visent dev) : ${SUIVIES:-aucune}"
  if [ -n "$SANS_NOEUD" ]; then exiger_seul "$SHA_LOT"; TETE_JUGEE=$(git rev-parse origin/dev); fi   # le `dev` jugé seul
  if [ -n "$PR_MAIN" ]; then fusionner "$PR_MAIN"
  elif [ -n "$GARDE" ]; then TETE_JUGEE=""; garder "dev → main"; fi   # à blanc : pas de PR à lier
fi

# ── 5. Après la fusion : dev, les PR suivies, le déploiement ──
synchroniser
M=$(git rev-parse origin/main)
DEV_AVANT=${DEV_AVANT:-$(etat_lire dev_avant)}
SUIVIES=${SUIVIES:-$(etat_lire suivies)}
if [ -n "$A_BLANC" ]; then
  dire "À BLANC — après la fusion : attendre que GitHub supprime dev (${DEV_AVANT:0:8}), au plus $((ESSAIS_DEV * PAUSE_DEV_S)) s, puis la recréer sur main"
  for n in $SUIVIES; do read -r ST BASE <<<"$(etat_pr "$n")"; dire "PR #$n : ${ST:-?} vers ${BASE:-?} — ramenée sur dev et relue"; done
else
  #  GitHub supprime `dev` APRÈS la fusion, quand il veut (#2676) : on attend le fait.
  case "$(attendre_dev_supprimee lire_dev "$ESSAIS_DEV" "$PAUSE_DEV_S" "$DEV_AVANT" "$M")" in
    RECREER)       recreer_dev ;;
    PRETE)         dire "dev déjà recréée sur main (${M:0:8})" ;;
    NON_SUPPRIMEE) dire "⚠ dev non supprimée après $((ESSAIS_DEV * PAUSE_DEV_S)) s : elle porte encore l'historique d'avant le squash — les PR qui la visent restent valides" ;;
    AUTRE)         stop "dev porte un commit inconnu ($(lire_dev | cut -c1-8)) — quelqu'un y a poussé pendant la fusion : vérifier à la main" ;;
    *)             stop "dev illisible après la fusion (dépôt distant muet)" ;;
  esac
  #  L'heure de fusion du train : une PR suivie fermée AVANT elle l'a été à la main (#2688).
  FUSION_LE=""; [ -n "$PR_MAIN" ] && FUSION_LE=$(g pr view "$PR_MAIN" --json mergedAt --jq '.mergedAt // ""' 2>/dev/null)
  dire "train fusionné le ${FUSION_LE:-? (heure illisible : aucune PR fermée ne sera rouverte)}"
  #  GitHub réoriente lui aussi de façon asynchrone : chaque passe relit les PR vers
  #  `main` hors de `dev` et celles vers `dev` fermées depuis la fusion (un brouillon
  #  ouvert après le relevé, #2619), et la boucle ne conclut qu'après le délai de
  #  réorientation (`fin_des_passes`, #3568). Une PR toujours hors de `dev` à la
  #  dernière passe arrête le conducteur, nommée.
  LAISSEES=""; T_PASSES=$(date +%s)
  for ((passe = 1; ; passe++)); do
    A_RAMENER=""
    FERMEES=""; [ -n "$FUSION_LE" ] && FERMEES=$(g pr list --base dev --state closed --limit 100 --json number,closedAt \
      --jq ".[]|select(.closedAt >= \"$FUSION_LE\")|.number" 2>/dev/null)
    for n in $SUIVIES $FERMEES $(g pr list --base main --state open --json number,headRefName --jq '.[]|select(.headRefName!="dev")|.number'); do
      read -r ST BASE <<<"$(etat_pr "$n")"
      [ "$(verdict_recible "${ST:-}" "${BASE:-}")" = OK ] && continue
      if [ "$(geste_pour "$n" "${ST:-}" "${BASE:-}")" = LAISSER ]; then
        case " $LAISSEES " in *" $n "*) ;; *)
          LAISSEES="$LAISSEES $n"
          dire "⚠ PR #$n fermée, mais pas par la suppression de dev après la fusion du train (ou la mesure est illisible) : laissée fermée. Si elle devait revenir : gh pr reopen $n && gh pr edit $n --base dev" ;;
        esac
        continue
      fi
      A_RAMENER="$A_RAMENER $n"
    done
    NB_A_RAMENER=$(wc -w <<<"$A_RAMENER" | tr -d ' ')
    case "$(fin_des_passes "$passe" "$NB_A_RAMENER" "$(( $(date +%s) - T_PASSES ))" "$DELAI_REORIENTATION_S" "$PASSES_MAX")" in
      FINI)  dire "PR suivies : toutes sur dev${LAISSEES:+ — laissées fermées :$LAISSEES}"; break ;;
      ECHEC) stop "PR toujours hors de dev :${A_RAMENER:- (délai de réorientation non mesuré)}" ;;
    esac
    for n in $A_RAMENER; do ramener_pr "$n"; done
    sleep "$PAUSE_PASSES_S"
  done
fi
if [ -n "$SANS_NOEUD" ]; then
  V=$(lire_version origin/main); dire "attente de la version $V annoncée par $SITE"
  for ((i = 0; i < DELAI_DEPLOYE_MIN * 60 / PAUSE_S; i++)); do
    P=$(version_publiee "$SITE" 2>/dev/null); [ "$P" = "$V" ] && break
    [ -n "$A_BLANC" ] && break
    sleep "$PAUSE_S"
  done
  [ -n "$A_BLANC" ] && { dire "✓ À BLANC, sans nœud — version annoncée : $P"; exit 0; }
  [ "$P" = "$V" ] || version_publiee "$SITE" >/dev/null   # relue pour sa raison, sur l'erreur
  [ "$P" = "$V" ] || stop "le site annonce « $P », pas $V, après $DELAI_DEPLOYE_MIN min — à diagnostiquer depuis un poste"
  #  L'API et le site redémarrent l'un après l'autre : le post-check se rejoue cinq fois.
  for ((i = 0; i < 5; i++)); do
    SITE="$SITE" bash "$RACINE_DEPOT/scripts/poste/precheck-sans-noeud.sh" --post-mep && i=99 || sleep "$PAUSE_S"
  done
  [ "$i" -ge 99 ] || stop "version $V annoncée, mais le post-check échoue — à diagnostiquer depuis un poste"
  dire "✓ MEP conduite sans nœud — version $V annoncée ; le post-check des nœuds reste au poste, le robot du site aussi : $COMMANDE_ROBOT_SITE"; exit 0
fi
A=$(sur "$RPI1" 'cat /opt/5hostachy/.active')
case "$A" in rpi1) ACTIF=$RPI1 ;; rpi2) ACTIF=$RPI2 ;; *) stop "nœud actif illisible (« ${A:-?} »)" ;; esac
dire "actif=$A — attente de « Déployé: ${M:0:8} »"
for ((i = 0; i < DELAI_DEPLOYE_MIN * 60 / PAUSE_S; i++)); do
  D=$(sur "$ACTIF" "grep -o 'Déployé: [0-9a-f]*' /var/log/hostachy-deploy.log 2>/dev/null | tail -1"); D=${D#Déployé: }
  [ "$(memes_hachages "$M" "$D")" = oui ] && { dire "Déployé: $D sur $A"; break; }
  [ -n "$A_BLANC" ] && { dire "À BLANC — dernier « Déployé: » de $A : ${D:-absent} (origin/main ${M:0:8})"; break; }
  sleep "$PAUSE_S"
done
[ -n "$A_BLANC" ] || [ "$(memes_hachages "$M" "${D:-}")" = oui ] || stop "pas de « Déployé: ${M:0:8} » en $DELAI_DEPLOYE_MIN min"
bash scripts/poste/precheck-mep.sh --post-mep; RC_POST=$?
agir "veille de sécurité relancée sur main" g workflow run veille-securite.yml --ref main
#  Avant d'effacer l'état : tué pendant l'attente de la release, le conducteur reprend ici.
[ "$RC_POST" = 0 ] && proposer_version_site "$(lire_version origin/main)"
[ -z "$A_BLANC" ] && rm -f "$ETAT"
[ "$RC_POST" = 0 ] || stop "post-check en échec (code $RC_POST) — diagnostiquer, ou rollback (skill mep-precheck)"
dire "✓ MEP conduite$([ -n "$A_BLANC" ] && echo ' à blanc') — origin/main ${M:0:8}, version $(lire_version origin/main)"
