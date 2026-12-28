"""Prévenir la personne qu'une TV vient d'être appairée à son compte.

Même famille que l'avis d'une passkey ajoutée (`passkeys_avis`) : un accès DURABLE à ce que le
compte lit, posé depuis une session. Le courriel part à l'adresse du compte, et rien ne le coupe.
"""

from __future__ import annotations

from fastapi import BackgroundTasks
from sqlmodel import Session

from app.auth.passkeys_avis import contexte_passkey
from app.models.core import Utilisateur


def prevenir_de_l_appairage(
    session: Session, user: Utilisateur, nom: str, background_tasks: BackgroundTasks
) -> None:
    """Met en file l'avis « TV appairée » — sans `destinataire_id` : aucune préférence ne le
    coupe (`test_courriels_transactionnels.py`)."""
    from app.utils.email import send_email

    contexte = contexte_passkey(session, user)
    contexte["television_nom"] = nom
    background_tasks.add_task(
        send_email, code="television_appairee_avis", to=user.email, context=contexte
    )
