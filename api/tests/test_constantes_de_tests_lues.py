"""Une constante de module d'un fichier de tests est lue dans son fichier (#3443).

Ruff ne signale pas une constante de module inutilisée : `ECART_CONNU`, une
exception déclarée que rien ne lisait, a survécu ainsi, avec quatre autres
constantes et un reste de test de migration retiré. Une constante qu'aucun test
ne lit ne garde rien — l'écart qu'elle nomme non plus.

Un fichier de tests ne s'importe pas depuis un autre (`test_aides_de_tests_source_unique`) :
lue nulle part dans son fichier, une constante n'est lue nulle part.
"""

from __future__ import annotations

import ast

from tests.aides_sources import sources_api

#: Les noms que pytest lit lui-même, sans qu'aucun test les nomme.
LUS_PAR_PYTEST = frozenset({"pytestmark", "pytest_plugins"})


def constantes_non_lues(source: str) -> list[str]:
    """Les constantes de niveau module (MAJUSCULES) jamais lues dans le module. PURE."""
    arbre = ast.parse(source)
    definies: dict[str, int] = {}
    for noeud in arbre.body:
        cibles = noeud.targets if isinstance(noeud, ast.Assign) else []
        if isinstance(noeud, ast.AnnAssign):
            cibles = [noeud.target]
        for cible in cibles:
            if isinstance(cible, ast.Name) and cible.id.lstrip("_").isupper():
                definies.setdefault(cible.id, noeud.lineno)
    lues = {
        n.id for n in ast.walk(arbre) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
    }
    return sorted(
        f"{nom} (l. {ligne})"
        for nom, ligne in definies.items()
        if nom not in lues and nom not in LUS_PAR_PYTEST
    )


def test_chaque_constante_de_test_est_lue_dans_son_fichier():
    fautes = {
        chemin.name: noms
        for chemin, source in sources_api("tests", minimum=500)
        if chemin.name.startswith("test_") and (noms := constantes_non_lues(source))
    }
    assert not fautes, (
        "Constante(s) de module qu'aucun test ne lit — la retirer, ou la faire lire par "
        f"le test qu'elle devait tenir : {fautes}"
    )


def test_le_controle_sait_REFUSER():
    source = "A = 1\nB: int = 2\n_C = (3,)\npytestmark = 0\n\ndef test_x():\n    assert B\n"
    assert constantes_non_lues(source) == ["A (l. 1)", "_C (l. 3)"]
