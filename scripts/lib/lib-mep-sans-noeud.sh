#!/usr/bin/env bash
# =============================================================================
#  lib-mep-sans-noeud.sh — la MEP conduite d'une machine qui n'atteint AUCUN nœud
#
#  POURQUOI. Le robot des signalements livre depuis GitHub Actions (#3735, palier 3 ;
#  spec `remontee-bugs.md` §5). Il n'a pas de SSH vers les RPi : son pré-check
#  (`precheck-sans-noeud.sh`) nomme un par un les points qu'il ne mesure pas. `conduire-mep.sh --sans-noeud` reste le SEUL conducteur —
#  version, PR vers `main`, `dev` recréée, PR ramenées ne se réécrivent pas ailleurs — et
#  compense par trois règles, décidées ici :
#    1. le train part SEUL : rien d'autre que le lot et sa version dans `dev`, aucune PR
#       `dev → main` ouverte par quelqu'un d'autre, aucune PR d'une personne prête ou dont la CI
#       tourne : un conducteur au poste qui attend sa CI n'a pas d'autre trace visible d'ici
#       (#4092). Sans pré-check des nœuds, on n'emporte le travail de personne ;
#    2. hors de la fenêtre de bascule, avec la marge d'un déploiement, relue avant chaque fusion ;
#    3. la preuve est la version ANNONCÉE par le site, puis `precheck-sans-noeud.sh
#       --post-mep` : base, version, contrat, fichiers d'association des apps.
#
#  D'une machine d'Actions, le site ne se lit pas : sa protection anti-robots la refuse
#  (24/12/2026), et on ne la contourne pas. Il annonce lui-même son état au dépôt privé
#  (`remontees_bug/etat_site.py`) ; `ETAT_DU_SITE` nomme le script qui rend cette annonce, et
#  `valeur_publiee` l'y lit au lieu de `GET /config`.
#
#  Fonctions pures, sauf `exiger_seul` et `exiger_hors_bascule` (des gestes du conducteur) et `version_publiee` (une lecture du
#  site ou de son annonce), que le post-check emprunte aussi (`lib-precheck-post.sh`).
#
#  Lancer : bash scripts/lib/lib-mep-sans-noeud.sh --selftest
# =============================================================================

if ! declare -F dans_fenetre >/dev/null 2>&1; then
  # shellcheck source=lib-mep-conduite.sh
  . "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib-mep-conduite.sh"
fi

#: Rien du robot ne se fusionne ni ne se déploie pendant la bascule et les sauvegardes (#4092).
#: De la fusion à la mise en ligne : 27 min d'images au plus haut relevé (25/12/2026), 5 de
#: relève d'auto-deploy. Après cette heure, elle tomberait dans la fenêtre.
DERNIERE_FUSION="00:45"
#: Avant elle, la CI de la PR vers `main` (15 min au plus haut du même relevé), et la marge.
DERNIER_DEPART="00:00"
#: Le sujet du commit de version : le conducteur l'écrit, `verdict_train_seul` le reconnaît.
SUJET_BUMP="chore(version): bump v"

# depart_permis HH:MM [dernière heure] → oui | non | inconnu
depart_permis() {
  case "$(dans_fenetre "${1:-}" "${2:-$DERNIER_DEPART}" "$FENETRE_BASCULE_FIN")" in
    non) echo oui ;;
    oui) echo non ;;
    *)   echo inconnu ;;
  esac
}

# verdict_train_seul commits sha_du_lot auteur_pr_main auteur_du_lot pr_pretes
#    → OK | REPORTER <raison>
#  `commits` : `git log --format='%H %s' origin/main..origin/dev`. `sha_du_lot` : le commit
#  de sa fusion dans `dev`, vide tant qu'elle n'a pas eu lieu. `auteur_pr_main` : l'auteur de
#  la PR `dev → main` ouverte, vide s'il n'y en a pas ; `?` (illisible) n'est l'auteur de
#  personne, et fait reporter. `pr_pretes` : les PR que rend `filtre_pr_devant` — un rang
#  déjà pris dans la file des MEP ; `?` : illisible.
verdict_train_seul() {
  local sha sujet
  if [ -n "${3:-}" ] && [ "$3" != "${4:-}" ]; then
    echo "REPORTER une PR dev → main est déjà ouverte"; return
  fi
  [ -z "${5:-}" ] || { echo "REPORTER PR prête, ou en cours de CI, vers dev : $5"; return; }
  while read -r sha sujet; do
    [ -n "$sha" ] || continue
    [ -n "${2:-}" ] && [ "$sha" = "$2" ] && continue
    case "$sujet" in "$SUJET_BUMP"*) continue ;; esac
    echo "REPORTER dev porte autre chose que ce lot"; return
  done <<<"${1:-}"
  echo OK
}

