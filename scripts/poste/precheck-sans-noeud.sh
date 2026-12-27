#!/usr/bin/env bash
# =============================================================================
#  precheck-sans-noeud.sh — le pré-check et le post-check d'une MEP conduite sans SSH
#
#  POURQUOI. `conduire-mep.sh --sans-noeud` (le robot des signalements, #3735) n'atteint
#  aucun nœud, et sa machine ne lit pas le site non plus : elle lit ce qu'il ANNONCE
#  (`ETAT_DU_SITE`, voir `lib-mep-sans-noeud.sh`). « Le pré-check est INCONNU » en bloc
#  aurait caché ce qui se mesure quand même : l'annonce, la version, le contrat, les PR vers
#  `main`. Et un INCONNU n'est pas un OK (`standards/04` §1).
#
#  Chaque point de `precheck-mep.sh` est donc soit MESURÉ ici, par la même fonction, soit
#  nommé dans `non_mesures` avec sa raison. Un INCONNU hors de cette liste arrête la MEP,
#  comme un échec. L'autotest confronte la liste aux points réels : un point ajouté demain
#  au pré-check échoue ici tant qu'il n'est pas rangé.
#
#  Usage : SITE=https://… ETAT_DU_SITE=<script> bash scripts/poste/precheck-sans-noeud.sh [--post-mep|--selftest]
#  Sortie : 0 rien ne s'oppose · 1 un point échoue ou n'a pas pu se mesurer
# =============================================================================
set -uo pipefail
# shellcheck source=../lib/lib-poste-gnu.sh
. "$(dirname "$0")/../lib/lib-poste-gnu.sh"
poste_gnu_poser "$@"   # macOS : les outils GNU en tête du PATH, comme Git Bash et la CI (#2419)
RACINE_DEPOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$RACINE_DEPOT" || exit 1

#: Ce qui se mesure d'ici, avant et après. Après, seul compte ce que la PRODUCTION sert : un
#: échec suspend le robot jusqu'à l'éditeur, et une lecture de GitHub n'y suffit pas.
#: `ETAT` : l'annonce est fraîche et dit que la base répond. Avant de partir, P3b dit aussi que
#: le train précédent est bien arrivé.
MESURES_AVANT="ETAT P3b 23 25"
MESURES_APRES="ETAT P3b P3c P4"
#: Les points de ce script seul, absents de `precheck-mep.sh`.
PROPRES="ETAT P4"

# La liste FERMÉE : « point|raison ». Rien d'autre ne peut rester inconnu.
non_mesures() {
  cat <<'LISTE'
0a|le lot est la PR elle-même : GitHub la dit fusionnable (CLEAN), exigé avant de partir
0b|modularité : jouée par la CI de la PR, verte exigée
0c|CI de la branche : les contrôles de la PR, tous verts exigés
0d|version du lot : le conducteur la pose et arrête un bump inattendu
0f|titre et descriptif : des gabarits fixes du robot
0g|rang de version : le conducteur le calcule et le confronte au titre
0h|texte légal : une migration ou un texte juridique ne se livre pas par le robot
0i|test d'une migration livrée : le robot ne livre pas de migration
15|endpoints orphelins : joué par la CI de la PR, verte exigée
16|suite de la CI : les contrôles de la PR, tous verts exigés
1|le site public ne répond pas à cette machine (anti-robots) ; sa surveillance le sonde en continu
19|liens des courriels : des pages du site, illisibles de cette machine
20|ordre du menu : une donnée de la base, que le robot ne change pas
21|textes légaux servis : une donnée de la base, que le robot ne change pas
P3|pied de page du site : illisible de cette machine ; la version annoncée (P3b) le remplace
2|nœud : le rôle actif se lit dans .active, sur chaque nœud
3|nœud : les conteneurs du standby se comptent par docker
4|nœud : le .env de l'actif
5|nœud : le journal du bridge WhatsApp
6|nœud : le journal de l'API
7|nœud : les bits d'exécution des scripts installés
8|nœud : le journal d'auto-deploy du standby
9|nœud : la clé de maintenance vit dans le .env de l'actif
10|nœud : le commit de chaque nœud
11|nœud : le propriétaire du journal d'auto-deploy
12|nœud : les images des conteneurs
13|nœud : le canal d'alerte
14|nœud : le disque de chaque nœud
17|nœud : crontabs et unités systemd installées
18|nœud : le marqueur d'images du standby
22|nœud : la réplication se lit dans chaque base
26|pages de coprofirst.fr : les copies du site et des deux apps sont au poste ; ce robot ne change aucun des faits cités
24|alertes Dependabot : l'App n'a pas ce droit ; le robot ne livre pas de dépendance
P3d|la démo : une autre installation, qui ne se met pas à jour avec ce train
P1|nœud : la ligne « Déployé: » de l'actif ; la version publiée (P3, P3b) la remplace
LISTE
}

