"""Les courriels qu'un test fait « partir » : interceptés, jamais envoyés (#3775).

La fixture `courriels` vivait dans `test_changement_adresse.py` ; un second fichier
(`test_passkeys.py`) en a eu besoin, et un test qui sert de bibliothèque ne se découpe
plus sans casser ceux qui s'en servent. Elle s'importe par son nom :
`from tests.aides_envois import courriels  # noqa: F401 — la fixture`.
"""

from __future__ import annotations

import pytest


@pytest.fixture()
def courriels(monkeypatch) -> list[tuple[str, str, dict]]:
    """Les courriels « envoyés » : (code, destinataire, contexte) — rien ne part."""
    envois: list[tuple[str, str, dict]] = []

    async def _intercepter(code, to, context, *args, **kwargs):
        envois.append((code, to, context))

    monkeypatch.setattr("app.utils.email.send_email", _intercepter)
    return envois
