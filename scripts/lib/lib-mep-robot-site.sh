#!/usr/bin/env bash
# =============================================================================
#  lib-mep-robot-site.sh — la version livrée, proposée au site de l'éditeur (#3753)
#
#  POURQUOI. coprofirst.fr affiche la dernière release de CoproFirst, écrite par le robot
#  « Version affichée » de son dépôt, une fois par jour (05:41 UTC). Le 20/12/2026 il
#  annonçait la 3.159.5 alors que la 4.3.3 était publiée : le relancer après une MEP
#  n'était qu'une consigne. Le conducteur le lance donc lui-même, avec le `gh` déjà
#  connecté du poste — la CI n'a pas de jeton pour cet autre dépôt, et n'en reçoit pas.
#
#  🔴 Le robot écrit la release que GitHub marque « latest ». Elle est publiée au bout du
#  workflow « Images », que « Déployé » n'attend pas : lancé trop tôt, il reproposerait la
#  version d'avant. On attend donc de la LIRE, dans un délai borné.
#
#  Un pas annexe : aucun de ses échecs n'arrête la MEP, chacun se dit avec la commande à
#  rejouer. « Lancé » n'est pas « servi » : la PR du robot se fusionne et se déploie depuis
#  une session du site.
#
#  Sourcé par `conduire-mep.sh`, qui fournit `dire`, `agir`, `g` et `A_BLANC`.
#  Lancer : bash scripts/lib/lib-mep-robot-site.sh --selftest
# =============================================================================

DEPOT_SITE_EDITEUR="philippe-tressard/coprofirst-site"
ROBOT_SITE="version-produit.yml"
#: La commande à rejouer à la main, dite à chaque échec.
COMMANDE_ROBOT_SITE="gh workflow run $ROBOT_SITE -R $DEPOT_SITE_EDITEUR"
ESSAIS_RELEASE=${ESSAIS_RELEASE:-20}; PAUSE_RELEASE_S=${PAUSE_RELEASE_S:-30}   # 10 min au plus

# geste_robot_site version derniere_release → LANCER | ATTENDRE | INCONNU
#  `derniere_release` : l'étiquette que GitHub marque « latest » (`vX.Y.Z`), vide si la
#  lecture a échoué — ce n'est pas « pas encore publiée » (standards/04 §1).
geste_robot_site() {
  [ -n "${1:-}" ] && [ -n "${2:-}" ] || { echo INCONNU; return; }
  [ "$2" = "v$1" ] && echo LANCER || echo ATTENDRE
}

# attendre_release lecteur essais pause version → LANCER | NON_PUBLIEE | INCONNU
#  Le LECTEUR est injecté, comme dans `attendre_dev_supprimee`. Au bout du délai, c'est la
#  DERNIÈRE lecture qui parle.
attendre_release() {
  local lecteur=$1 essais=$2 pause=$3 version=${4:-} i d=INCONNU
  for ((i = 1; i <= essais; i++)); do
    d=$(geste_robot_site "$version" "$("$lecteur")")
    [ "$d" = LANCER ] && { echo LANCER; return; }
    [ "$i" -lt "$essais" ] && sleep "$pause"
  done
  [ "$d" = ATTENDRE ] && echo NON_PUBLIEE || echo INCONNU
}

lire_derniere_release() { g release view --json tagName --jq .tagName 2>/dev/null; }

# proposer_version_site version — attend la release, lance le robot. Rend TOUJOURS 0.
#  À blanc, une seule lecture : rien n'a été fusionné, il n'y a rien à attendre.
proposer_version_site() {
  local v=${1:-} essais=$ESSAIS_RELEASE
  [ -n "${A_BLANC:-}" ] && essais=1
  case "$(attendre_release lire_derniere_release "$essais" "$PAUSE_RELEASE_S" "$v")" in
    LANCER)
      agir "robot de la version du site de l'éditeur, lancé pour la v$v" \
        g workflow run "$ROBOT_SITE" -R "$DEPOT_SITE_EDITEUR" \
        || { dire "⚠ robot du site NON lancé — à rejouer : $COMMANDE_ROBOT_SITE"; return 0; }
      [ -n "${A_BLANC:-}" ] || dire "site de l'éditeur : reste à fusionner la PR « version » du robot, déployer et constater le servi" ;;
    NON_PUBLIEE)
      dire "⚠ robot du site NON lancé : la release v$v n'est pas la dernière publiée (workflow « Images » en cours ou en échec) — une fois publiée : $COMMANDE_ROBOT_SITE" ;;
    *)
      dire "⚠ robot du site NON lancé : dernière release illisible — à rejouer : $COMMANDE_ROBOT_SITE" ;;
  esac
  return 0
}

