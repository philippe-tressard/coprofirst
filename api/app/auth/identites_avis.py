"""Prévenir la personne qu'un compte Google ou Apple vient d'être lié au sien (#3775).

Même famille que l'avis d'une passkey ajoutée (`passkeys_avis`) : un moyen DURABLE d'entrer,
posé depuis une session. Le courriel part à l'adresse du compte, et rien ne le coupe.
"""

from __future__ import annotations

from fastapi import BackgroundTasks
from sqlmodel import Session

from app.auth.passkeys_avis import contexte_passkey
from app.models.core import Utilisateur


def prevenir_du_lien(
    session: Session, user: Utilisateur, nom: str, background_tasks: BackgroundTasks
) -> None:
    """Met en file l'avis « compte lié » — sans `destinataire_id` : aucune préférence ne le
    coupe (`test_courriels_transactionnels.py`)."""
    from app.utils.email import send_email

    contexte = contexte_passkey(session, user)
    contexte["fournisseur"] = nom
    background_tasks.add_task(
        send_email, code="identite_externe_ajoutee_avis", to=user.email, context=contexte
    )
