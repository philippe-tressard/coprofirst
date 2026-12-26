"""L'effacement de ce qu'une vente garde des personnes, chaque nuit (#4129).

Deux règles, chacune dans sa transaction : les ventes de deux ans (`ventes.purger_ventes`), et
les notes d'un vendeur dès que la vente ne peut plus s'annuler (`vente_annulation`). La politique
promet « au plus tard deux ans » et « dans la semaine » : un passage par nuit, et des ventes prises
sept jours d'avance, laissent une nuit manquée sans conséquence.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from sqlmodel import Session

from app.utils import horloge
from app.utils.vente_annulation import oublier_les_notes
from app.utils.ventes import purger_ventes

logger = logging.getLogger("hostachy.purge_ventes")

#: L'identifiant de la tâche permanente (`main.py`, `TACHES_PERMANENTES`).
ID_TACHE = "purge_ventes"


def effacer_les_ventes_echues(
    session: Optional[Session] = None, maintenant: Optional[datetime] = None
) -> int:
    """La tâche permanente. Rend le nombre d'effacements. ⚠️ Ne lève jamais."""
    from app import contexte

    propre = session is None
    session = session or contexte.nouvelle_session()
    le = maintenant or horloge.maintenant()
    regles = {"ventes échues": lambda: purger_ventes(session, le)}
    regles["notes de vendeur"] = lambda: oublier_les_notes(session)
    effacees = 0
    try:
        for quoi, effacer in regles.items():
            try:
                nombre = effacer()
                session.commit()
                effacees += nombre
                logger.info("Ventes — %s effacées : %d", quoi, nombre)
            except Exception as exc:  # noqa: BLE001 — l'échec d'une règle n'arrête pas l'autre
                session.rollback()
                logger.warning("Ventes — %s non effacées : %s", quoi, type(exc).__name__)
    finally:
        if propre:
            session.close()
    return effacees


def enregistrer(planificateur) -> None:
    """La tâche permanente, chaque jour à 04:47, jouée pour chaque copropriété."""
    from app import contexte

    planificateur.add_job(
        contexte.pour_chaque_copropriete(effacer_les_ventes_echues, "purge_ventes"),
        "cron",
        hour=4,
        minute=47,
        id="purge_ventes",
    )


__all__ = ["ID_TACHE", "effacer_les_ventes_echues", "enregistrer"]
