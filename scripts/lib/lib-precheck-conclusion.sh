#!/usr/bin/env bash
# =============================================================================
#  lib-precheck-conclusion.sh — ce que le pré-check conclut, et quand il écrit sa trace
#
#  POURQUOI (#4475). La trace `precheck-mep.ok` est ce que `conduire-mep.sh` et le hook
#  `pre-push` lisent pour laisser partir. Elle s'écrivait dès qu'il n'y avait qu'UN point
#  INCONNU, quel qu'il soit : une exception datée invérifiable, un nœud muet ou un site
#  illisible passait donc pour peu qu'il fût seul. La tolérance avait été pensée pour le 16.
#
#  LA RÈGLE. Un INCONNU ne laisse partir que si son point est NOMMÉ dans `inconnus_admis`,
#  avec ce qui le juge ensuite. Tout autre refuse la trace, seul ou non — et un pré-check
#  refusé retire celle d'un passage précédent : elle laisserait partir malgré lui.
#  Le post-check n'écrit pas de trace : il garde sa tolérance d'un INCONNU, qu'il nomme.
#
#  Sourcé par `precheck-mep.sh`, qui tient les comptes (`rapporter`) et `MARQUEUR`.
#  Autotest : bash scripts/lib/lib-precheck-conclusion.sh --selftest   (job `test-scripts`)
# =============================================================================

# La liste FERMÉE : « point|ce qui le juge ensuite ».
inconnus_admis() {
  cat <<'LISTE'
16|les checks de la PR, que le conducteur exige verts avant chaque fusion
LISTE
}

