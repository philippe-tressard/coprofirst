#!/usr/bin/env bash
# =============================================================================
#  lib-mep-dev.sh — les GESTES du conducteur de MEP sur `dev` et les PR qui la visent
#
#  La fusion du train fait supprimer `dev` par GitHub : la recréer sur `main`, puis y
#  ramener chaque PR qui la visait. Sorti de `conduire-mep.sh` à l'arrivée du mode sans
#  nœud (#3735), pour qu'il tienne sous 500 lignes ; aucun geste n'a changé.
#
#  Sourcé par `conduire-mep.sh`, qui fournit `dire`, `stop`, `agir`, `g`, `synchroniser`,
#  `etat_pr`, `A_BLANC` et `FUSION_LE`. Les décisions restent pures, dans
#  `lib-mep-conduite.sh` (`geste_pr_suivie`, `verdict_recible`), avec leur autotest.
# =============================================================================

# lire_dev — le sha de `dev` sur GitHub, `absent` si la lecture réussit sans la trouver,
#  vide si le dépôt distant ne répond pas (jamais lu comme « absente »).
lire_dev() {
  local l
  l=$(timeout 30 git ls-remote --heads origin dev 2>/dev/null) || { echo ""; return; }
  [ -z "$l" ] && echo absent || echo "${l%%[[:space:]]*}"
}

# recreer_dev — `dev` supprimée : recréée sur origin/main par l'API (le hook `pre-push`
#  refuse un push sans trace de pré-check, et il n'y a rien à vérifier), puis RELUE.
recreer_dev() {
  local m; m=$(git rev-parse origin/main)
  agir "dev absente : recréée sur origin/main (${m:0:8})" \
    g api -X POST "repos/{owner}/{repo}/git/refs" -f ref=refs/heads/dev -f sha="$m" --jq .ref >/dev/null \
    || stop "recréation de dev refusée par GitHub"
  [ -n "$A_BLANC" ] && return 0
  [ "$(lire_dev)" = "$m" ] || stop "dev relue après sa recréation : « $(lire_dev) », attendu ${m:0:8}"
  synchroniser
}

# assurer_dev — avant le train et avant chaque reciblage : `dev` doit exister.
assurer_dev() {
  case "$(lire_dev)" in
    "")     stop "dépôt distant muet : dev illisible" ;;
    absent) recreer_dev ;;
  esac
}

# fermeture_pr n° → « closedAt derniers » : l'heure de la dernière fermeture, et les deux
#  derniers événements de la PR parmi fermeture, suppression de sa base et réouverture
#  (`fermee_par_suppression` dit ce qu'on y lit). Vide si GitHub ne répond pas.
fermeture_pr() {
  g api graphql -F owner='{owner}' -F name='{repo}' -F n="$1" -f query='
    query($owner:String!,$name:String!,$n:Int!){repository(owner:$owner,name:$name){pullRequest(number:$n){
      closedAt timelineItems(last:2,itemTypes:[CLOSED_EVENT,BASE_REF_DELETED_EVENT,REOPENED_EVENT]){nodes{__typename}}}}}' \
    --jq '.data.repository.pullRequest|(.closedAt // "-")+" "+([.timelineItems.nodes[].__typename]|join("+"))' 2>/dev/null
}

# geste_pour n° etat base → le geste de `geste_pr_suivie`. Une PR FERMÉE se juge sur
#  quand et par quoi elle l'a été, face à l'heure de fusion du train (#2688) : fermée à
#  la main, ou une mesure illisible, elle rend LAISSER et personne n'y touche.
geste_pour() {
  local n=$1 st=${2:-} base=${3:-} ferme="" derniers=""
  [ "$st" = CLOSED ] && read -r ferme derniers <<<"$(fermeture_pr "$n")"
  geste_pr_suivie "$st" "$base" "$ferme" "${FUSION_LE:-}" "$derniers"
}

# ramener_pr n° — une PR suivie revient sur `dev`, et le FAIT se relit (#2676) : un
#  reciblage refusé arrête le conducteur en nommant la PR, il ne continue jamais.
ramener_pr() {
  local n=$1 st base
  read -r st base <<<"$(etat_pr "$n")"
  [ "$(verdict_recible "${st:-}" "${base:-}")" = OK ] && return 0
  case "$(geste_pour "$n" "${st:-}" "${base:-}")" in
    ROUVRIR)  agir "PR #$n fermée par la suppression de dev : rouverte" g pr reopen "$n" >/dev/null \
                || stop "PR #$n : réouverture refusée — la rouvrir et la recibler sur dev à la main" ;;
    RECIBLER) ;;
    LAISSER)  return 0 ;;   # fermée autrement que par la suppression de dev : on n'y touche pas
    *)        stop "PR #$n : état illisible (« ${st:-?} ${base:-?} »)" ;;
  esac
  assurer_dev
  agir "PR #$n reciblée sur dev (elle visait ${base:-?})" g pr edit "$n" --base dev >/dev/null \
    || stop "PR #$n : reciblage sur dev refusé par GitHub — elle vise ${base:-?}"
  [ -n "$A_BLANC" ] && return 0
  read -r st base <<<"$(etat_pr "$n")"
  [ "$(verdict_recible "${st:-}" "${base:-}")" = OK ] || stop "PR #$n : relue « ${st:-?} vers ${base:-?} » après reciblage"
}
