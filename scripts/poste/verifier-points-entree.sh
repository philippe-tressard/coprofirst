#!/usr/bin/env bash
# =============================================================================
#  Conformité des points d'entrée d'un nœud à ce que le dépôt attend.
#
#  POURQUOI. Les tâches cron et l'unité systemd qui lancent l'exploitation
#  n'étaient écrites nulle part : il fallait ouvrir un terminal sur chaque nœud
#  pour savoir ce qui tourne. `check-reliability.sh` C18 compare bien les deux
#  nœuds, mais ENTRE EUX — deux crontabs identiquement périmés lui paraissent
#  parfaits. Ce contrôle-ci compare au **dépôt**, ce qui attrape aussi la dérive
#  commune.
#
#  CE QU'IL NE FAIT PAS : écrire quoi que ce soit sur un nœud. Poser un crontab
#  reste un geste explicite, un nœud à la fois.
#
#  Sur le POSTE, le lien du Bureau qui lance la copie hors site (#2708).
#
#  Usage : bash scripts/poste/verifier-points-entree.sh [ptressard@IP …]
#          bash scripts/poste/verifier-points-entree.sh --selftest
# =============================================================================
set -uo pipefail
# shellcheck source=../lib/lib-poste-gnu.sh
. "$(dirname "$0")/../lib/lib-poste-gnu.sh"
poste_gnu_poser "$@"   # macOS : les outils GNU en tête du PATH, comme Git Bash et la CI (#2419)

RACINE_DEPOT="$(cd "$(dirname "$0")/../.." && pwd)"
ATTENDU="$RACINE_DEPOT/infra/points-entree"
# shellcheck source=../lib/lib-role.sh
. "$(dirname "$0")/../lib/lib-role.sh"      # les nœuds : une table, jamais recopiée (#3467)
# shellcheck source=../lib/lib-ssh-poste.sh
. "$(dirname "$0")/../lib/lib-ssh-poste.sh" || { echo "ERREUR : lib-ssh-poste.sh illisible — sans sur(), aucun nœud ne serait lu (#3466)" >&2; exit 2; }
NOEUDS_DEFAUT="$(noeud_ssh rpi1) $(noeud_ssh rpi2)"
[ -n "${NOEUDS_DEFAUT// /}" ] || { echo "ERREUR : table des nœuds (lib-role.sh) illisible : aucun nœud à mesurer, rien ne serait jugé (#3467)" >&2; exit 2; }

# ── Fonctions de décision PURES ──────────────────────────────────────────────
#  Extraites dans `lib-points-entree.sh` le 15/08/2026 (#352) : `check-reliability.sh`
#  surveille désormais le MÊME invariant en continu, sur les nœuds, et deux
#  normalisations de crontab qui divergent donneraient deux verdicts opposés sans
#  qu'on sache lequel croire. Le self-test est parti avec elles — il est leur contrat.
# shellcheck source=../lib/lib-points-entree.sh
. "$(dirname "$0")/../lib/lib-points-entree.sh"

#  Le lien du Bureau qui lance la copie hors site (#2708) : un point d'entrée du
#  POSTE, que rien ne vérifiait — `lib-lien-bureau.sh`.
# shellcheck source=../lib/lib-lien-bureau.sh
. "$(dirname "$0")/../lib/lib-lien-bureau.sh"

if [ "${1:-}" = "--selftest" ]; then
  points_entree_selftest; r=$?
  lien_bureau_selftest || r=1
  exit "$r"
fi

# ── Exécution ────────────────────────────────────────────────────────────────

#  Chaque mesure devient une ligne `VERDICT|nœud point`, et UNE fonction pure
#  en tire le verdict global : `agreger_points_entree`, celle de C22. Ce script
#  décidait lui-même par `global=`, et la dernière affectation l'emportait — un
#  écart sur rpi1 suivi d'un INCONNU sur rpi2 était rendu INCONNU, et un état
#  de service illisible, ÉCART (#1302). Deux écritures de la même décision.
verdicts=""
note() { verdicts+="$1|$2"$'\n'; }
for noeud in ${*:-$NOEUDS_DEFAUT}; do
  echo "═══ $noeud ═══"

  #  `sudo -n` est refusé sur rpi2 (#302) : la sortie sera vide, et le verdict
  #  INCONNU le dira au lieu de prétendre à un écart.
  for couple in "cron-root.crontab:sudo -n crontab -l" \
                "cron-ptressard.crontab:crontab -l"; do
    fichier="${couple%%:*}"; commande="${couple#*:}"
    att=$(normaliser_cron < "$ATTENDU/$fichier")
    ins=$(sur "$noeud" "$commande" | normaliser_cron)
    v=$(verdict_conformite "$att" "$ins")
    printf "  %-26s %s\n" "$fichier" "$v"
    [ "$v" = "ECART" ] && diff <(printf '%s\n' "$att") <(printf '%s\n' "$ins") | sed 's/^/      /'
    note "$v" "$noeud $fichier"
  done

  att=$(normaliser_unit < "$ATTENDU/hostachy-role-guard.service")
  ins=$(sur "$noeud" 'cat /etc/systemd/system/hostachy-role-guard.service' | normaliser_unit)
  v=$(verdict_conformite "$att" "$ins")
  printf "  %-26s %s\n" "hostachy-role-guard.service" "$v"
  [ "$v" = "ECART" ] && diff <(printf '%s\n' "$att") <(printf '%s\n' "$ins") | sed 's/^/      /'
  note "$v" "$noeud hostachy-role-guard.service"

  #  Le fichier peut être conforme et le service désactivé : la conformité du
  #  texte ne dit rien de l'état. Ni l'un ni l'autre ne prouve qu'il FONCTIONNE —
  #  cela ne s'observe qu'au démarrage (redémarrer le standby, qui ne sert rien).
  etat=$(sur "$noeud" 'systemctl is-enabled hostachy-role-guard.service')
  v=$(verdict_etat_service "$etat")
  printf "  %-26s %s\n" "  → service activé" "${etat:-INCONNU} ($v)"
  note "$v" "$noeud service activé"
done

echo "═══ poste ═══"
lien=$(lien_bureau_releve "$RACINE_DEPOT")
printf "  %-26s %s — %s\n" "lien du Bureau" "${lien%%|*}" "${lien#*|}"
note "${lien%%|*}" "poste lien du Bureau"

bilan=$(printf '%s' "$verdicts" | agreger_points_entree)
case "${bilan%%|*}" in
  OK)      global=0 ;;
  INCONNU) global=2 ;;
  *)       global=1 ;;
esac
[ -n "${bilan#*|}" ] && echo && echo "  → ${bilan#*|}"

case "$global" in
  0) echo; echo "✓ Points d'entrée conformes au dépôt." ;;
  2) echo; echo "? Au moins un point n'a pas pu être lu — INCONNU, pas OK." ;;
  *) echo; echo "✗ Écart entre le dépôt et un nœud : corriger le nœud, ou le dépôt s'il a raison." ;;
esac
exit "$global"
