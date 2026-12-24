"""La base répond-elle ? — la question de `/health`, posée aussi par l'annonce de l'état du
site (`remontees_bug/annonce_etat.py`). Une réponse, jamais une exception."""

from __future__ import annotations

import logging

from sqlmodel import text

from app import contexte

#: Le nom du journal de l'API : ce que `/health` y écrit depuis l'origine.
_logger = logging.getLogger("hostachy.api")

OK, DEGRADE, INDISPONIBLE = "ok", "degrade", "db_unavailable"


def etat() -> str:
    """`OK`, `INDISPONIBLE` — ou `DEGRADE`, dans une installation commune dont une partie
    seulement des bases se sert (#2053) : ni nom ni nombre, la réponse est publique."""
    if contexte.est_commune():
        from app.installation_commune.bases_pretes import bilan
        from app.installation_commune.declaration import DeclarationInvalide

        try:
            pretes, total = bilan()
        except DeclarationInvalide:
            pretes, total = 0, 1
        if pretes:
            return OK if pretes == total else DEGRADE
        _logger.error("Health check : aucune base de copropriete servable")
        return INDISPONIBLE
    try:
        with contexte.nouvelle_session() as session:
            session.exec(text("SELECT 1"))  # type: ignore[arg-type]
        return OK
    except Exception as exc:  # noqa: BLE001 — toute panne de la base répond 503, jamais 500
        _logger.error("Health check DB failed : %s", exc)
        return INDISPONIBLE


__all__ = ["DEGRADE", "INDISPONIBLE", "OK", "etat"]
