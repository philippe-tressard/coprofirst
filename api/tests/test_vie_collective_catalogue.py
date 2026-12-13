"""Les textes du code placés dans un courriel de la vie collective sont au catalogue (#3322).

Balayage du dépôt, sans base — le rendu, lui, est éprouvé par
`test_vie_collective_courriel_langue.py` : un fichier qui lit le dépôt ET exige la base
échouerait aux balayages (`scripts/ci/balayages.sh`).
"""

from __future__ import annotations

import ast

from app.utils import messages_api
from tests.aides_sources import modules_app


def _rubriques_passees() -> set[str]:
    """Chaque `rubrique_label="…"` écrit par un appelant, dans `app/`."""
    vues: set[str] = set()
    for module in modules_app():
        for noeud in ast.walk(module.arbre):
            if isinstance(noeud, ast.Call):
                for mot in noeud.keywords:
                    if mot.arg == "rubrique_label" and isinstance(mot.value, ast.Constant):
                        vues.add(mot.value.value)
    return vues


def test_chaque_rubrique_et_chaque_statut_d_idee_sont_au_catalogue():
    from app.routers.idees import _STATUT_NOTIF_LABELS

    rubriques = _rubriques_passees()
    assert {"votre annonce", "votre idée", "votre sondage"} <= rubriques, "cas zéro"
    textes = messages_api.catalogue().textes
    absents = sorted((rubriques | set(_STATUT_NOTIF_LABELS.values())) - set(textes))
    assert not absents, f"au catalogue `textes` de messages_api.json : {absents}"
