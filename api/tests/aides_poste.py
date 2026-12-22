"""Les tests « du poste » : ils ne se jouent pas en CI (#3877).

Un test qui compare le dépôt à un fichier de l'OUTILLAGE du poste (`~/.claude`, privé,
absent de l'exécuteur de CI) n'a rien à mesurer là-bas. Le sauter y serait un SAUT, et un
saut fait échouer la CI (#2952) ; le laisser passer sans rien comparer serait un vert sur
rien (`standards/04` §2). Il se déclare donc `@pytest.mark.poste` : en CI il est RETIRÉ de
la collecte (« deselected » au bilan, jamais « skipped »), au poste il joue — et s'il ne
trouve pas son fichier, il saute en INCONNU comme avant.

La CI se reconnaît comme `issue_sauts` (`scripts/ci/mesure-postgresql.sh`) la reconnaît :
🔒 test_tests_du_poste.py refuse que les deux lectures divergent.
"""

from __future__ import annotations

#: Les valeurs de `CI` qui disent « exécuteur d'intégration continue ».
VALEURS_CI = frozenset({"1", "true", "TRUE", "True", "yes"})


def est_en_ci(valeur: str | None) -> bool:
    """PURE. `CI` vaut-il l'une des valeurs que la CI pose ?"""
    return (valeur or "") in VALEURS_CI


def retirer_les_tests_du_poste(config, items: list, ci: str | None) -> None:
    """Hors du poste, retire de la collecte les tests marqués `poste` (le bilan les compte)."""
    if not est_en_ci(ci):
        return
    retires = [item for item in items if item.get_closest_marker("poste")]
    if retires:
        config.hook.pytest_deselected(items=retires)
        items[:] = [item for item in items if item not in retires]