# filtre_pr_devant n°_du_lot → le filtre jq qui rend les PR vers `dev` à laisser passer
#  D'une personne, du dépôt même, hors brouillon : prête (`CLEAN` ; `UNKNOWN`, GitHub calcule
#  encore), ou dont la CI tourne sans rouge. Un rouge ou un conflit ne tient pas le robot : cette
#  PR ne part pas. Les checks se comptent par `COMPTES_CHECKS_JQ` (lib-depot.sh), comme partout.
filtre_pr_devant() {
  printf '%s' "[.[] | select(.number != $1 and (.isDraft or .author.is_bot or .isCrossRepository | not))
    | . as \$p | [$COMPTES_CHECKS_JQ] as [\$nb, \$cours, \$rouges]
    | select((\$p.mergeStateStatus | IN(\"CLEAN\", \"UNKNOWN\"))
        or (\$p.mergeStateStatus != \"DIRTY\" and \$cours > 0 and \$rouges == 0))
    | \$p.number] | map(tostring) | join(\" \")"
}

# exiger_hors_bascule [dernière heure] — sans nœud, l'heure se relit avant de partir ET avant chaque
#  fusion : la CI peut finir en pleine fenêtre. Un report, pas un arrêt : le passage du matin reprend.
exiger_hors_bascule() {
  [ -n "$SANS_NOEUD" ] || return 0
  [ "$(depart_permis "$(TZ=Europe/Paris date +%H:%M)" "${1:-$DERNIERE_FUSION}")" = oui ] \
    || reporter "trop près de la fenêtre de bascule"
}

# exiger_seul [sha du lot dans dev] — le geste du conducteur, qui fournit `g`, `reporter`, `SANS_NOEUD`,
#  `LOT` et `AUTEUR_LOT` : sans nœud, rien d'autre que le lot ne part. Avant la
#  fusion du lot (pas de sha), une PR prête, ou dont la CI tourne, passe d'abord (#4092).
exiger_seul() {
  [ -n "$SANS_NOEUD" ] || return 0
  local v pr_main commits pretes=""
  #  Une lecture manquée n'est jamais « dev ne porte rien » : elle reporte.
  timeout -k 5 60 git fetch -q origin --prune || reporter "dépôt distant muet"
  commits=$(git log --format='%H %s' origin/main..origin/dev) || reporter "dev ou main illisible"
  pr_main=$(g pr list --base main --head dev --state open --json author --jq '.[0].author.login // ""') || pr_main="?"
  [ -n "${1:-}" ] || pretes=$(g pr list --base dev --state open --limit 100 \
    --json number,isDraft,isCrossRepository,mergeStateStatus,author,statusCheckRollup --jq "$(filtre_pr_devant "$LOT")") || pretes="?"
  v=$(verdict_train_seul "$commits" "${1:-}" "$pr_main" "$AUTEUR_LOT" "$pretes")
  [ "$v" = OK ] || reporter "${v#REPORTER }"
}

# version_publiee site → la version que l'API publie, ou « INCONNU: <raison> » — jamais vide
version_publiee() { valeur_publiee "$1" version_logicielle; }

# etat_publie site → le JSON que le site publie, ou celui qu'il a annoncé (`ETAT_DU_SITE`)
etat_publie() {
  if [ -n "${ETAT_DU_SITE:-}" ]; then bash "$ETAT_DU_SITE"
  else curl -s --max-time 15 "$1/api/config" 2>/dev/null; fi
}

# valeur_publiee site clé → une valeur de cet état, ou « INCONNU: <raison> »
valeur_publiee() {
  local v
  v=$(etat_publie "$1" | python3 -c \
    'import json,sys
try: print(json.load(sys.stdin).get(sys.argv[1]) or "INCONNU: clé absente")
except Exception as e: print(f"INCONNU: {type(e).__name__}")' "$2" 2>/dev/null)
  echo "${v:-INCONNU: python3 absent}"
}

if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  echecs=0
  t() {
    local libelle="$1" att="$2" obtenu; shift 2
    obtenu=$("$@")
    if [ "$obtenu" = "$att" ]; then echo "PASS  $libelle → $obtenu"
    else echo "FAIL  $libelle — attendu « $att », obtenu « $obtenu »"; echecs=$((echecs + 1)); fi
  }
  ROBOT=app/robot; AUTRE_PR="REPORTER une PR dev → main est déjà ouverte"
  AUTRE_LOT="REPORTER dev porte autre chose que ce lot"
  BUMP="bbb ${SUJET_BUMP}4.33.1"
  t "14:00 : on part"                          oui     depart_permis 14:00
  t "23:59 : on part encore"                   oui     depart_permis 23:59
  t "🔒 minuit : le train finirait trop tard"   non     depart_permis 00:00
  t "00:44 : un train parti fusionne encore"   oui     depart_permis 00:44 "$DERNIERE_FUSION"
  t "🔒 00:45 : déployée pendant la bascule"    non     depart_permis 00:45 "$DERNIERE_FUSION"
  t "🔒 02:00 : la CI a fini dans la fenêtre"   non     depart_permis 02:00 "$DERNIERE_FUSION"
  t "04:30 : la fenêtre est passée"            oui     depart_permis 04:30
  t "heure illisible : pas un oui"             inconnu depart_permis ""
  t "dev = main, aucune PR"                    OK      verdict_train_seul "" "" "" "$ROBOT"
  t "le lot fusionné, seul"                    OK      verdict_train_seul "aaa fix: x (#1)" aaa "" "$ROBOT"
  t "reprise : lot, version, sa propre PR"     OK      verdict_train_seul "$BUMP"$'\n'"aaa fix: x (#1)" aaa "$ROBOT" "$ROBOT"
  t "🔒 un autre lot attend dans dev"           "$AUTRE_LOT" verdict_train_seul "ccc feat: y (#2)" "" "" "$ROBOT"
  t "🔒 un autre lot est entré après le nôtre"  "$AUTRE_LOT" verdict_train_seul "ccc feat: y (#2)"$'\n'"aaa fix: x (#1)" aaa "" "$ROBOT"
  t "🔒 un humain conduit déjà un train"        "$AUTRE_PR"  verdict_train_seul "" "" editeur "$ROBOT"
  t "auteur de la PR illisible : reporter"     "$AUTRE_PR"  verdict_train_seul "" "" "?" "$ROBOT"
  t "🔒 une PR prête à partir a son rang"       "REPORTER PR prête, ou en cours de CI, vers dev : 12" verdict_train_seul "" "" "" "$ROBOT" 12
  t "🔒 PR prêtes illisibles : reporter"        "REPORTER PR prête, ou en cours de CI, vers dev : ?" verdict_train_seul "" "" "" "$ROBOT" "?"
  t "auteur du lot illisible : reporter"       "$AUTRE_PR"  verdict_train_seul "" "" editeur ""
  curl() { printf '%s' "$REPONSE"; }
  REPONSE='{"version_logicielle": "4.33.1"}'
  t "version publiée"                          4.33.1  version_publiee https://exemple.test
  REPONSE='{}'
  t "clé absente"                              "INCONNU: clé absente" version_publiee https://exemple.test
  REPONSE=''
  t "🔒 site muet : jamais une version"         "INCONNU: JSONDecodeError" version_publiee https://exemple.test
  REPONSE='{"version_logicielle": "4.33.1"}'; ETAT_DU_SITE=$(mktemp)
  echo "echo '{\"version_logicielle\": \"4.34.0\"}'" > "$ETAT_DU_SITE"
  t "l'annonce remplace la lecture du site"    4.34.0  version_publiee https://exemple.test
  echo 'exit 1' > "$ETAT_DU_SITE"
  t "🔒 annonce refusée : jamais la lecture"    "INCONNU: JSONDecodeError" version_publiee https://exemple.test
  rm -f "$ETAT_DU_SITE"
  if [ "$echecs" -eq 0 ]; then
    echo "✓ MEP sans nœud : un train seul, hors de la bascule, prouvé par la version publiée."
    exit 0
  fi
  echo "✗ $echecs décision(s) en défaut."
  exit 1
fi