raison_non_mesure() { non_mesures | sed -n "s/^$1|//p"; }

# juger_point numéro verdict → OK | CONNU | REFUS   — PURE
juger_point() {
  case "$2" in
    OK|ECART) echo OK ;;
    INCONNU)  if [ -n "$(raison_non_mesure "$1")" ]; then echo CONNU; else echo REFUS; fi ;;
    *)        echo REFUS ;;
  esac
}

# conclure « points attendus » « points rendus » refus → OK | REFUS <raison>   — PURE
#  Un point attendu qui n'a rien rendu est un contrôle qui n'a pas tourné.
conclure() {
  local p
  [ -n "${1:-}" ] || { echo "REFUS aucun point attendu"; return; }
  for p in $1; do
    case " ${2:-} " in *" $p "*) ;; *) echo "REFUS point $p muet"; return ;; esac
  done
  [ -z "${3:-}" ] && echo OK || echo "REFUS point(s) ${3# }"
}

# points_du_precheck — les numéros que le pré-check rend réellement, lus dans ses scripts
points_du_precheck() {
  grep -hoE '(rapporter|_point_github|numero=)[ ]*"?(0[a-z]|P[0-9][a-z]?|[0-9]+)\b' \
    scripts/poste/precheck-mep.sh scripts/lib/lib-precheck-*.sh | grep -oE '(0[a-z]|P[0-9][a-z]?|[0-9]+)$' | sort -u
}

if [ "${1:-}" = "--selftest" ]; then
  echecs=0
  t() {
    local libelle="$1" att="$2" obtenu; shift 2; obtenu=$("$@")
    if [ "$obtenu" = "$att" ]; then echo "PASS  $libelle → $obtenu"
    else echo "FAIL  $libelle — attendu « $att », obtenu « $obtenu »"; echecs=$((echecs + 1)); fi
  }
  t "un point vert"                            OK    juger_point P3b OK
  t "un écart se tolère, comme au poste"       OK    juger_point 23 ECART
  t "un point du nœud, déclaré"                CONNU juger_point 22 INCONNU
  t "🔒 l'annonce du site INCONNUE arrête"      REFUS juger_point ETAT INCONNU
  t "🔒 la version INCONNUE arrête"             REFUS juger_point P3b INCONNU
  t "🔒 un point neuf INCONNU arrête"           REFUS juger_point 99 INCONNU
  t "🔒 un échec déclaré reste un échec"        REFUS juger_point 22 FAIL
  t "tout rendu, rien refusé"                  OK    conclure "1 19" "1 19" ""
  t "🔒 un point muet arrête"                   "REFUS point 19 muet" conclure "1 19" "1" ""
  t "🔒 rien d'attendu n'est pas un vert"       "REFUS aucun point attendu" conclure "" "" ""
  t "un refus se nomme"                        "REFUS point(s) 20" conclure "1" "1" " 20"
  reels=$(points_du_precheck)
  ranges=$({ non_mesures | cut -d'|' -f1; tr ' ' '\n' <<<"$MESURES_AVANT $MESURES_APRES" | grep -vxF "${PROPRES// /$'\n'}"; } | sort -u)
  t "🔒 chaque point du pré-check est rangé, et aucun rangé n'a disparu" "" \
    diff <(printf '%s\n' "$reels") <(printf '%s\n' "$ranges")
  t "au moins trente points lus" oui eval '[ "$(wc -l <<<"$reels")" -ge 30 ] && echo oui || echo non'
  t "chaque raison est écrite" 0 eval 'non_mesures | grep -cvE "^[0-9A-Za-z]+\|.{15,}" || true'
  [ "$echecs" -eq 0 ] || { echo "✗ $echecs décision(s) en défaut."; exit 1; }
  echo "✓ pré-check sans nœud : mesuré, ou nommé avec sa raison ; tout autre INCONNU arrête."
  exit 0
