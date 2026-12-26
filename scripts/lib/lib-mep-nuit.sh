#!/usr/bin/env bash
# =============================================================================
#  lib-mep-nuit.sh — à quelle heure une fusion dans `main` est-elle permise ? (#4092)
#
#  POURQUOI. Fusionner, c'est déployer une demi-heure PLUS TARD. Jusqu'au 25/12/2026, le
#  conducteur ne refusait que la fenêtre de bascule elle-même (#2631) : une fusion à 01:29
#  passait, et se déployait pendant que les nœuds changeaient de rôle. L'heure se lisait
#  avant les derniers gestes, jamais juste avant la fusion. Une seule borne, relue là, pour
#  les deux conduites : le poste s'arrête, le robot (`--sans-noeud`) reporte.
#
#  Lancer : bash scripts/lib/lib-mep-nuit.sh --selftest
# =============================================================================

#: La fenêtre de nuit où l'on ne fusionne pas dans `main` : la bascule de 02:00
#: (`infra/points-entree/cron-root.crontab`), puis le nouveau standby qui pose ses
#: mises à jour et redémarre (`noyau-standby.sh`), et la maintenance du dimanche à
#: 03:00. Un déploiement pendant qu'un nœud change de rôle part sur l'ancien actif.
#: L'autotest vérifie que la bascule de la crontab tombe bien DANS cette fenêtre.
FENETRE_BASCULE_DEBUT="01:30"
FENETRE_BASCULE_FIN="04:30"
#: Une fusion dans `main` se DÉPLOIE plus tard : 27 min d'images au plus haut relevé
#: (25/12/2026), 5 de relève d'auto-deploy. Après cette heure, elle tomberait dans la fenêtre (#4092).
DERNIERE_FUSION="00:45"

# minutes_hhmm HH:MM → minutes depuis minuit, vide si illisible
minutes_hhmm() {
  [[ "${1:-}" =~ ^([0-9]{1,2}):([0-9]{2})$ ]] || { echo ""; return; }
  echo $((10#${BASH_REMATCH[1]} * 60 + 10#${BASH_REMATCH[2]}))
}

# dans_fenetre HH:MM [debut fin] → oui | non | inconnu (bornes : début inclus, fin exclue)
dans_fenetre() {
  local m d f
  m=$(minutes_hhmm "${1:-}"); d=$(minutes_hhmm "${2:-$FENETRE_BASCULE_DEBUT}")
  f=$(minutes_hhmm "${3:-$FENETRE_BASCULE_FIN}")
  [ -n "$m" ] && [ -n "$d" ] && [ -n "$f" ] || { echo inconnu; return; }
  if [ "$d" -le "$f" ]; then
    { [ "$m" -ge "$d" ] && [ "$m" -lt "$f" ]; } && echo oui || echo non
  else   # fenêtre qui passe minuit
    { [ "$m" -ge "$d" ] || [ "$m" -lt "$f" ]; } && echo oui || echo non
  fi
}

# verdict_nuit HH:MM [limite] [sans_noeud] [urgence] → OK | URGENCE | REPORTER | STOP
#  Peut-on fusionner à cette heure ? La même borne pour les deux conduites : le robot reporte,
#  le poste s'arrête. L'urgence ne lève que la MARGE, jamais la fenêtre elle-même, où un nœud
#  change de rôle ; le robot n'en a pas. Une heure illisible n'est jamais un OK.
verdict_nuit() {
  [ "$(dans_fenetre "${1:-}" "${2:-$DERNIERE_FUSION}" "$FENETRE_BASCULE_FIN")" = non ] && { echo OK; return; }
  [ -z "${3:-}" ] || { echo REPORTER; return; }
  [ -n "${4:-}" ] && [ "$(dans_fenetre "${1:-}")" = non ] && { echo URGENCE; return; }
  echo STOP
}

# heure_cron_bascule fichier_crontab → HH:MM de `bascule.sh`, vide si absente ou non quotidienne
heure_cron_bascule() {
  local ligne mn hr
  ligne=$(grep -E '^[0-9]+ [0-9]+ \* \* \* [^ ]*/bascule\.sh' "${1:-/dev/null}" 2>/dev/null | head -1)
  [ -n "$ligne" ] || { echo ""; return; }
  read -r mn hr _ <<<"$ligne"
  printf '%02d:%02d\n' "$hr" "$mn"
}

# exiger_hors_bascule [dernière heure] — la même borne au poste et sans nœud (#4092) : la CI
#  peut finir en pleine nuit, l'heure se relit donc juste avant la fusion.
#  Le seul geste du module : le conducteur fournit `dire`, `stop`, `reporter`, `SANS_NOEUD`, `URGENCE`.
exiger_hors_bascule() {
  local h; h=$(TZ=Europe/Paris date +%H:%M)
  case "$(verdict_nuit "$h" "${1:-$DERNIERE_FUSION}" "$SANS_NOEUD" "$URGENCE")" in
    OK)       ;;
    URGENCE)  dire "⚠️ URGENCE — fusion à $h malgré la marge de nuit ($DERNIERE_FUSION-$FENETRE_BASCULE_DEBUT) : $URGENCE" ;;
    REPORTER) reporter "trop près de la fenêtre de bascule" ;;
    *)        stop "trop près de la bascule (${h:-heure illisible}) : aucune fusion dans main de $DERNIERE_FUSION à $FENETRE_BASCULE_FIN ; relancer ensuite, la reprise lit l'état" ;;
  esac
}

