"""Un objet attendu qui n'est pas revenu : la cloche sonne une fois, le lendemain (#4362).

Elle sonne chez le détenteur s'il a un compte. Une entreprise ou une personne extérieure n'en a
pas : c'est alors le membre du conseil qui le lui a confié, et tout le conseil si ce membre est
parti. Une seule fois par date : la corriger (`gestes.changer_retour`) relance le compte.

🔒 La cloche ne dit que le repère, jamais ce que la clé ouvre ni où elle se range. Le lien n'est
donné qu'au conseil, à qui l'écran est réservé.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Optional

from sqlmodel import Session, col, select

from app.auth.deps import est_moderateur
from app.models.core import Utilisateur
from app.models.materiel import DetentionObjet, ObjetCommun
from app.utils import horloge
from app.utils.cloche import sonner_systeme
from app.utils.dates_fr import date_courte
from app.utils.destinataires import membres_cs_ou_admin
from app.utils.liens import lien_element
from app.utils.recuperer import ou_rien

logger = logging.getLogger("hostachy.materiel")

#: L'identifiant de la tâche permanente (`TACHES_PERMANENTES`).
ID_TACHE = "rappels_objets_communs"


def _actif(session: Session, compte_id: Optional[int]) -> Optional[Utilisateur]:
    compte = ou_rien(session, Utilisateur, compte_id)
    return compte if compte is not None and compte.actif else None


def _rappeler(session: Session, detention: DetentionObjet, objet: ObjetCommun) -> None:
    attendu = date_courte(detention.retour_prevu)
    lien = lien_element("objet", objet.id)
    if (detenteur := _actif(session, detention.detenteur_id)) is not None:
        destinataires = [detenteur]
        corps = f"Son retour était attendu le {attendu}. Rendez-le au conseil syndical."
    else:
        relais = _actif(session, detention.saisi_par_id)
        destinataires = [relais] if relais else membres_cs_ou_admin(session)
        corps = f"Confié à quelqu'un d'autre, son retour était attendu le {attendu}."
    for compte in destinataires:
        sonner_systeme(
            session,
            "objet_commun",
            destinataire_id=compte.id,
            type="system",
            titre=f"{objet.repere} n'est pas revenu",
            corps=corps,
            lien=lien if est_moderateur(compte) else None,
        )


def rappeler_les_retours(
    session: Optional[Session] = None, aujourd_hui: Optional[date] = None
) -> int:
    """La tâche permanente. Rend le nombre de rappels. ⚠️ Ne lève jamais."""
    from app import contexte

    propre = session is None
    session = session or contexte.nouvelle_session()
    jour = aujourd_hui or horloge.aujourd_hui()
    rappeles = 0
    try:
        en_retard = session.exec(
            select(DetentionObjet, ObjetCommun)
            .join(ObjetCommun, col(ObjetCommun.id) == DetentionObjet.objet_id)
            .where(
                col(DetentionObjet.rendu_le).is_(None),
                col(DetentionObjet.rappele_le).is_(None),
                col(DetentionObjet.retour_prevu) < jour,
            )
        ).all()
        for detention, objet in en_retard:
            _rappeler(session, detention, objet)
            detention.rappele_le = horloge.maintenant()
            session.add(detention)
            rappeles += 1
        session.commit()
        logger.info("Matériel et clés : %d rappel(s) de retour", rappeles)
    except Exception as exc:  # noqa: BLE001 — la tâche planifiée ne meurt pas
        session.rollback()
        rappeles = 0
        logger.warning("Matériel et clés : rappels non envoyés (%s)", type(exc).__name__)
    finally:
        if propre:
            session.close()
    return rappeles


def enregistrer(planificateur) -> None:
    """La tâche permanente, chaque jour à 09:05, jouée pour chaque copropriété."""
    from app import contexte

    planificateur.add_job(
        contexte.pour_chaque_copropriete(rappeler_les_retours, "rappels_objets_communs"),
        "cron",
        hour=9,
        minute=5,
        id="rappels_objets_communs",
    )


__all__ = ["ID_TACHE", "enregistrer", "rappeler_les_retours"]