fi

SITE="${SITE:-}"
[ -n "$SITE" ] && [ -f "${ETAT_DU_SITE:-}" ] || { echo "SITE et ETAT_DU_SITE (le script qui rend l'annonce) sont exigés"; exit 1; }
RENDUS=""; REFUSES=""
rapporter() {   # le même appel que dans precheck-mep.sh : numéro, verdict, libellé, détail
  local j; j=$(juger_point "$1" "$2"); RENDUS="$RENDUS $1"
  [ "$j" = REFUS ] && REFUSES="$REFUSES $1"
  printf '%-6s %-4s %-46s %-8s %s\n' "$j" "$1" "$3" "$2" "${4:-}"
}
ACTIF="aucun-noeud.invalid"; export ACTIF   # ce qu'une fonction partagée y lirait reste vide
. scripts/lib/lib-ssh-poste.sh
. scripts/lib/lib-verdicts-mep.sh
. scripts/lib/lib-precheck-pr.sh
APRES=""; [ "${1:-}" = "--post-mep" ] && APRES=1
set --   # une bibliothèque sourcée lirait `$1`
. scripts/lib/lib-precheck-post.sh   # verdict_version_servie, et version_publiee (l'annonce)
HOTE_DEMO=""

git fetch -q origin 2>/dev/null
P=$(version_publiee "$SITE")
case "$P" in INCONNU*) V=INCONNU ;; *) V=OK ;; esac
rapporter ETAT "$V" "État annoncé par le site" "$P"
if [ -z "$APRES" ]; then
  M=$(git show origin/main:front/package.json 2>/dev/null | grep -m1 '"version"' | cut -d'"' -f4)
  rapporter P3b "$(verdict_version_servie "$M" "$P")" "Version annoncée, celle de main" "main=${M:-?} annoncée=$P"
  precheck_point_pr
  precheck_point_porteurs
  ATTENDUS=$MESURES_AVANT
else
  ATTENDUS=$MESURES_APRES
  precheck_points_post
  #  P4 — le contrat que l'API dit servir est celui de `main` : les apps le lisent là.
  C=$(git show origin/main:api/app/contrat/reference.json 2>/dev/null \
      | python3 -c 'import json,sys; print(json.load(sys.stdin)["version"])' 2>/dev/null)
  S=$(valeur_publiee "$SITE" version_contrat)
  rapporter P4 "$(verdict_version_servie "$C" "$S")" "Contrat servi" "attendu=${C:-?} publié=$S"
fi
echo "Non mesurés d'ici : $(non_mesures | cut -d'|' -f1 | tr '\n' ' ')"
V=$(conclure "$ATTENDUS" "$RENDUS" "$REFUSES")
[ "$V" = OK ] && { echo "✓ Rien de ce qui se mesure sans nœud ne s'oppose à la MEP."; exit 0; }
echo "✗ ${V#REFUS }"; exit 1