if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  echecs=0
  t() {
    local libelle="$1" att="$2" obtenu; shift 2
    obtenu=$("$@")
    if [ "$obtenu" = "$att" ]; then echo "PASS  $libelle → $obtenu"
    else echo "FAIL  $libelle — attendu « $att », obtenu « $obtenu »"; echecs=$((echecs + 1)); fi
  }
  t "02:00 dans la fenêtre"                    oui     dans_fenetre 02:00
  t "01:30 inclus"                             oui     dans_fenetre 01:30
  t "04:30 exclu"                              non     dans_fenetre 04:30
  t "21:15 hors fenêtre"                       non     dans_fenetre 21:15
  t "fenêtre qui passe minuit"                 oui     dans_fenetre 00:10 23:00 01:00
  t "heure illisible"                          inconnu dans_fenetre ""
  t "00:44 : la fusion passe encore"           OK       verdict_nuit 00:44
  t "🔒 01:29 : déployée pendant la bascule"    STOP     verdict_nuit 01:29
  t "🔒 01:29, robot : reporté"                 REPORTER verdict_nuit 01:29 "" 1
  t "01:29, urgence : la marge se lève"        URGENCE  verdict_nuit 01:29 "" "" panne
  t "🔒 01:30, urgence : pas la fenêtre"        STOP     verdict_nuit 01:30 "" "" panne
  t "🔒 le robot n'a pas d'urgence"             REPORTER verdict_nuit 01:29 "" 1 panne
  t "🔒 heure illisible, urgence : STOP"        STOP     verdict_nuit "" "" "" panne
  t "04:30 : la nuit est passée"               OK       verdict_nuit 04:30
  t "départ du robot à 23:59"                  OK       verdict_nuit 23:59 00:00 1
  t "🔒 départ du robot à minuit : reporté"     REPORTER verdict_nuit 00:00 00:00 1
  CRONTAB="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/infra/points-entree/cron-root.crontab"
  H_BASCULE=$(heure_cron_bascule "$CRONTAB")
  t "la bascule de la crontab est lue"         02:00   echo "$H_BASCULE"
  t "🔒 la bascule tombe DANS la fenêtre"       oui     dans_fenetre "$H_BASCULE"
  t "crontab absente : rien de lu"             ""      heure_cron_bascule /nonexistent
  if [ "$echecs" -eq 0 ]; then
    echo "✓ la nuit : aucune fusion dans main qui se déploierait pendant la bascule."
    exit 0
  fi
  echo "✗ $echecs décision(s) sur l'heure en défaut."
  exit 1
fi