if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  echecs=0
  t() {
    local libelle="$1" att="$2" obtenu; shift 2
    obtenu=$("$@")
    if [ "$obtenu" = "$att" ]; then echo "PASS  $libelle → $obtenu"
    else echo "FAIL  $libelle — attendu « $att », obtenu « $obtenu »"; echecs=$((echecs + 1)); fi
  }
  t "la release livrée est la dernière"          LANCER   geste_robot_site 4.40.0 v4.40.0
  t "🔴 la version d'avant : ne pas la reproposer" ATTENDRE geste_robot_site 4.40.0 v4.39.0
  t "un numéro qui commence pareil"              ATTENDRE geste_robot_site 4.4.0 v4.4.01
  t "🔒 lecture en échec : pas « non publiée »"   INCONNU  geste_robot_site 4.40.0 ""
  t "version de main illisible"                  INCONNU  geste_robot_site "" v4.40.0

  OBS=$(mktemp -d); trap 'rm -rf "$OBS"' EXIT
  observer() { printf '%s\n' "$@" > "$OBS/suite"; rm -f "$OBS/k" "$OBS/gestes"; }
  lecteur_faux() { local k; k=$(cat "$OBS/k" 2>/dev/null || echo 1); echo $((k + 1)) > "$OBS/k"
                   sed -n "${k}p" "$OBS/suite"; }
  observer v4.39.0 "" v4.40.0
  t "publiée pendant l'attente, une lecture ratée au milieu" LANCER attendre_release lecteur_faux 5 0 4.40.0
  observer v4.39.0 v4.39.0 v4.39.0 v4.40.0
  t "🔒 l'attente est bornée"                     NON_PUBLIEE attendre_release lecteur_faux 3 0 4.40.0
  observer "" "" ""
  t "GitHub muet"                                INCONNU  attendre_release lecteur_faux 3 0 4.40.0

  #  Le geste entier, sur un `gh` et un journal faux : ce qui part, ce qui se dit, le code rendu.
  ESSAIS_RELEASE=3; PAUSE_RELEASE_S=0; RC_LANCEMENT=0
  dire() { printf '%s\n' "$*" >> "$OBS/journal"; }
  agir() { local quoi=$1; shift; if [ -n "$A_BLANC" ]; then dire "À BLANC — $quoi"; return 0; fi; dire "$quoi"; "$@"; }
  g() { case "$1" in release) lecteur_faux ;; *) echo "$*" >> "$OBS/gestes"; return "$RC_LANCEMENT" ;; esac; }
  jouer() {   # → « code gestes alerte(oui|non) »
    : > "$OBS/journal"; rm -f "$OBS/k" "$OBS/gestes"; proposer_version_site 4.40.0
    echo "$? $(cat "$OBS/gestes" 2>/dev/null | wc -l | tr -d ' ') $(grep -qF "$COMMANDE_ROBOT_SITE" "$OBS/journal" && echo oui || echo non)"
  }
  A_BLANC=""
  observer v4.39.0 v4.40.0
  t "release publiée : un lancement, aucune alerte" "0 1 non" jouer
  t "…sur le robot du site"  "workflow run version-produit.yml -R philippe-tressard/coprofirst-site" cat "$OBS/gestes"
  RC_LANCEMENT=1
  t "🔒 lancement refusé : dit, la MEP continue"  "0 1 oui" jouer
  RC_LANCEMENT=0; observer v4.39.0 v4.39.0 v4.39.0
  t "🔒 jamais publiée : dit, rien de lancé"      "0 0 oui" jouer
  observer "" "" ""
  t "🔒 release illisible : dit, rien de lancé"   "0 0 oui" jouer
  A_BLANC=1; observer v4.40.0
  t "🔒 à blanc : rien de lancé"                  "0 0 non" jouer
  t "…et le journal le dit"                      1         grep -c "À BLANC" "$OBS/journal"
  observer v4.39.0 v4.40.0
  t "🔒 à blanc : une seule lecture"              "0 0 oui" jouer
  #  Le branchement : un seul appel, sur un post-check vert, avant que l'état s'efface.
  CONDUCTEUR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../poste/conduire-mep.sh"
  t "🔒 le conducteur l'appelle après le post-check, avant d'effacer son état" "post-check robot état" \
    awk '/^bash scripts\/poste\/precheck-mep.sh --post-mep/ { r = r "post-check " }
         /^\[ "\$RC_POST" = 0 \] && proposer_version_site /   { r = r "robot " }
         /rm -f "\$ETAT"$/                                   { r = r "état" }
         END { print r }' "$CONDUCTEUR"
  if [ "$echecs" -eq 0 ]; then
    echo "✓ robot du site : lancé une fois la release publiée, jamais à blanc ; un échec se dit sans arrêter la MEP."
    exit 0
  fi
  echo "✗ $echecs décision(s) en défaut."
  exit 1
fi
