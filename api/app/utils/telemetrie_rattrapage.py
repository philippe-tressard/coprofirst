"""L'agrégation de la télémétrie doit-elle se rejouer au démarrage, sans attendre 2 h ?

Le FAIT qu'interroge `utils/rattrapage` pour cette tâche : ce que la base attend encore. Sorti
de `telemetry_aggregation`, qui garde l'agrégation elle-même (modularité, #3459).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from sqlmodel import Session, select

from app.models.core import HistoriqueTelemetrie, TelemetryDaily
from app.utils import horloge, telemetrie_presence
from app.utils.telemetry_aggregation import REAGREGATION_JOURS


def derniere_agregation_reussie(session) -> Optional[datetime]:
    """L'horodatage de la dernière agrégation qui a abouti, ou `None`.

    Le fait qu'interroge le rattrapage — la RÈGLE, elle, vit dans
    `utils/rattrapage.py` et sert aussi la sauvegarde (#876). Elle était écrite
    ici, et le commentaire de `main.py` annonçait déjà qu'elle « ne concerne pas
    que la télémétrie » : elle n'a servi qu'à elle pendant une journée.
    """
    ligne = session.exec(
        select(HistoriqueTelemetrie)
        .where(HistoriqueTelemetrie.statut == "succes")
        .order_by(HistoriqueTelemetrie.cree_le.desc())
        .limit(1)
    ).first()
    return ligne.cree_le if ligne else None


def reagregation_en_attente(session: Session) -> bool:
    """Reste-t-il un jour récent dont l'agrégat ne distingue pas le gestionnaire ?

    Après la mise en production du filtre « sans le gestionnaire du site », les
    lignes déjà agrégées portent `None` jusqu'au PROCHAIN passage de 02:00 : la
    vue Mois lisait zéro vue du gestionnaire, donc ne proposait pas le filtre —
    toute la journée de la mise en production (03/10/2026, signalé à l'écran).
    Les évènements de ces jours existent encore : on les réagrège sans attendre.
    """
    plancher = (
        horloge.a_paris(horloge.maintenant()) - timedelta(days=REAGREGATION_JOURS)
    ).strftime("%Y-%m-%d")
    return (
        session.exec(
            select(TelemetryDaily.id)
            .where(TelemetryDaily.gestionnaire.is_(None), TelemetryDaily.jour >= plancher)
            .limit(1)
        ).first()
        is not None
    )


def derniere_agregation_ou_rejeu(session: Session) -> Optional[datetime]:
    """Le fait qu'interroge le rattrapage : `derniere_agregation_reussie`, ou `None`
    (« rien n'a abouti », donc on rejoue) tant qu'une réagrégation est en attente, ou qu'un
    mois terminé attend son nombre de personnes (#4263)."""
    if reagregation_en_attente(session) or telemetrie_presence.mois_a_compter(
        session, horloge.a_paris(horloge.maintenant())
    ):
        return None
    return derniere_agregation_reussie(session)
