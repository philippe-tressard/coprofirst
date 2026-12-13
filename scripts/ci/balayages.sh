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
#  que le test lit (`tests/aides_balayages.est_un_balayage`), jamais par une liste.
#  Sans `TESTS_BASE_URL` : un balayage qui voudrait la base échoue ici, et son
#  fichier se déclare `pytestmark = pytest.mark.avec_base`.
#
#  Cas zéro : moins de PLANCHER tests passés, c'est que rien n'a été marqué —
#  rouge, jamais un vert sur rien (`standards/04` §2).
# =============================================================================
set -uo pipefail
#  1 781 passés le 13/12/2026, une fois la lecture d'un fichier nommé reconnue (#3444).
PLANCHER=1500
cd "$(dirname "$0")/../../api" || exit 1
sortie=$(env -u TESTS_BASE_URL -u DATABASE_URL python -m pytest -m balayage -q -n auto -p no:cacheprovider 2>&1)
code=$?
tail -n 25 <<<"$sortie"
passes=$(grep -oE '[0-9]+ passed' <<<"$sortie" | tail -1 | grep -oE '[0-9]+')
if [ "$code" -ne 0 ]; then
    echo "✗ Un balayage échoue SANS base. S'il lit le dépôt ET exige la base, son fichier"
    echo "  se déclare : pytestmark = pytest.mark.avec_base (#3172)."
    exit "$code"
fi
if [ "${passes:-0}" -lt "$PLANCHER" ]; then
    echo "✗ ${passes:-0} balayage(s) passé(s), plancher $PLANCHER : le marquage ne voit plus rien (#3172)."
    exit 1
fi
echo "✓ ${passes} balayages du dépôt verts, sans base."
