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
#  AU POSTE, AUSSI LES TESTS QUI SE PASSENT DE BASE (#4214). Ils ne lisent pas le dépôt :
#  ce sont les règles pures, le schéma de l'API, les gabarits. Leur rouge n'arrivait
#  qu'après 13 min de CI. `tests/aides_sans_base` les marque, et rend à la suite celui
#  qui demande la base en jouant. En CI, non : la suite les joue à côté, avec sa base —
#  ici ils ne seraient que rejoués.
#
#  Cas zéro : moins de PLANCHER tests passés, c'est que rien n'a été marqué —
#  rouge, jamais un vert sur rien (`standards/04` §2).
# =============================================================================
set -uo pipefail
#  2 580 passés le 24/12/2026, les aides suivies d'un module à l'autre (#4003).
PLANCHER=2200
CHOIX=(-m balayage)
QUOI="balayages du dépôt"
#  La CI se reconnaît comme partout : 🔒 test_tests_du_poste.py.
case "${CI:-}" in
    1|true|TRUE|True|yes) ;;
    *)  #  6 010 passés le 27/12/2026, dont 2 980 sans base.
        PLANCHER=5200
        CHOIX=(-p tests.aides_sans_base -m "balayage or sans_base")
        QUOI="balayages du dépôt et tests sans base" ;;
esac
cd "$(dirname "$0")/../../api" || exit 1
sortie=$(env -u TESTS_BASE_URL -u DATABASE_URL python -m pytest "${CHOIX[@]}" -q -n auto -p no:cacheprovider 2>&1)
code=$?
tail -n 25 <<<"$sortie"
passes=$(grep -oE '[0-9]+ passed' <<<"$sortie" | tail -1 | grep -oE '[0-9]+')
if [ "$code" -ne 0 ]; then
    #  Les noms à l'alerte d'échec, dont le silence vaut pour une cause (coprofirst-ios#841).
    python ../scripts/ci/signaler_echec_ci.py --retenir <<<"$sortie" || true
    echo "✗ Un test échoue SANS base (${QUOI}). Pour un balayage, si c'est la base qui lui manque, le test se"
    echo "  déclare : @pytest.mark.avec_base (#3172, #4003)."
    exit "$code"
fi
if [ "${passes:-0}" -lt "$PLANCHER" ]; then
    echo "✗ ${passes:-0} ${QUOI} passés, plancher $PLANCHER : le marquage ne voit plus rien (#3172)."
    exit 1
fi
echo "✓ ${passes} ${QUOI} verts, sans base."
