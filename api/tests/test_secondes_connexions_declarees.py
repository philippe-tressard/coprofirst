"""Chaque seconde connexion déclarée nomme une fonction du dépôt, avec sa raison (#3899).

`SECONDES_CONNEXIONS` (`aides_connexions`) ne fait que baisser : une lecture qui reçoit
enfin la session de sa route s'en retire, et une entrée qui ne nomme plus rien
fait échouer ici.
"""

from __future__ import annotations

import ast
from pathlib import Path

from tests.aides_connexions import SECONDES_CONNEXIONS

_APP = Path(__file__).resolve().parent.parent / "app"


def _fonctions(fichier: Path) -> set[str]:
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    return {
        n.name for n in ast.walk(arbre) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
    }


def test_chaque_seconde_connexion_declaree_existe():
    ecarts = []
    for site, raison in SECONDES_CONNEXIONS.items():
        fichier, _, fonction = site.partition(":")
        if not raison.strip():
            ecarts.append(f"{site} : sans raison")
        elif not (_APP / fichier).is_file() or fonction not in _fonctions(_APP / fichier):
            ecarts.append(f"{site} : ne nomme plus une fonction de app/ — à retirer")
    assert not ecarts, "\n".join(ecarts)
