"""L'effacement d'une arrivée déclarée, au plus tard deux ans après la réponse (#4130)."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from sqlmodel import Session

from app.utils import horloge
from app.utils.arrivee_declaree import purger

logger = logging.getLogger("hostachy.purge_arrivees")

#: L'identifiant de la tâche permanente (`main.py`, `TACHES_PERMANENTES`).
ID_TACHE = "purge_arrivees"


def effacer_les_arrivees_echues(
    session: Optional[Session] = None, maintenant: Optional[datetime] = None
) -> int:
    """La tâche permanente. Rend le nombre d'effacements. ⚠️ Ne lève jamais."""
    from app import contexte

    propre = session is None
    session = session or contexte.nouvelle_session()
    try:
        nombre = purger(session, maintenant or horloge.maintenant())
        session.commit()
        logger.info("Arrivées déclarées effacées : %d", nombre)
        return nombre
    except Exception as exc:  # noqa: BLE001 — une tâche planifiée ne lève pas
        session.rollback()
        logger.warning("Arrivées déclarées non effacées : %s", type(exc).__name__)
        return 0
    finally:
        if propre:
            session.close()


def enregistrer(planificateur) -> None:
    """La tâche permanente, chaque jour à 04:49, jouée pour chaque copropriété."""
    from app import contexte

    planificateur.add_job(
        contexte.pour_chaque_copropriete(effacer_les_arrivees_echues, "purge_arrivees"),
        "cron",
        hour=4,
        minute=49,
        id="purge_arrivees",
    )


__all__ = ["ID_TACHE", "effacer_les_arrivees_echues", "enregistrer"]
