#!/bin/bash
# =============================================================================
#  balayages.sh — Les balayages du dépôt, sans base, en quelques dizaines de
#  secondes (#3172)
#
#  POURQUOI. Le rejeu au poste s'arrête à la phase rapide et confie pytest à la
#  CI de la PR (#2571). Or les tests qui refusent une copie, une route ou une
#  aide non déclarée lisent le dépôt et ne touchent aucune base : un lot ne les
#  voyait qu'après 13 min de CI (28/11/2026, #3170 : quatre refus au premier
#  passage, un tour perdu). Lancés par ce script — et non par une commande
#  pytest dans le workflow, que le rejeu confierait à la CI —, ils sont joués au
#  poste avec le reste de la phase rapide.
#
#  QUOI. `pytest -m balayage` : le marqueur est posé par le conftest d'après ce
#  que le test lit (`tests/aides_balayages`), jamais par une liste ; celui qui prend
#  la base en est écarté de la même façon (#4003).
#  Sans `TESTS_BASE_URL` : un balayage dont la base ne s'est pas déduite échoue ici,
#  et le test se déclare `@pytest.mark.avec_base`.
#
#  Cas zéro : moins de PLANCHER tests passés, c'est que rien n'a été marqué —
#  rouge, jamais un vert sur rien (`standards/04` §2).
# =============================================================================
set -uo pipefail
#  2 580 passés le 24/12/2026, les aides suivies d'un module à l'autre (#4003).
PLANCHER=2200
cd "$(dirname "$0")/../../api" || exit 1
sortie=$(env -u TESTS_BASE_URL -u DATABASE_URL python -m pytest -m balayage -q -n auto -p no:cacheprovider 2>&1)
code=$?
tail -n 25 <<<"$sortie"
passes=$(grep -oE '[0-9]+ passed' <<<"$sortie" | tail -1 | grep -oE '[0-9]+')
if [ "$code" -ne 0 ]; then
    #  Les noms à l'alerte d'échec, dont le silence vaut pour une cause (coprofirst-ios#841).
    python ../scripts/ci/signaler_echec_ci.py --retenir <<<"$sortie" || true
    echo "✗ Un balayage échoue SANS base. Si c'est la base qui lui manque, le test se"
    echo "  déclare : @pytest.mark.avec_base (#3172, #4003)."
    exit "$code"
fi
if [ "${passes:-0}" -lt "$PLANCHER" ]; then
    echo "✗ ${passes:-0} balayage(s) passé(s), plancher $PLANCHER : le marquage ne voit plus rien (#3172)."
    exit 1
fi
echo "✓ ${passes} balayages du dépôt verts, sans base."
