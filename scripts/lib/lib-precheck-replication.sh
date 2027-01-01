#!/usr/bin/env bash
# =============================================================================
#  lib-precheck-replication.sh — le point 22 du pré-check : la réplication, et la
#  seule exception qu'elle admette (#4474)
#
#  POURQUOI. Après une reprise automatique, l'actif sert SANS réplique jusqu'à ce que
#  l'utilisateur la refasse. Le point 22 rendait FAIL sans voie pour le lever : le
#  01/01/2027, il a retenu le correctif même qui protège un nœud sans réplique.
#
#  CE QU'ELLE COUVRE — un état et un seul, relevé sur les DEUX nœuds : l'actif porte un
#  primaire lisible que personne ne rejoue, et le standby n'a pas de base en marche.
#  Tout autre état est FAIL dès qu'une exception est déclarée, illisible compris : un
#  standby muet peut porter un second primaire, et le pré-check tolère UN point INCONNU.
#
#  CE QU'ELLE ENGAGE : une mise en ligne sans nœud capable de reprendre.
#
#  LE FAIT DATÉ, le plus récent de deux, tous deux antérieurs à la borne :
#    • l'écriture de `.active` sur l'actif — bascule, failover, garde au démarrage ;
#    • l'arrêt du conteneur de la base du standby : une réplique refaite puis reperdue
#      depuis la borne est un autre incident.
#  L'un des deux non daté : FAIL. Une exception invérifiable n'excuse rien.
#
#  Sourcé par `precheck-mep.sh`, qui fournit `sur`, `rapporter`, `ACTIF`, `STANDBY` et
#  `EXCEPTIONS_PRECHECK` ; collecte et verdict brut : `lib-replication.sh`, ceux de C37.
#  Autotest : bash scripts/lib/lib-precheck-replication.sh --selftest   (job `test-scripts`)
# =============================================================================

_LIB_PRECHECK_REPLICATION=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib-replication.sh
. "$_LIB_PRECHECK_REPLICATION/lib-replication.sh"
# shellcheck source=lib-precheck-exception.sh
. "$_LIB_PRECHECK_REPLICATION/lib-precheck-exception.sh"

#  Séparés par « | » : `read` fusionne les blancs consécutifs (tabulation
#  comprise), et un champ vide décalerait les suivants.
champs_replication() {  # $1 = nœud → « present|recovery|flux|retard|recepteur| »
  local brut c
  brut=$(sur "$1" "$COLLECT_REPLICATION")
  [ -n "$brut" ] || { echo ""; return; }
  for c in pg_present pg_recovery pg_flux pg_retard pg_recepteur; do
    printf '%s|' "$(printf '%s\n' "$brut" | sed -n "s/^$c=//p")"
  done
}

# PURE. Les dix champs de `verdict_precheck_replication` → oui | non : l'état couvert ?
seulement_sans_replique() {
  [ "$1" = 1 ] && [ "$2" = f ] && [ "$3" = 0 ] && [ "$6" = 0 ] && echo oui || echo non
}

#  Les deux lectures : un instant UTC, ou rien. Une trace disparue (conteneur supprimé) et un
#  conteneur jamais démarré (Docker rend l'an 1) ne datent rien : `instant_lu` les refuse.
lecture_role_sh() {     # $1 = le dépôt du nœud
  printf '%s' "date -u -r $1/.active +%Y-%m-%dT%H:%M:%SZ 2>/dev/null"
}
LECTURE_ARRET_BASE='docker inspect -f "{{.State.FinishedAt}}" hostachy_postgres 2>/dev/null'

