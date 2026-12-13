"""Le schéma OpenAPI de l'application, pour les tests qui le lisent (#3440)."""

from __future__ import annotations

import pytest


@pytest.fixture(scope="module")
def schema() -> dict:
    """Calculé une fois par fichier : `app.openapi()` relit toutes les routes."""
    from app.main import app

    return app.openapi()