# PURE. « 5, 16 » → les points dont l'INCONNU n'est pas admis, « 5 » ; vide si aucun.
inconnus_refuses() {
  local p refuses=""
  for p in ${1//,/ }; do
    grep -q "^$p|" <<< "$(inconnus_admis)" || refuses+="${refuses:+, }$p"
  done
  echo "$refuses"
}

precheck_conclure() {
  local refuses
  echo
  echo "───────────────────────────────────────────────────────────────"
  printf "OK=%d  ÉCART=%d  INCONNU=%d  ÉCHEC=%d\n" "$NB_OK" "$NB_ECART" "$NB_INCONNU" "$NB_FAIL"

  #  Le mode post-MEP (#1282) conclut sur la PRODUCTION, et n'écrit JAMAIS la
  #  trace : elle autorise un push, et il n'y a rien à pousser.
  if [ -n "${MODE_POST_MEP:-}" ]; then
    if [ "$NB_FAIL" -gt 0 ]; then
      echo "✗ MEP NON VÉRIFIÉE — la production porte un échec (ci-dessus) : diagnostiquer, ou rollback."
      exit 1
    fi
    if [ "$NB_INCONNU" -gt 1 ]; then
      echo "? Trop de points non mesurables : un INCONNU n'est pas un vert (socle 04 §1)."
      exit 2
    fi
    echo "✓ MEP VÉRIFIÉE — l'actif sert ${VERSION_SERVIE:-?}, déployée depuis origin/main."
    [ "$NB_INCONNU" -gt 0 ] && echo "  (non mesuré : point(s) $POINTS_INCONNUS — un INCONNU n'est pas un vert.)"
    exit 0
  fi
  rm -f "$MARQUEUR"
  if [ "$NB_FAIL" -gt 0 ]; then
    echo "✗ MEP NON AUTORISÉE — diagnostiquer les échecs, corriger, relancer."
    exit 1
  fi
  refuses=$(inconnus_refuses "$POINTS_INCONNUS")
  if [ -n "$refuses" ]; then
    echo "? MEP NON AUTORISÉE — non mesuré : point(s) $refuses — un INCONNU n'est pas un vert (socle 04 §1)."
    echo "  Rendre la mesure possible, puis relancer. Seul admis : $(inconnus_admis | tr '|' ' ' | sed 's/ / : /')."
    exit 2
  fi

  #  Le marqueur porte le commit couvert : le hook refusera un push d'autre chose.
  mkdir -p "$(dirname "$MARQUEUR")"
  printf '%s %s\n' "$(git rev-parse HEAD)" "$(date +%s)" > "$MARQUEUR"
  echo "✓ Pré-check passé pour $(git rev-parse --short HEAD) — push autorisé."
  #  Le message nommait le point 9 en dur : n'importe quel INCONNU était donc
  #  présenté comme normal et attribué à une limite connue. Constaté le 14/08/2026,
  #  le point 9 étant OK et le 16 (CI rejouée) INCONNU : le script disait le
  #  contraire de ce qu'il avait mesuré. Un contrôle qui ne sait pas dire CE QU'IL
  #  n'a pas mesuré fabrique la confiance qu'il devrait retirer (socle 04 §1).
  [ "$NB_INCONNU" -gt 0 ] && echo "  (non mesuré : point(s) $POINTS_INCONNUS — un INCONNU n'est pas un vert.)"
  exit 0
}

if [ "${BASH_SOURCE[0]}" = "$0" ] && [ "${1:-}" = "--selftest" ]; then
  _ICI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
  # shellcheck source=lib-autotest.sh
  . "$_ICI/lib-autotest.sh"
  st=0
  t() { autotest_egal "$@" || st=1; }
  d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
  #  $1 points INCONNUS (« 5, 16 ») · $2 nombre d'échecs · $3 mode post-MEP → « code trace|sans »
  conclut() {
    rm -f "$d/trace"
    ( POINTS_INCONNUS=$1; NB_INCONNU=$(wc -w <<< "$1"); NB_FAIL=${2:-0}; MODE_POST_MEP=${3:-}
      NB_OK=30 NB_ECART=0 MARQUEUR=$d/trace; precheck_conclure ) > "$d/dit"
    echo "$? $([ -s "$d/trace" ] && echo trace || echo sans)"
  }
  dit() { grep -qF -- "$1" "$d/dit" && echo oui || echo "non : $(tail -n 2 "$d/dit")"; }

  t "tout est mesuré"                              "0 trace" "$(conclut "")"
  t "le 16 seul : la CI de la PR le juge ensuite"  "0 trace" "$(conclut "16")"
  t "… et il est nommé"                            oui       "$(dit "point(s) 16")"
  for p in 0c 1 5 6 9 12 17 22 26; do
    t "🔴 le $p seul : pas de trace"                "2 sans"  "$(conclut "$p")"
    t "… et il est nommé"                          oui       "$(dit "point(s) $p")"
  done
  t "🔴 le 16 et un autre"                          "2 sans"  "$(conclut "16, 9")"
  t "… seul l'autre est en cause"                  oui       "$(dit "point(s) 9 ")"
  t "🔴 un échec prime"                             "1 sans"  "$(conclut "16" 1)"
  t "post-check : un INCONNU se tolère et se nomme" "0 sans"  "$(conclut "24" 0 1)"
  t "… nommé"                                      oui       "$(dit "point(s) 24")"
  t "post-check : deux, non"                       "2 sans"  "$(conclut "24, 26" 0 1)"
  echo ancienne > "$d/ancienne"
  refuse() { cp "$d/ancienne" "$d/trace"; ( POINTS_INCONNUS=$1 NB_INCONNU=$2 NB_FAIL=$3 MODE_POST_MEP=$4 NB_OK=1 NB_ECART=0 MARQUEUR=$d/trace
             precheck_conclure ) > /dev/null; [ -e "$d/trace" ] && echo gardée || echo retirée; }
  t "🔴 refusé après un passage vert : sa trace part" "retirée retirée" "$(refuse 5 1 0 "") $(refuse "" 0 1 "")"
  t "le post-check ne touche pas à la trace"       gardée   "$(refuse "" 0 1 1)"
  t "post-check : un échec"                        "1 sans"  "$(conclut "" 1 1)"
  echo "== la liste admise =="
  t "chaque point admis existe au pré-check, et dit qui le juge" "" "$(inconnus_admis | while IFS='|' read -r p r; do
      cat "$_ICI"/lib-precheck-*.sh "$_ICI/../poste/precheck-mep.sh" | grep -E "^ *rapporter $p " > /dev/null && [ "${#r}" -ge 20 ] || echo "$p"; done)"
  t "elle n'est pas vide"                          oui "$([ -n "$(inconnus_admis)" ] && echo oui || echo non)"

  [ "$st" -eq 0 ] && echo "lib-precheck-conclusion : tous les cas passent."
  exit "$st"
fi