# PURE. Une lecture → l'instant à la seconde, vide si ce n'en est pas un.
instant_lu() {
  [[ "${1:-}" =~ ^(20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(\.[0-9]+)?Z$ ]] && echo "${BASH_REMATCH[1]}Z"
}

# PURE. $1 lecture du rôle · $2 lecture de l'arrêt → l'instant le plus récent, vide si l'un
#  des deux manque. Même forme des deux côtés : l'ordre du texte est celui du temps.
fait_sans_replique() {
  local r b
  r=$(instant_lu "$1"); b=$(instant_lu "$2")
  [ -n "$r" ] && [ -n "$b" ] || return 0
  printf '%s\n' "$r" "$b" | LC_ALL=C sort | tail -n 1
}

precheck_point_replication() {
  local a s v detail role arret
  IFS='|' read -ra a <<< "$(champs_replication "$ACTIF")"
  IFS='|' read -ra s <<< "$(champs_replication "$STANDBY")"
  set -- "${a[0]:-}" "${a[1]:-}" "${a[2]:-}" "${a[3]:-}" "${a[4]:-}" \
         "${s[0]:-}" "${s[1]:-}" "${s[2]:-}" "${s[3]:-}" "${s[4]:-}"
  v=$(verdict_precheck_replication "$@")
  detail="actif: base=${1:-?} réplique=${2:-?} flux=${3:-?} retard=${4:-?}o · standby: base=${6:-?} réplique=${7:-?} réception=${10:-?}"
  if [ -n "$(ligne_exception "$EXCEPTIONS_PRECHECK" 22)" ]; then
    if [ "$v" = OK ]; then
      juger_exception "$EXCEPTIONS_PRECHECK" 22 OK ""; v=$EXC_V; detail+=$EXC_D
    elif [ "$(seulement_sans_replique "$@")" = oui ]; then
      role=$(sur "$ACTIF" "$(lecture_role_sh /opt/5hostachy)"); arret=$(sur "$STANDBY" "$LECTURE_ARRET_BASE")
      juger_exception "$EXCEPTIONS_PRECHECK" 22 FAIL "$(fait_sans_replique "$role" "$arret")"; v=$EXC_V; detail+=$EXC_D
      #  Invérifiable = FAIL ici : un INCONNU seul laisse le pré-check écrire sa trace (#4475).
      [ "$v" != INCONNU ] || { v=FAIL; detail+=" (rôle : ${role:-?} · arrêt de la base du standby : ${arret:-?})"; }
      [ "$v" != OK ] || detail+=" — ⚠ AUCUN nœud ne peut reprendre : réplique à refaire sur le standby"
    else
      v=FAIL; detail+=" — l'exception déclarée ne couvre que « actif primaire, sans réplique » : pas cet état"
    fi
  fi
  rapporter 22 "$v" "Réplication PostgreSQL" "$detail"
}

# ── Autotest : le point ENTIER, sur deux nœuds simulés ────────────────────────
if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  # shellcheck source=lib-autotest.sh
  . "$_LIB_PRECHECK_REPLICATION/lib-autotest.sh"
  # shellcheck source=lib-ssh-poste.sh
  . "$_LIB_PRECHECK_REPLICATION/lib-ssh-poste.sh"
  st=0
  t() { autotest_egal "$@" || st=1; }
  d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
  ACTIF=actif STANDBY=standby EXCEPTIONS_PRECHECK=$d/exceptions
  rapporter() { V=$2 D=$4; }
  #  Un nœud = ce que rend sa collecte, et sa lecture datée ; fichier absent : muet.
  #  `sur` est le vrai (#3466) : c'est son transport qui est simulé.
  timeout() {     # … <nœud> <commande>
    local noeud="${*: -2:1}"
    case "${*: -1}" in
      *pg_is_in_recovery*) cat "$d/$noeud.base" 2>/dev/null ;;
      *)                   cat "$d/$noeud.fait" 2>/dev/null ;;
    esac
  }
  base() { printf 'pg_present=%s\npg_recovery=%s\npg_flux=%s\npg_retard=%s\npg_recepteur=%s\n' "$2" "$3" "$4" "$5" "$6" > "$d/$1.base"; }
  fait() { echo "$2" > "$d/$1.fait"; }
  point() { V="" D=""; precheck_point_replication; echo "$V"; }
  raison() { point > /dev/null; case "$D" in *"$1"*) echo oui ;; *) echo "non : $D" ;; esac; }

  sans_replique() { base actif 1 f 0 -1 ""; base standby 0 "" "" "" ""; fait actif 2026-11-05T01:00:00Z; fait standby 2026-11-05T00:58:07.123456789Z; }
  declarer() { echo "22|#1|2026-11-05 03:00 +0100|${1:-2026-11-06 12:00 +0100}|réplique à refaire" > "$EXCEPTIONS_PRECHECK"; }
  MAINTENANT_EPOCH=$(epoch_de "2026-11-05 20:00 +0100")

  echo "== sans exception : le verdict d'avant =="
  rm -f "$EXCEPTIONS_PRECHECK"
  sans_replique;                                     t "actif sans réplique" FAIL "$(point)"
  base standby 1 t "" "" streaming; base actif 1 f 1 0 ""; t "primaire et réplique saines" OK "$(point)"
  rm -f "$d/standby.base";                           t "standby muet" INCONNU "$(point)"

  echo "== l'état couvert, et le fait daté =="
  declarer; sans_replique
  t "déclaré, rien depuis la borne" OK "$(point)"
  t "… le détail dit ce que cela engage" oui "$(raison "AUCUN nœud ne peut reprendre")"
  t "🔴 échéance passée" FAIL "$(declarer "2026-11-05 19:00 +0100"; point)"
  declarer
  fait actif 2026-11-05T02:00:01Z;                   t "🔴 changement de rôle après la borne" FAIL "$(point)"
  fait actif 2026-11-05T02:00:00Z;                   t "à la borne exactement : couvert" OK "$(point)"
  fait standby 2026-11-05T09:00:00.5Z;               t "🔴 réplique refaite, puis reperdue après la borne" FAIL "$(point)"
  non_date() { t "🔴 $1" "FAIL|oui|oui" "$(point)|$(raison "non vérifiable")|$(raison "arrêt de la base du standby : ")"; }
  for lu in "" Z 0001-01-01T00:00:00Z 2026-11-05T00:58:07 2026-11-05T01:58:07+01:00 "2026-11-05 00:58" "lu|"; do
    sans_replique; fait standby "$lu";               non_date "arrêt de la base non daté : « $lu »"
    sans_replique; fait actif "$lu";                 non_date "rôle non daté : « $lu »"
  done
  sans_replique; declarer "bientôt";                 t "🔴 échéance illisible" "FAIL|oui" "$(point)|$(raison "illisible dans")"
  declarer

  echo "== tout autre état : FAIL, exception ou non =="
  autre() { t "🔴 $1" "FAIL|oui" "$(point)|$(raison "pas cet état")"; }
  sans_replique; base actif 1 "" "" "" "";           autre "actif illisible (psql muet), standby sans base"
  base standby 1 t "" "" streaming;                  autre "actif illisible, réplique en marche"
  rm -f "$d/actif.base";                             autre "actif muet"
  sans_replique; base actif 1 f "" "" "";            autre "compte des répliques illisible"
  base actif "" f 0 -1 "";                           autre "présence de la base de l'actif non lue"
  base actif 1 t 0 -1 "";                            autre "actif qui porte une réplique"
  base actif 0 "" "" "" "";                          autre "aucune base"
  sans_replique; base standby 1 f 0 -1 "";           autre "deux primaires"
  base standby 1 "" "" "" "";                        autre "base du standby illisible"
  rm -f "$d/standby.base";                           autre "standby muet"
  base actif 1 f 1 $((REPLICATION_RETARD_MAX + 1)) ""; base standby 1 t "" "" streaming; autre "réplique en retard"
  base actif 1 f 0 -1 ""; base standby 1 t "" "" "";  autre "réplique débranchée"
  base actif 1 f 1 0 ""; base standby 0 "" "" "" ""; autre "une réplique branchée, mais pas celle du standby"

  echo "== le point redevenu vert =="
  base actif 1 f 1 0 ""; base standby 1 t "" "" streaming
  t "exception restée déclarée : à retirer" "ECART|oui" "$(point)|$(raison "la retirer")"
  declarer "bientôt"
  t "… même mal écrite" "ECART|oui" "$(point)|$(raison "illisible dans")"
  echo "9|#1|2026-11-05 03:00 +0100|2026-11-06 12:00 +0100|autre point" > "$EXCEPTIONS_PRECHECK"
  sans_replique;                                     t "l'exception d'un autre point n'excuse rien" FAIL "$(point)"

  echo "== les deux lectures, exécutées =="
  echo rpi1 > "$d/.active"; TZ=UTC touch -t 202611050100.00 "$d/.active"
  t "la date de .active, en UTC" 2026-11-05T01:00:00Z "$(instant_lu "$(bash -c "$(lecture_role_sh "$d")")")"
  t "pas de .active : rien de lu" "" "$(bash -c "$(lecture_role_sh "$d/absent")")"
  #  `inspect` lit un conteneur ARRÊTÉ comme un autre ; absent, il échoue.
  docker() {
    [ "$1 $4" = "inspect hostachy_postgres" ] && [ "$3" = "{{.State.FinishedAt}}" ] && [ -n "$FIN" ] && echo "$FIN"
  }
  export -f docker
  arret() { instant_lu "$(FIN=$1 bash -c "$LECTURE_ARRET_BASE")"; }
  t "l'arrêt du conteneur de la base, à la seconde" 2026-11-05T00:58:07Z "$(arret 2026-11-05T00:58:07.123456789Z)"
  t "conteneur supprimé, ou docker en panne : rien" "" "$(arret "")"
  t "conteneur créé, jamais démarré : rien" "" "$(arret 0001-01-01T00:00:00Z)"
  unset -f docker

  [ "$st" -eq 0 ] && echo "lib-precheck-replication : tous les cas passent."
  exit "$st"
fi
